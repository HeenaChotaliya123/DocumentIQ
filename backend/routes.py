"""
FastAPI route handlers for DocumentIQ.
Handles PDF upload, invoice listing, and metrics aggregation.
Uses native Python for data aggregation (no pandas dependency).
"""

from fastapi import APIRouter, UploadFile, File, HTTPException
from fastapi.responses import StreamingResponse
from database import invoices_collection
from parser import extract_invoice_data
from bson import ObjectId
import pandas as pd
from datetime import datetime
import os
import csv
import io
import tempfile
import shutil

router = APIRouter(prefix="/api")


@router.post("/upload")
async def upload_invoice(file: UploadFile = File(...)):
    """
    Upload a PDF invoice, extract structured data using pdfplumber,
    and store the result in MongoDB.
    """
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are accepted.")

    # Save uploaded file to a temp location
    temp_dir = tempfile.mkdtemp()
    temp_path = os.path.join(temp_dir, file.filename)

    try:
        with open(temp_path, "wb") as f:
            content = await file.read()
            f.write(content)

        # Extract data from the PDF
        extracted_data = extract_invoice_data(temp_path, file.filename)

        # Insert into MongoDB
        result = invoices_collection.insert_one(extracted_data)
        extracted_data["id"] = str(result.inserted_id)

        # Remove MongoDB's internal _id field for JSON response
        extracted_data.pop("_id", None)

        return {"status": "success", "data": extracted_data}

    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Processing error: {str(e)}")
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)


@router.get("/invoices")
async def get_invoices():
    """Retrieve all stored invoice records from MongoDB."""
    invoices = []
    for doc in invoices_collection.find().sort("uploaded_at", -1):
        doc["id"] = str(doc.pop("_id"))
        # Ensure uploaded_at is a string
        if "uploaded_at" in doc and not isinstance(doc["uploaded_at"], str):
            doc["uploaded_at"] = str(doc["uploaded_at"])
        invoices.append(doc)
    return {"status": "success", "data": invoices}


@router.get("/metrics")
async def get_metrics():
    """
    Calculate aggregated metrics from all stored invoices.
    Uses Pandas for data aggregation.
    """
    docs = list(invoices_collection.find())

    if not docs:
        return {
            "status": "success",
            "data": {
                "total_invoices": 0,
                "total_amount": 0.0,
                "total_tax": 0.0,
                "unique_vendors": 0,
                "avg_invoice_amount": 0.0,
                "vendor_breakdown": [],
                "monthly_trend": []
            }
        }

    # Convert to Pandas DataFrame for aggregation
    df = pd.DataFrame(docs)

    # Clean numeric columns
    df["total_amount"] = pd.to_numeric(df["total_amount"], errors="coerce").fillna(0)
    df["tax_amount"] = pd.to_numeric(df["tax_amount"], errors="coerce").fillna(0)

    total_invoices = len(df)
    total_amount = round(float(df["total_amount"].sum()), 2)
    total_tax = round(float(df["tax_amount"].sum()), 2)
    unique_vendors = int(df["vendor_name"].nunique())
    avg_invoice_amount = round(total_amount / total_invoices, 2) if total_invoices > 0 else 0.0

    # Vendor breakdown - total spend per vendor
    vendor_breakdown = (
        df.groupby("vendor_name")["total_amount"]
        .sum()
        .reset_index()
        .rename(columns={"vendor_name": "vendor", "total_amount": "amount"})
        .sort_values("amount", ascending=False)
        .to_dict("records")
    )
    # Round amounts
    for v in vendor_breakdown:
        v["amount"] = round(v["amount"], 2)

    # Monthly trend - try to parse dates
    monthly_trend = []
    try:
        df["parsed_date"] = pd.to_datetime(df["date"], format="mixed", dayfirst=False, errors="coerce")
        valid_dates = df.dropna(subset=["parsed_date"])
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
                m["amount"] = round(m["amount"], 2)
    except Exception:
        pass

    return {
        "status": "success",
        "data": {
            "total_invoices": total_invoices,
            "total_amount": total_amount,
            "total_tax": total_tax,
            "unique_vendors": unique_vendors,
            "avg_invoice_amount": avg_invoice_amount,
            "vendor_breakdown": vendor_breakdown,
            "monthly_trend": monthly_trend
        }
    }


@router.delete("/invoices/{invoice_id}")
async def delete_invoice(invoice_id: str):
    """Delete a specific invoice by its ID."""
    try:
        result = invoices_collection.delete_one({"_id": ObjectId(invoice_id)})
        if result.deleted_count == 0:
            raise HTTPException(status_code=404, detail="Invoice not found.")
        return {"status": "success", "message": "Invoice deleted."}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/export/csv")
async def export_csv():
    """Export all invoices as a CSV file."""
    docs = list(invoices_collection.find())
    if not docs:
        raise HTTPException(status_code=404, detail="No invoices to export.")

    output = io.StringIO()
    fieldnames = ["invoice_number", "date", "due_date", "vendor_name",
                  "vendor_address", "tax_amount", "total_amount", "filename", "uploaded_at"]
    writer = csv.DictWriter(output, fieldnames=fieldnames, extrasaction='ignore')
    writer.writeheader()
    for doc in docs:
        doc.pop("_id", None)
        writer.writerow(doc)

    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=invoices_export.csv"}
    )
