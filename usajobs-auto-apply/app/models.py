import enum
from datetime import datetime

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from app.database import Base


class ApplicationStatus(str, enum.Enum):
    matched = "matched"              # scored above threshold, not yet reviewed
    queued = "queued"                # user (or auto-queue) wants to apply
    documents_ready = "documents_ready"  # tailored resume/cover letter generated
    applied = "applied"              # user manually submitted on USAJOBS/agency site
    interview = "interview"
    offer = "offer"
    rejected = "rejected"
    withdrawn = "withdrawn"


class Profile(Base):
    __tablename__ = "profiles"

    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)
    email = Column(String, nullable=False)

    keywords = Column(Text, default="")           # comma-separated search terms
    skills = Column(Text, default="")              # comma-separated skills
    locations = Column(Text, default="")            # comma-separated USAJOBS location names
    series_codes = Column(Text, default="")         # comma-separated occupational series, e.g. 2210,1550
    min_grade = Column(Integer, nullable=True)       # GS grade low
    max_grade = Column(Integer, nullable=True)       # GS grade high
    remote_ok = Column(Boolean, default=False)
    veteran_preference = Column(Boolean, default=False)
    security_clearance = Column(String, default="")
    resume_text = Column(Text, default="")           # master resume, plain text

    auto_queue_threshold = Column(Float, default=70.0)  # score (0-100) to auto-queue
    auto_generate_documents = Column(Boolean, default=True)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    last_search_at = Column(DateTime, nullable=True)

    applications = relationship("Application", back_populates="profile", cascade="all, delete-orphan")

    def keyword_list(self) -> list[str]:
        return [k.strip() for k in self.keywords.split(",") if k.strip()]

    def skill_list(self) -> list[str]:
        return [s.strip() for s in self.skills.split(",") if s.strip()]

    def location_list(self) -> list[str]:
        return [loc.strip() for loc in self.locations.split(",") if loc.strip()]

    def series_list(self) -> list[str]:
        return [s.strip() for s in self.series_codes.split(",") if s.strip()]


class Job(Base):
    __tablename__ = "jobs"
    __table_args__ = (UniqueConstraint("usajobs_id", name="uq_job_usajobs_id"),)

    id = Column(Integer, primary_key=True)
    usajobs_id = Column(String, nullable=False, index=True)  # PositionID / MatchedObjectId
    title = Column(String, nullable=False)
    agency = Column(String, default="")
    department = Column(String, default="")
    locations = Column(Text, default="")          # comma-separated display locations
    salary_min = Column(Float, nullable=True)
    salary_max = Column(Float, nullable=True)
    pay_interval = Column(String, default="")
    grade_low = Column(String, default="")
    grade_high = Column(String, default="")
    series = Column(String, default="")
    open_date = Column(String, default="")
    close_date = Column(String, default="")
    summary = Column(Text, default="")
    qualifications_summary = Column(Text, default="")
    apply_url = Column(String, default="")
    position_url = Column(String, default="")
    raw_json = Column(Text, default="")
    fetched_at = Column(DateTime, default=datetime.utcnow)

    applications = relationship("Application", back_populates="job", cascade="all, delete-orphan")


class Application(Base):
    __tablename__ = "applications"
    __table_args__ = (UniqueConstraint("profile_id", "job_id", name="uq_application_profile_job"),)

    id = Column(Integer, primary_key=True)
    profile_id = Column(Integer, ForeignKey("profiles.id"), nullable=False)
    job_id = Column(Integer, ForeignKey("jobs.id"), nullable=False)

    match_score = Column(Float, default=0.0)
    match_reasons = Column(Text, default="")  # human-readable explanation of the score
    status = Column(Enum(ApplicationStatus), default=ApplicationStatus.matched)

    generated_resume_summary = Column(Text, default="")
    generated_cover_letter = Column(Text, default="")

    notes = Column(Text, default="")
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    applied_at = Column(DateTime, nullable=True)

    profile = relationship("Profile", back_populates="applications")
    job = relationship("Job", back_populates="applications")
