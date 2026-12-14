"""TalentAI Scout — premium recruiter workspace and recruitment management."""

from __future__ import annotations

import csv
import io
import json
import os
from datetime import datetime, time
from typing import Any

import streamlit as st
from docx import Document
from pypdf import PdfReader

import database as db
from brain import (
    analyze_candidate,
    extract_candidate_profile,
    extract_requirement_details,
)


# =====================================================================
# PAGE CONFIGURATION
# =====================================================================

st.set_page_config(
    page_title="TalentAI Scout | Recruitment Workspace",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded",
)


# =====================================================================
# PREMIUM DESIGN SYSTEM
# =====================================================================

st.markdown(
    """
    <style>
    :root {
        --bg: #080D19;
        --surface: #101A2C;
        --surface-2: #142239;
        --surface-3: #192B45;
        --border: rgba(148, 163, 184, 0.15);
        --text: #F1F5FC;
        --muted: #9AAAC0;
        --blue: #548BFF;
        --blue-light: #83ADFF;
        --violet: #9275F5;
        --cyan: #48C8E8;
        --green: #42D6A4;
        --orange: #F5B75C;
        --red: #F47786;
    }

    /* -------------------------------------------------------------
       GLOBAL
    ------------------------------------------------------------- */

    html, body, [data-testid="stAppViewContainer"] {
        background: var(--bg);
    }

    .stApp {
        background:
            radial-gradient(
                circle at 10% 0%,
                rgba(65, 111, 225, 0.15),
                transparent 30%
            ),
            radial-gradient(
                circle at 90% 10%,
                rgba(132, 91, 225, 0.10),
                transparent 28%
            ),
            linear-gradient(145deg, #080D19 0%, #0B1424 55%, #080D19 100%);
        color: var(--text);
    }

    .block-container {
        max-width: 1500px;
        padding-top: 1.8rem;
        padding-bottom: 3rem;
    }

    [data-testid="stHeader"] {
        background: rgba(8, 13, 25, 0.65);
    }

    h1, h2, h3, h4 {
        color: var(--text) !important;
        font-weight: 750 !important;
        letter-spacing: -0.65px !important;
    }

    h1 {
        font-size: 2.25rem !important;
        letter-spacing: -1.3px !important;
    }

    h2 {
        font-size: 1.55rem !important;
    }

    h3 {
        font-size: 1.2rem !important;
    }

    p, label, li {
        color: #DCE5F2;
    }

    [data-testid="stCaptionContainer"] {
        color: var(--muted) !important;
    }

    a {
        color: var(--blue-light) !important;
    }

    /* -------------------------------------------------------------
       SIDEBAR
    ------------------------------------------------------------- */

    section[data-testid="stSidebar"] {
        background: linear-gradient(
            180deg,
            #111D32 0%,
            #0C1526 55%,
            #0A1220 100%
        );
        border-right: 1px solid var(--border);
    }

    section[data-testid="stSidebar"] > div {
        padding-top: 1.5rem;
    }

    section[data-testid="stSidebar"] h1 {
        font-size: 1.45rem !important;
        letter-spacing: -0.8px !important;
    }

    section[data-testid="stSidebar"] [data-testid="stRadio"] > div {
        gap: 7px;
    }

    section[data-testid="stSidebar"] [data-testid="stRadio"] label {
        padding: 9px 11px;
        border-radius: 10px;
        transition: background 0.18s ease;
    }

    section[data-testid="stSidebar"] [data-testid="stRadio"] label:hover {
        background: rgba(84, 139, 255, 0.13);
    }

    section[data-testid="stSidebar"] [data-testid="stRadio"] p {
        font-weight: 550;
        font-size: 0.91rem;
    }

    /* -------------------------------------------------------------
       METRIC CARDS
    ------------------------------------------------------------- */

    div[data-testid="stMetric"] {
        background: linear-gradient(
            145deg,
            rgba(25, 43, 68, 0.96),
            rgba(15, 27, 45, 0.98)
        );
        border: 1px solid rgba(133, 164, 211, 0.17);
        border-radius: 15px;
        padding: 17px 18px;
        min-height: 112px;
        box-shadow: 0 8px 24px rgba(0, 0, 0, 0.15);
        transition: transform 0.2s ease, border-color 0.2s ease;
    }

    div[data-testid="stMetric"]:hover {
        transform: translateY(-3px);
        border-color: rgba(84, 139, 255, 0.48);
    }

    div[data-testid="stMetric"] label {
        color: #AABBD1 !important;
        font-size: 0.82rem !important;
        font-weight: 650 !important;
    }

    div[data-testid="stMetric"] [data-testid="stMetricValue"] {
        color: #F7FAFF !important;
        font-size: 1.75rem !important;
        font-weight: 800 !important;
        letter-spacing: -0.7px;
    }

    div[data-testid="stMetric"] [data-testid="stMetricDelta"] {
        font-size: 0.76rem !important;
    }

    /* -------------------------------------------------------------
       BUTTONS
    ------------------------------------------------------------- */

    .stButton > button,
    .stFormSubmitButton > button,
    .stDownloadButton > button {
        min-height: 42px;
        border-radius: 10px;
        font-weight: 650;
        border: 1px solid rgba(84, 139, 255, 0.34);
        background: #14243B;
        color: #EAF1FF;
        transition: all 0.2s ease;
    }

    .stButton > button[kind="primary"],
    .stFormSubmitButton > button[kind="primary"] {
        background: linear-gradient(120deg, #397CF5, #6559DF);
        color: white;
        border: none;
        box-shadow: 0 5px 18px rgba(65, 105, 230, 0.25);
    }

    .stButton > button:hover,
    .stFormSubmitButton > button:hover,
    .stDownloadButton > button:hover {
        border-color: var(--blue-light);
        color: white;
        transform: translateY(-1px);
    }

    /* -------------------------------------------------------------
       INPUTS
    ------------------------------------------------------------- */

    .stTextInput input,
    .stNumberInput input,
    .stTextArea textarea,
    .stDateInput input,
    .stTimeInput input {
        background: #101C30 !important;
        color: #F1F5FC !important;
        border: 1px solid #2A3B56 !important;
        border-radius: 9px !important;
    }

    .stTextInput input:focus,
    .stNumberInput input:focus,
    .stTextArea textarea:focus,
    .stDateInput input:focus,
    .stTimeInput input:focus {
        border-color: var(--blue) !important;
        box-shadow: 0 0 0 1px var(--blue) !important;
    }

    div[data-baseweb="select"] > div {
        background: #101C30;
        border-color: #2A3B56;
        border-radius: 9px;
    }

    [data-testid="stForm"] {
        background: rgba(17, 29, 48, 0.78);
        border: 1px solid var(--border);
        border-radius: 15px;
        padding: 20px;
    }

    /* -------------------------------------------------------------
       EXPANDERS AND TABS
    ------------------------------------------------------------- */

    [data-testid="stExpander"] {
        background: rgba(17, 29, 48, 0.72);
        border: 1px solid var(--border);
        border-radius: 12px;
        overflow: hidden;
    }

    [data-testid="stExpander"] summary {
        font-weight: 650;
        color: #EAF1FC;
    }

    [data-testid="stExpander"] summary:hover {
        color: var(--blue-light);
    }

    .stTabs [data-baseweb="tab-list"] {
        gap: 8px;
        border-bottom: 1px solid var(--border);
    }

    .stTabs [data-baseweb="tab"] {
        padding: 10px 15px;
        border-radius: 9px 9px 0 0;
        font-weight: 600;
    }

    .stTabs [aria-selected="true"] {
        color: var(--blue-light) !important;
        border-bottom-color: var(--blue) !important;
    }

    /* -------------------------------------------------------------
       TABLES, ALERTS AND UPLOADS
    ------------------------------------------------------------- */

    [data-testid="stDataFrame"] {
        border: 1px solid var(--border);
        border-radius: 12px;
        overflow: hidden;
    }

    [data-testid="stAlert"] {
        border-radius: 11px;
        border: 1px solid var(--border);
    }

    [data-testid="stFileUploader"] {
        background: rgba(17, 29, 48, 0.68);
        border: 1px dashed #49658C;
        border-radius: 13px;
        padding: 12px;
    }

    .stCheckbox label,
    .stRadio label {
        color: #DCE5F2 !important;
    }

    hr {
        border-color: var(--border) !important;
        margin-top: 1.4rem;
        margin-bottom: 1.4rem;
    }

    /* -------------------------------------------------------------
       CUSTOM DASHBOARD COMPONENTS
    ------------------------------------------------------------- */

    .brand-kicker {
        color: #8FB5FF;
        font-size: 0.76rem;
        font-weight: 800;
        letter-spacing: 2px;
        text-transform: uppercase;
        margin-bottom: 8px;
    }

    .hero-panel {
        position: relative;
        overflow: hidden;
        background:
            radial-gradient(
                circle at 85% 15%,
                rgba(130, 105, 245, 0.28),
                transparent 33%
            ),
            linear-gradient(
                115deg,
                #172D4C 0%,
                #182B49 48%,
                #25234E 100%
            );
        border: 1px solid rgba(130, 164, 225, 0.28);
        border-radius: 20px;
        padding: 28px 30px;
        margin-bottom: 23px;
        box-shadow: 0 14px 36px rgba(0, 0, 0, 0.18);
    }

    .hero-title {
        color: #FFFFFF;
        font-size: 1.85rem;
        font-weight: 850;
        letter-spacing: -1px;
        margin-bottom: 8px;
    }

    .hero-description {
        color: #C3D3EA;
        font-size: 0.94rem;
        line-height: 1.6;
        max-width: 690px;
    }

    .hero-pill {
        display: inline-block;
        margin-top: 15px;
        padding: 6px 11px;
        border-radius: 20px;
        color: #C9D9FF;
        background: rgba(104, 148, 255, 0.15);
        border: 1px solid rgba(146, 177, 255, 0.28);
        font-size: 0.73rem;
        font-weight: 700;
    }

    .section-kicker {
        color: #83AFFF;
        font-size: 0.72rem;
        font-weight: 800;
        letter-spacing: 1.6px;
        text-transform: uppercase;
        margin-bottom: 5px;
    }

    .section-heading {
        color: #F1F5FC;
        font-size: 1.25rem;
        font-weight: 800;
        letter-spacing: -0.5px;
        margin-bottom: 5px;
    }

    .section-description {
        color: #9AAAC0;
        font-size: 0.85rem;
        margin-bottom: 14px;
    }

    .job-card {
        background: linear-gradient(
            145deg,
            rgba(23, 39, 62, 0.96),
            rgba(15, 27, 44, 0.98)
        );
        border: 1px solid rgba(137, 164, 205, 0.17);
        border-radius: 14px;
        padding: 17px 18px;
        margin-bottom: 10px;
    }

    .job-card-title {
        color: #F1F5FC;
        font-size: 1rem;
        font-weight: 750;
        margin-bottom: 5px;
    }

    .job-card-meta {
        color: #9BAEC6;
        font-size: 0.8rem;
        line-height: 1.5;
    }

    .status-chip {
        display: inline-block;
        padding: 5px 9px;
        border-radius: 20px;
        background: rgba(66, 214, 164, 0.12);
        color: #6DE4B9;
        border: 1px solid rgba(66, 214, 164, 0.23);
        font-size: 0.72rem;
        font-weight: 750;
    }

    .footer-note {
        color: #8293AA;
        font-size: 0.76rem;
        line-height: 1.6;
        text-align: center;
        padding: 8px 0;
    }

    /* -------------------------------------------------------------
       RESPONSIVE
    ------------------------------------------------------------- */

    @media (max-width: 900px) {
        .block-container {
            padding-top: 1.2rem;
            padding-left: 1rem;
            padding-right: 1rem;
        }

        .hero-panel {
            padding: 22px;
        }

        .hero-title {
            font-size: 1.5rem;
        }

        h1 {
            font-size: 1.8rem !important;
        }

        div[data-testid="stMetric"] {
            padding: 13px;
        }

        div[data-testid="stMetric"] [data-testid="stMetricValue"] {
            font-size: 1.4rem !important;
        }
    }

    @media (prefers-reduced-motion: reduce) {
        *, *::before, *::after {
            transition-duration: 0.01ms !important;
            animation-duration: 0.01ms !important;
        }
    }
    </style>
    """,
    unsafe_allow_html=True,
)


# =====================================================================
# REUSABLE UI HELPERS
# =====================================================================

def section_header(kicker: str, heading: str, description: str = ""):
    """Render a consistent section heading."""
    st.markdown(
        f"""
        <div class="section-kicker">{kicker}</div>
        <div class="section-heading">{heading}</div>
        <div class="section-description">{description}</div>
        """,
        unsafe_allow_html=True,
    )


def safe_list(value: Any) -> list[str]:
    if value is None:
        return []

    if isinstance(value, (list, tuple)):
        return [str(item).strip() for item in value if str(item).strip()]

    if isinstance(value, str):
        return [item.strip() for item in value.split(",") if item.strip()]

    return []


def display(value: Any) -> str:
    return str(value) if value not in (None, "") else "Not provided"


def display_experience(value: Any) -> str:
    if value is None:
        return "Not provided"

    try:
        return f"{float(value):g} years"
    except (TypeError, ValueError):
        return str(value)


def read_file(uploaded_file) -> str:
    """Extract text from PDF, DOCX or TXT resumes and job descriptions."""
    if uploaded_file is None:
        return ""

    extension = os.path.splitext(uploaded_file.name)[1].lower()

    try:
        uploaded_file.seek(0)

        if extension == ".pdf":
            reader = PdfReader(uploaded_file)

            if reader.is_encrypted:
                raise ValueError("This PDF is password-protected.")

            content = "\n".join(
                page.extract_text() or "" for page in reader.pages
            ).strip()

        elif extension == ".docx":
            document = Document(uploaded_file)

            parts = [
                paragraph.text.strip()
                for paragraph in document.paragraphs
                if paragraph.text.strip()
            ]

            for table in document.tables:
                for row in table.rows:
                    cells = [
                        cell.text.strip()
                        for cell in row.cells
                        if cell.text.strip()
                    ]

                    if cells:
                        parts.append(" | ".join(cells))

            content = "\n".join(parts).strip()

        elif extension == ".txt":
            content = uploaded_file.getvalue().decode(
                "utf-8-sig",
                errors="replace",
            ).strip()

        else:
            raise ValueError("Supported formats: PDF, DOCX and TXT.")

        if not content:
            raise ValueError(
                "No readable text found. Scanned PDFs may require OCR."
            )

        return content

    except Exception as exc:
        raise ValueError(f"{uploaded_file.name}: {exc}") from exc


def load_demo_candidates() -> list[dict]:
    """Load synthetic profiles, clearly separated from real applicants."""
    path = os.path.join(os.path.dirname(__file__), "candidates.json")

    if not os.path.isfile(path):
        raise FileNotFoundError("candidates.json was not found.")

    with open(path, "r", encoding="utf-8") as file:
        data = json.load(file)

    if isinstance(data, dict):
        data = data.get("candidates", data.get("profiles", []))

    if not isinstance(data, list):
        raise ValueError("Invalid candidates.json format.")

    output = []

    for index, item in enumerate(data):
        if not isinstance(item, dict):
            continue

        candidate = dict(item)
        candidate.setdefault("name", f"Demo Candidate {index + 1}")
        candidate["source_file"] = "candidates.json"
        candidate["source_type"] = "Synthetic demonstration data"
        candidate["is_synthetic"] = True

        output.append(candidate)

    return output


def score_scale_for_job(job) -> float:
    """The scoring engine uses 70 points without an experience criterion."""
    if job.experience_min is None and job.experience_max is None:
        return 70.0

    return 100.0


def get_score_label(application) -> str:
    if application.match_score is None:
        return "Not assessed"

    scale = application.score_scale or 100
    return f"{application.match_score:.1f} / {scale:.0f} points"


def export_applications(applications) -> bytes:
    output = io.StringIO()

    fields = [
        "Candidate",
        "Email",
        "Phone",
        "Job",
        "Status",
        "Match score",
        "Score scale",
        "Assessment status",
        "Experience",
        "Location",
        "Source",
    ]

    writer = csv.DictWriter(output, fieldnames=fields)
    writer.writeheader()

    for application in applications:
        candidate = application.candidate
        job = application.job

        writer.writerow({
            "Candidate": candidate.name,
            "Email": candidate.email or "",
            "Phone": candidate.phone or "",
            "Job": job.title,
            "Status": application.status,
            "Match score": application.match_score,
            "Score scale": application.score_scale,
            "Assessment status": application.assessment_status,
            "Experience": candidate.experience_years,
            "Location": candidate.location or "",
            "Source": candidate.source or "",
        })

    return output.getvalue().encode("utf-8-sig")


def get_job_options():
    return db.list_jobs()


def get_application_options(job_id=None):
    return db.list_applications(job_id=job_id)


def show_match_evidence(application):
    section_header(
        "AI ASSESSMENT",
        "Match assessment",
        "Review the evidence behind the candidate's job match.",
    )

    if application.match_score is not None:
        st.metric("Job Match Score", get_score_label(application))

    st.write(
        "**Assessment status:**",
        display(application.assessment_status),
    )

    if application.assessment_coverage is not None:
        st.write(
            f"**Assessment coverage:** "
            f"{application.assessment_coverage:.1f}%"
        )

    col1, col2 = st.columns(2)

    with col1:
        st.write("**Matched requirements**")
        matched = safe_list(application.matched_requirements)
        st.write(", ".join(matched) if matched else "None identified")

        st.write("**Partially matched**")
        partial = safe_list(application.partial_requirements)
        st.write(", ".join(partial) if partial else "None identified")

    with col2:
        st.write("**Not evidenced**")
        missing = safe_list(application.missing_requirements)
        st.write(", ".join(missing) if missing else "None identified")

    evidence = application.requirement_evidence or []

    if evidence:
        with st.expander("View requirement-level evidence"):
            for item in evidence:
                if isinstance(item, dict):
                    requirement = item.get("requirement", "Requirement")
                    status = item.get("status", "Not assessed")
                    evidence_text = item.get("evidence", "")

                    st.write(f"**{requirement} — {status}**")

                    if evidence_text:
                        st.caption(str(evidence_text))


def show_application_summary(application):
    candidate = application.candidate

    st.markdown(f"### {candidate.name}")

    a, b, c = st.columns(3)

    a.metric("Pipeline stage", application.status)
    b.metric("Job Match", get_score_label(application))
    c.metric(
        "Experience",
        display_experience(candidate.experience_years),
    )

    st.divider()

    left, right = st.columns(2)

    with left:
        st.write("**Email:**", display(candidate.email))
        st.write("**Phone:**", display(candidate.phone))
        st.write("**Location:**", display(candidate.location))

    with right:
        st.write("**Notice period:**", display(candidate.notice_period))
        st.write("**Expected CTC:**", display(candidate.expected_ctc))
        st.write("**Source:**", display(candidate.source))

    if candidate.is_synthetic:
        st.warning(
            "Synthetic demonstration profile. This is not a real applicant."
        )

    show_match_evidence(application)

    with st.expander("Recruiter notes and candidate information"):
        st.write("**Recruiter notes**")
        st.write(application.recruiter_notes or "No notes recorded.")

        if candidate.resume_text:
            st.text_area(
                "Extracted resume text",
                candidate.resume_text,
                height=180,
                disabled=True,
                key=f"resume_text_{application.id}",
            )


def sort_applications(applications):
    applications.sort(
        key=lambda item: (
            item.match_score is not None,
            item.match_score or 0,
        ),
        reverse=True,
    )
    return applications


# =====================================================================
# HEADER AND NAVIGATION
# =====================================================================

with st.sidebar:
    st.markdown(
        """
        <div style="
            padding: 12px 8px 18px;
            border-bottom: 1px solid rgba(148,163,184,0.15);
            margin-bottom: 18px;
        ">
            <div style="
                font-size: 0.72rem;
                letter-spacing: 2px;
                color: #83ADFF;
                font-weight: 800;
            ">AI RECRUITMENT PLATFORM</div>
            <div style="
                font-size: 1.42rem;
                color: #F5F8FF;
                font-weight: 850;
                letter-spacing: -0.8px;
                margin-top: 5px;
            ">🤖 TalentAI Scout</div>
            <div style="
                color: #91A4BE;
                font-size: 0.79rem;
                margin-top: 4px;
            ">Recruiter workspace</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.caption("WORKSPACE")

    page = st.radio(
        "Navigation",
        [
            "Dashboard",
            "Job Openings",
            "Screen Candidates",
            "Candidate Pipeline",
            "Interviews & Offers",
            "Activity History",
        ],
        label_visibility="collapsed",
    )

    st.divider()

    st.markdown(
        """
        <div style="
            background: rgba(84,139,255,0.09);
            border: 1px solid rgba(84,139,255,0.20);
            border-radius: 11px;
            padding: 12px;
        ">
            <div style="font-weight:700;color:#C8D9FF;font-size:0.8rem;">
                ✦ AI-assisted screening
            </div>
            <div style="font-size:0.74rem;color:#9BAEC6;margin-top:5px;">
                Evidence-led assessments with human-led hiring decisions.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

st.markdown(
    """
    <div class="brand-kicker">TALENTAI SCOUT / RECRUITER WORKSPACE</div>
    """,
    unsafe_allow_html=True,
)


# =====================================================================
# DASHBOARD
# =====================================================================

if page == "Dashboard":

    stats = db.get_dashboard_stats()
    jobs = db.list_jobs()

    # Welcome banner
    st.markdown(
        """
        <div class="hero-panel">
            <div class="brand-kicker">YOUR RECRUITMENT COMMAND CENTER</div>
            <div class="hero-title">Build your best team. ✦</div>
            <div class="hero-description">
                Manage job openings, discover qualified candidates,
                track recruitment progress and coordinate hiring —
                all from one intelligent workspace.
            </div>
            <div class="hero-pill">
                AI-ASSISTED SCREENING &nbsp;·&nbsp; HUMAN-LED HIRING
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    section_header(
        "OVERVIEW",
        "Recruitment at a glance",
        "A live snapshot of your hiring workspace.",
    )

    # Primary KPI cards
    metrics = st.columns(5)

    metrics[0].metric("Total jobs", stats["total_jobs"])
    metrics[1].metric("Open jobs", stats["open_jobs"])
    metrics[2].metric("Candidates", stats["total_candidates"])
    metrics[3].metric("Applications", stats["total_applications"])
    metrics[4].metric("Joined", stats["joined"])

    st.markdown("<br>", unsafe_allow_html=True)

    # Recruitment pipeline overview
    section_header(
        "HIRING PROGRESS",
        "Recruitment pipeline",
        "Track how applications are moving through your hiring process.",
    )

    stage_data = {
        "Shortlisted": stats["shortlisted"],
        "Interviews": stats["interview"],
        "Selected": stats["selected"],
        "Offers": stats["offers"],
        "Pre-joining": stats["pre_joining"],
        "Joined": stats["joined"],
    }

    stage_columns = st.columns(6)

    stage_colors = [
        "#548BFF",
        "#9275F5",
        "#48C8E8",
        "#F5B75C",
        "#42D6A4",
        "#6CCB91",
    ]

    for index, (label, value) in enumerate(stage_data.items()):
        with stage_columns[index]:
            st.metric(label, value)

    # Recent job openings
    st.markdown("<br>", unsafe_allow_html=True)

    section_header(
        "RECENT ACTIVITY",
        "Recent job openings",
        "Quickly review your latest roles and application activity.",
    )

    if not jobs:
        st.info(
            "Your workspace is ready. Create your first job opening "
            "to start building your recruitment pipeline."
        )
    else:
        for job in jobs[:8]:
            applications = db.list_applications(job_id=job.id)

            with st.container(border=True):
                left, middle, right = st.columns([3, 2, 1])

                with left:
                    st.markdown(f"**{job.title}**")
                    st.caption(
                        f"{display(job.department)} · "
                        f"{display(job.location)}"
                    )

                with middle:
                    st.write(f"**{job.status}**")
                    st.caption(
                        f"{len(applications)} application(s)"
                    )

                with right:
                    st.metric("Openings", job.openings)

    st.markdown("<br>", unsafe_allow_html=True)

    # Workspace guidance
    section_header(
        "WORKSPACE GUIDE",
        "Your hiring workflow",
        "Move from a job requirement to a completed hire.",
    )

    guide_columns = st.columns(3)

    guide_items = [
        (
            "01",
            "Create a job",
            "Add a job description and identify mandatory and preferred requirements.",
        ),
        (
            "02",
            "Screen candidates",
            "Upload resumes and review evidence-based candidate assessments.",
        ),
        (
            "03",
            "Manage hiring",
            "Track interviews, offers, pre-joining tasks and actual joining.",
        ),
    ]

    for column, item in zip(guide_columns, guide_items):
        number, heading, description = item

        with column:
            st.markdown(
                f"""
                <div class="job-card">
                    <div style="
                        color:#83ADFF;
                        font-size:0.76rem;
                        font-weight:850;
                        letter-spacing:1.5px;
                    ">STEP {number}</div>
                    <div class="job-card-title" style="margin-top:9px;">
                        {heading}
                    </div>
                    <div class="job-card-meta">{description}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )


# =====================================================================
# JOB OPENINGS
# =====================================================================

elif page == "Job Openings":

    section_header(
        "RECRUITMENT",
        "Job openings",
        "Create, review and manage the roles you are hiring for.",
    )

    jobs = get_job_options()

    with st.expander(
        "＋  Create a new job opening",
        expanded=not jobs,
    ):
        st.markdown("#### Job information")

        with st.form("create_job_form"):
            title = st.text_input("Job title *")

            col1, col2 = st.columns(2)

            with col1:
                department = st.text_input("Department")
                location = st.text_input("Location")

            with col2:
                employment_type = st.selectbox(
                    "Employment type",
                    [
                        "Full-time",
                        "Part-time",
                        "Contract",
                        "Internship",
                        "Other",
                    ],
                )

                openings = st.number_input(
                    "Number of openings",
                    min_value=1,
                    max_value=500,
                    value=1,
                )

            st.markdown("#### Compensation")

            salary_col1, salary_col2 = st.columns(2)

            with salary_col1:
                salary_min = st.number_input(
                    "Minimum annual salary (₹)",
                    min_value=0,
                    value=0,
                    step=50000,
                )

            with salary_col2:
                salary_max = st.number_input(
                    "Maximum annual salary (₹)",
                    min_value=0,
                    value=0,
                    step=50000,
                )

            st.markdown("#### Job description")

            description = st.text_area(
                "Complete job description *",
                height=220,
                placeholder=(
                    "Paste the job description, including required skills, "
                    "qualifications and experience."
                ),
            )

            submitted = st.form_submit_button(
                "Create job opening",
                type="primary",
                use_container_width=True,
            )

            if submitted:
                if not title.strip() or not description.strip():
                    st.error(
                        "Job title and job description are required."
                    )

                elif salary_max and salary_min > salary_max:
                    st.error(
                        "Maximum salary cannot be lower than minimum salary."
                    )

                else:
                    try:
                        extracted = extract_requirement_details(description)

                        required = safe_list(
                            extracted.get("required_requirements")
                        )

                        preferred = safe_list(
                            extracted.get("preferred_requirements")
                        )

                        if not required:
                            st.error(
                                "No mandatory requirements were identified. "
                                "Add a clear Required Skills or Qualifications "
                                "section to the job description."
                            )
                        else:
                            job_id = db.create_job(
                                title=title,
                                department=department,
                                location=location,
                                employment_type=employment_type,
                                salary_min=salary_min or None,
                                salary_max=salary_max or None,
                                description=description,
                                required_requirements=required,
                                preferred_requirements=preferred,
                                experience_min=extracted.get("exp_min"),
                                experience_max=extracted.get("exp_max"),
                                openings=int(openings),
                            )

                            st.success(
                                f"Job created successfully. Job ID: {job_id}"
                            )
                            st.rerun()

                    except Exception as exc:
                        st.error(f"Could not create job: {exc}")

    st.markdown("<br>", unsafe_allow_html=True)

    section_header(
        "YOUR ROLES",
        "Manage existing jobs",
        "Review job requirements, descriptions and opening status.",
    )

    jobs = get_job_options()

    if not jobs:
        st.info("No job openings available.")
    else:
        for job in jobs:
            applications = db.list_applications(job_id=job.id)

            with st.expander(
                f"{job.title}  |  {job.status}  |  "
                f"{len(applications)} applications"
            ):
                left, right = st.columns(2)

                with left:
                    st.write("**Department:**", display(job.department))
                    st.write("**Location:**", display(job.location))
                    st.write("**Employment:**", display(job.employment_type))
                    st.write("**Openings:**", job.openings)

                    st.write("**Experience:**")

                    if (
                        job.experience_min is None
                        and job.experience_max is None
                    ):
                        st.write("Not specified")

                    elif job.experience_max is None:
                        st.write(f"{job.experience_min}+ years")

                    else:
                        st.write(
                            f"{job.experience_min}–{job.experience_max} years"
                        )

                with right:
                    st.write("**Mandatory requirements**")

                    for requirement in safe_list(
                        job.required_requirements
                    ):
                        st.write(f"• {requirement}")

                    st.write("**Preferred requirements**")

                    for requirement in safe_list(
                        job.preferred_requirements
                    ):
                        st.write(f"• {requirement}")

                st.write("**Job description**")

                st.text_area(
                    "Description",
                    job.description,
                    height=150,
                    disabled=True,
                    key=f"job_description_{job.id}",
                )

                new_status = st.selectbox(
                    "Job status",
                    db.JOB_STATUSES,
                    index=(
                        db.JOB_STATUSES.index(job.status)
                        if job.status in db.JOB_STATUSES
                        else 0
                    ),
                    key=f"job_status_{job.id}",
                )

                if st.button(
                    "Update job status",
                    key=f"update_job_{job.id}",
                ):
                    db.update_job(job.id, status=new_status)

                    db.log_activity(
                        "Job status updated",
                        f"Job status changed to {new_status}.",
                        job_id=job.id,
                    )

                    st.success("Job status updated.")
                    st.rerun()


# =====================================================================
# SCREEN CANDIDATES
# =====================================================================

elif page == "Screen Candidates":

    section_header(
        "AI-ASSISTED SCREENING",
        "Screen candidates",
        "Upload resumes and evaluate candidates against a selected job's requirements.",
    )

    jobs = [
        job for job in get_job_options()
        if job.status == "Open"
    ]

    if not jobs:
        st.warning(
            "There are no Open jobs available. Create an Open job "
            "before screening candidates."
        )

    else:
        selected_job_id = st.selectbox(
            "Select job opening",
            [job.id for job in jobs],
            format_func=lambda job_id: next(
                f"{job.title} (ID: {job.id})"
                for job in jobs
                if job.id == job_id
            ),
        )

        job = db.get_job(selected_job_id)

        st.markdown(
            f"""
            <div class="job-card">
                <div class="brand-kicker">SELECTED ROLE</div>
                <div class="job-card-title" style="font-size:1.2rem;">
                    {job.title}
                </div>
                <div class="job-card-meta">
                    {display(job.department)} · {display(job.location)}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        with st.expander("Review job requirements"):
            st.write("**Mandatory requirements**")

            for item in safe_list(job.required_requirements):
                st.write(f"• {item}")

            st.write("**Preferred requirements — not scored**")

            for item in safe_list(job.preferred_requirements):
                st.write(f"• {item}")

            st.write("**Experience required**")

            if (
                job.experience_min is None
                and job.experience_max is None
            ):
                st.write("Not specified")

            elif job.experience_max is None:
                st.write(f"{job.experience_min}+ years")

            else:
                st.write(
                    f"{job.experience_min}–{job.experience_max} years"
                )

        st.markdown("#### Upload resumes")

        uploaded_files = st.file_uploader(
            "Upload candidate resumes",
            type=["pdf", "docx", "txt"],
            accept_multiple_files=True,
            key="screen_resume_upload",
        )

        include_demo = st.checkbox(
            "Include synthetic demo candidates (for testing only)",
            value=False,
        )

        st.info(
            "Only upload resumes you are authorized to process. "
            "Synthetic candidates are labelled and kept separate from "
            "real applicants."
        )

        if st.button(
            "Analyze resumes and save candidates",
            type="primary",
            use_container_width=True,
        ):
            candidates_to_process = []

            if uploaded_files:
                for uploaded_file in uploaded_files:
                    try:
                        resume_text = read_file(uploaded_file)

                        profile = extract_candidate_profile(
                            resume_text,
                            uploaded_file.name,
                        )

                        profile["resume_text"] = resume_text
                        profile["source_file"] = uploaded_file.name
                        profile["source_type"] = "Uploaded resume"
                        profile["is_synthetic"] = False

                        candidates_to_process.append(profile)

                    except Exception as exc:
                        st.warning(str(exc))

            if include_demo:
                try:
                    candidates_to_process.extend(
                        load_demo_candidates()
                    )

                except Exception as exc:
                    st.error(
                        f"Could not load demo candidates: {exc}"
                    )

            if not candidates_to_process:
                st.warning("Upload at least one readable resume.")

            else:
                progress = st.progress(0)
                status_text = st.empty()

                saved = 0
                skipped = 0
                failed = []

                total = len(candidates_to_process)

                for index, profile in enumerate(
                    candidates_to_process
                ):
                    candidate_name = str(
                        profile.get("name")
                        or f"Candidate {index + 1}"
                    )

                    status_text.write(
                        f"Processing {index + 1} of {total}: "
                        f"{candidate_name}"
                    )

                    try:
                        evaluation = analyze_candidate(
                            profile,
                            safe_list(job.required_requirements),
                            (
                                job.experience_min,
                                job.experience_max,
                            ),
                            job.title,
                        )

                        score_scale = score_scale_for_job(job)

                        candidate_id = db.create_or_get_candidate(
                            name=candidate_name,
                            email=profile.get("email"),
                            phone=profile.get("phone"),
                            location=profile.get("location"),
                            skills=safe_list(profile.get("skills")),
                            experience_years=profile.get("experience"),
                            notice_period=profile.get("notice_period"),
                            expected_ctc=profile.get("expected_ctc"),
                            resume_filename=profile.get("source_file"),
                            resume_text=profile.get("resume_text", ""),
                            source=profile.get("source_file"),
                            source_type=profile.get(
                                "source_type",
                                "Uploaded resume",
                            ),
                            profile_data={
                                key: value
                                for key, value in profile.items()
                                if key != "resume_text"
                                and isinstance(
                                    value,
                                    (
                                        str,
                                        int,
                                        float,
                                        bool,
                                        list,
                                        dict,
                                        type(None),
                                    ),
                                )
                            },
                            is_synthetic=bool(
                                profile.get("is_synthetic", False)
                            ),
                        )

                        db.create_application(
                            job_id=job.id,
                            candidate_id=candidate_id,
                            match_score=evaluation.get("match_score"),
                            score_scale=score_scale,
                            assessment_status=evaluation.get(
                                "assessment_status",
                                "Completed",
                            ),
                            assessment_coverage=evaluation.get(
                                "assessment_coverage"
                            ),
                            matched_requirements=evaluation.get(
                                "matched", []
                            ),
                            partial_requirements=evaluation.get(
                                "partial", []
                            ),
                            missing_requirements=evaluation.get(
                                "missing", []
                            ),
                            requirement_evidence=evaluation.get(
                                "requirement_details",
                                [],
                            ),
                            score_breakdown=evaluation.get(
                                "score_breakdown",
                                {},
                            ),
                            recruiter_notes=evaluation.get(
                                "recruiter_note",
                                "",
                            ),
                        )

                        saved += 1

                    except ValueError as exc:
                        if "already linked" in str(exc).lower():
                            skipped += 1
                        else:
                            failed.append(
                                f"{candidate_name}: {exc}"
                            )

                    except Exception as exc:
                        failed.append(
                            f"{candidate_name}: {exc}"
                        )

                    progress.progress((index + 1) / total)

                progress.empty()
                status_text.empty()

                st.success(
                    f"Screening complete: {saved} application(s) saved, "
                    f"{skipped} duplicate(s) skipped."
                )

                if failed:
                    with st.expander(
                        f"Items needing attention ({len(failed)})"
                    ):
                        for error in failed:
                            st.warning(error)

        st.markdown("<br>", unsafe_allow_html=True)

        section_header(
            "SCREENING RESULTS",
            "Existing applications",
            "Candidates already assessed for this job.",
        )

        applications = db.list_applications(job_id=job.id)

        if not applications:
            st.info(
                "No candidates have been screened for this job yet."
            )

        else:
            sort_applications(applications)

            rows = []

            for application in applications:
                rows.append({
                    "Candidate": application.candidate.name,
                    "Stage": application.status,
                    "Match score": get_score_label(application),
                    "Assessment": display(
                        application.assessment_status
                    ),
                    "Experience": display_experience(
                        application.candidate.experience_years
                    ),
                    "Type": (
                        "Demo"
                        if application.candidate.is_synthetic
                        else "Applicant"
                    ),
                })

            st.dataframe(
                rows,
                use_container_width=True,
                hide_index=True,
            )


# =====================================================================
# CANDIDATE PIPELINE
# =====================================================================

elif page == "Candidate Pipeline":

    section_header(
        "CANDIDATE MANAGEMENT",
        "Candidate pipeline",
        "Review applicants, assess match evidence and update recruitment stages.",
    )

    jobs = get_job_options()

    if not jobs:
        st.info("Create a job opening first.")

    else:
        selected_job_id = st.selectbox(
            "Filter by job",
            [None] + [job.id for job in jobs],
            format_func=lambda job_id: (
                "All jobs"
                if job_id is None
                else next(
                    job.title
                    for job in jobs
                    if job.id == job_id
                )
            ),
        )

        applications = db.list_applications(
            job_id=selected_job_id
        )

        if not applications:
            st.info("No applications found.")

        else:
            filter_status = st.selectbox(
                "Filter by pipeline stage",
                ["All stages"] + list(db.APPLICATION_STATUSES),
            )

            if filter_status != "All stages":
                applications = [
                    item for item in applications
                    if item.status == filter_status
                ]

            sort_applications(applications)

            st.markdown(
                f"""
                <div class="job-card">
                    <div class="brand-kicker">FILTERED RESULTS</div>
                    <div style="
                        color:#F4F7FF;
                        font-size:1.45rem;
                        font-weight:850;
                    ">{len(applications)} application(s)</div>
                    <div class="job-card-meta">
                        Review candidate profiles and update their progress.
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

            st.download_button(
                "Download pipeline CSV",
                data=export_applications(applications),
                file_name="talentai_pipeline.csv",
                mime="text/csv",
            )

            for application in applications:
                candidate = application.candidate
                job = application.job

                with st.expander(
                    f"{candidate.name}  |  {job.title}  |  "
                    f"{application.status}  |  "
                    f"{get_score_label(application)}"
                ):
                    show_application_summary(application)

                    st.divider()

                    section_header(
                        "RECRUITMENT MANAGEMENT",
                        "Update recruitment stage",
                        "Save the latest stage and recruiter notes.",
                    )

                    with st.form(
                        f"stage_form_{application.id}"
                    ):
                        new_status = st.selectbox(
                            "Pipeline stage",
                            db.APPLICATION_STATUSES,
                            index=(
                                db.APPLICATION_STATUSES.index(
                                    application.status
                                )
                                if application.status
                                in db.APPLICATION_STATUSES
                                else 0
                            ),
                        )

                        recruiter_notes = st.text_area(
                            "Recruiter notes",
                            value=application.recruiter_notes or "",
                        )

                        rejection_reason = st.text_input(
                            "Reason (if rejected)",
                            value=application.rejection_reason or "",
                        )

                        save_stage = st.form_submit_button(
                            "Save changes",
                            type="primary",
                        )

                        if save_stage:
                            if new_status == "Joined":
                                db.record_joining(application.id)

                            else:
                                db.update_application(
                                    application.id,
                                    status=new_status,
                                    recruiter_notes=recruiter_notes,
                                    rejection_reason=(
                                        rejection_reason
                                        if new_status == "Rejected"
                                        else None
                                    ),
                                )

                            if new_status == "Joined":
                                db.update_application(
                                    application.id,
                                    recruiter_notes=recruiter_notes,
                                )

                            st.success("Application updated.")
                            st.rerun()


# =====================================================================
# INTERVIEWS AND OFFERS
# =====================================================================

elif page == "Interviews & Offers":

    section_header(
        "HIRING OPERATIONS",
        "Interviews & offers",
        "Coordinate interviews, manage offers and confirm candidate joining.",
    )

    applications = get_application_options()

    if not applications:
        st.info(
            "Screen candidates before managing interviews and offers."
        )

    else:
        selected_application_id = st.selectbox(
            "Select candidate application",
            [application.id for application in applications],
            format_func=lambda application_id: next(
                f"{application.candidate.name} — "
                f"{application.job.title} "
                f"({application.status})"
                for application in applications
                if application.id == application_id
            ),
        )

        application = db.get_application(
            selected_application_id
        )

        candidate = application.candidate

        st.markdown(
            f"""
            <div class="job-card">
                <div class="brand-kicker">SELECTED CANDIDATE</div>
                <div class="job-card-title" style="font-size:1.25rem;">
                    {candidate.name}
                </div>
                <div class="job-card-meta">
                    {application.job.title} · {application.status}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        interview_tab, offer_tab, joining_tab = st.tabs(
            [
                "Interview management",
                "Offer & pre-joining",
                "Joining confirmation",
            ]
        )

        # -------------------------------------------------------------
        # INTERVIEW MANAGEMENT
        # -------------------------------------------------------------

        with interview_tab:

            section_header(
                "INTERVIEW PROCESS",
                "Schedule an interview",
                "Create an interview round and assign an interviewer.",
            )

            with st.form("create_interview_form"):

                round_name = st.selectbox(
                    "Interview round",
                    [
                        "HR Screening",
                        "Technical Round",
                        "Functional Round",
                        "Managerial Round",
                        "Final Interview",
                        "Other",
                    ],
                )

                if round_name == "Other":
                    round_name = st.text_input(
                        "Enter round name"
                    )

                interviewer = st.text_input("Interviewer")

                date_col, time_col = st.columns(2)

                with date_col:
                    interview_date = st.date_input(
                        "Interview date",
                        value=datetime.now().date(),
                    )

                with time_col:
                    interview_time = st.time_input(
                        "Interview time",
                        value=time(10, 0),
                    )

                create_interview_button = st.form_submit_button(
                    "Schedule interview",
                    type="primary",
                    use_container_width=True,
                )

                if create_interview_button:
                    if not str(round_name).strip():
                        st.error("Enter an interview round.")

                    else:
                        scheduled_at = datetime.combine(
                            interview_date,
                            interview_time,
                        )

                        db.create_interview(
                            application_id=application.id,
                            round_name=round_name,
                            interviewer=interviewer,
                            scheduled_at=scheduled_at,
                        )

                        db.update_application(
                            application.id,
                            status="Interview",
                        )

                        st.success("Interview scheduled.")
                        st.rerun()

            st.divider()

            section_header(
                "INTERVIEW RECORDS",
                "Interview history",
                "Update interview status, rating and feedback.",
            )

            interviews = db.list_interviews(application.id)

            if not interviews:
                st.info("No interviews scheduled.")

            else:
                for interview in interviews:
                    with st.expander(
                        f"{interview.round_name} — "
                        f"{interview.status}"
                    ):
                        st.write(
                            "**Scheduled:**",
                            interview.scheduled_at or "Not scheduled",
                        )

                        st.write(
                            "**Interviewer:**",
                            display(interview.interviewer),
                        )

                        with st.form(
                            f"interview_update_{interview.id}"
                        ):
                            interview_status_options = [
                                "Scheduled",
                                "Completed",
                                "Cancelled",
                                "Rescheduled",
                            ]

                            interview_status = st.selectbox(
                                "Interview status",
                                interview_status_options,
                                index=(
                                    interview_status_options.index(
                                        interview.status
                                    )
                                    if interview.status
                                    in interview_status_options
                                    else 0
                                ),
                            )

                            rating = st.number_input(
                                "Rating (out of 5)",
                                min_value=0.0,
                                max_value=5.0,
                                value=float(interview.rating or 0),
                                step=0.5,
                            )

                            feedback = st.text_area(
                                "Interview feedback",
                                value=interview.feedback or "",
                            )

                            save_feedback = st.form_submit_button(
                                "Save interview feedback",
                                type="primary",
                            )

                            if save_feedback:
                                db.update_interview(
                                    interview.id,
                                    status=interview_status,
                                    rating=rating or None,
                                    feedback=feedback,
                                )

                                st.success(
                                    "Interview feedback saved."
                                )
                                st.rerun()

        # -------------------------------------------------------------
        # OFFER AND PRE-JOINING
        # -------------------------------------------------------------

        with offer_tab:

            section_header(
                "OFFER MANAGEMENT",
                "Offer details",
                "Record compensation, offer status and pre-joining requirements.",
            )

            offer = db.get_offer(application.id)

            with st.form("offer_form"):

                offered_ctc = st.number_input(
                    "Offered annual CTC (₹)",
                    min_value=0.0,
                    value=(
                        float(offer.offered_ctc or 0)
                        if offer
                        else 0.0
                    ),
                    step=50000.0,
                )

                date_col, joining_col = st.columns(2)

                with date_col:
                    offer_date = st.date_input(
                        "Offer date",
                        value=(
                            offer.offer_date.date()
                            if offer and offer.offer_date
                            else datetime.now().date()
                        ),
                    )

                with joining_col:
                    expected_joining = st.date_input(
                        "Expected joining date",
                        value=(
                            offer.expected_joining_date.date()
                            if offer and offer.expected_joining_date
                            else datetime.now().date()
                        ),
                    )

                offer_statuses = [
                    "Draft",
                    "Sent",
                    "Accepted",
                    "Declined",
                    "Withdrawn",
                ]

                current_offer_status = (
                    offer.status if offer else "Draft"
                )

                offer_status = st.selectbox(
                    "Offer status",
                    offer_statuses,
                    index=(
                        offer_statuses.index(current_offer_status)
                        if current_offer_status in offer_statuses
                        else 0
                    ),
                )

                existing_docs = (
                    "\n".join(
                        offer.pre_joining_documents or []
                    )
                    if offer
                    else ""
                )

                documents_text = st.text_area(
                    "Pre-joining documents checklist",
                    value=existing_docs,
                    placeholder=(
                        "Identity proof\n"
                        "Address proof\n"
                        "Educational certificates\n"
                        "Previous employment documents"
                    ),
                    help=(
                        "Enter one document per line. This tracks checklist "
                        "items; it does not verify documents."
                    ),
                )

                offer_notes = st.text_area(
                    "Offer notes",
                    value=offer.notes if offer else "",
                )

                save_offer = st.form_submit_button(
                    "Save offer details",
                    type="primary",
                    use_container_width=True,
                )

                if save_offer:
                    documents = [
                        line.strip()
                        for line in documents_text.splitlines()
                        if line.strip()
                    ]

                    db.create_or_update_offer(
                        application_id=application.id,
                        offered_ctc=offered_ctc or None,
                        offer_date=datetime.combine(
                            offer_date,
                            time.min,
                        ),
                        expected_joining_date=datetime.combine(
                            expected_joining,
                            time.min,
                        ),
                        status=offer_status,
                        notes=offer_notes,
                        pre_joining_documents=documents,
                    )

                    if offer_status in ("Sent", "Accepted"):
                        db.update_application(
                            application.id,
                            status="Offer",
                        )

                    elif offer_status == "Declined":
                        db.update_application(
                            application.id,
                            status="Rejected",
                            rejection_reason="Offer declined",
                        )

                    elif offer_status == "Withdrawn":
                        db.update_application(
                            application.id,
                            status="Withdrawn",
                        )

                    st.success("Offer details saved.")
                    st.rerun()

            if offer:
                st.divider()

                section_header(
                    "PRE-JOINING",
                    "Document checklist",
                    "Review the documents listed for this candidate.",
                )

                for document in offer.pre_joining_documents or []:
                    st.write(f"• {document}")

                st.caption(
                    "This is a tracking checklist only. Actual document "
                    "collection and verification must be handled through "
                    "an authorized secure process."
                )

        # -------------------------------------------------------------
        # ACTUAL JOINING
        # -------------------------------------------------------------

        with joining_tab:

            section_header(
                "JOINING",
                "Joining confirmation",
                "Record the actual joining date only after the candidate joins.",
            )

            st.warning(
                "Offer acceptance is not the same as joining. "
                "Only record Joined after the candidate has actually joined."
            )

            if application.status == "Joined":
                st.success(
                    f"Joining recorded: {application.joined_at}"
                )

            else:
                joining_date = st.date_input(
                    "Actual joining date",
                    value=datetime.now().date(),
                    key=f"actual_joining_{application.id}",
                )

                confirm = st.checkbox(
                    "I confirm that the candidate has actually joined.",
                    key=f"confirm_joining_{application.id}",
                )

                if st.button(
                    "Confirm candidate joined",
                    type="primary",
                    disabled=not confirm,
                    use_container_width=True,
                ):
                    db.record_joining(
                        application.id,
                        datetime.combine(
                            joining_date,
                            time.min,
                        ),
                    )

                    st.success("Candidate marked as Joined.")
                    st.rerun()


# =====================================================================
# ACTIVITY HISTORY
# =====================================================================

elif page == "Activity History":

    section_header(
        "WORKSPACE TRACKING",
        "Recruitment activity history",
        "Review recorded actions across your recruitment workspace.",
    )

    jobs = get_job_options()

    selected_job_id = st.selectbox(
        "Filter activity by job",
        [None] + [job.id for job in jobs],
        format_func=lambda job_id: (
            "All jobs"
            if job_id is None
            else next(
                job.title
                for job in jobs
                if job.id == job_id
            )
        ),
    )

    activities = db.list_activities(
        job_id=selected_job_id,
        limit=200,
    )

    if not activities:
        st.info("No recruitment activity recorded yet.")

    else:
        st.caption(
            f"Showing {len(activities)} recent activity record(s)."
        )

        for activity in activities:
            with st.container(border=True):
                left, right = st.columns([4, 1])

                with left:
                    st.markdown(
                        f"**{activity.action}**"
                    )
                    st.write(activity.description)

                with right:
                    st.caption(str(activity.created_at))

                st.caption(
                    f"Job ID: {display(activity.job_id)} · "
                    f"Application ID: "
                    f"{display(activity.application_id)}"
                )


# =====================================================================
# FOOTER
# =====================================================================

st.divider()

st.markdown(
    """
    <div class="footer-note">
        <strong style="color:#C4D5F0;">TalentAI Scout</strong>
        &nbsp;·&nbsp; Persistent recruitment workspace
        &nbsp;·&nbsp; Evidence-led AI screening
        &nbsp;·&nbsp; Human-led hiring decisions
    </div>
    <div class="footer-note">
        AI assessments may be incomplete or incorrect. Verify candidate
        information against original documents. Match scores are decision
        support, not automatic hiring decisions.
    </div>
    """,
    unsafe_allow_html=True,
)
