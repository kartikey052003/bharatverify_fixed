"""
Verification Router
────────────────────
Endpoints used exclusively by the Officer Dashboard:
  GET  /api/verification/reports          — list all pending reports
  GET  /api/verification/report/{id}      — get single report
  POST /api/verification/report/{id}/review — officer marks as approved/rejected
  GET  /api/verification/blockchain/{hash} — verify hash on-chain
"""

import json, logging
from pathlib import Path
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from modules.blockchain import verify_on_chain

logger = logging.getLogger("bharatverify_last.verification")
router = APIRouter()

UPLOAD_DIR = Path("uploads")


# ─── Models ──────────────────────────────────────────────────────────────────

class OfficerReview(BaseModel):
    officer_id:   str
    decision:     str      # "approved" | "rejected"
    notes:        Optional[str] = None


# ─── Endpoints ───────────────────────────────────────────────────────────────

@router.get("/reports", summary="List all verification reports")
def list_reports(status: Optional[str] = None):
    """Return all reports, optionally filtered by status."""
    reports = []

    for report_path in UPLOAD_DIR.rglob("report.json"):
        try:
            with open(report_path) as f:
                report = json.load(f)
            if status is None or report.get("overall_status") == status:
                reports.append({
                    "document_id":    report["document_id"],
                    "application_id": report["application_id"],
                    "document_type":  report["document_type"],
                    "overall_status": report["overall_status"],
                    "created_at":     report["created_at"],
                    "match_ratio":    report["validation"]["match_ratio"],
                })
        except Exception as e:
            logger.warning(f"Could not read report at {report_path}: {e}")

    # Sort newest first
    reports.sort(key=lambda r: r["created_at"], reverse=True)
    return {"total": len(reports), "reports": reports}


@router.get("/report/{document_id}", summary="Get full verification report")
def get_report(document_id: str):
    """Return the full report for a document (officer view)."""
    matches = list(UPLOAD_DIR.rglob(f"*/{document_id}/processed/report.json"))
    if not matches:
        raise HTTPException(404, f"Report for document {document_id} not found")
    with open(matches[0]) as f:
        return json.load(f)


@router.post("/report/{document_id}/review", summary="Officer submits review decision")
def review_document(document_id: str, review: OfficerReview):
    """Officer approves or rejects a document after reviewing the report."""
    matches = list(UPLOAD_DIR.rglob(f"*/{document_id}/processed/report.json"))
    if not matches:
        raise HTTPException(404, f"Report not found for document {document_id}")

    report_path = matches[0]
    with open(report_path) as f:
        report = json.load(f)

    report["officer_notes"]   = review.notes
    report["officer_id"]      = review.officer_id
    report["officer_decision"]= review.decision
    report["reviewed_at"]     = datetime.now(timezone.utc).isoformat()

    with open(report_path, "w") as f:
        json.dump(report, f, indent=2)

    logger.info(f"Officer {review.officer_id} marked {document_id} as {review.decision}")
    return {"status": "ok", "decision": review.decision, "document_id": document_id}


@router.get("/blockchain/{document_hash}", summary="Verify document hash on-chain")
def verify_blockchain(document_hash: str):
    """Query the smart contract to verify a document hash exists on-chain."""
    result = verify_on_chain(document_hash)
    if result:
        return {"verified": True, "record": result}
    return {"verified": False, "record": None}


@router.get("/stats", summary="Dashboard statistics")
def get_stats():
    """Aggregate stats for the officer dashboard overview cards."""
    total = passed = failed = flagged = 0

    for report_path in UPLOAD_DIR.rglob("report.json"):
        try:
            with open(report_path) as f:
                report = json.load(f)
            total += 1
            s = report.get("overall_status", "")
            if s == "passed":   passed  += 1
            elif s == "failed": failed  += 1
            elif s == "flagged": flagged += 1
        except Exception:
            pass

    return {
        "total": total,
        "passed": passed,
        "failed": failed,
        "flagged": flagged,
        "pending": total - passed - failed - flagged,
    }
