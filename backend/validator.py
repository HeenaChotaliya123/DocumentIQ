"""
Invoice Validation & Confidence Scoring for DocumentIQ.
Checks required fields, date validity, positive amounts, and line-item arithmetic
to compute a confidence score (0.0-1.0) and status ('auto_approved' or 'needs_review').
"""

import logging
from datetime import datetime
from typing import List, Tuple

import pandas as pd

logger = logging.getLogger("documentiq.validator")
if not logger.handlers:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

GENERIC_VENDOR_PLACEHOLDERS = {
    "unknown vendor",
    "invoice",
    "tax invoice",
    "receipt",
    "bill",
}

AUTO_APPROVE_THRESHOLD = 0.80


def _is_valid_date(date_str: str) -> Tuple[bool, str]:
    """Validate an invoice date string and ensure year is in a sensible range."""
    if not date_str or not isinstance(date_str, str):
        return False, "Missing invoice date."

    cleaned = date_str.strip()
    if cleaned.lower() == "unknown":
        return False, "Invoice date could not be extracted."

    parsed = pd.to_datetime(cleaned, format="mixed", dayfirst=False, errors="coerce")
    if pd.isna(parsed):
        parsed = pd.to_datetime(cleaned, format="mixed", dayfirst=True, errors="coerce")
    if pd.isna(parsed):
        return False, f"Invalid invoice date format: '{cleaned}'."

    current_year = datetime.utcnow().year
    if parsed.year < 1990 or parsed.year > current_year + 2:
        return False, f"Invoice date year out of expected range: {parsed.year}."

    return True, ""


def _check_amounts(record: dict) -> Tuple[List[str], float]:
    """Verify total, tax, and line item amounts are valid and positive."""
    reasons: List[str] = []
    penalty = 0.0

    total = record.get("total_amount")
    try:
        total_val = float(total) if total is not None else 0.0
    except (TypeError, ValueError):
        total_val = 0.0

    if total_val <= 0:
        reasons.append("Total amount must be positive and greater than 0.")
        penalty += 0.30

    tax = record.get("tax_amount")
    if tax is not None:
        try:
            tax_val = float(tax)
            if tax_val < 0:
                reasons.append("Tax amount cannot be negative.")
                penalty += 0.25
            elif total_val > 0 and tax_val >= total_val:
                reasons.append("Tax amount must be less than total amount.")
                penalty += 0.25
        except (TypeError, ValueError):
            reasons.append("Tax amount is not a valid number.")
            penalty += 0.15

    return reasons, penalty


def _check_line_items(record: dict) -> Tuple[List[str], float, bool]:
    """
    Validate line-item arithmetic and check that line items sum to subtotal or total.
    Returns (reasons, penalty, has_critical_mismatch).
    """
    reasons: List[str] = []
    penalty = 0.0
    critical = False

    line_items = record.get("line_items") or []
    if not isinstance(line_items, list) or len(line_items) == 0:
        # Regex extraction does not extract line items; slight confidence reduction only.
        return reasons, 0.05, False

    total_val = float(record.get("total_amount") or 0.0)
    tax_val = float(record.get("tax_amount") or 0.0)
    expected_subtotal = total_val - tax_val

    computed_sum = 0.0
    valid_item_amounts = 0
    item_calc_mismatch = False

    for idx, item in enumerate(line_items, start=1):
        if not isinstance(item, dict):
            continue
        qty = item.get("quantity")
        unit_price = item.get("unit_price")
        amount = item.get("amount")

        # Negative value guard
        for field_name, val in (("quantity", qty), ("unit_price", unit_price), ("amount", amount)):
            if val is not None:
                try:
                    if float(val) < 0:
                        reasons.append(f"Line item {idx} has negative {field_name}.")
                        penalty += 0.20
                        critical = True
                except (TypeError, ValueError):
                    pass

        if amount is not None:
            try:
                amt_val = float(amount)
                computed_sum += amt_val
                valid_item_amounts += 1

                if qty is not None and unit_price is not None:
                    expected_line = float(qty) * float(unit_price)
                    if abs(expected_line - amt_val) > max(0.05, 0.02 * abs(amt_val)):
                        item_calc_mismatch = True
            except (TypeError, ValueError):
                pass
        elif qty is not None and unit_price is not None:
            try:
                computed_sum += float(qty) * float(unit_price)
                valid_item_amounts += 1
            except (TypeError, ValueError):
                pass

    if item_calc_mismatch:
        reasons.append("One or more line items have quantity x unit_price != amount.")
        penalty += 0.10

    if valid_item_amounts > 0 and total_val > 0:
        tolerance = max(0.05, 0.01 * total_val)
        matches_subtotal = abs(computed_sum - expected_subtotal) <= tolerance
        matches_total = abs(computed_sum - total_val) <= tolerance
        if not (matches_subtotal or matches_total):
            reasons.append(
                f"Line items sum ({computed_sum:.2f}) does not match "
                f"subtotal ({expected_subtotal:.2f}) or total ({total_val:.2f})."
            )
            penalty += 0.25
            critical = True

    return reasons, penalty, critical


def validate_invoice(record: dict) -> dict:
    """
    Validate an extracted invoice record and return updated dict with:
    - confidence: float in [0.0, 1.0]
    - status: 'auto_approved' or 'needs_review'
    - validation_reasons: list of human-readable flag reasons
    """
    reasons: List[str] = []
    score = 1.0
    critical_failure = False

    # 1. Required fields check
    inv_num = (record.get("invoice_number") or "").strip()
    if not inv_num or inv_num.upper() == "UNKNOWN":
        reasons.append("Missing invoice number.")
        score -= 0.25
        critical_failure = True

    vendor = (record.get("vendor_name") or "").strip()
    if not vendor or vendor.lower() in GENERIC_VENDOR_PLACEHOLDERS:
        reasons.append("Missing or generic vendor name.")
        score -= 0.25
        critical_failure = True

    # 2. Date validity check
    date_ok, date_reason = _is_valid_date(record.get("date"))
    if not date_ok:
        reasons.append(date_reason)
        score -= 0.20
        critical_failure = True

    # Optional due_date sanity check if present
    due_date = record.get("due_date")
    if due_date:
        due_ok, due_reason = _is_valid_date(due_date)
        if not due_ok:
            reasons.append(f"Invalid due date: {due_reason}")
            score -= 0.05

    # 3. Positive amounts check
    amt_reasons, amt_penalty = _check_amounts(record)
    if amt_reasons:
        reasons.extend(amt_reasons)
        score -= amt_penalty
        critical_failure = True

    # 4. Line items sum check
    item_reasons, item_penalty, item_critical = _check_line_items(record)
    if item_reasons:
        reasons.extend(item_reasons)
    score -= item_penalty
    if item_critical:
        critical_failure = True

    confidence = round(max(0.0, min(1.0, score)), 2)
    status = "needs_review" if (critical_failure or confidence < AUTO_APPROVE_THRESHOLD) else "auto_approved"

    logger.info(
        "Validated '%s' (%s): confidence=%.2f, status=%s, reasons=%s",
        record.get("filename", "unknown"),
        record.get("extraction_method", "unknown"),
        confidence,
        status,
        reasons,
    )

    updated = dict(record)
    updated["confidence"] = confidence
    updated["status"] = status
    updated["validation_reasons"] = reasons
    return updated
