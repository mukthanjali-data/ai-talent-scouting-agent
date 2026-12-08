from __future__ import annotations

import csv
import hashlib
import io
import json
from pathlib import Path
from typing import Any

import docx
import streamlit as st
from pypdf import PdfReader

from brain import (
    ai_assess_interest,
    analyze,
    analyze_candidate,
    extract_candidate_profile,
    extract_requirements,
    interest_score,
)

st.set_page_config(page_title="TalentAI Scout", layout="wide", page_icon="🤖")

st.markdown(
    """
    <style>
    .stButton > button[kind="primary"] {
        background: linear-gradient(135deg, #6366f1, #4f46e5);
        color: white; border: 0; border-radius: 10px;
    }
    [data-testid="stMetric"] {
        background: rgba(99,102,241,.08); padding: 12px; border-radius: 10px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

QUESTIONS = [
    "Are you currently open to exploring this opportunity?",
    "Would you be comfortable working from the location mentioned for this role?",
    "Does the role and its responsibilities match what you are looking for?",
    "What is your current notice period or earliest possible joining date?",
    "Is there anything about this opportunity that particularly interests you?",
]

DEFAULT_STATE = {
    "results": [],
    "jd_cache": "",
    "req_skills": [],
    "req_exp": (0, 0),
    "req_role": "Unknown Role",
    "chat_step": {},
    "chat_history": {},
    "interest_scores": {},
    "active_chat": None,
    "eval_result": None,
    "eval_interest": None,
}
for key, default in DEFAULT_STATE.items():
    if key not in st.session_state:
        st.session_state[key] = default.copy() if isinstance(default, (dict, list)) else default


def read_file(upload: Any) -> str:
    """Read supported resume/JD files. Return empty text if extraction fails."""
    if upload is None:
        return ""
    suffix = Path(upload.name).suffix.lower()
    try:
        upload.seek(0)
        if suffix == ".pdf":
            reader = PdfReader(upload)
            return "\n".join(page.extract_text() or "" for page in reader.pages).strip()
        if suffix == ".docx":
            document = docx.Document(upload)
            paragraphs = [p.text for p in document.paragraphs if p.text.strip()]
            return "\n".join(paragraphs).strip()
        if suffix == ".txt":
            return upload.getvalue().decode("utf-8", errors="replace").strip()
    except Exception:
        return ""
    return ""


def load_sample_candidates() -> list[dict[str, Any]]:
    path = Path(__file__).with_name("candidates.json")
    if not path.exists():
        raise FileNotFoundError("candidates.json was not found. Upload candidate resumes instead.")
    with path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, list):
        raise ValueError("candidates.json must contain a JSON list of candidate objects.")

    valid = []
