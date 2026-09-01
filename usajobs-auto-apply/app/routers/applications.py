from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.documents import generate_documents
from app.models import Application, ApplicationStatus, Profile
from app.schemas import ApplicationOut, ApplicationStatusUpdate
from app.search_service import run_search_for_profile
from app.usajobs_client import USAJobsAPIError, USAJobsNotConfiguredError

router = APIRouter(tags=["applications"])


@router.post("/api/profiles/{profile_id}/search", response_model=list[ApplicationOut])
def search_now(profile_id: int, db: Session = Depends(get_db)):
    """Runs a live USAJOBS search for this profile right now, caches
    results, scores them, and auto-queues/generates documents for strong
    matches per the profile's settings."""
    profile = db.get(Profile, profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
    try:
        return run_search_for_profile(db, profile)
    except USAJobsNotConfiguredError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except USAJobsAPIError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.get("/api/profiles/{profile_id}/applications", response_model=list[ApplicationOut])
def list_applications(
    profile_id: int, status: ApplicationStatus | None = None, db: Session = Depends(get_db)
):
    query = db.query(Application).filter(Application.profile_id == profile_id)
    if status is not None:
        query = query.filter(Application.status == status)
    return query.order_by(Application.match_score.desc()).all()


@router.post("/api/applications/{application_id}/generate-documents", response_model=ApplicationOut)
def generate_application_documents(application_id: int, db: Session = Depends(get_db)):
    application = db.get(Application, application_id)
    if not application:
        raise HTTPException(status_code=404, detail="Application not found")
    summary, cover_letter = generate_documents(application.profile, application.job)
    application.generated_resume_summary = summary
    application.generated_cover_letter = cover_letter
    if application.status == ApplicationStatus.matched:
        application.status = ApplicationStatus.documents_ready
    db.commit()
    db.refresh(application)
    return application


@router.patch("/api/applications/{application_id}", response_model=ApplicationOut)
def update_application_status(
    application_id: int, payload: ApplicationStatusUpdate, db: Session = Depends(get_db)
):
    application = db.get(Application, application_id)
    if not application:
        raise HTTPException(status_code=404, detail="Application not found")
    application.status = payload.status
    if payload.notes is not None:
        application.notes = payload.notes
    if payload.status == ApplicationStatus.applied and application.applied_at is None:
        application.applied_at = datetime.utcnow()
    db.commit()
    db.refresh(application)
    return application
