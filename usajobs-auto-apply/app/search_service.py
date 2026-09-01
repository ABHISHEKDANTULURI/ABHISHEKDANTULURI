"""Shared logic: run a USAJOBS search for a profile, cache results, score
them, and auto-queue/auto-generate documents for strong matches.

Used by both the on-demand "search now" API endpoint and the background
scheduler so the two paths can never drift apart.
"""
from __future__ import annotations

import json
from datetime import datetime

from sqlalchemy.orm import Session

from app.documents import generate_documents
from app.matching import score_job
from app.models import Application, ApplicationStatus, Job, Profile
from app.usajobs_client import JobListing, USAJobsClient


def _upsert_job(db: Session, listing: JobListing) -> Job:
    job = db.query(Job).filter(Job.usajobs_id == listing.usajobs_id).one_or_none()
    if job is None:
        job = Job(usajobs_id=listing.usajobs_id)
        db.add(job)

    job.title = listing.title
    job.agency = listing.agency
    job.department = listing.department
    job.locations = ", ".join(listing.locations)
    job.salary_min = listing.salary_min
    job.salary_max = listing.salary_max
    job.pay_interval = listing.pay_interval
    job.grade_low = listing.grade_low
    job.grade_high = listing.grade_high
    job.series = listing.series
    job.open_date = listing.open_date
    job.close_date = listing.close_date
    job.summary = listing.summary
    job.qualifications_summary = listing.qualifications_summary
    job.apply_url = listing.apply_url
    job.position_url = listing.position_url
    job.raw_json = json.dumps(listing.raw)[:20000]
    job.fetched_at = datetime.utcnow()
    db.flush()
    return job


def run_search_for_profile(
    db: Session, profile: Profile, client: USAJobsClient | None = None
) -> list[Application]:
    """Searches USAJOBS using the profile's saved preferences, caches
    results, scores each against the profile, and creates/updates
    Application rows. Jobs scoring at or above the profile's
    auto_queue_threshold are auto-queued (and get draft documents
    generated if auto_generate_documents is set). Nothing is ever
    submitted anywhere -- this only prepares and tracks.
    """
    client = client or USAJobsClient()
    keywords = profile.keyword_list()
    locations = profile.location_list()
    series_list = profile.series_list()

    keyword_query = " ".join(keywords) if keywords else ""
    location_query = locations[0] if locations else ""
    series_query = series_list[0] if series_list else None

    listings = client.search(
        keyword=keyword_query,
        location_name=location_query,
        series=series_query,
        pay_grade_low=profile.min_grade,
        pay_grade_high=profile.max_grade,
        remote=profile.remote_ok,
    )

    touched: list[Application] = []
    for listing in listings:
        job = _upsert_job(db, listing)

        application = (
            db.query(Application)
            .filter(Application.profile_id == profile.id, Application.job_id == job.id)
            .one_or_none()
        )
        score, reasons = score_job(profile, job)

        if application is None:
            application = Application(
                profile_id=profile.id,
                job_id=job.id,
                match_score=score,
                match_reasons=reasons,
                status=ApplicationStatus.matched,
            )
            db.add(application)
        else:
            application.match_score = score
            application.match_reasons = reasons

        if score >= profile.auto_queue_threshold and application.status == ApplicationStatus.matched:
            application.status = ApplicationStatus.queued
            if profile.auto_generate_documents:
                summary, cover_letter = generate_documents(profile, job)
                application.generated_resume_summary = summary
                application.generated_cover_letter = cover_letter
                application.status = ApplicationStatus.documents_ready

        db.flush()
        touched.append(application)

    profile.last_search_at = datetime.utcnow()
    db.commit()
    return touched
