"""
Sequential Background Upload Queue for DocumentIQ.
Processes multi-file upload batches one file at a time, deduplicates via SHA-256,
tracks per-file progress in MongoDB, and switches to regex-only mode if Gemini
daily quota is exhausted.
"""

import logging
import shutil
from datetime import datetime, timezone
from typing import List, Optional

from database import invoices_collection, jobs_collection
from gemini_service import GeminiQuotaExhaustedError
from insights import refresh_all_anomaly_flags
from parser import extract_invoice_data

logger = logging.getLogger("documentiq.queue")
if not logger.handlers:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )


def create_upload_job(job_id: str, user_id: str, staged_files: List[dict]) -> dict:
    """Create and persist a new upload job document in MongoDB."""
    now = datetime.now(timezone.utc).isoformat()
    file_entries = []
    for item in staged_files:
        file_entries.append({
            "filename": item["filename"],
            "status": "failed" if item.get("pre_error") else "queued",
            "cached": False,
            "extraction_method": None,
            "invoice_id": None,
            "invoice_status": None,
            "confidence": None,
            "message": None,
            "error": item.get("pre_error"),
        })

    job_doc = {
        "job_id": job_id,
        "user_id": user_id,
        "status": "queued",
        "total_files": len(staged_files),
        "processed_files": sum(1 for f in file_entries if f["status"] == "failed"),
        "quota_exhausted": False,
        "message": None,
        "files": file_entries,
        "created_at": now,
        "updated_at": now,
    }
    jobs_collection.insert_one(dict(job_doc))
    return job_doc


def get_upload_job(job_id: str) -> Optional[dict]:
    """Fetch a job status document from MongoDB."""
    doc = jobs_collection.find_one({"job_id": job_id})
    if not doc:
        return None
    doc.pop("_id", None)
    return doc


def _update_job_file(job_id: str, index: int, updates: dict, job_updates: Optional[dict] = None):
    """Update a single file entry and optional top-level job fields."""
    set_payload = {f"files.{index}.{k}": v for k, v in updates.items()}
    set_payload["updated_at"] = datetime.now(timezone.utc).isoformat()
    if job_updates:
        set_payload.update(job_updates)
    jobs_collection.update_one({"job_id": job_id}, {"$set": set_payload})


def process_upload_job(job_id: str, temp_dir: str, staged_files: List[dict]):
    """
    Background worker that processes each staged file sequentially.
    Always cleans up `temp_dir` when finished.
    """
    quota_exhausted = False
    processed_count = sum(1 for item in staged_files if item.get("pre_error"))
    has_errors = any(item.get("pre_error") for item in staged_files)

    jobs_collection.update_one(
        {"job_id": job_id},
        {
            "$set": {
                "status": "processing",
                "updated_at": datetime.now(timezone.utc).isoformat(),
            }
        },
    )

    try:
        for idx, item in enumerate(staged_files):
            if item.get("pre_error"):
                continue

            filename = item["filename"]
            file_hash = item["file_hash"]
            _update_job_file(job_id, idx, {"status": "processing"})

            try:
                # 1. Check SHA-256 cache before running extraction or Gemini
                existing = invoices_collection.find_one({"file_hash": file_hash})
                if existing:
                    processed_count += 1
                    _update_job_file(
                        job_id,
                        idx,
                        {
                            "status": "cached",
                            "cached": True,
                            "extraction_method": existing.get("extraction_method", "regex"),
                            "invoice_id": str(existing["_id"]),
                            "invoice_status": existing.get("status", "auto_approved"),
                            "confidence": existing.get("confidence", 1.0),
                            "message": "Already processed (loaded from SHA-256 cache).",
                        },
                        {"processed_files": processed_count},
                    )
                    logger.info("Job %s: cache hit for '%s'.", job_id, filename)
                    continue

                # 2. Extract and validate sequentially
                extracted = extract_invoice_data(
                    file_path=item["temp_path"],
                    filename=filename,
                    mime_type=item["mime_type"],
                    file_hash=file_hash,
                    force_regex=quota_exhausted,
                )

                if extracted.pop("quota_fallback", False):
                    quota_exhausted = True

                warning_msg = extracted.pop("extraction_warning", None)
                result = invoices_collection.insert_one(extracted)
                invoice_id = str(result.inserted_id)
                refresh_all_anomaly_flags(invoices_collection)

                processed_count += 1
                job_patch = {"processed_files": processed_count}
                if quota_exhausted:
                    job_patch["quota_exhausted"] = True
                    job_patch["message"] = (
                        "Gemini daily quota exhausted. Falling back to regex-only mode."
                    )

                _update_job_file(
                    job_id,
                    idx,
                    {
                        "status": "completed",
                        "cached": False,
                        "extraction_method": extracted.get("extraction_method", "regex"),
                        "invoice_id": invoice_id,
                        "invoice_status": extracted.get("status", "auto_approved"),
                        "confidence": extracted.get("confidence", 1.0),
                        "message": warning_msg,
                    },
                    job_patch,
                )
            except GeminiQuotaExhaustedError as exc:
                quota_exhausted = True
                has_errors = True
                processed_count += 1
                _update_job_file(
                    job_id,
                    idx,
                    {
                        "status": "failed",
                        "error": str(exc),
                    },
                    {
                        "processed_files": processed_count,
                        "quota_exhausted": True,
                        "message": "Gemini daily quota exhausted. Falling back to regex-only mode for text PDFs.",
                    },
                )
            except Exception as exc:
                has_errors = True
                processed_count += 1
                logger.error("Job %s: failed processing '%s': %s", job_id, filename, exc)
                _update_job_file(
                    job_id,
                    idx,
                    {
                        "status": "failed",
                        "error": str(exc),
                    },
                    {"processed_files": processed_count},
                )

        final_status = "completed_with_errors" if has_errors else "completed"
        jobs_collection.update_one(
            {"job_id": job_id},
            {
                "$set": {
                    "status": final_status,
                    "processed_files": processed_count,
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                }
            },
        )
        logger.info("Job %s finished with status=%s.", job_id, final_status)
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)
