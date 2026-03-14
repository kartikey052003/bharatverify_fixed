"""
Cross-Document Validation Engine — v3 (Optimized)
===================================================
Features:
  • Weighted field scoring (name 3×, ID numbers 5×, pincode 0.5×)
  • Critical-field auto-fail (wrong Aadhaar/PAN → FAILED regardless of ratio)
  • Document-type-specific required field checks
  • Pre-comparison unicode normalisation + whitespace collapse
  • Tiered fuzzy thresholds (strict for IDs, fuzzy for names/addresses)
  • Cross-document field comparison (Aadhaar + PAN same person check)
  • Structured confidence scoring with actionable officer notes
"""

import logging
import re
import unicodedata
from typing import Dict, List, Optional
from rapidfuzz import fuzz
from models.schemas import (
    ExtractedField, ExtractionResult,
    CrossDocValidation, FieldValidation, VerificationStatus,
)

logger = logging.getLogger("bharatverify_last.validation")

# ── Field weights ─────────────────────────────────────────────────────────────
FIELD_WEIGHTS: Dict[str, float] = {
    "name":               3.0,
    "aadhaar_number":     5.0,
    "pan_number":         5.0,
    "dob":                2.0,
    "father_name":        2.0,
    "annual_income":      1.5,
    "caste":              1.5,
    "certificate_number": 2.0,
    "district":           1.0,
    "state":              1.0,
    "issue_date":         1.0,
    "pincode":            0.5,
}
DEFAULT_WEIGHT = 1.0

# ── Thresholds ────────────────────────────────────────────────────────────────
STRICT_FIELDS    = {"aadhaar_number", "pan_number", "certificate_number", "pincode"}
STRICT_THRESHOLD = 95   # almost exact match required
FUZZY_THRESHOLD  = 80   # allows OCR typos in names/addresses

# ── Critical fields ───────────────────────────────────────────────────────────
# Any mismatch here forces FAILED status regardless of overall ratio
CRITICAL_FIELDS = {"aadhaar_number", "pan_number"}

# ── Cross-document comparison fields ─────────────────────────────────────────
CROSS_DOC_FIELDS = {"name", "dob", "father_name", "district", "state"}

# ── Document-type required fields (for completeness check) ───────────────────
REQUIRED_FIELDS = {
    "aadhaar":            {"name", "aadhaar_number"},
    "pan":                {"name", "pan_number"},
    "income_certificate": {"name", "annual_income"},
    "caste_certificate":  {"name", "caste"},
    "domicile":           {"name", "district"},
}


# ── Public API ────────────────────────────────────────────────────────────────

def validate_document(
    extraction: ExtractionResult,
    application_metadata: Dict[str, str],
    other_documents: Optional[List[ExtractionResult]] = None,
) -> CrossDocValidation:
    """
    Weighted cross-validation of extracted fields against:
      • application_metadata — citizen-submitted form fields
      • other_documents      — other uploaded documents for same application

    Returns CrossDocValidation with weighted match ratio and per-field results.
    """
    field_results: List[FieldValidation] = []
    critical_fail  = False

    # 1. Validate against application metadata
    for field_name, expected_val in application_metadata.items():
        if not expected_val:
            continue
        extracted_field = extraction.fields.get(field_name)

        if extracted_field is None:
            field_results.append(FieldValidation(
                field=field_name, status="missing",
                expected=expected_val, extracted=None, confidence=0.0,
            ))
            continue

        score  = _compare(field_name, expected_val, extracted_field.value)
        status = "match" if score >= _threshold(field_name) else "mismatch"

        if status == "mismatch" and field_name in CRITICAL_FIELDS:
            critical_fail = True
            logger.warning(
                f"CRITICAL FIELD MISMATCH: {field_name} "
                f"expected='{expected_val}' got='{extracted_field.value}'"
            )

        field_results.append(FieldValidation(
            field=field_name, status=status,
            expected=expected_val, extracted=extracted_field.value,
            confidence=round(score / 100, 4),
        ))

    # 2. Cross-document validation
    if other_documents:
        for other_doc in other_documents:
            for fname in CROSS_DOC_FIELDS:
                my_f    = extraction.fields.get(fname)
                other_f = other_doc.fields.get(fname)
                if my_f and other_f:
                    score  = _compare(fname, my_f.value, other_f.value)
                    status = "match" if score >= _threshold(fname) else "mismatch"
                    field_results.append(FieldValidation(
                        field=f"cross:{fname}:{other_doc.document_type}",
                        status=status,
                        expected=other_f.value,
                        extracted=my_f.value,
                        confidence=round(score / 100, 4),
                    ))

    # 3. Completeness check — informational only, NOT scored
    # Flags fields missing from OCR extraction (not from metadata).
    # Prefixed with "completeness:" so weighted scoring skips them.
    doc_type = extraction.document_type
    # Use .value because REQUIRED_FIELDS keys are plain strings, not enums
    required = REQUIRED_FIELDS.get(doc_type.value if hasattr(doc_type, "value") else doc_type, set())
    for req_field in required:
        if req_field not in extraction.fields:
            already_reported = any(f.field == req_field for f in field_results)
            if not already_reported:
                field_results.append(FieldValidation(
                    field=f"completeness:{req_field}", status="missing",
                    expected=None, extracted=None, confidence=0.0,
                ))

    # 4. Weighted scoring — skip completeness flags (informational only)
    matched_count = 0
    total_count   = 0
    w_match = w_total = 0.0

    for fr in field_results:
        if fr.field.startswith("completeness:"):
            continue                       # do not penalise ratio
        total_count += 1
        base = fr.field.split(":")[-2] if fr.field.startswith("cross:") else fr.field
        w = FIELD_WEIGHTS.get(base, DEFAULT_WEIGHT)
        w_total += w
        if fr.status == "match":
            w_match += w
            matched_count += 1

    match_ratio = round(w_match / w_total, 4) if w_total else 0.0
    # Total shown to officer includes completeness flags for transparency
    total_count = len(field_results)

    # 5. Overall status
    if critical_fail:
        overall = VerificationStatus.FAILED
    elif match_ratio >= 0.85:
        overall = VerificationStatus.PASSED
    elif match_ratio >= 0.60:
        overall = VerificationStatus.FLAGGED
    else:
        overall = VerificationStatus.FAILED

    logger.info(
        f"Validation: {matched_count}/{total_count} fields matched "
        f"(weighted {w_match:.1f}/{w_total:.1f} = {match_ratio}) "
        f"critical_fail={critical_fail} → {overall}"
    )

    return CrossDocValidation(
        overall_status=overall,
        matched_fields=matched_count,
        total_fields=total_count,
        match_ratio=match_ratio,
        field_results=field_results,
    )


# ── Comparison helpers ────────────────────────────────────────────────────────

def _compare(field_name: str, a: str, b: str) -> float:
    """Return similarity score 0–100."""
    a, b = _normalize(a), _normalize(b)
    if field_name in STRICT_FIELDS:
        a_c = re.sub(r"[\s\-]", "", a)
        b_c = re.sub(r"[\s\-]", "", b)
        return 100.0 if a_c == b_c else fuzz.ratio(a_c, b_c)
    return max(fuzz.token_sort_ratio(a, b), fuzz.partial_ratio(a, b))


def _normalize(s: str) -> str:
    """NFC unicode + lowercase + collapse whitespace."""
    s = unicodedata.normalize("NFC", s)
    return " ".join(s.lower().split())


def _threshold(field_name: str) -> float:
    return STRICT_THRESHOLD if field_name in STRICT_FIELDS else FUZZY_THRESHOLD
