"""
PDF & Image Invoice Parser + Hybrid Router for DocumentIQ.
Runs pdfplumber + regex extraction first for speed and zero API cost.
If any key field is missing (or the file is a scanned PDF or image),
falls back to Gemini and records extraction_method, confidence, and status.
"""

import logging
import os
import re
from datetime import datetime
from typing import List, Optional

import pandas as pd
import pdfplumber

from gemini_service import (
    GeminiExtractionError,
    GeminiQuotaExhaustedError,
    extract_invoice_with_gemini,
)
from insights import categorize_invoice
from validator import validate_invoice

logger = logging.getLogger("documentiq.parser")
if not logger.handlers:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

MAX_PAGES_PER_INVOICE = 10

GENERIC_VENDOR_PLACEHOLDERS = {
    "unknown vendor",
    "invoice",
    "tax invoice",
    "receipt",
    "bill",
}


def get_missing_key_fields(record: dict) -> List[str]:
    """Return list of key fields missing or unresolved after extraction."""
    missing: List[str] = []

    inv_num = (record.get("invoice_number") or "").strip()
    if not inv_num or inv_num.upper() == "UNKNOWN":
        missing.append("invoice_number")

    inv_date = (record.get("date") or "").strip()
    if not inv_date or inv_date.lower() == "unknown":
        missing.append("date")

    vendor = (record.get("vendor_name") or "").strip()
    if not vendor or vendor.lower() in GENERIC_VENDOR_PLACEHOLDERS:
        missing.append("vendor_name")

    total = record.get("total_amount")
    try:
        if total is None or pd.isna(total) or float(total) <= 0:
            missing.append("total_amount")
    except (TypeError, ValueError):
        missing.append("total_amount")

    return missing


def _extract_raw_pdf_text(file_path: str) -> str:
    """Extract raw text from PDF pages using pdfplumber and enforce page limit."""
    text_chunks: List[str] = []
    with pdfplumber.open(file_path) as pdf:
        if len(pdf.pages) > MAX_PAGES_PER_INVOICE:
            raise ValueError(
                f"Invoice has {len(pdf.pages)} pages, exceeding the {MAX_PAGES_PER_INVOICE}-page limit."
            )
        for page in pdf.pages:
            page_text = page.extract_text()
            if page_text:
                text_chunks.append(page_text)
    return "\n".join(text_chunks)


def _extract_with_regex(text: str, filename: str) -> dict:
    """Run rule-based regex extraction on extracted PDF text."""
    return {
        "invoice_number": _extract_invoice_number(text),
        "date": _extract_date(text, label="date"),
        "due_date": _extract_date(text, label="due"),
        "vendor_name": _extract_vendor_name(text),
        "vendor_address": _extract_vendor_address(text),
        "tax_amount": _extract_amount(text, label="tax"),
        "total_amount": _extract_amount(text, label="total"),
        "line_items": [],
        "currency": None,
        "filename": filename,
        "uploaded_at": datetime.utcnow().isoformat(),
    }


def _merge_ai_result(regex_record: Optional[dict], ai_result: dict, filename: str) -> dict:
    """Map Gemini structured output into the DocumentIQ invoice record format."""
    base = regex_record or {
        "invoice_number": "UNKNOWN",
        "date": "Unknown",
        "due_date": None,
        "vendor_name": "Unknown Vendor",
        "vendor_address": None,
        "tax_amount": None,
        "total_amount": 0.0,
        "line_items": [],
        "currency": None,
        "filename": filename,
        "uploaded_at": datetime.utcnow().isoformat(),
    }

    ai_vendor = (ai_result.get("vendor") or "").strip()
    ai_inv_num = (ai_result.get("invoice_number") or "").strip()
    ai_date = (ai_result.get("invoice_date") or "").strip()
    ai_tax = ai_result.get("tax")
    ai_total = ai_result.get("total")
    ai_currency = (ai_result.get("currency") or "").strip() or None
    ai_items = ai_result.get("line_items") or []

    vendor_name = ai_vendor or base.get("vendor_name") or "Unknown Vendor"
    invoice_number = ai_inv_num or base.get("invoice_number") or "UNKNOWN"
    invoice_date = ai_date or base.get("date") or "Unknown"

    tax_amount = ai_tax if ai_tax is not None else base.get("tax_amount")
    total_amount = ai_total if ai_total is not None else base.get("total_amount", 0.0)

    return {
        "invoice_number": invoice_number,
        "date": invoice_date,
        "due_date": base.get("due_date"),
        "vendor_name": vendor_name,
        "vendor_address": base.get("vendor_address"),
        "tax_amount": tax_amount,
        "total_amount": total_amount,
        "line_items": ai_items,
        "currency": ai_currency,
        "filename": filename,
        "uploaded_at": base.get("uploaded_at") or datetime.utcnow().isoformat(),
    }


def _standardize_record(
    record: dict,
    extraction_method: str,
    file_hash: Optional[str] = None,
    quota_fallback: bool = False,
    extraction_warning: Optional[str] = None,
) -> dict:
    """Use Pandas to standardize/clean scalar fields and attach metadata."""
    scalar_df = pd.DataFrame([{
        "invoice_number": record.get("invoice_number"),
        "date": record.get("date"),
        "due_date": record.get("due_date"),
        "vendor_name": record.get("vendor_name"),
        "vendor_address": record.get("vendor_address"),
        "tax_amount": record.get("tax_amount"),
        "total_amount": record.get("total_amount"),
        "currency": record.get("currency"),
        "filename": record.get("filename"),
        "uploaded_at": record.get("uploaded_at"),
    }])

    for col in ["invoice_number", "date", "due_date", "vendor_name", "vendor_address", "currency"]:
        scalar_df[col] = scalar_df[col].apply(lambda x: x.strip() if isinstance(x, str) else x)

    scalar_df["tax_amount"] = pd.to_numeric(scalar_df["tax_amount"], errors="coerce")
    scalar_df["total_amount"] = pd.to_numeric(scalar_df["total_amount"], errors="coerce")

    cleaned = scalar_df.iloc[0].to_dict()
    for key, value in cleaned.items():
        if pd.isna(value):
            cleaned[key] = None

    # Ensure native Python types & safe defaults
    if not cleaned.get("invoice_number"):
        cleaned["invoice_number"] = "UNKNOWN"
    if not cleaned.get("date"):
        cleaned["date"] = "Unknown"
    if not cleaned.get("vendor_name"):
        cleaned["vendor_name"] = "Unknown Vendor"
    cleaned["total_amount"] = float(cleaned["total_amount"]) if cleaned.get("total_amount") is not None else 0.0
    if cleaned.get("tax_amount") is not None:
        cleaned["tax_amount"] = float(cleaned["tax_amount"])

    cleaned["line_items"] = record.get("line_items") or []
    cleaned["extraction_method"] = extraction_method
    cleaned["file_hash"] = file_hash
    cleaned["category"] = record.get("category") or "Other"
    cleaned["anomaly_flags"] = record.get("anomaly_flags") or []
    cleaned["corrected_by_user"] = bool(record.get("corrected_by_user", False))
    if quota_fallback:
        cleaned["quota_fallback"] = True
    if extraction_warning:
        cleaned["extraction_warning"] = extraction_warning
    return cleaned


def _finalize_invoice(standardized: dict, allow_ai: bool, text_hint: str = "") -> dict:
    """Run validation scoring and auto-categorization before returning record."""
    validated = validate_invoice(standardized)
    validated["category"] = categorize_invoice(
        validated,
        allow_ai=allow_ai,
        text_hint=text_hint,
    )
    return validated


def extract_invoice_data(
    file_path: str,
    filename: str,
    mime_type: Optional[str] = None,
    file_hash: Optional[str] = None,
    force_regex: bool = False,
) -> dict:
    """
    Extract and validate structured invoice data from a PDF or PNG/JPG image.

    - For images or scanned PDFs (no selectable text), routes to Gemini vision.
    - For text PDFs, runs regex first and skips Gemini when all key fields match.
    - Falls back to regex-only mode with a clear warning if Gemini daily quota is exhausted.
    """
    ext = os.path.splitext(filename or file_path)[1].lower()
    is_image = ext in (".png", ".jpg", ".jpeg") or (mime_type is not None and mime_type.startswith("image/"))

    if is_image:
        if force_regex:
            raise ValueError(
                "Gemini daily quota exhausted; image invoices cannot be extracted in regex-only mode."
            )
        logger.info("Image invoice '%s' routed directly to Gemini vision extraction.", filename)
        try:
            ai_result = extract_invoice_with_gemini(file_path=file_path, mime_type=mime_type)
            merged = _merge_ai_result(None, ai_result, filename)
            standardized = _standardize_record(merged, extraction_method="ai", file_hash=file_hash)
            return _finalize_invoice(standardized, allow_ai=True)
        except GeminiQuotaExhaustedError as exc:
            logger.error("Gemini quota exhausted on image '%s': %s", filename, exc)
            raise GeminiQuotaExhaustedError(
                "Gemini daily quota exhausted; image invoices cannot be extracted in regex-only mode."
            ) from exc
        except GeminiExtractionError as exc:
            logger.error("Gemini extraction failed for image '%s': %s", filename, exc)
            raise ValueError(f"Could not extract data from image invoice: {exc}") from exc

    text = _extract_raw_pdf_text(file_path)

    if not text.strip():
        if force_regex:
            raise ValueError(
                "No selectable text in PDF and Gemini is unavailable (regex-only mode active)."
            )
        logger.info("No extractable text in '%s'; routing directly to Gemini image extraction.", filename)
        try:
            ai_result = extract_invoice_with_gemini(file_path=file_path, mime_type="application/pdf")
            merged = _merge_ai_result(None, ai_result, filename)
            standardized = _standardize_record(merged, extraction_method="ai", file_hash=file_hash)
            return _finalize_invoice(standardized, allow_ai=True)
        except GeminiQuotaExhaustedError as exc:
            logger.error("Gemini quota exhausted on scanned PDF '%s': %s", filename, exc)
            raise GeminiQuotaExhaustedError(
                "Gemini daily quota exhausted; scanned PDFs cannot be extracted in regex-only mode."
            ) from exc
        except GeminiExtractionError as exc:
            logger.error("Gemini extraction failed for scanned PDF '%s': %s", filename, exc)
            raise ValueError(f"Could not extract text from PDF and Gemini fallback failed: {exc}") from exc

    regex_record = _extract_with_regex(text, filename)
    missing_fields = get_missing_key_fields(regex_record)

    if not missing_fields or force_regex:
        warning_msg = None
        if force_regex and missing_fields:
            warning_msg = "Gemini daily quota exhausted — processed in regex-only mode."
        logger.info(
            "Regex extraction used for '%s' (missing=%s, force_regex=%s).",
            filename,
            missing_fields,
            force_regex,
        )
        standardized = _standardize_record(
            regex_record,
            extraction_method="regex",
            file_hash=file_hash,
            quota_fallback=bool(force_regex and missing_fields),
            extraction_warning=warning_msg,
        )
        return _finalize_invoice(standardized, allow_ai=not force_regex, text_hint=text)

    logger.info(
        "Regex incomplete for '%s' (missing=%s); calling Gemini fallback.",
        filename,
        missing_fields,
    )
    try:
        ai_result = extract_invoice_with_gemini(file_path=file_path, text=text)
        merged = _merge_ai_result(regex_record, ai_result, filename)
        standardized = _standardize_record(merged, extraction_method="ai", file_hash=file_hash)
        return _finalize_invoice(standardized, allow_ai=True, text_hint=text)
    except GeminiQuotaExhaustedError as exc:
        warning_msg = "Gemini daily quota exhausted — fell back to regex-only mode."
        logger.warning("%s (file='%s': %s)", warning_msg, filename, exc)
        standardized = _standardize_record(
            regex_record,
            extraction_method="regex",
            file_hash=file_hash,
            quota_fallback=True,
            extraction_warning=warning_msg,
        )
        return _finalize_invoice(standardized, allow_ai=False, text_hint=text)
    except GeminiExtractionError as exc:
        logger.warning(
            "Gemini fallback failed for '%s' (%s); returning partial regex extraction.",
            filename,
            exc,
        )
        standardized = _standardize_record(
            regex_record,
            extraction_method="regex",
            file_hash=file_hash,
            extraction_warning=f"AI fallback unavailable ({exc}); saved partial regex extraction.",
        )
        return _finalize_invoice(standardized, allow_ai=False, text_hint=text)


def _extract_invoice_number(text: str) -> str:
    """Extract invoice number using common patterns."""
    patterns = [
        r'Invoice\s+Number\s*:?\s*([A-Z0-9\-]+)',
        r'Invoice\s+ID\s*:?\s*([A-Z0-9\-]+)',
        r'Invoice\s*#\s*:?\s*([A-Z0-9\-]+)',
        r'(INV[\-]?\d[\w\-]*)',
    ]
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return match.group(1).strip()
    return "UNKNOWN"


def _extract_date(text: str, label: str = "date") -> Optional[str]:
    """Extract date fields (invoice date or due date)."""
    if label == "due":
        patterns = [
            r'Due\s+Date\s*:?\s*(\d{1,2}[\/\-]\d{1,2}[\/\-]\d{2,4})',
            r'Due\s*:?\s*(\d{1,2}[\/\-]\d{1,2}[\/\-]\d{2,4})',
            r'Payment\s+Due\s*:?\s*(\d{1,2}[\/\-]\d{1,2}[\/\-]\d{2,4})',
            r'Due\s+Date\s*:?\s*([A-Za-z]+\s+\d{1,2},?\s+\d{4})',
        ]
    else:
        patterns = [
            r'Invoice\s+Date\s*:?\s*(\d{1,2}[\/\-]\d{1,2}[\/\-]\d{2,4})',
            r'Date\s*:?\s*(\d{1,2}[\/\-]\d{1,2}[\/\-]\d{2,4})',
            r'Date\s*:?\s*([A-Za-z]+\s+\d{1,2},?\s+\d{4})',
            r'Issued\s*:?\s*(\d{1,2}[\/\-]\d{1,2}[\/\-]\d{2,4})',
        ]
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return match.group(1).strip()
    return None if label == "due" else "Unknown"


def _extract_vendor_name(text: str) -> str:
    """Extract vendor/company name from invoice header."""
    patterns = [
        r'From\s*:?\s*(.+)',
        r'Vendor\s*:?\s*(.+)',
        r'Supplier\s*:?\s*(.+)',
        r'Company\s*:?\s*(.+)',
        r'Sold\s+By\s*:?\s*(.+)',
    ]
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            name = match.group(1).strip()
            return name.split('\n')[0].strip()

    lines = [l.strip() for l in text.split('\n') if l.strip()]
    if lines:
        return lines[0]
    return "Unknown Vendor"


def _extract_vendor_address(text: str) -> Optional[str]:
    """Extract vendor address."""
    patterns = [
        r'Address\s*:\s*([^\n]+)',
    ]
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            address = match.group(1).strip()
            address = address.split('INVOICE')[0].strip()
            address = address.split('Invoice Number')[0].strip()
            return address if address else None
    return None


def _extract_amount(text: str, label: str = "total") -> float:
    """Extract monetary amounts (total or tax)."""
    if label == "tax":
        patterns = [
            r'Tax\s*\([^)]*\)\s*:?\s*\$?\s*([\d,]+\.?\d*)',
            r'Tax\s*:?\s*\$?\s*([\d,]+\.?\d*)',
            r'GST\s*:?\s*\$?\s*([\d,]+\.?\d*)',
            r'VAT\s*:?\s*\$?\s*([\d,]+\.?\d*)',
            r'Tax\s+Amount\s*:?\s*\$?\s*([\d,]+\.?\d*)',
        ]
    else:
        patterns = [
            r'Total\s+Amount\s*:?\s*\$?\s*([\d,]+\.?\d*)',
            r'Grand\s+Total\s*:?\s*\$?\s*([\d,]+\.?\d*)',
            r'Total\s+Due\s*:?\s*\$?\s*([\d,]+\.?\d*)',
            r'Amount\s+Due\s*:?\s*\$?\s*([\d,]+\.?\d*)',
            r'Total\s*:?\s*\$?\s*([\d,]+\.?\d*)',
            r'Balance\s+Due\s*:?\s*\$?\s*([\d,]+\.?\d*)',
        ]
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            amount_str = match.group(1).replace(',', '')
            try:
                return float(amount_str)
            except ValueError:
                continue
    return 0.0
