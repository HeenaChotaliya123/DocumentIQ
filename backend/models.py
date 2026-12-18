"""
Pydantic models for DocumentIQ API request/response validation.
"""

from pydantic import BaseModel, Field
from typing import List, Optional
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
    line_items: List[dict] = Field(default_factory=list, description="Extracted line items")
    currency: Optional[str] = Field(None, description="Currency code if identified")
    extraction_method: str = Field("regex", description="Extraction path used: 'regex' or 'ai'")
    file_hash: Optional[str] = Field(None, description="SHA-256 hash of uploaded file")
    confidence: float = Field(1.0, description="Validation confidence score (0-1)")
    status: str = Field("auto_approved", description="Status: 'auto_approved', 'needs_review', or 'approved'")
    category: str = Field("Other", description="Spend category (Office, Travel, Software, Utilities, Services, Other)")
    anomaly_flags: List[str] = Field(default_factory=list, description="Detected anomaly flags")
    corrected_by_user: bool = Field(False, description="Whether fields were manually edited/corrected by a user")
    validation_reasons: List[str] = Field(default_factory=list, description="Reasons for review flag")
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
    line_items: List[dict] = Field(default_factory=list)
    currency: Optional[str] = None
    extraction_method: str = "regex"
    file_hash: Optional[str] = None
    confidence: float = 1.0
    status: str = "auto_approved"
    category: str = "Other"
    anomaly_flags: List[str] = Field(default_factory=list)
    corrected_by_user: bool = False
    validation_reasons: List[str] = Field(default_factory=list)
    filename: str
    uploaded_at: str


class InvoiceUpdateRequest(BaseModel):
    """Payload for editing and approving a flagged invoice in Needs Review."""
    invoice_number: Optional[str] = None
    date: Optional[str] = None
    due_date: Optional[str] = None
    vendor_name: Optional[str] = None
    vendor_address: Optional[str] = None
    tax_amount: Optional[float] = None
    total_amount: Optional[float] = None
    currency: Optional[str] = None
    category: Optional[str] = None
    approve: bool = True


class MetricsResponse(BaseModel):
    """Model for aggregated metrics response."""
    total_invoices: int
    total_amount: float
    total_tax: float
    unique_vendors: int
    avg_invoice_amount: float
    pending_review_count: int = 0
    anomaly_count: int = 0
    vendor_breakdown: list
    monthly_trend: list
    category_breakdown: list = Field(default_factory=list)
