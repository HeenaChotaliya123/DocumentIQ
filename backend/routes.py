"""
FastAPI route handlers for DocumentIQ.
Handles PDF upload, invoice listing, and metrics aggregation.
Uses native Python for data aggregation (no pandas dependency).
"""

from fastapi import APIRouter, BackgroundTasks, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from database import invoices_collection, normalize_invoice_doc
from file_utils import (
    MAX_FILES_PER_UPLOAD,
    DailyCapExceededError,
    FileValidationError,
    check_and_increment_daily_cap,
    compute_sha256,
    detect_and_validate_file,
    find_preview_file,
    save_uploaded_preview_file,
)
from gemini_service import GeminiQuotaExhaustedError
from insights import generate_monthly_ai_summary, refresh_all_anomaly_flags
from models import InvoiceUpdateRequest
from parser import extract_invoice_data
from upload_queue import create_upload_job, get_upload_job, process_upload_job
from bson import ObjectId
import pandas as pd
from datetime import datetime
import os
import csv
import io
import tempfile
import shutil
import uuid
from typing import List

router = APIRouter(prefix="/api")


def _resolve_user_id(request: Request) -> str:
    """Resolve user identifier from X-User-Id header or client host."""
    header_user = (request.headers.get("X-User-Id") or "").strip()
    if header_user:
        return header_user
    if request.client and request.client.host:
        return request.client.host
    return "default_user"


@router.post("/upload")
async def upload_invoice(request: Request, file: UploadFile = File(...)):
    """
    Upload a single PDF/PNG/JPG invoice, enforce size/type/page/daily limits,
    check SHA-256 cache, extract structured data, and store in MongoDB.
    """
    user_id = _resolve_user_id(request)
    filename = os.path.basename(file.filename or "invoice")
    content = await file.read()

    try:
        _, mime_type = detect_and_validate_file(content, filename)
    except FileValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    file_hash = compute_sha256(content)
    existing = invoices_collection.find_one({"file_hash": file_hash})
    if existing:
        return {
            "status": "success",
            "cached": True,
            "message": "Already processed (returned from SHA-256 cache without calling Gemini).",
            "data": normalize_invoice_doc(existing),
        }

    try:
        check_and_increment_daily_cap(user_id, requested_count=1)
    except DailyCapExceededError as exc:
        raise HTTPException(status_code=429, detail=str(exc))

    temp_dir = tempfile.mkdtemp()
    temp_path = os.path.join(temp_dir, filename)

    try:
        with open(temp_path, "wb") as f:
            f.write(content)
        save_uploaded_preview_file(content, file_hash, filename)

        extracted_data = extract_invoice_data(
            temp_path,
            filename,
            mime_type=mime_type,
            file_hash=file_hash,
        )
        extracted_data.pop("quota_fallback", None)
        warning_msg = extracted_data.pop("extraction_warning", None)

        result = invoices_collection.insert_one(extracted_data)
        inserted_id = str(result.inserted_id)
        refresh_all_anomaly_flags(invoices_collection)
        saved_doc = invoices_collection.find_one({"_id": result.inserted_id})

        response_payload = {
            "status": "success",
            "cached": False,
            "data": normalize_invoice_doc(saved_doc) if saved_doc else {**extracted_data, "id": inserted_id},
        }
        if warning_msg:
            response_payload["message"] = warning_msg
        return response_payload

    except GeminiQuotaExhaustedError as e:
        raise HTTPException(status_code=429, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Processing error: {str(e)}")
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)


@router.post("/upload/batch")
async def upload_invoices_batch(
    request: Request,
    background_tasks: BackgroundTasks,
    files: List[UploadFile] = File(...),
):
    """
    Accept up to 10 PDF/PNG/JPG invoices, validate size/real-type/pages/daily cap,
    and process files sequentially in a background task with per-file progress.
    """
    if not files:
        raise HTTPException(status_code=400, detail="No files provided.")
    if len(files) > MAX_FILES_PER_UPLOAD:
        raise HTTPException(
            status_code=400,
            detail=f"Maximum {MAX_FILES_PER_UPLOAD} files allowed per upload (received {len(files)}).",
        )

    user_id = _resolve_user_id(request)
    temp_dir = tempfile.mkdtemp()
    staged_files = []
    uncached_valid_count = 0

    try:
        for idx, upload in enumerate(files):
            filename = os.path.basename(upload.filename or f"invoice_{idx + 1}")
            content = await upload.read()

            try:
                _, mime_type = detect_and_validate_file(content, filename)
            except FileValidationError as exc:
                staged_files.append({
                    "filename": filename,
                    "pre_error": str(exc),
                })
                continue

            file_hash = compute_sha256(content)
            is_cached = invoices_collection.find_one({"file_hash": file_hash}, {"_id": 1}) is not None
            if not is_cached:
                uncached_valid_count += 1

            temp_path = os.path.join(temp_dir, f"{idx}_{filename}")
            with open(temp_path, "wb") as f:
                f.write(content)
            save_uploaded_preview_file(content, file_hash, filename)

            staged_files.append({
                "filename": filename,
                "temp_path": temp_path,
                "mime_type": mime_type,
                "file_hash": file_hash,
                "pre_error": None,
            })

        valid_files = [f for f in staged_files if not f.get("pre_error")]
        if not valid_files:
            shutil.rmtree(temp_dir, ignore_errors=True)
            errors = [f"{f['filename']}: {f['pre_error']}" for f in staged_files]
            raise HTTPException(status_code=400, detail="All uploaded files failed validation: " + "; ".join(errors))

        if uncached_valid_count > 0:
            try:
                check_and_increment_daily_cap(user_id, requested_count=uncached_valid_count)
            except DailyCapExceededError as exc:
                shutil.rmtree(temp_dir, ignore_errors=True)
                raise HTTPException(status_code=429, detail=str(exc))

        job_id = str(uuid.uuid4())
        job_doc = create_upload_job(job_id, user_id, staged_files)
        background_tasks.add_task(process_upload_job, job_id, temp_dir, staged_files)
        return {"status": "success", "data": job_doc}
    except HTTPException:
        raise
    except Exception as exc:
        shutil.rmtree(temp_dir, ignore_errors=True)
        raise HTTPException(status_code=500, detail=f"Failed to queue batch upload: {exc}")


@router.get("/upload/jobs/{job_id}")
async def get_batch_job_status(job_id: str):
    """Retrieve background processing progress for a multi-file upload job."""
    job = get_upload_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Upload job not found.")
    return {"status": "success", "data": job}


@router.get("/invoices")
async def get_invoices():
    """Retrieve all stored invoice records from MongoDB."""
    invoices = [
        normalize_invoice_doc(doc)
        for doc in invoices_collection.find().sort("uploaded_at", -1)
    ]
    return {"status": "success", "data": invoices}


def _compute_metrics_data():
    """
    Calculate aggregated metrics from approved invoices only
    (status in 'auto_approved' or 'approved') using Pandas,
    and report pending_review_count separately.
    """
    all_docs = [normalize_invoice_doc(doc) for doc in invoices_collection.find()]
    pending_review_count = sum(1 for d in all_docs if d.get("status") == "needs_review")
    docs = [d for d in all_docs if d.get("status") in ("auto_approved", "approved")]
    anomaly_count = sum(1 for d in all_docs if d.get("anomaly_flags"))

    if not docs:
        return {
            "total_invoices": 0,
            "total_amount": 0.0,
            "total_tax": 0.0,
            "unique_vendors": 0,
            "avg_invoice_amount": 0.0,
            "pending_review_count": pending_review_count,
            "anomaly_count": anomaly_count,
            "vendor_breakdown": [],
            "monthly_trend": [],
            "category_breakdown": [],
        }, docs

    df = pd.DataFrame(docs)
    df["total_amount"] = pd.to_numeric(df["total_amount"], errors="coerce").fillna(0)
    df["tax_amount"] = pd.to_numeric(df["tax_amount"], errors="coerce").fillna(0)
    df["category"] = df["category"].fillna("Other")

    total_invoices = len(df)
    total_amount = round(float(df["total_amount"].sum()), 2)
    total_tax = round(float(df["tax_amount"].sum()), 2)
    unique_vendors = int(df["vendor_name"].nunique())
    avg_invoice_amount = round(total_amount / total_invoices, 2) if total_invoices > 0 else 0.0

    vendor_breakdown = (
        df.groupby("vendor_name")["total_amount"]
        .sum()
        .reset_index()
        .rename(columns={"vendor_name": "vendor", "total_amount": "amount"})
        .sort_values("amount", ascending=False)
        .to_dict("records")
    )
    for v in vendor_breakdown:
        v["amount"] = round(float(v["amount"]), 2)

    category_breakdown = (
        df.groupby("category")["total_amount"]
        .sum()
        .reset_index()
        .rename(columns={"total_amount": "amount"})
        .sort_values("amount", ascending=False)
        .to_dict("records")
    )
    for c in category_breakdown:
        c["amount"] = round(float(c["amount"]), 2)

    monthly_trend = []
    try:
        parsed_dates = pd.to_datetime(df["date"], format="mixed", dayfirst=False, errors="coerce")
        missing_mask = parsed_dates.isna() & df["date"].notna()
        if missing_mask.any():
            parsed_dates.loc[missing_mask] = pd.to_datetime(
                df.loc[missing_mask, "date"], format="mixed", dayfirst=True, errors="coerce"
            )
        df["parsed_date"] = parsed_dates
        valid_dates = df.dropna(subset=["parsed_date"]).copy()
        if not valid_dates.empty:
            valid_dates["month"] = valid_dates["parsed_date"].dt.to_period("M").astype(str)
            monthly_trend = (
                valid_dates.groupby("month")["total_amount"]
                .sum()
                .reset_index()
                .rename(columns={"total_amount": "amount"})
                .sort_values("month")
                .to_dict("records")
            )
            for m in monthly_trend:
                m["amount"] = round(float(m["amount"]), 2)
    except Exception:
        pass

    return {
        "total_invoices": total_invoices,
        "total_amount": total_amount,
        "total_tax": total_tax,
        "unique_vendors": unique_vendors,
        "avg_invoice_amount": avg_invoice_amount,
        "pending_review_count": pending_review_count,
        "anomaly_count": anomaly_count,
        "vendor_breakdown": vendor_breakdown,
        "monthly_trend": monthly_trend,
        "category_breakdown": category_breakdown,
    }, docs


@router.get("/metrics")
async def get_metrics():
    """Return aggregated dashboard metrics for approved invoices."""
    metrics_data, _ = _compute_metrics_data()
    return {"status": "success", "data": metrics_data}


@router.get("/insights/summary")
async def get_insights_summary(refresh: bool = False):
    """
    Generate or retrieve a cached AI monthly summary based solely on
    aggregated numbers (never raw invoice documents).
    """
    metrics_data, approved_docs = _compute_metrics_data()
    summary = generate_monthly_ai_summary(
        metrics_data,
        approved_docs,
        force_refresh=refresh,
    )
    return {"status": "success", "data": summary}


@router.get("/invoices/{invoice_id}/file")
async def get_invoice_file(invoice_id: str):
    """Serve the stored PDF or image file for inline preview in Needs Review."""
    try:
        doc = invoices_collection.find_one({"_id": ObjectId(invoice_id)})
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid invoice ID.")
    if not doc:
        raise HTTPException(status_code=404, detail="Invoice not found.")

    found = find_preview_file(doc.get("file_hash"), doc.get("filename"))
    if not found:
        raise HTTPException(status_code=404, detail="Preview file not available for this invoice.")

    path, media_type = found
    filename = os.path.basename(doc.get("filename") or os.path.basename(path))
    return FileResponse(
        path,
        media_type=media_type,
        headers={"Content-Disposition": f'inline; filename="{filename}"'},
    )


@router.patch("/invoices/{invoice_id}")
async def update_and_approve_invoice(invoice_id: str, payload: InvoiceUpdateRequest):
    """Update invoice fields from the Needs Review screen and optionally approve."""
    try:
        oid = ObjectId(invoice_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid invoice ID.")

    existing = invoices_collection.find_one({"_id": oid})
    if not existing:
        raise HTTPException(status_code=404, detail="Invoice not found.")

    editable_fields = [
        "invoice_number",
        "date",
        "due_date",
        "vendor_name",
        "vendor_address",
        "tax_amount",
        "total_amount",
        "currency",
        "category",
    ]
    updates = {}
    was_edited = False
    submitted = payload.model_dump(exclude_unset=True)

    for field in editable_fields:
        if field in submitted:
            new_val = submitted[field]
            if isinstance(new_val, str):
                new_val = new_val.strip()
            if new_val != existing.get(field):
                was_edited = True
            updates[field] = new_val

    if was_edited:
        updates["corrected_by_user"] = True

    if payload.approve:
        updates["status"] = "approved"
        updates["approved_at"] = datetime.utcnow().isoformat()

    if updates:
        invoices_collection.update_one({"_id": oid}, {"$set": updates})
        refresh_all_anomaly_flags(invoices_collection)

    updated_doc = invoices_collection.find_one({"_id": oid})
    return {"status": "success", "data": normalize_invoice_doc(updated_doc)}


@router.delete("/invoices/{invoice_id}")
async def delete_invoice(invoice_id: str):
    """Delete a specific invoice by its ID."""
    try:
        result = invoices_collection.delete_one({"_id": ObjectId(invoice_id)})
        if result.deleted_count == 0:
            raise HTTPException(status_code=404, detail="Invoice not found.")
        refresh_all_anomaly_flags(invoices_collection)
        return {"status": "success", "message": "Invoice deleted."}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/export/csv")
async def export_csv():
    """Export all invoices as a CSV file."""
    docs = [normalize_invoice_doc(doc) for doc in invoices_collection.find()]
    if not docs:
        raise HTTPException(status_code=404, detail="No invoices to export.")

    output = io.StringIO()
    fieldnames = ["invoice_number", "date", "due_date", "vendor_name",
                  "vendor_address", "tax_amount", "total_amount",
                  "currency", "extraction_method", "confidence", "status",
                  "category", "anomaly_flags", "corrected_by_user",
                  "file_hash", "filename", "uploaded_at"]
    writer = csv.DictWriter(output, fieldnames=fieldnames, extrasaction='ignore')
    writer.writeheader()
    for doc in docs:
        row = dict(doc)
        if isinstance(row.get("anomaly_flags"), list):
            row["anomaly_flags"] = "; ".join(row["anomaly_flags"])
        writer.writerow(row)

    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=invoices_export.csv"}
    )
