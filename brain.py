"""TalentAI Scout matching engine.

Ranking is based exclusively on job-match score. Candidate interest is a
separate, response-based assessment and is never used by the ranking engine.
"""

from __future__ import annotations

import json
import os
import re
from typing import Any

from dotenv import load_dotenv

load_dotenv()

try:
    from google import genai
except ImportError:  # deterministic operation remains available without Gemini
    genai = None

API_KEY = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
MODEL_NAME = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
client = None
if genai is not None and API_KEY:
    try:
        client = genai.Client(api_key=API_KEY)
    except Exception:
        client = None


# Extend this vocabulary as the product is tested against more industries.
SKILL_CATALOG = [
    "natural language processing", "stakeholder management", "talent acquisition",
    "problem solving", "rest api development", "data visualization",
    "digital marketing", "machine learning", "deep learning", "data analytics",
    "data analysis", "project management", "business analysis", "client handling",
    "customer service", "lead generation", "target achievement", "communication",
    "negotiation", "recruitment", "salesforce", "power bi", "tableau", "excel",
    "python", "sql", "java", "javascript", "typescript", "react", "node.js",
    "django", "flask", "fastapi", "rest api", "rest apis", "api development",
    "git", "github", "docker", "kubernetes", "aws", "azure", "gcp", "mongodb",
    "postgresql", "mysql", "sqlite", "c++", "c#", ".net", "nlp", "tensorflow",
    "pytorch", "scikit-learn", "statistics", "data science", "data engineering",
    "etl", "linux", "agile", "scrum", "jira", "html", "css", "bootstrap",
    "communication skills", "leadership", "crm", "seo", "content marketing",
    "account management", "financial analysis", "accounting", "auditing", "taxation",
    "inventory management", "supply chain", "operations", "quality assurance",
    "analytics", "campaign management", "data entry", "documentation", "field sales",
    "hr", "interviewing", "marketing", "process management", "reporting",
    "sales", "screening", "social media",
    "manual testing", "automation testing", "selenium", "api testing",
]


def gemini_available() -> bool:
    """Whether a Gemini client was initialized (not a live health check)."""
    return client is not None


def _generate(prompt: str) -> str:
    if client is None:
        raise RuntimeError("Gemini is not configured; deterministic fallback was used.")
    response = client.models.generate_content(model=MODEL_NAME, contents=prompt)
    text = getattr(response, "text", None)
    if not text or not str(text).strip():
        raise RuntimeError("Gemini returned an empty response.")
    return str(text).strip()


def _parse_json(raw: str) -> dict:
    cleaned = re.sub(r"```(?:json)?", "", str(raw), flags=re.I).replace("```", "").strip()
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start < 0 or end < start:
        raise ValueError("Gemini response did not contain a JSON object.")
    parsed = json.loads(cleaned[start:end + 1])
    if not isinstance(parsed, dict):
        raise ValueError("Gemini response JSON must be an object.")
    return parsed


def _preserve_lines(value: Any) -> str:
    value = str(value or "").replace("\r\n", "\n").replace("\r", "\n")
    return "\n".join(re.sub(r"[\t ]+", " ", line).strip() for line in value.splitlines()).strip()


def _clean_text(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()


def _clean_list(items: Any) -> list[str]:
    if not isinstance(items, list):
        return []
    result, seen = [], set()
    for item in items:
