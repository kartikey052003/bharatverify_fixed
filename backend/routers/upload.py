"""
Upload Router — v3 (Optimized)
================================
POST /api/upload/document
  Full 9-step processing pipeline with security hardening:
  1. Rate limiting (10 uploads/min/IP)
  2. File type validation (MIME header + magic bytes)
  3. File size check (max 20 MB)
  4. Compression (JPEG binary-search to ≤200 KB)
  5. SHA-256 document hash
  6. Image preprocessing (sharpen, deskew, CLAHE, binarize)
  7. OCR text extraction
  8. Structured field extraction + validation
  9. Cross-validation against application metadata
  10. Blockchain proof (with offline fallback)
  11. Atomic JSON report write
"""

import json
import logging
import os
import time
import uuid
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from models.schemas import UploadResponse, VerificationReport, VerificationStatus
from modules.blockchain import compute_document_hash, record_on_chain
from modules.compression import compress_document, validate_magic_bytes
from modules.field_extractor import extract_fields
from modules.ocr_engine import run_ocr
from modules.preprocessing import preprocess_for_ocr, save_preprocessed
from modules.validator import validate_document
from utils.helpers import save_report

logger = logging.getLogger("bharatverify_last.upload")
router = APIRouter()

# ── Config ────────────────────────────────────────────────────────────────────
UPLOAD_DIR  = Path("uploads")
MAX_FILE_MB = 20
ALLOWED_TYPES = {
    "image/jpeg", "image/jpg", "image/png",
    "image/webp", "image/tiff", "image/tif",
    "application/pdf",
}

# ── Rate limiter ──────────────────────────────────────────────────────────────
_rate_store: dict = defaultdict(list)
_rate_lock        = Lock()
RATE_LIMIT        = 10    # requests
RATE_WINDOW       = 60    # seconds


def _check_rate_limit(ip: str) -> bool:
    """Return True if allowed, False if rate-limited."""
    now = time.time()
    with _rate_lock:
        _rate_store[ip] = [t for t in _rate_store[ip] if now - t < RATE_WINDOW]
        if len(_rate_store[ip]) >= RATE_LIMIT:
            return False
        _rate_store[ip].append(now)
        return True


# ── Endpoint ──────────────────────────────────────────────────────────────────

@router.post(
    "/document",
    response_model=UploadResponse,
    summary="Upload and process a government identity document",
    description=(
        "Accepts JPEG, PNG, WebP, TIFF, or PDF. "
        "Automatically compresses, preprocesses, runs OCR, extracts fields, "
        "validates against application metadata, and records a blockchain proof."
    ),
)
async def upload_document(
    request:            Request,
    file:               UploadFile = File(..., description="Document image or PDF"),
    application_id:     str = Form(...,  description="Unique application reference"),
    document_type_hint: str = Form("auto", description="aadhaar|pan|income_certificate|..."),
    applicant_name:     str = Form("",   description="Full name as on application form"),
    applicant_dob:      str = Form("",   description="Date of birth (dd/mm/yyyy)"),
    applicant_father:   str = Form("",   description="Father's name"),
    applicant_state:    str = Form("",   description="State of residence"),
    applicant_district: str = Form("",   description="District of residence"),
):
    # ── Rate limit ──────────────────────────────────────────────────────────
    ip = request.client.host if request.client else "unknown"
    if not _check_rate_limit(ip):
        raise HTTPException(
            status_code=429,
            detail=f"Rate limit exceeded ({RATE_LIMIT} uploads/{RATE_WINDOW}s). Please wait.",
        )

    # ── File type check (header) ────────────────────────────────────────────
    if file.content_type not in ALLOWED_TYPES:
        raise HTTPException(400, f"Unsupported file type: {file.content_type}")

    # ── Read + size check ───────────────────────────────────────────────────
    content = await file.read()
    size_mb = len(content) / (1024 * 1024)
    if size_mb > MAX_FILE_MB:
        raise HTTPException(400, f"File too large: {size_mb:.1f} MB (max {MAX_FILE_MB} MB)")

    # ── Magic-bytes validation (anti-spoofing) ──────────────────────────────
    if not validate_magic_bytes(content, file.content_type):
        logger.warning(f"Spoofed upload from {ip}: claimed {file.content_type}")
        raise HTTPException(
            400,
            "File content does not match declared type. Possible spoofed upload rejected.",
        )

    # ── Prepare directories ─────────────────────────────────────────────────
    document_id = str(uuid.uuid4())
    raw_dir     = UPLOAD_DIR / application_id / document_id / "raw"
    proc_dir    = UPLOAD_DIR / application_id / document_id / "processed"
    raw_dir.mkdir(parents=True, exist_ok=True)
    proc_dir.mkdir(parents=True, exist_ok=True)

    suffix   = Path(file.filename or "doc.jpg").suffix or ".jpg"
    raw_path = raw_dir / f"original{suffix}"
    raw_path.write_bytes(content)
    logger.info(f"[{document_id[:8]}] Saved {size_mb:.2f}MB upload from {ip}")

    # ── Step 1: Compress ────────────────────────────────────────────────────
    try:
        compression = compress_document(str(raw_path), str(proc_dir))
    except Exception as e:
        logger.error(f"[{document_id[:8]}] Compression error: {e}")
        raise HTTPException(500, f"Compression failed: {e}")

    compressed_path = compression.output_path
    logger.info(
        f"[{document_id[:8]}] Compressed "
        f"{compression.original_size_kb:.0f}→{compression.compressed_size_kb:.0f}KB "
        f"({compression.compression_ratio}×)"
    )

    # ── Step 2: Hash ────────────────────────────────────────────────────────
    doc_hash = compute_document_hash(compressed_path)
    logger.info(f"[{document_id[:8]}] Hash: {doc_hash[:16]}…")

    # ── Step 3: Preprocess ──────────────────────────────────────────────────
    try:
        preprocessed = preprocess_for_ocr(compressed_path)
        save_preprocessed(preprocessed, str(proc_dir / "preprocessed.png"))
    except Exception as e:
        logger.error(f"[{document_id[:8]}] Preprocessing error: {e}")
        raise HTTPException(500, f"Image preprocessing failed: {e}")

    # ── Step 4: OCR ─────────────────────────────────────────────────────────
    try:
        raw_text, word_boxes, ocr_ms = run_ocr(preprocessed)
        logger.info(f"[{document_id[:8]}] OCR: {len(raw_text)} chars in {ocr_ms}ms")
    except Exception as e:
        logger.error(f"[{document_id[:8]}] OCR error: {e}")
        raise HTTPException(500, f"OCR failed: {e}")

    # ── Step 5: Field extraction ────────────────────────────────────────────
    extraction = extract_fields(raw_text, elapsed_ms=ocr_ms)
    logger.info(
        f"[{document_id[:8]}] Extracted {len(extraction.fields)} fields "
        f"from {extraction.document_type}"
    )

    # ── Step 6: Cross-validation ────────────────────────────────────────────
    # Normalize applicant_dob: HTML <input type="date"> returns yyyy-mm-dd
    # but OCR extracts dd/mm/yyyy — convert to match OCR format
    dob_normalized = applicant_dob
    if applicant_dob and len(applicant_dob) == 10 and applicant_dob[4] == "-":
        try:
            parts = applicant_dob.split("-")
            dob_normalized = f"{parts[2]}/{parts[1]}/{parts[0]}"
        except Exception:
            dob_normalized = applicant_dob

    metadata = {
        k: v for k, v in {
            "name":        applicant_name,
            "dob":         dob_normalized,
            "father_name": applicant_father,
            "state":       applicant_state,
            "district":    applicant_district,
        }.items() if v
    }
    validation = validate_document(extraction, metadata)
    logger.info(
        f"[{document_id[:8]}] Validation: {validation.overall_status} "
        f"(ratio={validation.match_ratio})"
    )

    # ── Step 7: Blockchain proof ────────────────────────────────────────────
    proof = record_on_chain(
        document_hash=doc_hash,
        application_id=application_id,
        document_type=extraction.document_type.value,
        status=validation.overall_status.value,
    )

    # ── Step 8: Compose report ──────────────────────────────────────────────
    report = VerificationReport(
        application_id=application_id,
        document_id=document_id,
        document_type=extraction.document_type,
        compression=compression,
        extraction=extraction,
        validation=validation,
        blockchain_proof=proof,
        overall_status=validation.overall_status,
        created_at=datetime.now(timezone.utc).isoformat(),
    )

    # Atomic write — prevents corrupt JSON if process crashes mid-write
    save_report(report.model_dump(mode="json"), str(proc_dir / "report.json"))
    logger.info(
        f"[{document_id[:8]}] Pipeline complete → {validation.overall_status.value} "
        f"(network: {proof.network})"
    )

    return UploadResponse(
        document_id=document_id,
        status=validation.overall_status.value,
        report=report,
        message=f"Document processed. Status: {validation.overall_status.value}",
    )


@router.get("/status/{document_id}", summary="Retrieve processing status for a document")
def get_status(document_id: str, application_id: str):
    """
    Return the full verification report for a previously uploaded document.
    Useful for polling-based status checks.
    """
    report_path = UPLOAD_DIR / application_id / document_id / "processed" / "report.json"
    if not report_path.exists():
        raise HTTPException(404, f"Report not found for document {document_id}")
    with open(report_path) as f:
        return json.load(f)
