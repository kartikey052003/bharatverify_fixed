"""
Shared Utilities
─────────────────
Common helpers used across multiple backend modules.
Import from here — never duplicate these in individual modules.
"""

import os
import uuid
import hashlib
import logging
import json
import time
from pathlib import Path
from functools import wraps
from typing import Any, Callable

logger = logging.getLogger("bharatverify_last.utils")


# ─── File helpers ─────────────────────────────────────────────────────────────

def generate_doc_id() -> str:
    """Generate a unique document ID (UUID4)."""
    return str(uuid.uuid4())


def sha256_file(path: str) -> str:
    """Return hex SHA-256 of a file, prefixed with 0x."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return "0x" + h.hexdigest()


def safe_mkdir(path: str) -> Path:
    """Create directory and all parents; return Path object."""
    p = Path(path)
    p.mkdir(parents=True, exist_ok=True)
    return p


def file_size_kb(path: str) -> float:
    """Return file size in KB, rounded to 2 decimals."""
    return round(Path(path).stat().st_size / 1024, 2)


def cleanup_raw_upload(path: str) -> None:
    """
    Delete the original raw upload after processing to save disk space.
    Compressed + preprocessed copies are kept for audit.
    """
    try:
        os.remove(path)
        logger.debug(f"Cleaned up raw upload: {path}")
    except FileNotFoundError:
        pass
    except Exception as e:
        logger.warning(f"Could not delete raw upload {path}: {e}")


# ─── API response helpers ─────────────────────────────────────────────────────

def ok(data: Any = None, message: str = "ok") -> dict:
    return {"status": "ok", "message": message, "data": data}


def error_response(message: str, code: str = "ERROR") -> dict:
    return {"status": "error", "code": code, "message": message}


# ─── Timing decorator ─────────────────────────────────────────────────────────

def timed(label: str = ""):
    """
    Decorator that logs execution time of any function.

    Usage:
        @timed("OCR engine")
        def run_ocr(...): ...
    """
    def decorator(fn: Callable):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            start = time.perf_counter()
            result = fn(*args, **kwargs)
            ms = round((time.perf_counter() - start) * 1000, 1)
            logger.info(f"[{label or fn.__name__}] completed in {ms}ms")
            return result
        return wrapper
    return decorator


# ─── Report serialisation ─────────────────────────────────────────────────────

def save_report(report_dict: dict, path: str) -> None:
    """Atomically write a report JSON to disk."""
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(report_dict, f, indent=2, ensure_ascii=False)
    os.replace(tmp, path)   # atomic rename — prevents corrupt half-writes


def load_report(path: str) -> dict:
    """Load a report JSON from disk."""
    with open(path, encoding="utf-8") as f:
        return json.load(f)


# ─── Allowed file types ───────────────────────────────────────────────────────

ALLOWED_MIME_TYPES = {
    "image/jpeg", "image/jpg",
    "image/png",
    "image/webp",
    "image/tiff", "image/tif",           # both variants used by scanners
    "application/pdf",
}

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".tiff", ".tif", ".pdf"}


def validate_file_type(filename: str, content_type: str) -> bool:
    """Return True if the file is an allowed document format."""
    ext = Path(filename).suffix.lower()
    return (
        content_type in ALLOWED_MIME_TYPES
        and ext in ALLOWED_EXTENSIONS
    )
