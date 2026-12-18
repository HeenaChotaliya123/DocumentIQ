"""
AI Insights, Auto-Categorization, and Pandas Anomaly Detection for DocumentIQ.
- Categorizes invoices into: Office, Travel, Software, Utilities, Services, Other.
- Detects anomalies using Pandas (duplicates, vendor z-score outliers, spend spikes).
- Generates a cached Gemini monthly summary using aggregated metrics only.
"""

import hashlib
import json
import logging
from datetime import datetime, timezone
from typing import Dict, List

import pandas as pd
from bson import ObjectId

from database import insights_cache_collection, normalize_invoice_doc
from gemini_service import (
    GeminiExtractionError,
    classify_category_with_gemini,
    summarize_metrics_with_gemini,
)

logger = logging.getLogger("documentiq.insights")
if not logger.handlers:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

ALLOWED_CATEGORIES = ("Office", "Travel", "Software", "Utilities", "Services", "Other")

CATEGORY_KEYWORDS = {
    "Software": [
        "software", "saas", "cloud", "hosting", "ssl", "domain", "license",
        "aws", "azure", "gcp", "github", "slack", "zoom", "subscription",
        "analytics", "pipeline", "api", "dashboard", "app", "server",
    ],
    "Office": [
        "office", "chair", "desk", "stationery", "paper", "monitor",
        "supplies", "furniture", "printer", "ink", "toner", "ergonomic",
    ],
    "Travel": [
        "airline", "flight", "hotel", "uber", "lyft", "taxi", "rail",
        "train", "travel", "lodging", "airfare", "mileage", "parking", "rental",
    ],
    "Utilities": [
        "electric", "electricity", "water", "gas", "internet", "telecom",
        "phone", "utility", "utilities", "power", "broadband", "fiber", "energy",
    ],
    "Services": [
        "consulting", "design", "agency", "support", "implementation", "legal",
        "accounting", "audit", "maintenance", "marketing", "brand", "studio",
        "freelance", "advisory", "services", "logo", "mockup",
    ],
}


def categorize_invoice_rules(record: dict, text_hint: str = "") -> str:
    """Fast keyword-based categorization across vendor, line items, and local text hint."""
    vendor = (record.get("vendor_name") or "").lower()
    items = record.get("line_items") or []
    item_text = " ".join(
        str(item.get("description", "")) for item in items if isinstance(item, dict)
    ).lower()
    corpus = f"{vendor} {item_text} {(text_hint or '').lower()}".strip()

    if not corpus:
        return "Other"

    scores = {}
    for category, keywords in CATEGORY_KEYWORDS.items():
        hits = sum(1 for kw in keywords if kw in corpus)
        if hits > 0:
            scores[category] = hits

    if not scores:
        return "Other"
    return max(scores, key=scores.get)


def categorize_invoice(record: dict, allow_ai: bool = True, text_hint: str = "") -> str:
    """
    Auto-categorize an invoice into Office, Travel, Software, Utilities, Services, or Other.
    Uses local rules first and optionally falls back to Gemini using vendor/item names only.
    """
    rule_category = categorize_invoice_rules(record, text_hint=text_hint)
    if rule_category != "Other" or not allow_ai:
        return rule_category

    vendor = (record.get("vendor_name") or "").strip()
    if not vendor or vendor.lower() == "unknown vendor":
        return "Other"

    item_descriptions = [
        str(item.get("description", ""))
        for item in (record.get("line_items") or [])
        if isinstance(item, dict)
    ]
    try:
        return classify_category_with_gemini(vendor, item_descriptions)
    except GeminiExtractionError:
        return "Other"


def _parse_dates_series(series: pd.Series) -> pd.Series:
    """Parse mixed US/ISO/EU date strings into pandas Timestamps."""
    parsed = pd.to_datetime(series, format="mixed", dayfirst=False, errors="coerce")
    missing_mask = parsed.isna() & series.notna()
    if missing_mask.any():
        parsed.loc[missing_mask] = pd.to_datetime(
            series.loc[missing_mask], format="mixed", dayfirst=True, errors="coerce"
        )
    return parsed


def detect_anomalies(docs: List[dict]) -> Dict[str, List[str]]:
    """
    Detect invoice anomalies using Pandas rules:
    1. Duplicate invoice numbers (excluding 'UNKNOWN').
    2. Amounts far above that vendor's usual (leave-one-out z-score > 2.0).
    3. Sudden monthly spend spikes (> 2x median of other months).
    Returns mapping {invoice_id: [flag_messages]}.
    """
    if not docs:
        return {}

    flags_by_id: Dict[str, List[str]] = {str(d["id"]): [] for d in docs if "id" in d}
    df = pd.DataFrame(docs)
    if df.empty or "id" not in df.columns:
        return flags_by_id

    df["id"] = df["id"].astype(str)
    df["total_amount"] = pd.to_numeric(df["total_amount"], errors="coerce").fillna(0.0)
    df["norm_inv"] = df["invoice_number"].fillna("").astype(str).str.strip().str.upper()
    df["norm_vendor"] = df["vendor_name"].fillna("").astype(str).str.strip().str.lower()

    # 1. Duplicate invoice numbers
    valid_inv = df[(df["norm_inv"] != "") & (df["norm_inv"] != "UNKNOWN")]
    if not valid_inv.empty:
        dup_counts = valid_inv.groupby("norm_inv")["id"].transform("count")
        for _, row in valid_inv[dup_counts > 1].iterrows():
            flags_by_id[row["id"]].append(
                f"Duplicate invoice number ({row['invoice_number']})"
            )

    # 2. Vendor amount z-score outlier (leave-one-out for each vendor with >= 3 invoices)
    for _, group in df[df["total_amount"] > 0].groupby("norm_vendor"):
        if len(group) < 3:
            continue
        amounts = group["total_amount"]
        for idx, row in group.iterrows():
            others = amounts.drop(idx)
            other_mean = float(others.mean())
            other_std = float(others.std(ddof=0))
            val = float(row["total_amount"])

            if other_std > 0:
                z_score = (val - other_mean) / other_std
                if z_score > 2.0:
                    flags_by_id[row["id"]].append(
                        f"Amount unusually high for {row['vendor_name']} (z={z_score:.1f})"
                    )
            elif other_mean > 0 and val > other_mean * 2.0:
                flags_by_id[row["id"]].append(
                    f"Amount unusually high for {row['vendor_name']} (>{val / other_mean:.1f}x usual)"
                )

    # 3. Sudden monthly spend spikes (approved + valid dates)
    df["parsed_date"] = _parse_dates_series(df["date"])
    dated = df.dropna(subset=["parsed_date"]).copy()
    if not dated.empty:
        dated["month"] = dated["parsed_date"].dt.to_period("M").astype(str)
        monthly_totals = dated.groupby("month")["total_amount"].sum()
        if len(monthly_totals) >= 3:
            for month, m_total in monthly_totals.items():
                others = monthly_totals.drop(month)
                baseline_med = float(others.median())
                baseline_std = float(others.std(ddof=0))
                is_spike = False
                if baseline_med > 0 and m_total > baseline_med * 2.0:
                    if baseline_std == 0 or (m_total - float(others.mean())) / baseline_std > 1.5:
                        is_spike = True
                if is_spike:
                    for inv_id in dated[dated["month"] == month]["id"]:
                        flags_by_id[inv_id].append(
                            f"Monthly spend spike in {month} (${m_total:,.2f})"
                        )

    return flags_by_id


def refresh_all_anomaly_flags(invoices_collection) -> Dict[str, List[str]]:
    """Recompute Pandas anomaly flags across stored invoices and sync changes to MongoDB."""
    raw_docs = list(invoices_collection.find())
    normalized_docs = [normalize_invoice_doc(d) for d in raw_docs]
    flags_map = detect_anomalies(normalized_docs)

    for doc in normalized_docs:
        doc_id = doc["id"]
        new_flags = flags_map.get(doc_id, [])
        if new_flags != doc.get("anomaly_flags", []):
            try:
                invoices_collection.update_one(
                    {"_id": ObjectId(doc_id)},
                    {"$set": {"anomaly_flags": new_flags}},
                )
            except Exception as exc:
                logger.warning("Failed updating anomaly_flags for %s: %s", doc_id, exc)

    return flags_map


def _build_fallback_summary(agg: dict) -> dict:
    """Deterministic fallback summary when Gemini is unavailable or quota exhausted."""
    total_amt = agg.get("total_amount", 0.0)
    total_inv = agg.get("total_invoices", 0)
    if total_inv == 0:
        return {
            "headline": "No approved invoices available yet for monthly insights.",
            "insights": [
                "Upload and approve invoices to generate spend trends, category breakdowns, and anomaly insights."
            ],
            "source": "fallback",
        }

    insights = [
        f"Processed {total_inv} approved invoices totaling ${total_amt:,.2f} (avg ${agg.get('avg_invoice_amount', 0.0):,.2f}/invoice)."
    ]
    top_vendors = agg.get("top_vendors") or []
    if top_vendors:
        v = top_vendors[0]
        insights.append(f"Top vendor by spend is {v['vendor']} at ${v['amount']:,.2f}.")
    categories = agg.get("category_breakdown") or []
    if categories:
        c = categories[0]
        insights.append(f"Largest spend category is {c['category']} (${c['amount']:,.2f}).")
    if agg.get("flagged_anomaly_invoices", 0) > 0:
        insights.append(
            f"{agg['flagged_anomaly_invoices']} invoice(s) carry anomaly flags worth reviewing."
        )

    return {
        "headline": f"Approved spend stands at ${total_amt:,.2f} across {total_inv} invoices.",
        "insights": insights,
        "source": "fallback",
    }


def generate_monthly_ai_summary(
    metrics_data: dict,
    approved_docs: List[dict],
    force_refresh: bool = False,
) -> dict:
    """
    Generate (or return cached) short monthly summary from aggregated numbers only.
    Never sends raw invoice records, addresses, or line items to Gemini.
    """
    anomaly_type_counts = {"duplicates": 0, "vendor_outliers": 0, "spend_spikes": 0}
    flagged_count = 0
    for doc in approved_docs:
        flags = doc.get("anomaly_flags") or []
        if flags:
            flagged_count += 1
        for flag in flags:
            low = flag.lower()
            if "duplicate" in low:
                anomaly_type_counts["duplicates"] += 1
            elif "unusually high" in low:
                anomaly_type_counts["vendor_outliers"] += 1
            elif "spike" in low:
                anomaly_type_counts["spend_spikes"] += 1

    agg_payload = {
        "total_invoices": metrics_data.get("total_invoices", 0),
        "total_amount": metrics_data.get("total_amount", 0.0),
        "total_tax": metrics_data.get("total_tax", 0.0),
        "avg_invoice_amount": metrics_data.get("avg_invoice_amount", 0.0),
        "unique_vendors": metrics_data.get("unique_vendors", 0),
        "pending_review_count": metrics_data.get("pending_review_count", 0),
        "monthly_trend": metrics_data.get("monthly_trend", []),
        "top_vendors": (metrics_data.get("vendor_breakdown") or [])[:5],
        "category_breakdown": metrics_data.get("category_breakdown", []),
        "flagged_anomaly_invoices": flagged_count,
        "anomaly_counts_by_type": anomaly_type_counts,
    }

    if agg_payload["total_invoices"] == 0:
        return _build_fallback_summary(agg_payload)

    agg_hash = hashlib.sha256(
        json.dumps(agg_payload, sort_keys=True).encode("utf-8")
    ).hexdigest()

    if not force_refresh:
        cached = insights_cache_collection.find_one({"agg_hash": agg_hash})
        if cached:
            return {
                "headline": cached.get("headline", ""),
                "insights": cached.get("insights", []),
                "source": cached.get("source", "ai"),
                "cached": True,
                "generated_at": cached.get("generated_at"),
            }

    try:
        summary = summarize_metrics_with_gemini(agg_payload)
        now = datetime.now(timezone.utc).isoformat()
        result = {
            "headline": summary.get("headline", ""),
            "insights": summary.get("insights", []),
            "source": "ai",
            "cached": False,
            "generated_at": now,
        }
        insights_cache_collection.update_one(
            {"agg_hash": agg_hash},
            {"$set": {**result, "agg_hash": agg_hash}},
            upsert=True,
        )
        return result
    except GeminiExtractionError as exc:
        logger.warning("Using fallback monthly summary because Gemini failed: %s", exc)
        fallback = _build_fallback_summary(agg_payload)
        fallback["cached"] = False
        fallback["generated_at"] = datetime.now(timezone.utc).isoformat()
        return fallback
