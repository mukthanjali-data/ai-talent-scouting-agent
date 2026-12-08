"""TalentAI Scout analysis engine.

Gemini is optional. When no API key is configured, or a Gemini request fails,
the module uses deterministic local extraction and scoring.

Scoring is normalized to 0-100: skills contribute 70 points and experience
contributes 20 points; the combined 90-point raw score is scaled to 100.
"""
from __future__ import annotations

import json
import os
import re
from typing import Any

try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

# Override this in the environment or Streamlit secrets if Google changes models.
MODEL_NAME = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")


def _get_api_key() -> str | None:
    """Read the API key from environment variables or Streamlit secrets."""
    key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if not key:
        try:
            import streamlit as st
            key = st.secrets.get("GEMINI_API_KEY") or st.secrets.get("GOOGLE_API_KEY")
        except Exception:
            key = None
    return key.strip() if isinstance(key, str) and key.strip() else None


def _generate(prompt: str) -> str | None:
    """Call Gemini safely; never expose prompts, resumes, or credentials in logs."""
    api_key = _get_api_key()
    if not api_key:
        return None
    try:
        from google import genai
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(model=MODEL_NAME, contents=prompt)
        result = getattr(response, "text", None)
        return result.strip() if isinstance(result, str) and result.strip() else None
    except Exception:
        return None


def _parse_json(raw: str | None) -> dict[str, Any] | None:
    if not raw or not isinstance(raw, str):
        return None
    cleaned = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", raw.strip(), flags=re.I)
    try:
        data = json.loads(cleaned)
        return data if isinstance(data, dict) else None
    except json.JSONDecodeError:
        # Some model responses add a short sentence around the JSON object.
        match = re.search(r"\{.*\}", cleaned, flags=re.S)
        if match:
            try:
                data = json.loads(match.group(0))
                return data if isinstance(data, dict) else None
            except json.JSONDecodeError:
                return None
    return None


_SKILL_ALIASES = {
    "powerbi": "power bi", "ms excel": "excel", "microsoft excel": "excel",
    "py": "python", "js": "javascript", "nodejs": "node.js",
    "postgres": "postgresql", "postgre sql": "postgresql", "ml": "machine learning",
    "dl": "deep learning", "natural language processing": "nlp",
    "customer relationship management": "crm", "social-media marketing": "social media",
}

_KNOWN_SKILLS = [
    "python", "sql", "excel", "power bi", "tableau", "machine learning",
    "deep learning", "nlp", "java", "javascript", "react", "node.js", "aws",
    "docker", "kubernetes", "mongodb", "postgresql", "data analysis",
    "communication", "leadership", "project management", "sales", "crm",
    "lead generation", "negotiation", "field sales", "target achievement",
    "client handling", "digital marketing", "seo", "social media", "hr",
    "recruitment", "talent acquisition", "screening", "interviewing",
    "accounting", "financial analysis", "customer service", "marketing",
    "strategic planning", "reporting", "data visualization", "business analysis",
    "stakeholder management", "documentation", "campaign management",
    "analytics", "statistics", "data entry", "operations", "process management",
]


def _norm(value: Any) -> str:
    text = re.sub(r"\s+", " ", str(value or "").strip().lower())
