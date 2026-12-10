"""TalentAI Scout — evidence-led recruitment intelligence engine.

This module extracts job requirements and candidate evidence, calculates a
transparent match score, and optionally assesses candidate interest with
Gemini. Automated results are decision-support only; recruiters must verify
important details against the original resume.
"""

from __future__ import annotations

import json
import os
import re
from datetime import date
from typing import Any

try:
    import google.generativeai as genai
except Exception:
    genai = None


MODEL_NAME = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")

KNOWN_SKILLS = [
    "Python", "Java", "JavaScript", "TypeScript", "C", "C++", "C#",
    "SQL", "HTML", "CSS", "React", "Angular", "Vue", "Node.js",
    "Django", "Flask", "FastAPI", "REST API", "GraphQL", "Spring Boot",
    ".NET", "Machine Learning", "Deep Learning", "Generative AI", "LLM",
    "NLP", "Data Analysis", "Data Analytics", "Data Visualization",
    "Power BI", "Tableau", "Excel", "Statistics", "Pandas", "NumPy",
    "scikit-learn", "TensorFlow", "PyTorch", "AWS", "Azure",
    "Google Cloud", "GCP", "Docker", "Kubernetes", "Git", "Linux",
    "CI/CD", "Agile", "Project Management", "Communication",
    "Problem Solving", "Sales", "Marketing", "Recruitment",
    "Talent Acquisition", "Financial Analysis", "Accounting",
    "Customer Support", "Cybersecurity", "Networking",
    "Data Structures", "Algorithms", "MongoDB", "PostgreSQL",
    "MySQL", "SQLite", "Spark", "Hadoop", "ETL", "Data Engineering",
    "Reporting", "PowerPoint", "Word", "Leadership",
]

ALIASES = {
    "js": "JavaScript",
    "ts": "TypeScript",
    "py": "Python",
    "postgres": "PostgreSQL",
    "powerbi": "Power BI",
    "ml": "Machine Learning",
    "ai": "Artificial Intelligence",
    "restful api": "REST API",
    "rest apis": "REST API",
    "scikit learn": "scikit-learn",
    "sklearn": "scikit-learn",
    "gcp": "Google Cloud",
}

INTEREST_QUESTIONS = [
    "Are you currently open to exploring this opportunity?",
    "Would you be willing to relocate or commute if the role requires it?",
    "What is your current CTC and expected package?",
    "What is your notice period or earliest possible joining date?",
    "What interests you most about this role?",
]


# ---------------------------------------------------------------------------
# General text and skill helpers
# ---------------------------------------------------------------------------

_ZERO_WIDTH_RE = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2060\ufeff]")


def _text(value: Any) -> str:
    """Convert input to clean text while preserving line breaks."""
    return (
        str(value or "")
        .replace("\r\n", "\n")
        .replace("\r", "\n")
        .replace("\xa0", " ")
    )


def _preserve_lines(value: Any) -> str:
    source = _ZERO_WIDTH_RE.sub("", _text(value))
    lines = [
        re.sub(r"[\t ]+", " ", line).strip()
        for line in source.split("\n")
    ]
    return "\n".join(line for line in lines if line)


def _norm(value: Any) -> str:
    value = _ZERO_WIDTH_RE.sub("", _text(value)).lower().strip()
    value = re.sub(r"[^a-z0-9+#.]+", " ", value)
    return re.sub(r"\s+", " ", value).strip()
