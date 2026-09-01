"""Background job that periodically re-runs USAJOBS searches for every
saved profile, so new postings get scored and queued without the user
having to click "search now" themselves.
"""
from __future__ import annotations

import logging

from apscheduler.schedulers.background import BackgroundScheduler

from app.config import settings
from app.database import SessionLocal
from app.models import Profile
from app.search_service import run_search_for_profile
from app.usajobs_client import USAJobsAPIError, USAJobsNotConfiguredError

logger = logging.getLogger("usajobs_auto_apply.scheduler")

scheduler = BackgroundScheduler()


def run_all_profiles() -> None:
    db = SessionLocal()
    try:
        profiles = db.query(Profile).all()
        for profile in profiles:
            try:
                applications = run_search_for_profile(db, profile)
                logger.info(
                    "Profile %s (%s): refreshed %d matches",
                    profile.id,
                    profile.name,
                    len(applications),
                )
            except USAJobsNotConfiguredError:
                logger.warning("USAJOBS API credentials not configured; skipping scheduled search.")
                break
            except USAJobsAPIError as exc:
                logger.error("Scheduled search failed for profile %s: %s", profile.id, exc)
    finally:
        db.close()


def start_scheduler() -> None:
    if scheduler.running:
        return
    scheduler.add_job(
        run_all_profiles,
        "interval",
        hours=settings.search_interval_hours,
        id="refresh_all_profiles",
        replace_existing=True,
    )
    scheduler.start()


def stop_scheduler() -> None:
    if scheduler.running:
        scheduler.shutdown(wait=False)
