"""TalentAI Scout — persistent recruitment database.

Database: SQLite by default.
ORM: SQLAlchemy 2.x.

This module stores jobs, candidates, applications, interviews,
offers, joining information and recruitment activity.
"""

from __future__ import annotations

import os
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    create_engine,
    select,
)
from sqlalchemy.orm import (
    DeclarativeBase,
    Mapped,
    mapped_column,
    relationship,
    sessionmaker,
    joinedload,
    selectinload,
)


# ---------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent

DEFAULT_DATABASE_URL = (
    f"sqlite:///{(BASE_DIR / 'talentai_scout.db').as_posix()}"
)

DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    try:
        import streamlit as st
        DATABASE_URL = st.secrets.get("DATABASE_URL")
    except Exception:
        DATABASE_URL = None

DATABASE_URL = DATABASE_URL or DEFAULT_DATABASE_URL

engine_options: dict[str, Any] = {
    "pool_pre_ping": True,
}

if DATABASE_URL.startswith("sqlite"):
    engine_options["connect_args"] = {"check_same_thread": False}

engine = create_engine(DATABASE_URL, **engine_options)

SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    expire_on_commit=False,
)


def utc_now() -> datetime:
    """Return the current UTC time."""
    return datetime.now(timezone.utc)


# ---------------------------------------------------------------------
# Base model
# ---------------------------------------------------------------------

class Base(DeclarativeBase):
    pass


# ---------------------------------------------------------------------
# Recruitment status constants
# ---------------------------------------------------------------------

JOB_STATUSES = (
    "Open",
    "On Hold",
    "Closed",
    "Cancelled",
)

APPLICATION_STATUSES = (
    "Applied",
    "Screening",
    "Shortlisted",
    "Interview",
    "Selected",
    "Offer",
    "Pre-Joining",
    "Joined",
    "Rejected",
    "Withdrawn",
)


# ---------------------------------------------------------------------
# Job openings
# ---------------------------------------------------------------------

class Job(Base):
    __tablename__ = "jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    title: Mapped[str] = mapped_column(String(200), nullable=False)
    department: Mapped[str | None] = mapped_column(String(120))
    location: Mapped[str | None] = mapped_column(String(200))
    employment_type: Mapped[str | None] = mapped_column(String(80))

    salary_min: Mapped[float | None] = mapped_column(Float)
    salary_max: Mapped[float | None] = mapped_column(Float)

    description: Mapped[str] = mapped_column(Text, default="")
    required_requirements: Mapped[list] = mapped_column(
        JSON, default=list, nullable=False
    )
    preferred_requirements: Mapped[list] = mapped_column(
        JSON, default=list, nullable=False
    )

    experience_min: Mapped[float | None] = mapped_column(Float)
    experience_max: Mapped[float | None] = mapped_column(Float)

    openings: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[str] = mapped_column(
        String(40), default="Open", nullable=False
    )

    created_by: Mapped[str | None] = mapped_column(String(150))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        onupdate=utc_now,
        nullable=False,
    )

    applications: Mapped[list["Application"]] = relationship(
        back_populates="job",
        cascade="all, delete-orphan",
    )


# ---------------------------------------------------------------------
# Candidate profiles
# ---------------------------------------------------------------------

class Candidate(Base):
    __tablename__ = "candidates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    email: Mapped[str | None] = mapped_column(
        String(320), unique=True, index=True
    )
    phone: Mapped[str | None] = mapped_column(String(40))

    location: Mapped[str | None] = mapped_column(String(200))
    skills: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    experience_years: Mapped[float | None] = mapped_column(Float)

    notice_period: Mapped[str | None] = mapped_column(String(100))
    expected_ctc: Mapped[str | None] = mapped_column(String(100))

    resume_filename: Mapped[str | None] = mapped_column(String(255))
    resume_text: Mapped[str] = mapped_column(Text, default="")
    source: Mapped[str | None] = mapped_column(String(150))
    source_type: Mapped[str] = mapped_column(
        String(80), default="Uploaded resume"
    )

    profile_data: Mapped[dict] = mapped_column(
        JSON, default=dict, nullable=False
    )

    is_synthetic: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        onupdate=utc_now,
        nullable=False,
    )

    applications: Mapped[list["Application"]] = relationship(
        back_populates="candidate",
        cascade="all, delete-orphan",
    )


# ---------------------------------------------------------------------
# Applications
# ---------------------------------------------------------------------

class Application(Base):
    __tablename__ = "applications"

    __table_args__ = (
        UniqueConstraint(
            "job_id",
            "candidate_id",
            name="uq_job_candidate_application",
        ),
        Index("ix_application_job_status", "job_id", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    job_id: Mapped[int] = mapped_column(
        ForeignKey("jobs.id", ondelete="CASCADE"),
        nullable=False,
    )
    candidate_id: Mapped[int] = mapped_column(
        ForeignKey("candidates.id", ondelete="CASCADE"),
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        String(40), default="Applied", nullable=False
    )

    match_score: Mapped[float | None] = mapped_column(Float)
    score_scale: Mapped[float | None] = mapped_column(Float)
    assessment_status: Mapped[str | None] = mapped_column(String(60))
    assessment_coverage: Mapped[float | None] = mapped_column(Float)

    matched_requirements: Mapped[list] = mapped_column(
        JSON, default=list, nullable=False
    )
    partial_requirements: Mapped[list] = mapped_column(
        JSON, default=list, nullable=False
    )
    missing_requirements: Mapped[list] = mapped_column(
        JSON, default=list, nullable=False
    )
    requirement_evidence: Mapped[list] = mapped_column(
        JSON, default=list, nullable=False
    )
    score_breakdown: Mapped[dict] = mapped_column(
        JSON, default=dict, nullable=False
    )

    interest_score: Mapped[float | None] = mapped_column(Float)
    interest_assessment: Mapped[dict] = mapped_column(
        JSON, default=dict, nullable=False
    )

    recruiter_notes: Mapped[str] = mapped_column(Text, default="")
    rejection_reason: Mapped[str | None] = mapped_column(Text)

    applied_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        onupdate=utc_now,
        nullable=False,
    )
    joined_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )

    job: Mapped["Job"] = relationship(back_populates="applications")
    candidate: Mapped["Candidate"] = relationship(
        back_populates="applications"
    )
    interviews: Mapped[list["Interview"]] = relationship(
        back_populates="application",
        cascade="all, delete-orphan",
    )
    offer: Mapped["Offer | None"] = relationship(
        back_populates="application",
        cascade="all, delete-orphan",
        uselist=False,
    )


# ---------------------------------------------------------------------
# Interview rounds and feedback
# ---------------------------------------------------------------------

class Interview(Base):
    __tablename__ = "interviews"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    application_id: Mapped[int] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    round_name: Mapped[str] = mapped_column(
        String(150), nullable=False
    )
    interviewer: Mapped[str | None] = mapped_column(String(200))
    scheduled_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )

    status: Mapped[str] = mapped_column(
        String(50), default="Scheduled", nullable=False
    )
    feedback: Mapped[str] = mapped_column(Text, default="")
    rating: Mapped[float | None] = mapped_column(Float)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    application: Mapped["Application"] = relationship(
        back_populates="interviews"
    )


# ---------------------------------------------------------------------
# Offer management
# ---------------------------------------------------------------------

class Offer(Base):
    __tablename__ = "offers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    application_id: Mapped[int] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )

    offered_ctc: Mapped[float | None] = mapped_column(Float)
    offer_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )
    expected_joining_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )

    status: Mapped[str] = mapped_column(
        String(50), default="Draft", nullable=False
    )
    accepted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )

    pre_joining_documents: Mapped[list] = mapped_column(
        JSON, default=list, nullable=False
    )
    notes: Mapped[str] = mapped_column(Text, default="")

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    application: Mapped["Application"] = relationship(
        back_populates="offer"
    )


# ---------------------------------------------------------------------
# Recruitment activity history
# ---------------------------------------------------------------------

class Activity(Base):
    __tablename__ = "activities"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    job_id: Mapped[int | None] = mapped_column(
        ForeignKey("jobs.id", ondelete="SET NULL")
    )
    application_id: Mapped[int | None] = mapped_column(
        ForeignKey("applications.id", ondelete="SET NULL")
    )

    action: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="")
    performed_by: Mapped[str | None] = mapped_column(String(150))

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


# ---------------------------------------------------------------------
# Database initialization and session management
# ---------------------------------------------------------------------

def init_db() -> None:
    """Create database tables if they do not already exist."""
    Base.metadata.create_all(bind=engine)


@contextmanager
def session_scope():
    """Provide a database session with automatic commit/rollback."""
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


# ---------------------------------------------------------------------
# Activity helper
# ---------------------------------------------------------------------

def log_activity(
    action: str,
    description: str = "",
    job_id: int | None = None,
    application_id: int | None = None,
    performed_by: str | None = None,
) -> int:
    with session_scope() as session:
        record = Activity(
            action=action,
            description=description,
            job_id=job_id,
            application_id=application_id,
            performed_by=performed_by,
        )
        session.add(record)
        session.flush()
        return record.id


# ---------------------------------------------------------------------
# Job functions
# ---------------------------------------------------------------------

def create_job(
    title: str,
    department: str = "",
    location: str = "",
    employment_type: str = "",
    salary_min: float | None = None,
    salary_max: float | None = None,
    description: str = "",
    required_requirements: list | None = None,
    preferred_requirements: list | None = None,
    experience_min: float | None = None,
    experience_max: float | None = None,
    openings: int = 1,
    created_by: str = "",
) -> int:
    if not title.strip():
        raise ValueError("Job title is required.")

    if openings < 1:
        raise ValueError("At least one opening is required.")

    with session_scope() as session:
        job = Job(
            title=title.strip(),
            department=department.strip() or None,
            location=location.strip() or None,
            employment_type=employment_type.strip() or None,
            salary_min=salary_min,
            salary_max=salary_max,
            description=description,
            required_requirements=required_requirements or [],
            preferred_requirements=preferred_requirements or [],
            experience_min=experience_min,
            experience_max=experience_max,
            openings=openings,
            created_by=created_by.strip() or None,
        )
        session.add(job)
        session.flush()
        job_id = job.id

    log_activity("Job created", f"Created job: {title}")
    return job_id


def get_job(job_id: int) -> Job | None:
    with session_scope() as session:
        return session.get(Job, job_id)


def list_jobs(status: str | None = None) -> list[Job]:
    with session_scope() as session:
        statement = select(Job).order_by(Job.created_at.desc())
        if status:
            statement = statement.where(Job.status == status)
        return list(session.scalars(statement).all())


def update_job(job_id: int, **changes: Any) -> bool:
    allowed = {
        "title",
        "department",
        "location",
        "employment_type",
        "salary_min",
        "salary_max",
        "description",
        "required_requirements",
        "preferred_requirements",
        "experience_min",
        "experience_max",
        "openings",
        "status",
    }

    invalid = set(changes) - allowed
    if invalid:
        raise ValueError(f"Unsupported job fields: {sorted(invalid)}")

    with session_scope() as session:
        job = session.get(Job, job_id)
        if job is None:
            return False

        for field, value in changes.items():
            setattr(job, field, value)

    return True


# ---------------------------------------------------------------------
# Candidate functions
# ---------------------------------------------------------------------

def create_or_get_candidate(
    name: str,
    email: str | None = None,
    phone: str | None = None,
    location: str | None = None,
    skills: list | None = None,
    experience_years: float | None = None,
    notice_period: str | None = None,
    expected_ctc: str | None = None,
    resume_filename: str | None = None,
    resume_text: str = "",
    source: str | None = None,
    source_type: str = "Uploaded resume",
    profile_data: dict | None = None,
    is_synthetic: bool = False,
) -> int:
    if not name or not name.strip():
        raise ValueError("Candidate name is required.")

    normalized_email = email.strip().lower() if email else None

    with session_scope() as session:
        candidate = None

        if normalized_email:
            candidate = session.scalar(
                select(Candidate).where(
                    Candidate.email == normalized_email
                )
            )

        if candidate is None:
            candidate = Candidate(
                name=name.strip(),
                email=normalized_email,
                phone=phone,
                location=location,
                skills=skills or [],
                experience_years=experience_years,
                notice_period=notice_period,
                expected_ctc=expected_ctc,
                resume_filename=resume_filename,
                resume_text=resume_text,
                source=source,
                source_type=source_type,
                profile_data=profile_data or {},
                is_synthetic=is_synthetic,
            )
            session.add(candidate)
            session.flush()
        else:
            candidate.name = name.strip() or candidate.name
            candidate.phone = phone or candidate.phone
            candidate.location = location or candidate.location
            candidate.skills = skills or candidate.skills
            candidate.experience_years = (
                experience_years
                if experience_years is not None
                else candidate.experience_years
            )
            candidate.notice_period = notice_period or candidate.notice_period
            candidate.expected_ctc = expected_ctc or candidate.expected_ctc
            candidate.resume_filename = (
                resume_filename or candidate.resume_filename
            )
            candidate.resume_text = resume_text or candidate.resume_text
            candidate.source = source or candidate.source
            candidate.profile_data = profile_data or candidate.profile_data

        candidate_id = candidate.id

    return candidate_id


def get_candidate(candidate_id: int) -> Candidate | None:
    with session_scope() as session:
        return session.get(Candidate, candidate_id)


def list_candidates(limit: int = 500) -> list[Candidate]:
    with session_scope() as session:
        statement = (
            select(Candidate)
            .order_by(Candidate.created_at.desc())
            .limit(limit)
        )
        return list(session.scalars(statement).all())


# ---------------------------------------------------------------------
# Application functions
# ---------------------------------------------------------------------

def create_application(
    job_id: int,
    candidate_id: int,
    match_score: float | None = None,
    score_scale: float | None = None,
    assessment_status: str | None = None,
    assessment_coverage: float | None = None,
    matched_requirements: list | None = None,
    partial_requirements: list | None = None,
    missing_requirements: list | None = None,
    requirement_evidence: list | None = None,
    score_breakdown: dict | None = None,
    recruiter_notes: str = "",
) -> int:
    with session_scope() as session:
        job = session.get(Job, job_id)
        candidate = session.get(Candidate, candidate_id)

        if job is None:
            raise ValueError("Job opening not found.")
        if candidate is None:
            raise ValueError("Candidate not found.")

        existing = session.scalar(
            select(Application).where(
                Application.job_id == job_id,
                Application.candidate_id == candidate_id,
            )
        )

        if existing:
            raise ValueError(
                "This candidate is already linked to this job."
            )

        application = Application(
            job_id=job_id,
            candidate_id=candidate_id,
            match_score=match_score,
            score_scale=score_scale,
            assessment_status=assessment_status,
            assessment_coverage=assessment_coverage,
            matched_requirements=matched_requirements or [],
            partial_requirements=partial_requirements or [],
            missing_requirements=missing_requirements or [],
            requirement_evidence=requirement_evidence or [],
            score_breakdown=score_breakdown or {},
            recruiter_notes=recruiter_notes,
        )
        session.add(application)
        session.flush()
        application_id = application.id

    log_activity(
        "Candidate added",
        f"Candidate {candidate_id} added to job {job_id}.",
        job_id=job_id,
        application_id=application_id,
    )
    return application_id


def get_application(application_id: int) -> Application | None:
    """Get one application with its related records loaded."""
    with session_scope() as session:
        statement = (
            select(Application)
            .options(
                joinedload(Application.candidate),
                joinedload(Application.job),
                selectinload(Application.interviews),
                joinedload(Application.offer),
            )
            .where(Application.id == application_id)
        )
        return session.scalars(statement).unique().one_or_none()


def list_applications(
    job_id: int | None = None,
    status: str | None = None,
) -> list[Application]:
    """List applications with relationships loaded before session closes."""
    with session_scope() as session:
        statement = (
            select(Application)
            .options(
                joinedload(Application.candidate),
                joinedload(Application.job),
                selectinload(Application.interviews),
                joinedload(Application.offer),
            )
            .order_by(Application.applied_at.desc())
        )

        if job_id is not None:
            statement = statement.where(
                Application.job_id == job_id
            )

        if status:
            statement = statement.where(
                Application.status == status
            )

        return list(session.scalars(statement).unique().all())


def update_application(
    application_id: int,
    **changes: Any,
) -> bool:
    allowed = {
        "status",
        "match_score",
        "score_scale",
        "assessment_status",
        "assessment_coverage",
        "matched_requirements",
        "partial_requirements",
        "missing_requirements",
        "requirement_evidence",
        "score_breakdown",
        "interest_score",
        "interest_assessment",
        "recruiter_notes",
        "rejection_reason",
    }

    invalid = set(changes) - allowed
    if invalid:
        raise ValueError(
            f"Unsupported application fields: {sorted(invalid)}"
        )

    with session_scope() as session:
        application = session.get(Application, application_id)
        if application is None:
            return False

        old_status = application.status

        for field, value in changes.items():
            setattr(application, field, value)

        if "status" in changes and changes["status"] == "Joined":
            application.joined_at = utc_now()

        job_id = application.job_id
        new_status = application.status

    if old_status != new_status:
        log_activity(
            "Application status changed",
            f"Status changed from {old_status} to {new_status}.",
            job_id=job_id,
            application_id=application_id,
        )

    return True


# ---------------------------------------------------------------------
# Interview functions
# ---------------------------------------------------------------------

def create_interview(
    application_id: int,
    round_name: str,
    interviewer: str = "",
    scheduled_at: datetime | None = None,
) -> int:
    if not round_name.strip():
        raise ValueError("Interview round name is required.")

    with session_scope() as session:
        application = session.get(Application, application_id)
        if application is None:
            raise ValueError("Application not found.")

        interview = Interview(
            application_id=application_id,
            round_name=round_name.strip(),
            interviewer=interviewer.strip() or None,
            scheduled_at=scheduled_at,
        )
        session.add(interview)
        session.flush()
        interview_id = interview.id
        job_id = application.job_id

    log_activity(
        "Interview created",
        f"Interview round created: {round_name}",
        job_id=job_id,
        application_id=application_id,
    )
    return interview_id


def list_interviews(application_id: int) -> list[Interview]:
    with session_scope() as session:
        statement = (
            select(Interview)
            .options(joinedload(Interview.application))
            .where(Interview.application_id == application_id)
            .order_by(Interview.scheduled_at)
        )
        return list(session.scalars(statement).unique().all())


def update_interview(
    interview_id: int,
    **changes: Any,
) -> bool:
    allowed = {
        "round_name",
        "interviewer",
        "scheduled_at",
        "status",
        "feedback",
        "rating",
    }

    invalid = set(changes) - allowed
    if invalid:
        raise ValueError(
            f"Unsupported interview fields: {sorted(invalid)}"
        )

    with session_scope() as session:
        interview = session.get(Interview, interview_id)

        if interview is None:
            return False

        application_id = interview.application_id
        job_id = interview.application.job_id

        changed_fields = []

        for field, value in changes.items():
            old_value = getattr(interview, field)

            if old_value != value:
                setattr(interview, field, value)
                changed_fields.append(field)

    if changed_fields:
        log_activity(
            "Interview updated",
            f"Updated interview fields: {', '.join(changed_fields)}.",
            job_id=job_id,
            application_id=application_id,
        )

    return True


# ---------------------------------------------------------------------
# Offer functions
# ---------------------------------------------------------------------

def create_or_update_offer(
    application_id: int,
    offered_ctc: float | None = None,
    offer_date: datetime | None = None,
    expected_joining_date: datetime | None = None,
    status: str = "Draft",
    notes: str = "",
    pre_joining_documents: list | None = None,
) -> int:
    with session_scope() as session:
        application = session.get(Application, application_id)
        if application is None:
            raise ValueError("Application not found.")

        offer = session.scalar(
            select(Offer).where(
                Offer.application_id == application_id
            )
        )

        if offer is None:
            offer = Offer(application_id=application_id)
            session.add(offer)

        offer.offered_ctc = offered_ctc
        offer.offer_date = offer_date
        offer.expected_joining_date = expected_joining_date
        offer.status = status
        offer.notes = notes
        if pre_joining_documents is not None:
            offer.pre_joining_documents = pre_joining_documents

        if status.lower() == "accepted" and offer.accepted_at is None:
            offer.accepted_at = utc_now()

        session.flush()
        offer_id = offer.id
        job_id = application.job_id

    log_activity(
        "Offer updated",
        f"Offer status: {status}",
        job_id=job_id,
        application_id=application_id,
    )
    return offer_id


def get_offer(application_id: int) -> Offer | None:
    with session_scope() as session:
        statement = (
            select(Offer)
            .options(joinedload(Offer.application))
            .where(Offer.application_id == application_id)
        )
        return session.scalars(statement).unique().one_or_none()


# ---------------------------------------------------------------------
# Joining confirmation
# ---------------------------------------------------------------------

def record_joining(
    application_id: int,
    joining_date: datetime | None = None,
) -> bool:
    """Record actual joining; this is distinct from offer acceptance."""
    with session_scope() as session:
        application = session.get(Application, application_id)
        if application is None:
            return False

        application.status = "Joined"
        application.joined_at = joining_date or utc_now()
        job_id = application.job_id

    log_activity(
        "Candidate joined",
        "Actual candidate joining was recorded.",
        job_id=job_id,
        application_id=application_id,
    )
    return True


# ---------------------------------------------------------------------
# Activity history
# ---------------------------------------------------------------------

def list_activities(
    job_id: int | None = None,
    application_id: int | None = None,
    limit: int = 100,
) -> list[Activity]:
    with session_scope() as session:
        statement = select(Activity).order_by(
            Activity.created_at.desc()
        )

        if job_id is not None:
            statement = statement.where(Activity.job_id == job_id)

        if application_id is not None:
            statement = statement.where(
                Activity.application_id == application_id
            )

        statement = statement.limit(limit)
        return list(session.scalars(statement).all())


# ---------------------------------------------------------------------
# Dashboard statistics
# ---------------------------------------------------------------------

def get_dashboard_stats() -> dict[str, int]:
    with session_scope() as session:
        jobs = list(session.scalars(select(Job)).all())
        applications = list(
            session.scalars(select(Application)).all()
        )

        return {
            "total_jobs": len(jobs),
            "open_jobs": sum(
                1 for job in jobs if job.status == "Open"
            ),
            "total_candidates": len(
                session.scalars(select(Candidate)).all()
            ),
            "total_applications": len(applications),
            "shortlisted": sum(
                1 for app in applications
                if app.status == "Shortlisted"
            ),
            "interview": sum(
                1 for app in applications
                if app.status == "Interview"
            ),
            "selected": sum(
                1 for app in applications
                if app.status == "Selected"
            ),
            "offers": sum(
                1 for app in applications
                if app.status == "Offer"
            ),
            "pre_joining": sum(
                1 for app in applications
                if app.status == "Pre-Joining"
            ),
            "joined": sum(
                1 for app in applications
                if app.status == "Joined"
            ),
        }


# ---------------------------------------------------------------------
# Initialize database tables
# ---------------------------------------------------------------------

init_db()
