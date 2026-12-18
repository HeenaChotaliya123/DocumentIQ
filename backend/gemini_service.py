"""
Gemini AI Invoice Extraction Service for DocumentIQ.
Sends minimal invoice text (for digital PDFs) or rendered page images
(for scanned PDFs and image files) to the Gemini API using structured JSON mode.
"""

import io
import json
import logging
import os
import time
from typing import List, Optional

import pdfplumber
from dotenv import load_dotenv
from google import genai
from google.genai import types
from google.genai.errors import APIError
from PIL import Image
from pydantic import BaseModel, Field, ValidationError

load_dotenv()

logger = logging.getLogger("documentiq.gemini")
if not logger.handlers:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

MAX_TEXT_CHARS = 12000
MAX_IMAGE_PAGES = 10
MIN_TEXT_THRESHOLD = 40
MAX_429_RETRIES = 3
BASE_RETRY_DELAY_SECONDS = 1.5

EXTRACTION_PROMPT = (
    "Extract structured invoice fields from the provided invoice content. "
    "Return JSON matching the exact schema. "
    "Rules: "
    "- Use null for any scalar field not clearly present. "
    "- Use [] for line_items if none are listed. "
    "- Return numbers (not currency symbols) for quantity, unit_price, amount, tax, and total. "
    "- Use a 3-letter ISO currency code (e.g. USD, EUR, INR, GBP) for currency when identifiable. "
    "- Format invoice_date as YYYY-MM-DD when unambiguous, otherwise preserve the printed date."
)


class GeminiExtractionError(Exception):
    """Raised when Gemini extraction fails due to config, API, or invalid JSON."""


class GeminiRateLimitError(GeminiExtractionError):
    """Raised on transient HTTP 429 rate-limit errors from Gemini."""


class GeminiQuotaExhaustedError(GeminiExtractionError):
    """Raised when Gemini daily quota is exhausted or retries on 429 fail."""


class LineItemSchema(BaseModel):
    """Fixed schema for a single invoice line item."""

    description: str = Field(..., description="Description of the item or service")
    quantity: Optional[float] = Field(None, description="Quantity purchased")
    unit_price: Optional[float] = Field(None, description="Unit price of the item")
    amount: Optional[float] = Field(None, description="Line total amount")


class GeminiInvoiceSchema(BaseModel):
    """Fixed structured output schema returned by Gemini extraction."""

    vendor: Optional[str] = Field(None, description="Vendor or supplier name")
    invoice_number: Optional[str] = Field(None, description="Invoice number or ID")
    invoice_date: Optional[str] = Field(None, description="Invoice issue date")
    line_items: List[LineItemSchema] = Field(
        default_factory=list, description="Extracted line items"
    )
    tax: Optional[float] = Field(None, description="Tax amount")
    total: Optional[float] = Field(None, description="Total invoice amount")
    currency: Optional[str] = Field(None, description="3-letter ISO currency code")


class CategorySchema(BaseModel):
    """Fixed schema for invoice category classification."""

    category: str = Field(
        ...,
        description="One of: Office, Travel, Software, Utilities, Services, Other",
    )


class MonthlySummarySchema(BaseModel):
    """Fixed schema for aggregated monthly AI insights."""

    headline: str = Field(..., description="One-sentence executive headline")
    insights: List[str] = Field(
        default_factory=list,
        description="3-4 concise bullet insights grounded in the aggregated metrics",
    )


def _get_gemini_config() -> tuple[str, str]:
    """Load and validate GEMINI_API_KEY and GEMINI_MODEL from environment."""
    load_dotenv()
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    model_name = os.getenv("GEMINI_MODEL", "").strip()

    if not api_key:
        logger.error("GEMINI_API_KEY environment variable is not set.")
        raise GeminiExtractionError("GEMINI_API_KEY is not configured in environment.")
    if not model_name:
        logger.error("GEMINI_MODEL environment variable is not set.")
        raise GeminiExtractionError("GEMINI_MODEL is not configured in environment.")

    return api_key, model_name


def _prepare_text_payload(raw_text: str) -> str:
    """Trim redundant whitespace and cap text sent to Gemini."""
    lines = [line.strip() for line in raw_text.splitlines() if line.strip()]
    cleaned = "\n".join(lines)
    if len(cleaned) > MAX_TEXT_CHARS:
        logger.info(
            "Truncating invoice text from %d to %d characters before Gemini call.",
            len(cleaned),
            MAX_TEXT_CHARS,
        )
        cleaned = cleaned[:MAX_TEXT_CHARS]
    return cleaned


def _render_pdf_pages_as_png(file_path: str, max_pages: int = MAX_IMAGE_PAGES) -> List[bytes]:
    """Render PDF pages to PNG byte payloads for scanned PDFs."""
    images: List[bytes] = []
    with pdfplumber.open(file_path) as pdf:
        for idx, page in enumerate(pdf.pages[:max_pages]):
            page_img = page.to_image(resolution=150).original
            buf = io.BytesIO()
            page_img.save(buf, format="PNG")
            images.append(buf.getvalue())
            logger.debug("Rendered PDF page %d to PNG (%d bytes).", idx + 1, len(images[-1]))
    return images


def _load_image_part(file_path: str, mime_type: Optional[str] = None) -> types.Part:
    """Load a PNG/JPG image file and validate it with Pillow before sending."""
    with Image.open(file_path) as img:
        fmt = (img.format or "").upper()
        if fmt == "PNG":
            resolved_mime = "image/png"
            out_fmt = "PNG"
        elif fmt in ("JPEG", "JPG"):
            resolved_mime = "image/jpeg"
            out_fmt = "JPEG"
        else:
            resolved_mime = mime_type or "image/png"
            out_fmt = "PNG"

        buf = io.BytesIO()
        if out_fmt == "JPEG" and img.mode in ("RGBA", "P"):
            img = img.convert("RGB")
        img.save(buf, format=out_fmt)
        return types.Part.from_bytes(data=buf.getvalue(), mime_type=resolved_mime)


def _extract_pdf_text(file_path: str, max_pages: int = MAX_IMAGE_PAGES) -> str:
    """Extract text from up to max_pages of a PDF."""
    chunks: List[str] = []
    with pdfplumber.open(file_path) as pdf:
        for page in pdf.pages[:max_pages]:
            page_text = page.extract_text()
            if page_text:
                chunks.append(page_text)
    return "\n".join(chunks)


def _strip_json_fences(raw_text: str) -> str:
    """Remove accidental markdown code fences if present."""
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        cleaned = "\n".join(lines).strip()
    return cleaned


def parse_gemini_json(raw_text: str) -> dict:
    """Safely parse and validate Gemini JSON output against GeminiInvoiceSchema."""
    if not raw_text or not raw_text.strip():
        raise GeminiExtractionError("Gemini returned an empty response.")

    cleaned = _strip_json_fences(raw_text)
    try:
        payload = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        logger.error("Invalid JSON returned by Gemini: %s", exc)
        raise GeminiExtractionError(f"Invalid JSON returned by Gemini: {exc}") from exc

    if not isinstance(payload, dict):
        logger.error("Gemini JSON root is not an object: %s", type(payload).__name__)
        raise GeminiExtractionError("Gemini JSON response must be an object.")

    try:
        validated = GeminiInvoiceSchema.model_validate(payload)
    except ValidationError as exc:
        logger.error("Gemini JSON failed schema validation: %s", exc)
        raise GeminiExtractionError(f"Gemini output failed schema validation: {exc}") from exc

    return validated.model_dump()


def extract_invoice_with_gemini(
    file_path: Optional[str] = None,
    text: Optional[str] = None,
    mime_type: Optional[str] = None,
) -> dict:
    """
    Extract structured invoice fields using the Gemini API.

    Provide either `text` (for digital PDFs with extracted text) or `file_path`
    (for PDFs—text-first with automatic page-image fallback if scanned—or PNG/JPG images).

    Returns:
        dict matching GeminiInvoiceSchema:
        {
            "vendor": str | None,
            "invoice_number": str | None,
            "invoice_date": str | None,
            "line_items": [{"description": str, "quantity": float | None, "unit_price": float | None, "amount": float | None}],
            "tax": float | None,
            "total": float | None,
            "currency": str | None,
        }
    """
    if not text and not file_path:
        raise ValueError("Either 'text' or 'file_path' must be provided.")

    api_key, model_name = _get_gemini_config()
    contents: list = [EXTRACTION_PROMPT]
    input_mode = "text"

    if text and len(text.strip()) >= MIN_TEXT_THRESHOLD:
        contents.append(_prepare_text_payload(text))
    elif file_path:
        ext = os.path.splitext(file_path)[1].lower()
        if ext == ".pdf" or mime_type == "application/pdf":
            pdf_text = text if text is not None else _extract_pdf_text(file_path)
            if len(pdf_text.strip()) >= MIN_TEXT_THRESHOLD:
                contents.append(_prepare_text_payload(pdf_text))
            else:
                input_mode = "pdf_images"
                page_images = _render_pdf_pages_as_png(file_path)
                if not page_images:
                    raise GeminiExtractionError("No pages could be rendered from scanned PDF.")
                for img_bytes in page_images:
                    contents.append(types.Part.from_bytes(data=img_bytes, mime_type="image/png"))
        elif ext in (".png", ".jpg", ".jpeg") or (mime_type and mime_type.startswith("image/")):
            input_mode = "image"
            contents.append(_load_image_part(file_path, mime_type=mime_type))
        else:
            raise GeminiExtractionError(f"Unsupported file type for Gemini extraction: {ext or mime_type}")
    else:
        raise GeminiExtractionError("Insufficient invoice text provided and no file_path given.")

    logger.info("Calling Gemini API (model=%s, mode=%s).", model_name, input_mode)
    start_time = time.monotonic()

    client = genai.Client(api_key=api_key)
    config = types.GenerateContentConfig(
        response_mime_type="application/json",
        response_schema=GeminiInvoiceSchema,
        temperature=0.0,
    )

    response = None
    for attempt in range(MAX_429_RETRIES + 1):
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=contents,
                config=config,
            )
            break
        except APIError as exc:
            status_code = getattr(exc, "code", None)
            err_msg = str(exc)
            is_429 = status_code == 429 or "429" in err_msg or "RESOURCE_EXHAUSTED" in err_msg
            is_daily_exhausted = any(
                token in err_msg.lower()
                for token in ("perday", "daily", "quota exceeded", "limit: 0")
            )

            if is_429 and is_daily_exhausted:
                logger.error("Gemini daily quota exhausted: %s", err_msg)
                raise GeminiQuotaExhaustedError(
                    "Gemini daily quota is exhausted."
                ) from exc

            if is_429 and attempt < MAX_429_RETRIES:
                delay = BASE_RETRY_DELAY_SECONDS * (2 ** attempt)
                logger.warning(
                    "Gemini 429 rate limit hit (attempt %d/%d). Retrying in %.1fs...",
                    attempt + 1,
                    MAX_429_RETRIES,
                    delay,
                )
                time.sleep(delay)
                continue

            if is_429:
                logger.error("Gemini 429 retries exhausted after %d attempts.", MAX_429_RETRIES)
                raise GeminiQuotaExhaustedError(
                    "Gemini rate limit / quota exhausted after retries."
                ) from exc

            logger.error("Gemini API error (status=%s): %s", status_code or "unknown", exc)
            raise GeminiExtractionError(f"Gemini API error: {exc}") from exc
        except Exception as exc:
            logger.exception("Unexpected error during Gemini API call.")
            raise GeminiExtractionError(f"Unexpected Gemini call error: {exc}") from exc

    elapsed_ms = round((time.monotonic() - start_time) * 1000, 1)
    result = parse_gemini_json(getattr(response, "text", "") or "")
    logger.info(
        "Gemini extraction succeeded in %.1f ms (line_items=%d).",
        elapsed_ms,
        len(result.get("line_items", [])),
    )
    return result


def classify_category_with_gemini(vendor_name: str, item_descriptions: List[str]) -> str:
    """
    Classify an invoice into one of the fixed spend categories using only
    vendor name and line-item descriptions (never full invoice data).
    """
    allowed = {"Office", "Travel", "Software", "Utilities", "Services", "Other"}
    api_key, model_name = _get_gemini_config()
    short_items = [d.strip()[:80] for d in item_descriptions[:10] if isinstance(d, str) and d.strip()]
    prompt = (
        "Classify this vendor/purchase into exactly one category from: "
        "Office, Travel, Software, Utilities, Services, Other.\n"
        f"Vendor: {vendor_name[:120]}\n"
        f"Items: {short_items}"
    )

    logger.info("Calling Gemini for category classification (model=%s).", model_name)
    try:
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model=model_name,
            contents=[prompt],
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=CategorySchema,
                temperature=0.0,
            ),
        )
        cleaned = _strip_json_fences(getattr(response, "text", "") or "")
        parsed = CategorySchema.model_validate(json.loads(cleaned))
        return parsed.category if parsed.category in allowed else "Other"
    except Exception as exc:
        logger.warning("Gemini category classification failed (%s); defaulting to 'Other'.", exc)
        raise GeminiExtractionError(f"Category classification failed: {exc}") from exc


def summarize_metrics_with_gemini(aggregated_metrics: dict) -> dict:
    """
    Generate a concise monthly spend summary from aggregated numbers only
    (never raw invoices).
    """
    api_key, model_name = _get_gemini_config()
    prompt = (
        "You are a financial analytics assistant. Write a brief executive headline and "
        "3-4 concise bullet insights based ONLY on these aggregated invoice metrics. "
        "Highlight spending trends, top vendor/category concentration, and any anomalies if present.\n"
        f"Aggregated Metrics JSON:\n{json.dumps(aggregated_metrics, indent=2)}"
    )

    logger.info("Calling Gemini for monthly AI summary (model=%s).", model_name)
    start_time = time.monotonic()
    try:
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model=model_name,
            contents=[prompt],
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=MonthlySummarySchema,
                temperature=0.2,
            ),
        )
        cleaned = _strip_json_fences(getattr(response, "text", "") or "")
        parsed = MonthlySummarySchema.model_validate(json.loads(cleaned))
        elapsed_ms = round((time.monotonic() - start_time) * 1000, 1)
        logger.info("Gemini monthly summary generated in %.1f ms.", elapsed_ms)
        return parsed.model_dump()
    except APIError as exc:
        logger.error("Gemini summary API error: %s", exc)
        raise GeminiExtractionError(f"Gemini summary API error: {exc}") from exc
    except Exception as exc:
        logger.error("Gemini summary generation failed: %s", exc)
        raise GeminiExtractionError(f"Gemini summary generation failed: {exc}") from exc
