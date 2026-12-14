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
