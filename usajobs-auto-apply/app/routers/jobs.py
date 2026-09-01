from dataclasses import asdict

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import JobOut, SearchRequest
from app.usajobs_client import USAJobsAPIError, USAJobsClient, USAJobsNotConfiguredError

router = APIRouter(prefix="/api/jobs", tags=["jobs"])


@router.post("/search")
def search_jobs_live(payload: SearchRequest):
    """Ad-hoc live search against USAJOBS -- does not touch the database.
    Use POST /api/profiles/{id}/search to search + cache + score for a
    saved profile.
    """
    client = USAJobsClient()
    try:
        listings = client.search(**payload.model_dump())
    except USAJobsNotConfiguredError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except USAJobsAPIError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    results = []
    for listing in listings:
        item = asdict(listing)
        item.pop("raw", None)
        results.append(item)
    return results


@router.get("", response_model=list[JobOut])
def list_cached_jobs(db: Session = Depends(get_db)):
    from app.models import Job

    return db.query(Job).order_by(Job.fetched_at.desc()).limit(200).all()
