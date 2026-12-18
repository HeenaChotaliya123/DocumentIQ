"""
MongoDB connection utility and document normalization helpers for DocumentIQ.
Strictly connects to a real MongoDB instance as per the tech stack.
"""

import logging
import os

from dotenv import load_dotenv
from pymongo import ASCENDING, DESCENDING, MongoClient

load_dotenv()

logger = logging.getLogger("documentiq.database")

MONGO_URL = os.getenv("MONGO_URL", "mongodb://localhost:27017")
DB_NAME = os.getenv("DB_NAME", "documentiq")

client = MongoClient(MONGO_URL)
db = client[DB_NAME]

# Collections
invoices_collection = db["invoices"]
usage_collection = db["daily_usage"]
jobs_collection = db["upload_jobs"]
insights_cache_collection = db["insights_cache"]


def ensure_indexes() -> None:
    """Create MongoDB indexes safely without failing startup if offline."""
    try:
        invoices_collection.create_index([("file_hash", ASCENDING)], sparse=True)
        invoices_collection.create_index([("status", ASCENDING)])
        invoices_collection.create_index([("uploaded_at", DESCENDING)])
        usage_collection.create_index([("user_id", ASCENDING), ("date", ASCENDING)], unique=True)
        jobs_collection.create_index([("job_id", ASCENDING)], unique=True)
    except Exception as exc:
        logger.warning("Could not ensure MongoDB indexes: %s", exc)


def normalize_invoice_doc(doc: dict) -> dict:
    """
    Normalize a raw MongoDB invoice document so legacy records missing
    newer schema fields always return safe defaults without breaking APIs.
    """
    normalized = dict(doc)
    if "_id" in normalized:
        normalized["id"] = str(normalized.pop("_id"))

    if "uploaded_at" in normalized and not isinstance(normalized["uploaded_at"], str):
        normalized["uploaded_at"] = str(normalized["uploaded_at"])

    normalized.setdefault("due_date", None)
    normalized.setdefault("vendor_address", None)
    normalized.setdefault("tax_amount", None)
    normalized["total_amount"] = float(normalized.get("total_amount") or 0.0)
    normalized.setdefault("currency", None)

    if not isinstance(normalized.get("line_items"), list):
        normalized["line_items"] = []
    if not isinstance(normalized.get("validation_reasons"), list):
        normalized["validation_reasons"] = []

    # Step 5 fields with backward-compatible defaults
    normalized["file_hash"] = normalized.get("file_hash")
    normalized["extraction_method"] = normalized.get("extraction_method") or "regex"
    normalized["confidence"] = (
        float(normalized["confidence"]) if normalized.get("confidence") is not None else 1.0
    )
    normalized["status"] = normalized.get("status") or "auto_approved"
    normalized["category"] = normalized.get("category") or "Other"
    normalized["anomaly_flags"] = (
        normalized["anomaly_flags"]
        if isinstance(normalized.get("anomaly_flags"), list)
        else []
    )
    normalized["corrected_by_user"] = bool(normalized.get("corrected_by_user", False))

    return normalized


ensure_indexes()
