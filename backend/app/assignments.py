import os
import time
import logging
import requests

from fastapi import APIRouter, Depends, UploadFile, File, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional, Any

from . import db, models
from .auth import get_current_user

logger = logging.getLogger(__name__)

router = APIRouter(tags=["assignments"])

# Use environment variables
N8N_WEBHOOK_URL = os.getenv("N8N_WEBHOOK_URL")
UPLOAD_DIR = os.getenv("UPLOAD_DIR", "/app/uploads")

os.makedirs(UPLOAD_DIR, exist_ok=True)

def _safe_filename(name: str) -> str:
    return name.replace(" ", "_").replace("/", "_")

@router.post("/upload")
def upload_assignment(
    file: UploadFile = File(...),
    current_user = Depends(get_current_user),
    db_session: Session = Depends(db.get_db)
):
    """
    Save uploaded file, create assignment row, trigger n8n webhook (multipart)
    Returns assignment_id and webhook status.
    """
    # Save file to disk under uploads directory
    orig_filename = file.filename or "upload"
    safe_name = _safe_filename(orig_filename)
    ts = int(time.time())
    dest_path = os.path.join(UPLOAD_DIR, f"{ts}_{safe_name}")

    try:
        with open(dest_path, "wb") as fh:
            fh.write(file.file.read())
    except Exception as e:
        logger.exception("Failed saving uploaded file")
        raise HTTPException(status_code=500, detail="Failed to save upload") from e

    # Insert assignment row
    assignment = models.Assignment(
        student_id=current_user.id,
        filename=safe_name,
        original_text=None,
        topic=None,
        academic_level=None,
        word_count=0
    )
    db_session.add(assignment)
    db_session.commit()
    db_session.refresh(assignment)

    # Trigger n8n webhook (send file + metadata)
    webhook_status = "not_sent"
    webhook_response = None
    webhook_url_used = None
    try:
        files = {"file": (safe_name, open(dest_path, "rb"))}
        data = {
            "assignment_id": str(assignment.id),
            "student_id": str(current_user.id),
            "filename": safe_name,
            "filepath": dest_path
        }

        # Use the configured webhook URL only (no noisy fallbacks)
        candidates = [N8N_WEBHOOK_URL] if N8N_WEBHOOK_URL else []

        resp = None
        for url in candidates:
            try:
                logger.info(f"Attempting n8n webhook POST to: {url}")
                resp = requests.post(url, files=files, data=data, timeout=15)
                webhook_url_used = url
                webhook_status = f"sent_{resp.status_code}"
                # include status, headers and body for debugging
                webhook_response = {
                    "status_code": resp.status_code,
                    "headers": dict(resp.headers),
                    "body": resp.text,
                }
                resp.raise_for_status()
                # success
                break
            except requests.exceptions.RequestException as e:
                logger.warning(f"Webhook POST to {url} failed: {e}")
                webhook_response = {"error": str(e)}
                # try next candidate (if any)
                continue
    except Exception as e:
        logger.exception("n8n webhook call loop failed")
        webhook_status = "error"
        webhook_response = str(e)
    finally:
        try:
            files["file"][1].close()
        except Exception:
            pass

    return {
        "assignment_id": assignment.id,
        "filename": assignment.filename,
        "uploaded_at": str(assignment.uploaded_at),
        "webhook_status": webhook_status,
        "webhook_response": webhook_response,
        "webhook_url_used": webhook_url_used,
    }


@router.get("/analysis/{assignment_id}")
def get_analysis(assignment_id: int, current_user = Depends(get_current_user), db_session: Session = Depends(db.get_db)):
    """
    Returns analysis_results for a given assignment_id.
    If no analysis exists yet, return status pending.
    """
    # Optional: ensure assignment belongs to user (for now, allow owner only)
    assignment = db_session.query(models.Assignment).filter(models.Assignment.id == assignment_id).first()
    if not assignment:
        raise HTTPException(status_code=404, detail="Assignment not found")
    if assignment.student_id != current_user.id:
        # if you have instructor roles later, change this logic
        raise HTTPException(status_code=403, detail="Not allowed")

    ar = db_session.query(models.AnalysisResult).filter(models.AnalysisResult.assignment_id == assignment_id).first()
    if not ar:
        return {"status": "pending", "assignment_id": assignment_id}

    return {
        "status": "done",
        "assignment_id": assignment_id,
        "analysis": {
            "suggested_sources": ar.suggested_sources,
            "plagiarism_score": ar.plagiarism_score,
            "flagged_sections": ar.flagged_sections,
            "research_suggestions": ar.research_suggestions,
            "citation_recommendations": ar.citation_recommendations,
            "confidence_score": ar.confidence_score,
            "analyzed_at": ar.analyzed_at.isoformat() if ar.analyzed_at else None
        }
    }


@router.get("/sources")
def search_sources(q: str, limit: int = 5, db_session: Session = Depends(db.get_db)):
    """
    Simple text search for academic_sources (placeholder).
    Later: replace with RAG (pgvector similarity) using embeddings.
    """
    if not q:
        raise HTTPException(status_code=400, detail="q (query) is required")

    like = f"%{q}%"
    sql = """
        SELECT id, title, authors, publication_year, abstract, source_type
        FROM academic_sources
        WHERE title ILIKE :like OR abstract ILIKE :like
        LIMIT :limit
    """
    result = db_session.execute(sql, {"like": like, "limit": limit})
    rows = [dict(r) for r in result]
    return {"query": q, "count": len(rows), "results": rows}


class AnalysisPayload(BaseModel):
    suggested_sources: Optional[Any] = None
    plagiarism_score: Optional[float] = None
    flagged_sections: Optional[Any] = None
    research_suggestions: Optional[str] = None
    citation_recommendations: Optional[str] = None
    confidence_score: Optional[float] = None
    extracted_text: Optional[str] = None


@router.post("/analysis/{assignment_id}")
def save_analysis(assignment_id: int, payload: AnalysisPayload, db_session: Session = Depends(db.get_db)):
    """Save or update analysis results for an assignment. Intended for n8n or backend jobs to call.

    Note: this endpoint does not require user auth (adjust if you want to restrict access).
    """
    # ensure assignment exists
    assignment = db_session.query(models.Assignment).filter(models.Assignment.id == assignment_id).first()
    if not assignment:
        raise HTTPException(status_code=404, detail="Assignment not found")

    # update assignment original_text if provided
    if payload.extracted_text is not None:
        assignment.original_text = payload.extracted_text
        # optionally update word count
        try:
            assignment.word_count = len(payload.extracted_text.split())
        except Exception:
            pass
        db_session.add(assignment)

    # check for existing analysis
    ar = db_session.query(models.AnalysisResult).filter(models.AnalysisResult.assignment_id == assignment_id).first()
    if not ar:
        ar = models.AnalysisResult(
            assignment_id=assignment_id,
            suggested_sources=payload.suggested_sources,
            plagiarism_score=payload.plagiarism_score,
            flagged_sections=payload.flagged_sections,
            research_suggestions=payload.research_suggestions,
            citation_recommendations=payload.citation_recommendations,
            confidence_score=payload.confidence_score,
        )
        db_session.add(ar)
    else:
        ar.suggested_sources = payload.suggested_sources
        ar.plagiarism_score = payload.plagiarism_score
        ar.flagged_sections = payload.flagged_sections
        ar.research_suggestions = payload.research_suggestions
        ar.citation_recommendations = payload.citation_recommendations
        ar.confidence_score = payload.confidence_score
        db_session.add(ar)

    db_session.commit()
    db_session.refresh(ar)

    return {
        "assignment_id": assignment_id,
        "analysis_id": ar.id,
        "suggested_sources": ar.suggested_sources,
        "plagiarism_score": ar.plagiarism_score,
        "flagged_sections": ar.flagged_sections,
        "research_suggestions": ar.research_suggestions,
        "citation_recommendations": ar.citation_recommendations,
        "confidence_score": ar.confidence_score,
        "analyzed_at": ar.analyzed_at.isoformat() if ar.analyzed_at else None,
    }
