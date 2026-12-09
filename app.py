"""TalentAI Scout Streamlit application."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import os
from typing import Any

import streamlit as st
from docx import Document
from pypdf import PdfReader

from brain import (
    INTEREST_QUESTIONS,
    ai_assess_interest,
    analyze,
    analyze_candidate,
    extract_candidate_profile,
    extract_requirement_details,
    gemini_available,
)


st.set_page_config(page_title="TalentAI Scout", page_icon="🤖", layout="wide")
st.markdown(
    """
    <style>
    .stApp {background-color:#0f172a;}
    section[data-testid="stSidebar"] {background-color:#1e293b;}
    div[data-testid="stMetric"] {background-color:#1e293b;padding:12px;border-radius:10px;}
    button[kind="primary"] {background:#4f46e5 !important;color:white !important;}
    </style>
    """,
    unsafe_allow_html=True,
)


DEFAULTS = {
    "results": [], "jd_cache": "", "jd_details": {},
    "chat_step": {}, "chat_history": {}, "interest_scores": {},
    "active_chat": None, "eval_result": None, "eval_interest": None,
}
for key, default in DEFAULTS.items():
    if key not in st.session_state:
        st.session_state[key] = default


# ------------------------------- Helpers ----------------------------------
def display_value(value: Any) -> str:
    return "Not provided" if value is None or value == "" else str(value)


def display_experience(value: Any) -> str:
    if value is None:
        return "Not provided"
    try:
        return f"{float(value):g} years"
    except (TypeError, ValueError):
        return str(value)


def format_experience_range(exp_range) -> str:
    minimum, maximum = exp_range
    if minimum is None and maximum is None:
        return "Not specified"
    if minimum is None:
        return f"Up to {maximum:g} years"
    if maximum is None:
        return f"{minimum:g}+ years"
    return f"{minimum:g} years" if minimum == maximum else f"{minimum:g}–{maximum:g} years"


def read_file(uploaded_file):
    """Extract text from supported files; report empty/scanned PDFs clearly."""
    if uploaded_file is None:
        return ""
    extension = os.path.splitext(uploaded_file.name)[1].lower()
    try:
        uploaded_file.seek(0)
        if extension == ".pdf":
            reader = PdfReader(uploaded_file)
            if reader.is_encrypted:
                raise ValueError("PDF is password-protected. Upload an unlocked PDF.")
            pages = [(page.extract_text() or "") for page in reader.pages]
            text = "\n".join(pages).strip()
            if not text:
                st.warning(f"{uploaded_file.name} appears to be scanned/image-only. OCR is not currently built in; upload a text-based PDF or DOCX/TXT file.")
            return text
        if extension == ".docx":
            doc = Document(uploaded_file)
            parts = [p.text for p in doc.paragraphs if p.text.strip()]
            for table in doc.tables:
                for row in table.rows:
