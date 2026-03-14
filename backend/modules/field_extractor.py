"""
Structured Field Extraction — v3 (Optimized)
==============================================
OCR-error-tolerant field extraction for Indian government documents.

Improvements:
  • OCR noise correction table (common character confusions: 1↔I, 0↔O, etc.)
  • Expanded patterns covering more OCR output variations
  • Verhoeff checksum for Aadhaar (mathematical validation)
  • PAN structural validation (position-based rules)
  • Date sanity (no future DOB, no pre-1900 dates)
  • Unicode NFC normalisation
  • Hindi keyword support for all patterns
  • Better income parsing (lakh notation, comma formats)
  • Confidence tiering: checksum-verified > regex-only > fallback
"""

import re
import logging
import unicodedata
from datetime import datetime
from typing import Dict, Optional
from models.schemas import DocumentType, ExtractedField, ExtractionResult

logger = logging.getLogger("bharatverify_last.extraction")

# ── OCR noise correction ──────────────────────────────────────────────────────
# Common OCR confusions that break patterns. Applied before regex matching.
_OCR_CORRECTIONS = [
    # PAN / Aadhaar digit corrections in ID context
    (re.compile(r'\bO(\d{3})', re.I), r'0\1'),    # O123 → 0123 (O vs 0)
    (re.compile(r'(\d{3})O\b', re.I), r'\g<1>0'),  # 123O → 1230
    (re.compile(r'\bI(\d{3})', re.I), r'1\1'),    # I234 → 1234 (I vs 1)
    (re.compile(r'(\d{3})I\b', re.I), r'\g<1>1'),
    # Common scan artifacts
    (re.compile(r'[|]'),                r'1'),      # pipe → 1
    (re.compile(r'[\u2018\u2019]'),     r"'"),      # curly quotes
    (re.compile(r'[\u201c\u201d]'),     r'"'),
    (re.compile(r'\s{3,}'),            r' '),       # excessive spaces
]

# ── Stop-word lookahead (prevents regex greedily capturing next field) ────────
_STOP = (
    r"(?=\s*(?:DOB|Dob|Date|Gender|Father|S/O|D/O|पिता|जन्म|"
    r"Address|पता|District|जिला|State|राज्य|Pincode|"
    r"Aadhaar|PAN|Caste|जाति|Annual|Income|Cert|No\b|"
    r"UNIQUE|IDENTIFICATION|$|\n))"
)

# ── Compiled patterns ─────────────────────────────────────────────────────────
PATTERNS = {
    # Aadhaar: 12 digits in XXXX XXXX XXXX or XXXX-XXXX-XXXX format
    "aadhaar_number": re.compile(
        r"\b(\d{4}[\s\-]?\d{4}[\s\-]?\d{4})\b"
    ),
    # VID: 16-digit Virtual ID on newer Aadhaar cards (after "VID :")
    "vid_number": re.compile(
        r"VID\s*[:\-]?\s*(\d{4}[\s\-]?\d{4}[\s\-]?\d{4}[\s\-]?\d{4})",
        re.IGNORECASE,
    ),
    # Issue date (visible on card edge)
    "card_issue_date": re.compile(
        r"Issue\s*Date\s*[:\-]?\s*(\d{1,2}[/\-\.]\d{1,2}[/\-\.]\d{2,4})",
        re.IGNORECASE,
    ),
    # PAN: AAAAA9999A standard OR printed/sample cards (10 uppercase alphanum)
    # Some printed/e-PAN cards start with a digit on the card face
    "pan_number": re.compile(
        r"\b([A-Z0-9]{3,5}[A-Z0-9]{4,5}[A-Z0-9])\b"
        r"(?=\s*(?:\n|नाम|Name|पिता|Father|जन्म|Date|$))"
        r"|\b([A-Z]{5}[0-9]{4}[A-Z])\b"
    ),
    # Name: stops before next field keyword
    # Name: captures value after label; handles bilingual "नाम / Name" format
    # The (?!...) lookahead prevents capturing the English keyword itself when
    # label is "नाम / Name" → we want "Sample Kumar" not "Name Sample Kumar"
    "name": re.compile(
        r"(?:नाम|Name|NAME)\s*(?:[/|]\s*(?:नाम|Name|NAME)\s*)?[:\-]?\s*"
        r"(?!(?:Name|नाम)\b)"
        r"([A-Z][A-Za-z\s\.]{1,60}?)" + _STOP,
        re.IGNORECASE,
    ),
    # Bilingual Aadhaar: English name before DOB/gender (no 'Name :' label)
    # Handles cards like: "नासीर गोतम Nasir Gotam जन्म तिथि 27/07/1979"
    "name_bilingual": re.compile(
        r"(?<![a-z])([A-Z][a-z]{2,15}(?:\s+[A-Z][a-z]{2,15}){1,2})"
        r"(?=\s+(?:जन्म|DOB|Date|जेंडर|Gender|MALE|FEMALE|पुरम|पुरुष|महिला))",
        re.UNICODE,
    ),
    # DOB: dd/mm/yyyy, dd-mm-yyyy, dd.mm.yyyy, YYYY-MM-DD, "Dob of Birth" variant
    "dob": re.compile(
        r"(?:DOB|D\.O\.B|D(?:ate|ob)\s+of\s+Birth|जन्म\s*(?:की\s*तारीख|तिथि)?)\s*[:\-/]?\s*"
        r"((?:\d{4}-\d{2}-\d{2}|\d{1,2}[\-/\.]\d{1,2}[\-/\.]\d{2,4}))",
        re.IGNORECASE,
    ),
    # Gender: English and Hindi variants, slash-separated bilingual "पुरुष / MALE"
    # Prefer the English side when both present; normalize Hindi to English in post-processing
    "gender": re.compile(
        r"\b(MALE|FEMALE|TRANSGENDER|Male|Female|पुरुष|पुरष|पुरूष|महिला|स्त्री|किन्नर)\b"
    ),
    # Address: stops before District/State/Pincode
    "address": re.compile(
        r"(?:Address|पता|ADDRESS|Addr\.?)\s*[:\-]\s*(.+?)"
        r"(?=\s*(?:District|State|Pincode|Pin\b|\n|$))",
        re.IGNORECASE | re.DOTALL,
    ),
    # Father name: all variants — "Father :", "Father's Name", "Fathers Name",
    # "पिता का नाम / Father's Name", "S/O", "D/O"
    "father_name": re.compile(
        r"(?:पिता[^/]*/[^/]*Name|Father'?s?\s*(?:Name)?|S/O|D/O|W/O|पिता\s*का\s*नाम|F/O)"
        r"\s*[:\-]?\s*"
        r"([A-Z][A-Z\s\.]{2,50}?)"
        r"(?=\s*(?:Address|District|State|DOB|Date|जन्म|Caste|Annual|Cert|हस्ताक्षर|Signature|\n|$))",
        re.IGNORECASE,
    ),
    # Annual income: Rs., ₹, numeric with commas
    "annual_income": re.compile(
        r"(?:Annual\s+Income|वार्षिक\s+आय|Total\s+Income|Income)\s*"
        r"[:\-₹Rs\.\s]*([0-9][0-9,]*)",
        re.IGNORECASE,
    ),
    # Caste: stops before District/Date
    "caste": re.compile(
        r"(?:Caste|Category|Sub\s*Caste|जाति|वर्ग)\s*[:\-]\s*"
        r"([A-Za-z][A-Za-z\s\-]{1,50}?)"
        r"(?=\s*(?:District|State|Date|Cert|\n|$))",
        re.IGNORECASE,
    ),
    # Certificate number: various formats IC/DDN/2024/00142, CC-2024-001
    "certificate_number": re.compile(
        r"(?:Cert(?:ificate)?\.?\s*(?:No\.?|Number)|No\.?)\s*[:\-\.]\s*"
        r"([A-Z0-9][A-Z0-9\-/]+)",
        re.IGNORECASE,
    ),
    # Issue date
    "issue_date": re.compile(
        r"(?:Date\s+of\s+Issue|Issued\s+(?:on|Date)|Issue\s+Date)\s*[:\-]?\s*"
        r"(\d{1,2}[\-/\.]\d{1,2}[\-/\.]\d{2,4})",
        re.IGNORECASE,
    ),
    # District: stops before State/Pincode/UNIQUE
    "district": re.compile(
        r"(?:District|Dist\.?|जिला)\s*[:\-]\s*([A-Za-z][A-Za-z\s]{1,50}?)"
        r"(?=\s*(?:State|राज्य|Pincode|Pin\b|Aadhaar|PAN|Date|Issue|UNIQUE|\n|$))",
        re.IGNORECASE,
    ),
    # State: stops before Pincode/Aadhaar/UNIQUE footer
    "state": re.compile(
        r"(?:State|राज्य)\s*[:\-]\s*([A-Za-z][A-Za-z\s]{1,40}?)"
        r"(?=\s*(?:Pincode|Pin\b|Aadhaar|PAN|District|Date|Issue|UNIQUE|\n|$))",
        re.IGNORECASE,
    ),
    # Pincode: exactly 6 digits
    "pincode": re.compile(r"\b([1-9]\d{5})\b"),
}

# ── Document type keywords ────────────────────────────────────────────────────
_DOC_KEYWORDS = {
    DocumentType.AADHAAR: [
        "aadhaar", "आधार", "unique identification", "uidai", "enrolment"
    ],
    DocumentType.PAN: [
        "permanent account number", "income tax department", "pan card", "pan no"
    ],
    DocumentType.INCOME_CERT: [
        "income certificate", "आय प्रमाण", "annual income", "वार्षिक आय",
        "income proof", "salary certificate"
    ],
    DocumentType.DOMICILE: [
        "domicile", "निवास प्रमाण", "residence certificate", "domicile certificate"
    ],
    DocumentType.CASTE_CERT: [
        "caste certificate", "जाति प्रमाण", "scheduled caste", "scheduled tribe",
        "obc certificate", "community certificate"
    ],
}

# ── Verhoeff tables ───────────────────────────────────────────────────────────
_V_D = [
    [0,1,2,3,4,5,6,7,8,9],[1,2,3,4,0,6,7,8,9,5],[2,3,4,0,1,7,8,9,5,6],
    [3,4,0,1,2,8,9,5,6,7],[4,0,1,2,3,9,5,6,7,8],[5,9,8,7,6,0,4,3,2,1],
    [6,5,9,8,7,1,0,4,3,2],[7,6,5,9,8,2,1,0,4,3],[8,7,6,5,9,3,2,1,0,4],
    [9,8,7,6,5,4,3,2,1,0],
]
_V_P = [
    [0,1,2,3,4,5,6,7,8,9],[1,5,7,6,2,8,3,0,9,4],[5,8,0,3,7,9,6,1,4,2],
    [8,9,1,6,0,4,3,5,2,7],[9,4,5,3,1,2,6,8,7,0],[4,2,8,6,5,7,3,9,0,1],
    [2,7,9,3,8,0,6,4,1,5],[7,0,4,6,9,1,3,2,5,8],
]

# Valid PAN 4th-character codes (taxpayer type)
_VALID_PAN_4TH = set("PCHABGJLFTID")


# ── Public API ────────────────────────────────────────────────────────────────

def extract_fields(raw_text: str, elapsed_ms: int = 0) -> ExtractionResult:
    """
    Detect document type and extract structured fields from OCR text.
    Applies OCR noise correction before regex matching.
    """
    cleaned_text = _correct_ocr_noise(raw_text)
    doc_type = _detect_document_type(cleaned_text)
    logger.info(f"Detected: {doc_type}")

    fields: Dict[str, ExtractedField] = {}
    _extract_common(cleaned_text, fields)

    extractors = {
        DocumentType.AADHAAR:     _extract_aadhaar,
        DocumentType.PAN:         _extract_pan,
        DocumentType.INCOME_CERT: _extract_income,
        DocumentType.CASTE_CERT:  _extract_caste,
        DocumentType.DOMICILE:    _extract_domicile,
    }
    if doc_type in extractors:
        extractors[doc_type](cleaned_text, fields)

    _validate_and_normalize(fields)
    logger.info(f"Extracted {len(fields)} fields")

    return ExtractionResult(
        document_type=doc_type,
        fields=fields,
        raw_text=raw_text,
        processing_ms=elapsed_ms,
    )


# ── Type detection ────────────────────────────────────────────────────────────

def _detect_document_type(text: str) -> DocumentType:
    """Score document type by keyword presence. Returns highest-scoring type."""
    text_lower = text.lower()
    scores = {
        dt: sum(1 for kw in keywords if kw in text_lower)
        for dt, keywords in _DOC_KEYWORDS.items()
    }
    best = max(scores.items(), key=lambda x: x[1])
    return best[0] if best[1] > 0 else DocumentType.UNKNOWN


# ── OCR noise correction ──────────────────────────────────────────────────────

def _correct_ocr_noise(text: str) -> str:
    """Apply common OCR error corrections before pattern matching."""
    for pattern, replacement in _OCR_CORRECTIONS:
        text = pattern.sub(replacement, text)
    return text


# ── Per-type extractors ───────────────────────────────────────────────────────

def _extract_common(text: str, fields: Dict) -> None:
    _apply(fields, "name",        PATTERNS["name"],        text, 0.80)
    # Bilingual fallback: extract English name from bilingual Aadhaar if not found above
    if "name" not in fields:
        _apply(fields, "name", PATTERNS["name_bilingual"], text, 0.78)
    _apply(fields, "dob",         PATTERNS["dob"],         text, 0.95)
    _apply(fields, "gender",      PATTERNS["gender"],      text, 0.95)
    _apply(fields, "address",     PATTERNS["address"],     text, 0.70)
    _apply(fields, "father_name", PATTERNS["father_name"], text, 0.75)
    _apply(fields, "district",    PATTERNS["district"],    text, 0.80)
    _apply(fields, "state",       PATTERNS["state"],       text, 0.80)
    _apply(fields, "pincode",     PATTERNS["pincode"],     text, 0.95)

def _extract_aadhaar(text: str, fields: Dict) -> None:
    _apply(fields, "aadhaar_number",  PATTERNS["aadhaar_number"],  text, 0.98)
    _apply(fields, "vid_number",      PATTERNS["vid_number"],      text, 0.95)
    _apply(fields, "card_issue_date", PATTERNS["card_issue_date"], text, 0.85)

def _extract_pan(text: str, fields: Dict) -> None:
    _apply(fields, "pan_number",   PATTERNS["pan_number"],   text, 0.98)
    _apply(fields, "father_name",  PATTERNS["father_name"],  text, 0.80)

def _extract_income(text: str, fields: Dict) -> None:
    _apply(fields, "annual_income",      PATTERNS["annual_income"],      text, 0.88)
    _apply(fields, "certificate_number", PATTERNS["certificate_number"], text, 0.85)
    _apply(fields, "issue_date",         PATTERNS["issue_date"],         text, 0.95)

def _extract_caste(text: str, fields: Dict) -> None:
    _apply(fields, "caste",              PATTERNS["caste"],              text, 0.85)
    _apply(fields, "certificate_number", PATTERNS["certificate_number"], text, 0.85)
    _apply(fields, "issue_date",         PATTERNS["issue_date"],         text, 0.95)

def _extract_domicile(text: str, fields: Dict) -> None:
    _apply(fields, "certificate_number", PATTERNS["certificate_number"], text, 0.85)
    _apply(fields, "issue_date",         PATTERNS["issue_date"],         text, 0.95)


# ── Post-extraction validation & normalisation ────────────────────────────────

def _validate_and_normalize(fields: Dict) -> None:
    """Apply secondary validation and normalise all extracted values."""

    if "aadhaar_number" in fields:
        digits = re.sub(r"[\s\-]", "", fields["aadhaar_number"].value)
        if len(digits) == 12 and digits.isdigit():
            if _verhoeff_validate(digits):
                fields["aadhaar_number"].confidence = min(0.99, fields["aadhaar_number"].confidence + 0.01)
                fields["aadhaar_number"].source = "regex+checksum"
            else:
                fields["aadhaar_number"].confidence = max(0.45, fields["aadhaar_number"].confidence - 0.30)
                logger.warning(f"Aadhaar Verhoeff FAILED: {digits[:4]}****{digits[8:]}")
        else:
            fields["aadhaar_number"].confidence = 0.60

    if "pan_number" in fields:
        pan = fields["pan_number"].value.upper().strip()
        if _validate_pan_structure(pan):
            fields["pan_number"].confidence = min(0.99, fields["pan_number"].confidence + 0.01)
            fields["pan_number"].source = "regex+structural"
        else:
            fields["pan_number"].confidence = max(0.50, fields["pan_number"].confidence - 0.20)

    for date_field in ("dob", "issue_date"):
        if date_field in fields:
            if _validate_date(fields[date_field].value, date_field) is None:
                fields[date_field].confidence = max(0.30, fields[date_field].confidence - 0.40)
                logger.warning(f"Date sanity failed: {fields[date_field].value}")

    for fname, field in fields.items():
        field.value = _normalize_text(field.value)

        # ── Name: strip common false-positive prefix/suffix words ──────────
        if fname == "name":
            import re as _re
            # Remove leading non-name words that creep in from bilingual OCR
            field.value = _re.sub(
                r"^(?:Name|नाम|NAME|India|Government|of)\s+",
                "", field.value, flags=_re.IGNORECASE
            ).strip()
            # Remove trailing field keywords that bleed into name value
            field.value = _re.sub(
                r"\s+(?:DOB|Dob|Date|District|State|Pincode|Gender|Father).*$",
                "", field.value, flags=_re.IGNORECASE
            ).strip()

        # ── Gender: normalize Hindi words → English ─────────────────────────
        if fname == "gender":
            hindi_map = {
                "पुरुष": "MALE", "पुरष": "MALE", "पुरूष": "MALE",
                "महिला": "FEMALE", "स्त्री": "FEMALE",
                "किन्नर": "TRANSGENDER",
            }
            # Normalize mixed-case English variants
            if field.value in ("Male", "male"):
                field.value = "MALE"
            elif field.value in ("Female", "female"):
                field.value = "FEMALE"
            elif field.value in ("Transgender", "transgender"):
                field.value = "TRANSGENDER"
            # Map Hindi → English
            for hindi, english in hindi_map.items():
                if hindi in field.value:
                    field.value = english
                    break


# ── Validators ────────────────────────────────────────────────────────────────

def _verhoeff_validate(number: str) -> bool:
    """Aadhaar Verhoeff checksum — mathematical validation of digit sequence."""
    try:
        c = 0
        for i, d in enumerate(reversed(number)):
            c = _V_D[c][_V_P[i % 8][int(d)]]
        return c == 0
    except Exception:
        return False


def _validate_pan_structure(pan: str) -> bool:
    """
    PAN structural validation:
      [0-4]  : alpha (entity prefix)
      [3]    : must be one of P/C/H/A/B/G/J/L/F/T (taxpayer type)
      [4]    : alpha (first letter of name/entity)
      [5-8]  : digits
      [9]    : alpha (check digit)
    """
    if len(pan) != 10:
        return False
    if not (pan[:5].isalpha() and pan[5:9].isdigit() and pan[9].isalpha()):
        return False
    return pan[3].upper() in _VALID_PAN_4TH


def _validate_date(date_str: str, field_name: str) -> Optional[str]:
    """Return date_str if sane, None if impossible date."""
    # Support all common Indian document date formats including YYYY-MM-DD (e-PAN, DigiLocker)
    for fmt in ("%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y",
                "%d/%m/%y", "%d-%m-%y",
                "%Y-%m-%d", "%Y/%m/%d"):   # ← ISO format used on PAN cards
        try:
            parsed = datetime.strptime(date_str.strip(), fmt)
            now    = datetime.now()
            if field_name == "dob" and (parsed.year < 1900 or parsed > now):
                return None
            if field_name == "issue_date" and (parsed.year < 2000 or parsed > now):
                return None
            return date_str
        except ValueError:
            continue
    return None   # unparseable — confidence will be reduced


def _normalize_text(value: str) -> str:
    """NFC unicode normalisation + whitespace collapse + strip."""
    value = unicodedata.normalize("NFC", value)
    return re.sub(r"\s+", " ", value).strip()


# ── Regex helper ──────────────────────────────────────────────────────────────

def _apply(fields: Dict, name: str, pattern: re.Pattern,
           text: str, confidence: float) -> None:
    """Extract one field via regex and add to fields dict if matched."""
    m = pattern.search(text)
    if m:
        value = re.sub(r"\s{2,}", " ", m.group(1).strip())[:120]
        fields[name] = ExtractedField(value=value, confidence=confidence, source="regex")
