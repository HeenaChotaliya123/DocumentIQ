"""
File Validation, Hashing, and Daily Rate-Limit Utilities for DocumentIQ.
Enforces upload size limits, real magic-byte file type verification,
page limits, SHA-256 deduplication, and configurable per-user daily caps.
"""

import hashlib
import io
import logging
import os
from datetime import datetime, timezone
from typing import Tuple

import pdfplumber
from dotenv import load_dotenv
from PIL import Image, UnidentifiedImageError

from database import usage_collection

load_dotenv()

logger = logging.getLogger("documentiq.files")
if not logger.handlers:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

MAX_FILES_PER_UPLOAD = 10
MAX_FILE_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB
MAX_PAGES_PER_INVOICE = 10
ALLOWED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg"}
UPLOAD_STORAGE_DIR = os.path.join(os.path.dirname(__file__), "uploads")


class FileValidationError(ValueError):
    """Raised when an uploaded file violates size, type, or page limits."""


class DailyCapExceededError(Exception):
    """Raised when a user exceeds the configured daily upload cap."""


def get_daily_upload_limit() -> int:
    """Read configurable per-user daily upload cap from environment."""
    load_dotenv()
    raw = os.getenv("DAILY_UPLOAD_LIMIT", "50").strip()
    try:
        limit = int(raw)
        return max(1, limit)
    except ValueError:
        logger.warning("Invalid DAILY_UPLOAD_LIMIT='%s'; defaulting to 50.", raw)
        return 50


def compute_sha256(content: bytes) -> str:
    """Compute SHA-256 hex digest of raw file bytes."""
    return hashlib.sha256(content).hexdigest()


def detect_and_validate_file(content: bytes, filename: str) -> Tuple[str, str]:
    """
    Validate file size, extension, real magic-byte content, and PDF page count.

    Returns:
        Tuple (file_kind, mime_type) where file_kind is 'pdf' or 'image'.
    Raises:
        FileValidationError on any validation failure.
    """
    if not content:
        raise FileValidationError(f"'{filename}' is empty.")

    if len(content) > MAX_FILE_SIZE_BYTES:
        mb = len(content) / (1024 * 1024)
        raise FileValidationError(
            f"'{filename}' is {mb:.2f} MB, exceeding the 5 MB per-file limit."
        )

    ext = os.path.splitext(filename or "")[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise FileValidationError(
            f"'{filename}' has unsupported extension '{ext}'. Only PDF, PNG, and JPG are allowed."
        )

    # Verify real file signatures (magic bytes) and structural integrity
    header = content[:1024]
    if b"%PDF-" in header:
        if ext != ".pdf":
            raise FileValidationError(f"'{filename}' content is PDF but extension is '{ext}'.")
        try:
            with pdfplumber.open(io.BytesIO(content)) as pdf:
                page_count = len(pdf.pages)
        except Exception as exc:
            raise FileValidationError(f"'{filename}' is not a valid readable PDF: {exc}") from exc

        if page_count == 0:
            raise FileValidationError(f"'{filename}' contains 0 pages.")
        if page_count > MAX_PAGES_PER_INVOICE:
            raise FileValidationError(
                f"'{filename}' has {page_count} pages, exceeding the {MAX_PAGES_PER_INVOICE}-page limit."
            )
        return "pdf", "application/pdf"

    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        if ext != ".png":
            raise FileValidationError(f"'{filename}' content is PNG but extension is '{ext}'.")
        try:
            with Image.open(io.BytesIO(content)) as img:
                img.verify()
                if img.format != "PNG":
                    raise FileValidationError(f"'{filename}' failed PNG verification.")
        except UnidentifiedImageError as exc:
            raise FileValidationError(f"'{filename}' is corrupted or not a valid PNG.") from exc
        return "image", "image/png"

    if content.startswith(b"\xff\xd8\xff"):
        if ext not in (".jpg", ".jpeg"):
            raise FileValidationError(f"'{filename}' content is JPEG but extension is '{ext}'.")
        try:
            with Image.open(io.BytesIO(content)) as img:
                img.verify()
                if img.format != "JPEG":
                    raise FileValidationError(f"'{filename}' failed JPEG verification.")
        except UnidentifiedImageError as exc:
            raise FileValidationError(f"'{filename}' is corrupted or not a valid JPEG.") from exc
        return "image", "image/jpeg"

    raise FileValidationError(
        f"'{filename}' file signature does not match a valid PDF, PNG, or JPG."
    )


def get_user_daily_usage(user_id: str) -> int:
    """Return how many uploads the given user has made today (UTC)."""
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    doc = usage_collection.find_one({"user_id": user_id, "date": today})
    return int(doc.get("count", 0)) if doc else 0


def check_and_increment_daily_cap(user_id: str, requested_count: int = 1) -> int:
    """
    Verify user has not exceeded DAILY_UPLOAD_LIMIT and reserve `requested_count`.
    Returns remaining uploads for today after reservation.
    """
    limit = get_daily_upload_limit()
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    current = get_user_daily_usage(user_id)

    if current + requested_count > limit:
        remaining = max(0, limit - current)
        raise DailyCapExceededError(
            f"Daily upload limit ({limit}/day) reached for user '{user_id}'. "
            f"Remaining today: {remaining}."
        )

    usage_collection.update_one(
        {"user_id": user_id, "date": today},
        {
            "$inc": {"count": requested_count},
            "$set": {"updated_at": datetime.now(timezone.utc).isoformat()},
        },
        upsert=True,
    )
    return limit - (current + requested_count)


def save_uploaded_preview_file(content: bytes, file_hash: str, filename: str) -> str:
    """Persist uploaded PDF/image bytes by SHA-256 hash for review UI preview."""
    os.makedirs(UPLOAD_STORAGE_DIR, exist_ok=True)
    ext = os.path.splitext(filename or "")[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        ext = ".pdf"
    target_path = os.path.join(UPLOAD_STORAGE_DIR, f"{file_hash}{ext}")
    if not os.path.exists(target_path):
        with open(target_path, "wb") as f:
            f.write(content)
    return target_path


def find_preview_file(file_hash: str | None, filename: str | None = None) -> tuple[str, str] | None:
    """Locate a persisted preview file and return (path, media_type) if found."""
    if not file_hash:
        return None
    ext_to_mime = {
        ".pdf": "application/pdf",
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
    }
    candidates = []
    if filename:
        ext = os.path.splitext(filename)[1].lower()
        if ext in ext_to_mime:
            candidates.append(ext)
    for ext in ext_to_mime:
        if ext not in candidates:
            candidates.append(ext)

    for ext in candidates:
        path = os.path.join(UPLOAD_STORAGE_DIR, f"{file_hash}{ext}")
        if os.path.exists(path):
            return path, ext_to_mime[ext]
    return None
