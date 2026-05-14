"""
PDF Invoice Parser for DocumentIQ.
Uses pdfplumber to extract text from PDF invoices, then applies
rule-based parsing and regex pattern matching to extract structured fields.
"""

import pdfplumber
import re
import pandas as pd
from datetime import datetime

def extract_invoice_data(file_path: str, filename: str) -> dict:
    """
    Extract structured invoice data from a PDF file.
    
    Args:
        file_path: Path to the uploaded PDF file.
        filename: Original filename of the uploaded PDF.
    
    Returns:
        Dictionary containing extracted invoice fields.
    """
    text = ""
    with pdfplumber.open(file_path) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text()
            if page_text:
                text += page_text + "\n"

    if not text.strip():
        raise ValueError("Could not extract any text from the PDF.")

    # Extract fields using regex pattern matching
    invoice_number = _extract_invoice_number(text)
    date = _extract_date(text, label="date")
    due_date = _extract_date(text, label="due")
    vendor_name = _extract_vendor_name(text)
    vendor_address = _extract_vendor_address(text)
    tax_amount = _extract_amount(text, label="tax")
    total_amount = _extract_amount(text, label="total")

    # Use Pandas to standardize and clean the data
    df = pd.DataFrame([{
        "invoice_number": invoice_number,
        "date": date,
        "due_date": due_date,
        "vendor_name": vendor_name,
        "vendor_address": vendor_address,
        "tax_amount": tax_amount,
        "total_amount": total_amount,
        "filename": filename,
        "uploaded_at": datetime.utcnow().isoformat()
    }])

    # Clean string fields
    for col in ["invoice_number", "vendor_name", "vendor_address"]:
        df[col] = df[col].apply(lambda x: x.strip() if isinstance(x, str) else x)

    # Convert numeric fields
    df["tax_amount"] = pd.to_numeric(df["tax_amount"], errors="coerce")
    df["total_amount"] = pd.to_numeric(df["total_amount"], errors="coerce")

    record = df.iloc[0].to_dict()

    # Replace NaN values with None for JSON serialization
    for key, value in record.items():
        if pd.isna(value):
            record[key] = None

    return record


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


def _extract_date(text: str, label: str = "date") -> str:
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
            # Take only the first line of the match
            return name.split('\n')[0].strip()

    # Fallback: first non-empty line is often the company name
    lines = [l.strip() for l in text.split('\n') if l.strip()]
    if lines:
        return lines[0]
    return "Unknown Vendor"


def _extract_vendor_address(text: str) -> str:
    """Extract vendor address."""
    patterns = [
        r'Address\s*:\s*([^\n]+)',
    ]
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            address = match.group(1).strip()
            # Don't include invoice metadata that might follow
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
