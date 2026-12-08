from __future__ import annotations

import csv
import io
import json
import os
import uuid
from pathlib import Path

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

st.markdown("""
<style>
.stButton > button[kind="primary"] { background:linear-gradient(135deg,#6366f1,#4f46e5); color:white; border:0; border-radius:10px; }
textarea { border:1px solid #94a3b8 !important; }
[data-testid="stMetric"] { background:rgba(99,102,241,.08); padding:12px; border-radius:10px; }
</style>
""", unsafe_allow_html=True)

DEFAULT_STATE = {
    "results": None, "jd_cache": "", "req_skills": None, "req_exp": None,
    "req_role": None, "chat_step": {}, "chat_history": {},
    "interest_scores": {}, "active_chat": None, "eval_result": None,
    "eval_interest": None,
}
for key, default in DEFAULT_STATE.items():
    if key not in st.session_state:
        st.session_state[key] = default.copy() if isinstance(default, (dict, list)) else default


def read_file(upload) -> str:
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
            return "\n".join(p.text for p in document.paragraphs).strip()
        if suffix == ".txt":
            return upload.getvalue().decode("utf-8", errors="replace").strip()
    except Exception:
        return ""
    return ""


def load_sample_candidates():
    path = Path("candidates.json")
    if not path.exists():
        raise FileNotFoundError("candidates.json was not found. Upload candidate resumes instead.")
    with path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, list):
        raise ValueError("candidates.json must contain a JSON list of candidate objects.")
    valid = [item for item in data if isinstance(item, dict)]
    if not valid:
        raise ValueError("candidates.json contains no valid candidate objects.")
    return valid


def csv_bytes(rows):
    output = io.StringIO()
    fields = ["rank", "name", "match_score", "interest_score", "interest_status", "final_score",
              "experience", "location", "notice_period", "expected_ctc", "matched", "missing", "note"]
    writer = csv.DictWriter(output, fieldnames=fields, extrasaction="ignore")
    writer.writeheader()
    for rank, row in enumerate(rows, 1):
        item = dict(row)
        item["rank"] = rank
        item["matched"] = ", ".join(row.get("matched", []))
        item["missing"] = ", ".join(row.get("missing", []))
        writer.writerow(item)
    return output.getvalue().encode("utf-8-sig")


st.title("🤖 TalentAI Scout")
st.caption("AI-assisted candidate matching and recruiter workflow")
st.markdown("Job description → requirement extraction → resume matching → candidate engagement → shortlist")

# A missing key is allowed: brain.py falls back to local extraction and scoring.
