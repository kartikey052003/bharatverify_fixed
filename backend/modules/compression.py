"""
Compression Engine v2
──────────────────────
Improvements over v1:
  • PDF → PNG conversion (pdf2image if available)
  • TIFF multi-page → first page
  • Magic-bytes file validation (spoofed MIME defence)
  • Smart resize: upscale tiny images for better OCR
  • Binary-search JPEG quality to hit ≤200 KB
"""
import io, os, logging
from pathlib import Path
from PIL import Image, ImageOps
from models.schemas import CompressionResult

logger = logging.getLogger("bharatverify_last.compression")

TARGET_MAX_KB    = 250  # raised from 200 - real photo docs need more
MAX_DIMENSION    = 2000
MIN_DIMENSION    = 800
JPEG_QUALITY_MIN = 55
JPEG_QUALITY_MAX = 88

MAGIC_BYTES = {
    b"\xff\xd8\xff":        "jpeg",
    b"\x89PNG\r\n\x1a\n":  "png",
    b"RIFF":                "webp",
    b"II*\x00":             "tiff",
    b"MM\x00*":             "tiff",
    b"%PDF":                "pdf",
}


def compress_document(input_path: str, output_dir: str) -> CompressionResult:
    input_path = Path(input_path)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    original_size_kb = input_path.stat().st_size / 1024
    logger.info(f"Compressing {input_path.name} ({original_size_kb:.1f} KB)")

    detected = _detect_format(input_path)
    img = _open_document(input_path, detected)
    img = _fix_orientation(img)
    if img.mode not in ("RGB", "L"):
        img = img.convert("RGB")
    img = _smart_resize(img)
    out_bytes, quality = _compress_to_target(img, TARGET_MAX_KB)

    output_filename = input_path.stem + "_compressed.jpg"
    output_path = output_dir / output_filename
    with open(output_path, "wb") as f:
        f.write(out_bytes)

    compressed_size_kb = len(out_bytes) / 1024
    ratio = round(original_size_kb / compressed_size_kb, 2) if compressed_size_kb else 0
    logger.info(f"Compressed {original_size_kb:.1f}KB → {compressed_size_kb:.1f}KB (ratio {ratio}x, q{quality})")

    return CompressionResult(
        original_size_kb=round(original_size_kb, 2),
        compressed_size_kb=round(compressed_size_kb, 2),
        compression_ratio=ratio,
        output_path=str(output_path),
        format="JPEG",
    )


def validate_magic_bytes(file_bytes: bytes, claimed_mime: str) -> bool:
    """Verify file header matches claimed MIME — defends against spoofed uploads."""
    header = file_bytes[:12]
    detected = None
    for magic, fmt in MAGIC_BYTES.items():
        if header[:len(magic)] == magic:
            if fmt == "webp" and header[8:12] != b"WEBP":
                continue
            detected = fmt
            break
    mime_map = {
        "image/jpeg":"jpeg","image/jpg":"jpeg","image/png":"png",
        "image/webp":"webp","image/tiff":"tiff","image/tif":"tiff",
        "application/pdf":"pdf",
    }
    allowed = mime_map.get(claimed_mime.lower())
    if not allowed or detected is None:
        return False
    return detected == allowed


def _detect_format(path: Path) -> str:
    with open(path, "rb") as f:
        header = f.read(12)
    for magic, fmt in MAGIC_BYTES.items():
        if header[:len(magic)] == magic:
            if fmt == "webp" and header[8:12] != b"WEBP":
                continue
            return fmt
    return "unknown"


def _open_document(path: Path, detected: str) -> Image.Image:
    if detected == "pdf":
        return _pdf_to_image(path)
    img = Image.open(path)
    if detected == "tiff":
        try: img.seek(0)
        except EOFError: pass
    img.load()
    return img


def _pdf_to_image(path: Path) -> Image.Image:
    """
    Convert first page of PDF to PIL Image.
    Strategy (in order of preference):
      1. pdftoppm  — uses system poppler, no Python package needed  ← primary
      2. pdf2image — Python wrapper around poppler                  ← fallback
      3. Pillow    — works on some PDF builds                       ← last resort
    """
    import subprocess, tempfile, glob

    # ── Strategy 1: pdftoppm (system poppler — always available on server) ──
    try:
        with tempfile.TemporaryDirectory() as tmpdir:
            out_prefix = str(Path(tmpdir) / "page")
            result = subprocess.run(
                ["pdftoppm", "-r", "200", "-png", "-l", "1",
                 str(path), out_prefix],
                capture_output=True, timeout=30
            )
            if result.returncode == 0:
                pages = sorted(glob.glob(f"{out_prefix}*.png"))
                if pages:
                    img = Image.open(pages[0])
                    img.load()
                    logger.info("PDF converted via pdftoppm (system poppler)")
                    return img
    except FileNotFoundError:
        logger.debug("pdftoppm not found, trying pdf2image")
    except Exception as e:
        logger.warning(f"pdftoppm failed: {e}, trying pdf2image")

    # ── Strategy 2: pdf2image Python package ──────────────────────────────
    try:
        from pdf2image import convert_from_path
        pages = convert_from_path(str(path), dpi=150, first_page=1, last_page=1)
        if pages:
            logger.info("PDF converted via pdf2image")
            return pages[0]
    except ImportError:
        logger.debug("pdf2image not installed")
    except Exception as e:
        logger.warning(f"pdf2image failed: {e}")

    # ── Strategy 3: Pillow direct (some builds support PDF) ───────────────
    try:
        img = Image.open(path)
        img.load()
        logger.info("PDF opened directly via Pillow")
        return img
    except Exception as e:
        raise ValueError(
            f"Cannot convert PDF to image. "
            f"Tried pdftoppm, pdf2image, and Pillow — all failed ({e}). "
            f"On Ubuntu/Debian: sudo apt-get install poppler-utils"
        )


def _fix_orientation(img: Image.Image) -> Image.Image:
    try: return ImageOps.exif_transpose(img)
    except: return img


def _smart_resize(img: Image.Image) -> Image.Image:
    w, h = img.size
    long_side = max(w, h)
    short_side = min(w, h)
    if long_side > MAX_DIMENSION:
        s = MAX_DIMENSION / long_side
        return img.resize((int(w*s), int(h*s)), Image.LANCZOS)
    if short_side < MIN_DIMENSION:
        s = MIN_DIMENSION / short_side
        nw, nh = min(int(w*s), MAX_DIMENSION), min(int(h*s), MAX_DIMENSION)
        logger.info(f"Upscaling {w}x{h} → {nw}x{nh} for OCR quality")
        return img.resize((nw, nh), Image.LANCZOS)
    return img


def _compress_to_target(img, target_kb):
    lo, hi = JPEG_QUALITY_MIN, JPEG_QUALITY_MAX
    best_buf = None; best_q = JPEG_QUALITY_MAX
    buf = _encode_jpeg(img, hi)
    if len(buf)/1024 <= target_kb:
        return buf, hi
    while lo <= hi:
        mid = (lo+hi)//2
        buf = _encode_jpeg(img, mid)
        if len(buf)/1024 <= target_kb:
            best_buf, best_q = buf, mid; lo = mid+1
        else:
            hi = mid-1
    if best_buf is None:
        best_buf = _encode_jpeg(img, JPEG_QUALITY_MIN); best_q = JPEG_QUALITY_MIN
    return best_buf, best_q


def _encode_jpeg(img, quality):
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=quality, optimize=True)
    return buf.getvalue()
