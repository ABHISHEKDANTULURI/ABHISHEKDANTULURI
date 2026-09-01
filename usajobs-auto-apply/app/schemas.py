from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models import ApplicationStatus


class ProfileIn(BaseModel):
    name: str
    email: str
    keywords: str = ""
    skills: str = ""
    locations: str = ""
    series_codes: str = ""
    min_grade: int | None = None
    max_grade: int | None = None
    remote_ok: bool = False
    veteran_preference: bool = False
    security_clearance: str = ""
    resume_text: str = ""
    auto_queue_threshold: float = 70.0
    auto_generate_documents: bool = True


class ProfileOut(ProfileIn):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    updated_at: datetime
    last_search_at: datetime | None = None


class JobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    usajobs_id: str
    title: str
    agency: str
    department: str
    locations: str
    salary_min: float | None
    salary_max: float | None
    pay_interval: str
    grade_low: str
    grade_high: str
    series: str
    open_date: str
    close_date: str
    summary: str
    qualifications_summary: str
    apply_url: str
    position_url: str
    fetched_at: datetime


class ApplicationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    profile_id: int
    job_id: int
    match_score: float
    match_reasons: str
    status: ApplicationStatus
    generated_resume_summary: str
    generated_cover_letter: str
    notes: str
    created_at: datetime
    updated_at: datetime
    applied_at: datetime | None
    job: JobOut


class ApplicationStatusUpdate(BaseModel):
    status: ApplicationStatus
    notes: str | None = None


class SearchRequest(BaseModel):
    keyword: str = ""
    location_name: str = ""
    series: str | None = None
    pay_grade_low: int | None = None
    pay_grade_high: int | None = None
    remote: bool | None = None
    results_per_page: int = 25
