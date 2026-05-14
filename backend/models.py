"""
Pydantic models for DocumentIQ API request/response validation.
"""

from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class InvoiceData(BaseModel):
    """Model representing a single extracted invoice record."""
    invoice_number: str = Field(..., description="The unique invoice identifier")
    date: str = Field(..., description="Invoice issue date")
    due_date: Optional[str] = Field(None, description="Payment due date")
    vendor_name: str = Field(..., description="Name of the vendor/supplier")
    vendor_address: Optional[str] = Field(None, description="Address of the vendor")
    tax_amount: Optional[float] = Field(None, description="Tax amount on the invoice")
    total_amount: float = Field(..., description="Total transaction amount")
    filename: str = Field(..., description="Original PDF filename")
    uploaded_at: datetime = Field(default_factory=datetime.utcnow)


class InvoiceResponse(BaseModel):
    """Model for API responses containing invoice data."""
    id: str
    invoice_number: str
    date: str
    due_date: Optional[str] = None
    vendor_name: str
    vendor_address: Optional[str] = None
    tax_amount: Optional[float] = None
    total_amount: float
    filename: str
    uploaded_at: str


class MetricsResponse(BaseModel):
    """Model for aggregated metrics response."""
    total_invoices: int
    total_amount: float
    total_tax: float
    unique_vendors: int
    avg_invoice_amount: float
    vendor_breakdown: list
    monthly_trend: list
