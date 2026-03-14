"""
Bharatverify_last — FastAPI Application
======================================
Intelligent Document Processing & Upload Optimization Engine
for Apuni Sarkar — Bharatverify_last (Uttarakhand Government Citizen Services Portal)

Pipeline: compress → preprocess → OCR → extract → validate → blockchain → report
"""

import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
import os

from routers import upload, verification

# ── Logging ───────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("bharatverify_last")


# ── Lifespan (startup / shutdown) ─────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Warm up the OCR model at startup so the first upload request
    doesn't incur a 30-second cold-start delay.
    """
    logger.info("Starting Bharatverify_last server...")
    os.makedirs("uploads", exist_ok=True)

    try:
        from modules.ocr_engine import warmup_ocr
        warmup_ocr(languages=["en"])          # downloads models if not cached
    except Exception as e:
        logger.warning(f"OCR warmup skipped: {e} (install easyocr to enable)")

    logger.info("Server ready.")
    yield
    logger.info("Server shutting down.")


# ── App ───────────────────────────────────────────────────────────────────────
app = FastAPI(
    title="Bharatverify_last API",
    description=(
        "Intelligent Document Processing & Upload Optimization Engine. "
        "Compresses, preprocesses, OCR-extracts, cross-validates, and "
        "blockchain-proves citizen identity documents."
    ),
    version="3.0.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    lifespan=lifespan,
)

# ── CORS ──────────────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Request timing middleware ──────────────────────────────────────────────────
@app.middleware("http")
async def timing_middleware(request: Request, call_next):
    """Adds X-Process-Time-Ms to every response and logs slow requests."""
    start    = time.perf_counter()
    response = await call_next(request)
    ms       = round((time.perf_counter() - start) * 1000, 1)
    response.headers["X-Process-Time-Ms"] = str(ms)
    if ms > 5000:
        logger.warning(f"Slow request: {request.url.path} took {ms}ms")
    else:
        logger.info(f"{request.method} {request.url.path} {response.status_code} {ms}ms")
    return response

# ── Global error handler ──────────────────────────────────────────────────────
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled exception on {request.url.path}: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"error": "Internal server error", "detail": str(exc)},
    )

# ── Static files (processed documents) ───────────────────────────────────────
app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")

# ── Routers ───────────────────────────────────────────────────────────────────
app.include_router(upload.router,       prefix="/api/upload",       tags=["Upload"])
app.include_router(verification.router, prefix="/api/verification", tags=["Verification"])

@app.get("/api/health", tags=["Health"])
def health():
    """Health check endpoint — returns server status and version."""
    return {"status": "ok", "version": "3.0.0", "service": "Bharatverify_last"}
