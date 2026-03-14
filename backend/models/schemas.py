"""
Shared Pydantic schemas — used across all modules and API responses.
Keep all data contracts here so the team works from one source of truth.
"""

from pydantic import BaseModel, Field
from typing import Optional, Dict, List, Any
from enum import Enum


# ─── Enums ───────────────────────────────────────────────────────────────────

class DocumentType(str, Enum):
    AADHAAR       = "aadhaar"
    PAN           = "pan"
    INCOME_CERT   = "income_certificate"
    DOMICILE      = "domicile"
    CASTE_CERT    = "caste_certificate"
    UNKNOWN       = "unknown"

class VerificationStatus(str, Enum):
    PENDING   = "pending"
    PASSED    = "passed"
    FAILED    = "failed"
    FLAGGED   = "flagged"


# ─── Compression ─────────────────────────────────────────────────────────────

class CompressionResult(BaseModel):
    original_size_kb:   float
    compressed_size_kb: float
    compression_ratio:  float
    output_path:        str
    format:             str

# ─── OCR / Extraction ────────────────────────────────────────────────────────

class ExtractedField(BaseModel):
    value:      str
    confidence: float = Field(..., ge=0.0, le=1.0)
    source:     str   = "ocr"   # "ocr" | "regex" | "manual"

class ExtractionResult(BaseModel):
    document_type:  DocumentType
    fields:         Dict[str, ExtractedField]
    raw_text:       str
    processing_ms:  int

# ─── Validation ──────────────────────────────────────────────────────────────

class FieldValidation(BaseModel):
    field:      str
    status:     str       # "match" | "mismatch" | "missing"
    expected:   Optional[str]
    extracted:  Optional[str]
    confidence: float

class CrossDocValidation(BaseModel):
    overall_status:   VerificationStatus
    matched_fields:   int
    total_fields:     int
    match_ratio:      float
    field_results:    List[FieldValidation]

# ─── Blockchain ──────────────────────────────────────────────────────────────

class BlockchainProof(BaseModel):
    document_hash: str
    tx_hash:       Optional[str]
    block_number:  Optional[int]
    timestamp:     int
    network:       str

# ─── Verification Report (full officer view) ─────────────────────────────────

class VerificationReport(BaseModel):
    application_id:   str
    document_id:      str
    document_type:    DocumentType
    compression:      CompressionResult
    extraction:       ExtractionResult
    validation:       CrossDocValidation
    blockchain_proof: BlockchainProof
    overall_status:   VerificationStatus
    officer_notes:    Optional[str] = None
    created_at:       str

# ─── Upload response ─────────────────────────────────────────────────────────

class UploadResponse(BaseModel):
    document_id:   str
    status:        str
    report:        VerificationReport
    message:       str
