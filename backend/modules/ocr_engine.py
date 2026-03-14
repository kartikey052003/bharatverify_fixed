"""
OCR Engine v2
──────────────
Primary:  EasyOCR  (GPU if available, CPU fallback)
Fallback: PaddleOCR

v2 improvements:
  • Word boxes sorted top→bottom, left→right (correct reading order)
  • Low-confidence word filtering (< 0.30 threshold = dropped)
  • Line reconstruction from bounding boxes (preserves field structure)
  • Confidence-weighted text assembly
  • Model warm-up on import (reduces demo cold-start)
"""
import numpy as np
import logging
import time
from typing import List, Tuple, Optional

logger = logging.getLogger("bharatverify_last.ocr")

# ─── Config ───────────────────────────────────────────────────────────────────
CONFIDENCE_THRESHOLD = 0.30    # discard words below this
LINE_Y_TOLERANCE     = 12      # pixels — words within this Y range = same line

# Lazy-load models
_easyocr_reader  = None
_paddleocr_model = None


# ─── Public API ───────────────────────────────────────────────────────────────

def run_ocr(
    img: np.ndarray,
    languages: List[str] = ["en", "hi"],
    use_paddle: bool = False,
) -> Tuple[str, List[dict], int]:
    """
    Run OCR on a preprocessed image array.
    Returns:
        raw_text   : str   — lines reconstructed in reading order
        word_boxes : list  — [{text, confidence, bbox, line_idx}]
        elapsed_ms : int
    """
    start = time.time()

    if use_paddle:
        raw_boxes = _paddle_ocr(img)
    else:
        try:
            raw_boxes = _easy_ocr(img, languages)
        except Exception as e:
            logger.warning(f"EasyOCR failed ({e}), falling back to PaddleOCR")
            raw_boxes = _paddle_ocr(img)

    # Filter low-confidence words
    filtered = _filter_low_confidence(raw_boxes)

    # Sort into reading order
    sorted_boxes = _sort_reading_order(filtered)

    # Reconstruct lines
    lines, word_boxes = _reconstruct_lines(sorted_boxes)
    raw_text = "\n".join(lines)

    elapsed_ms = int((time.time() - start) * 1000)
    logger.info(
        f"OCR: {len(raw_text)} chars, {len(word_boxes)} words, "
        f"{len(lines)} lines, {elapsed_ms}ms"
    )
    return raw_text, word_boxes, elapsed_ms


def warmup_ocr(languages: List[str] = ["en"]) -> None:
    """
    Pre-load OCR model at server startup.
    Avoids 30-second cold start during live demo.
    Call this from FastAPI's lifespan event.
    """
    global _easyocr_reader
    if _easyocr_reader is None:
        try:
            import easyocr
            logger.info("Warming up EasyOCR model...")
            t0 = time.time()
            _easyocr_reader = easyocr.Reader(languages, gpu=_gpu_available())
            # Run a tiny synthetic image to fully initialise ONNX runtime
            dummy = np.ones((64, 200), dtype=np.uint8) * 255
            _easyocr_reader.readtext(dummy)
            logger.info(f"EasyOCR warm-up done in {int((time.time()-t0)*1000)}ms")
        except Exception as e:
            logger.warning(f"OCR warm-up failed: {e}")


# ─── EasyOCR ──────────────────────────────────────────────────────────────────

def _easy_ocr(img: np.ndarray, languages: List[str]) -> List[dict]:
    global _easyocr_reader
    if _easyocr_reader is None:
        import easyocr
        logger.info("Loading EasyOCR model (first call)...")
        _easyocr_reader = easyocr.Reader(languages, gpu=_gpu_available())

    results = _easyocr_reader.readtext(img)
    boxes = []
    for bbox, text, conf in results:
        text = text.strip()
        if not text:
            continue
        boxes.append({
            "text":       text,
            "confidence": round(float(conf), 4),
            "bbox":       bbox,   # [[x1,y1],[x2,y1],[x2,y2],[x1,y2]]
        })
    return boxes


# ─── PaddleOCR ────────────────────────────────────────────────────────────────

def _paddle_ocr(img: np.ndarray) -> List[dict]:
    global _paddleocr_model
    if _paddleocr_model is None:
        from paddleocr import PaddleOCR
        logger.info("Loading PaddleOCR model...")
        _paddleocr_model = PaddleOCR(use_angle_cls=True, lang="en", show_log=False)

    results = _paddleocr_model.ocr(img, cls=True)
    boxes = []
    if results and results[0]:
        for line in results[0]:
            bbox, (text, conf) = line
            text = text.strip()
            if not text:
                continue
            boxes.append({
                "text":       text,
                "confidence": round(float(conf), 4),
                "bbox":       bbox,
            })
    return boxes


# ─── Post-processing ──────────────────────────────────────────────────────────

def _filter_low_confidence(boxes: List[dict]) -> List[dict]:
    """Drop words below confidence threshold — prevents garbage chars in raw_text."""
    filtered = [b for b in boxes if b["confidence"] >= CONFIDENCE_THRESHOLD]
    dropped  = len(boxes) - len(filtered)
    if dropped:
        logger.debug(f"Dropped {dropped} low-confidence words (<{CONFIDENCE_THRESHOLD})")
    return filtered


def _get_bbox_y_center(bbox) -> float:
    """Get vertical center of a bounding box (handles both list and tuple formats)."""
    ys = [pt[1] for pt in bbox]
    return (min(ys) + max(ys)) / 2


def _get_bbox_x_start(bbox) -> float:
    return min(pt[0] for pt in bbox)


def _sort_reading_order(boxes: List[dict]) -> List[dict]:
    """
    Sort word boxes in reading order: top-to-bottom, left-to-right within a line.
    This corrects the arbitrary order EasyOCR/PaddleOCR returns boxes.
    """
    if not boxes:
        return boxes
    return sorted(boxes, key=lambda b: (
        round(_get_bbox_y_center(b["bbox"]) / LINE_Y_TOLERANCE),  # row bucket
        _get_bbox_x_start(b["bbox"])                               # then left-to-right
    ))


def _reconstruct_lines(boxes: List[dict]) -> Tuple[List[str], List[dict]]:
    """
    Group word boxes into lines based on Y proximity, then join words in each line.
    Returns (lines_list, enriched_word_boxes_with_line_idx).
    """
    if not boxes:
        return [], []

    lines: List[List[dict]] = []
    current_line: List[dict] = []
    current_y: Optional[float] = None

    for box in boxes:
        y = _get_bbox_y_center(box["bbox"])
        if current_y is None or abs(y - current_y) <= LINE_Y_TOLERANCE:
            current_line.append(box)
            current_y = y if current_y is None else (current_y + y) / 2
        else:
            if current_line:
                lines.append(current_line)
            current_line = [box]
            current_y = y

    if current_line:
        lines.append(current_line)

    # Build text lines and enrich boxes with line index
    text_lines = []
    enriched   = []
    for line_idx, line_boxes in enumerate(lines):
        line_text = " ".join(b["text"] for b in line_boxes)
        text_lines.append(line_text)
        for box in line_boxes:
            enriched.append({**box, "line_idx": line_idx})

    return text_lines, enriched


def _gpu_available() -> bool:
    try:
        import torch
        return torch.cuda.is_available()
    except ImportError:
        return False
