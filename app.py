"""TalentAI Scout — recruiter workspace and recruitment management."""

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
from brain import analyze_candidate, extract_candidate_profile, extract_requirement_details


# ---------------------------------------------------------------------
# Page configuration
# ---------------------------------------------------------------------

st.set_page_config(
    page_title="TalentAI Scout",
    page_icon="🤖",
    layout="wide",
)

# ---------------------------------------------------------------------
# PREMIUM UI STYLING
# ---------------------------------------------------------------------

st.markdown(
    """
    <style>
    :root {
        --app-bg: #0A0F1C;
        --panel-bg: #121C2E;
        --panel-hover: #19263B;
        --border: rgba(148, 163, 184, 0.16);
        --text-main: #E8EDF7;
        --text-muted: #94A3B8;
        --accent: #4F8CFF;
        --accent-light: #79A9FF;
    }

    /* Main background */
    .stApp {
        background:
            radial-gradient(
                ellipse at 15% 0%,
                rgba(37, 99, 235, 0.13),
                transparent 36%
            ),
            linear-gradient(
                145deg,
                #0A0F1C,
                #0D1728 55%,
                #0A0F1C
            );
        color: var(--text-main);
    }

    /* Content area */
    .block-container {
        max-width: 1500px;
        padding-top: 2.2rem;
        padding-bottom: 3rem;
    }

    /* Headings */
    h1 {
        color: #F8FAFC !important;
        font-weight: 800 !important;
        letter-spacing: -1.2px !important;
    }

    h2, h3, h4 {
        color: #E8EDF7 !important;
        font-weight: 700 !important;
        letter-spacing: -0.4px;
    }

    /* Text */
    p, label {
        color: var(--text-main);
    }

    [data-testid="stCaptionContainer"] {
        color: var(--text-muted) !important;
    }

    /* Sidebar */
    section[data-testid="stSidebar"] {
        background: linear-gradient(
            180deg,
            #111D31,
            #0C1525
        );
        border-right: 1px solid var(--border);
    }

    section[data-testid="stSidebar"] > div {
        padding-top: 1.8rem;
    }

    section[data-testid="stSidebar"] h1 {
        font-size: 1.45rem !important;
        letter-spacing: -0.6px !important;
    }

    section[data-testid="stSidebar"] [data-testid="stRadio"] label {
        border-radius: 9px;
        padding: 5px 8px;
        transition: background 0.2s ease;
    }

    section[data-testid="stSidebar"] [data-testid="stRadio"] label:hover {
        background: rgba(79, 140, 255, 0.12);
    }

    /* Metric cards */
    div[data-testid="stMetric"] {
        background: linear-gradient(
            145deg,
            rgba(25, 39, 61, 0.96),
            rgba(17, 28, 46, 0.96)
        );
        border: 1px solid var(--border);
        border-radius: 15px;
        padding: 18px 18px 16px;
        box-shadow: 0 8px 24px rgba(0, 0, 0, 0.12);
        transition: transform 0.2s ease, border-color 0.2s ease;
    }

    div[data-testid="stMetric"]:hover {
        transform: translateY(-2px);
        border-color: rgba(79, 140, 255, 0.45);
    }

    div[data-testid="stMetric"] label {
        color: #A9B8CC !important;
        font-size: 0.84rem !important;
        font-weight: 600 !important;
    }

    div[data-testid="stMetric"] [data-testid="stMetricValue"] {
        color: #F8FAFC !important;
        font-size: 1.8rem !important;
        font-weight: 750 !important;
    }

    /* Buttons */
    .stButton > button,
    .stFormSubmitButton > button,
    .stDownloadButton > button {
        border-radius: 10px;
        min-height: 42px;
        font-weight: 650;
        border: 1px solid rgba(79, 140, 255, 0.32);
        transition: all 0.2s ease;
    }

    .stButton > button[kind="primary"],
    .stFormSubmitButton > button[kind="primary"] {
        background: linear-gradient(
            135deg,
            #3478F6,
            #2563EB
        );
        color: white;
        border: none;
        box-shadow: 0 5px 16px rgba(37, 99, 235, 0.22);
    }

    .stButton > button:hover,
    .stFormSubmitButton > button:hover,
    .stDownloadButton > button:hover {
        border-color: var(--accent-light);
        transform: translateY(-1px);
    }

    /* Text inputs */
    .stTextInput input,
    .stNumberInput input,
    .stTextArea textarea,
    .stDateInput input,
    .stTimeInput input {
        background: #111D30 !important;
        color: #E8EDF7 !important;
        border: 1px solid #2A3A52 !important;
        border-radius: 9px !important;
    }

    .stTextInput input:focus,
    .stNumberInput input:focus,
    .stTextArea textarea:focus {
        border-color: var(--accent) !important;
        box-shadow: 0 0 0 1px var(--accent) !important;
    }

    /* Dropdowns */
    div[data-baseweb="select"] > div {
        background: #111D30;
        border-color: #2A3A52;
        border-radius: 9px;
    }

    /* Forms */
    [data-testid="stForm"] {
        background: rgba(18, 28, 46, 0.55);
        border: 1px solid var(--border);
        border-radius: 14px;
        padding: 20px;
    }

    /* Expanders */
    [data-testid="stExpander"] {
        background: rgba(18, 28, 46, 0.72);
        border: 1px solid var(--border);
        border-radius: 12px;
        overflow: hidden;
    }

    [data-testid="stExpander"] summary {
        font-weight: 650;
    }

    [data-testid="stExpander"] summary:hover {
        color: var(--accent-light);
    }

    /* Tabs */
    .stTabs [data-baseweb="tab-list"] {
        gap: 8px;
        border-bottom: 1px solid var(--border);
    }

    .stTabs [data-baseweb="tab"] {
        border-radius: 8px 8px 0 0;
        padding: 10px 16px;
        font-weight: 600;
    }

    .stTabs [aria-selected="true"] {
        color: var(--accent-light) !important;
        border-bottom-color: var(--accent) !important;
    }

    /* Data tables */
    [data-testid="stDataFrame"] {
        border: 1px solid var(--border);
        border-radius: 12px;
        overflow: hidden;
    }

    /* Alerts */
    [data-testid="stAlert"] {
        border-radius: 11px;
        border: 1px solid var(--border);
    }

    /* Dividers */
    hr {
        border-color: var(--border) !important;
        margin-top: 1.5rem;
        margin-bottom: 1.5rem;
    }

    /* File uploader */
    [data-testid="stFileUploader"] {
        background: rgba(18, 28, 46, 0.55);
        border: 1px dashed #405575;
        border-radius: 12px;
        padding: 12px;
    }

    /* Checkboxes and radio controls */
    .stCheckbox label,
    .stRadio label {
        color: #DCE5F2 !important;
    }

    /* Responsive design */
    @media (max-width: 768px) {
        .block-container {
            padding: 1.2rem 1rem 2rem;
        }

        h1 {
            font-size: 1.8rem !important;
        }

        div[data-testid="stMetric"] {
            padding: 12px;
        }

        div[data-testid="stMetric"] [data-testid="stMetricValue"] {
            font-size: 1.35rem !important;
        }
    }
    </style>
    """,
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------------
# HELPERS
# ---------------------------------------------------------------------

def safe_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        return [str(x).strip() for x in value if str(x).strip()]
    if isinstance(value, str):
        return [x.strip() for x in value.split(",") if x.strip()]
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
                "utf-8-sig", errors="replace"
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
    st.markdown("#### Match assessment")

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
    c.metric("Experience", display_experience(candidate.experience_years))

    st.write("**Email:**", display(candidate.email))
    st.write("**Phone:**", display(candidate.phone))
    st.write("**Location:**", display(candidate.location))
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


# ---------------------------------------------------------------------
# HEADER AND NAVIGATION
# ---------------------------------------------------------------------

st.title("🤖 TalentAI Scout")
st.caption(
    "Your recruitment workspace — from job opening to candidate joining."
)

with st.sidebar:
    st.title("TalentAI Scout")
    st.caption("Recruiter workspace")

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
    )

    st.divider()
    st.caption("AI-assisted screening | Human-led hiring decisions")


# ---------------------------------------------------------------------
# DASHBOARD
# ---------------------------------------------------------------------

if page == "Dashboard":
    st.subheader("Recruitment Dashboard")

    stats = db.get_dashboard_stats()

    metrics = st.columns(5)
    metrics[0].metric("Total jobs", stats["total_jobs"])
    metrics[1].metric("Open jobs", stats["open_jobs"])
    metrics[2].metric("Candidates", stats["total_candidates"])
    metrics[3].metric("Applications", stats["total_applications"])
    metrics[4].metric("Joined", stats["joined"])

    st.divider()

    stage_columns = st.columns(5)
    stage_columns[0].metric("Shortlisted", stats["shortlisted"])
    stage_columns[1].metric("Interviews", stats["interview"])
    stage_columns[2].metric("Selected", stats["selected"])
    stage_columns[3].metric("Offers", stats["offers"])
    stage_columns[4].metric("Pre-joining", stats["pre_joining"])

    st.divider()
    st.subheader("Recent job openings")

    jobs = db.list_jobs()

    if not jobs:
        st.info("No jobs created yet. Go to Job Openings to create your first job.")
    else:
        for job in jobs[:8]:
            applications = db.list_applications(job_id=job.id)

            with st.container(border=True):
                left, middle, right = st.columns([3, 2, 1])

                left.markdown(f"**{job.title}**")
                left.caption(
                    f"{display(job.department)} · {display(job.location)}"
                )

                middle.write(f"Status: **{job.status}**")
                middle.write(f"Applications: **{len(applications)}**")

                right.write(f"Openings: {job.openings}")


# ---------------------------------------------------------------------
# JOB OPENINGS
# ---------------------------------------------------------------------

elif page == "Job Openings":
    st.subheader("Job Openings")

    jobs = get_job_options()

    with st.expander("➕ Create a new job opening", expanded=not jobs):
        with st.form("create_job_form"):
            title = st.text_input("Job title *")
            department = st.text_input("Department")
            location = st.text_input("Location")
            employment_type = st.selectbox(
                "Employment type",
                ["Full-time", "Part-time", "Contract", "Internship", "Other"],
            )

            openings = st.number_input(
                "Number of openings",
                min_value=1,
                max_value=500,
                value=1,
            )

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
                    st.error("Job title and job description are required.")

                elif salary_max and salary_min > salary_max:
                    st.error("Maximum salary cannot be lower than minimum salary.")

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

                            st.success(f"Job created successfully. Job ID: {job_id}")
                            st.rerun()

                    except Exception as exc:
                        st.error(f"Could not create job: {exc}")

    st.divider()
    st.subheader("Manage existing jobs")

    jobs = get_job_options()

    if not jobs:
        st.info("No job openings available.")
    else:
        for job in jobs:
            applications = db.list_applications(job_id=job.id)

            with st.expander(
                f"{job.title} | {job.status} | {len(applications)} applications"
            ):
                left, right = st.columns(2)

                with left:
                    st.write("**Department:**", display(job.department))
                    st.write("**Location:**", display(job.location))
                    st.write("**Employment:**", display(job.employment_type))
                    st.write("**Openings:**", job.openings)

                    st.write("**Experience:**")
                    if job.experience_min is None and job.experience_max is None:
                        st.write("Not specified")
                    elif job.experience_max is None:
                        st.write(f"{job.experience_min}+ years")
                    else:
                        st.write(
                            f"{job.experience_min}–{job.experience_max} years"
                        )

                with right:
                    st.write("**Mandatory requirements**")
                    for requirement in safe_list(job.required_requirements):
                        st.write(f"• {requirement}")

                    st.write("**Preferred requirements**")
                    for requirement in safe_list(job.preferred_requirements):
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
                    index=db.JOB_STATUSES.index(job.status)
                    if job.status in db.JOB_STATUSES else 0,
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


# ---------------------------------------------------------------------
# SCREEN CANDIDATES
# ---------------------------------------------------------------------

elif page == "Screen Candidates":
    st.subheader("Screen Candidates")
    st.caption(
        "Choose a saved job, upload resumes and evaluate candidates against "
        "that job's requirements."
    )

    jobs = [
        job for job in get_job_options()
        if job.status == "Open"
    ]

    if not jobs:
        st.warning("Create an Open job before screening candidates.")
    else:
        selected_job_id = st.selectbox(
            "Select job opening",
            [job.id for job in jobs],
            format_func=lambda job_id: next(
                f"{job.title} (ID: {job.id})"
                for job in jobs if job.id == job_id
            ),
        )

        job = db.get_job(selected_job_id)

        st.markdown(f"### {job.title}")
        st.caption(
            f"{display(job.department)} · {display(job.location)}"
        )

        with st.expander("Review job requirements"):
            st.write("**Mandatory requirements**")
            for item in safe_list(job.required_requirements):
                st.write(f"• {item}")

            st.write("**Preferred requirements — not scored**")
            for item in safe_list(job.preferred_requirements):
                st.write(f"• {item}")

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
                    candidates_to_process.extend(load_demo_candidates())
                except Exception as exc:
                    st.error(f"Could not load demo candidates: {exc}")

            if not candidates_to_process:
                st.warning("Upload at least one readable resume.")
            else:
                progress = st.progress(0)
                status_text = st.empty()

                saved = 0
                skipped = 0
                failed = []

                total = len(candidates_to_process)

                for index, profile in enumerate(candidates_to_process):
                    candidate_name = str(
                        profile.get("name") or f"Candidate {index + 1}"
                    )

                    status_text.write(
                        f"Processing {index + 1} of {total}: {candidate_name}"
                    )

                    try:
                        evaluation = analyze_candidate(
                            profile,
                            safe_list(job.required_requirements),
                            (job.experience_min, job.experience_max),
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
                                "source_type", "Uploaded resume"
                            ),
                            profile_data={
                                key: value
                                for key, value in profile.items()
                                if key not in {"resume_text"}
                                and isinstance(
                                    value,
                                    (str, int, float, bool, list, dict, type(None)),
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
                                "assessment_status", "Completed"
                            ),
                            assessment_coverage=evaluation.get(
                                "assessment_coverage"
                            ),
                            matched_requirements=evaluation.get("matched", []),
                            partial_requirements=evaluation.get("partial", []),
                            missing_requirements=evaluation.get("missing", []),
                            requirement_evidence=evaluation.get(
                                "requirement_details", []
                            ),
                            score_breakdown=evaluation.get(
                                "score_breakdown", {}
                            ),
                            recruiter_notes=evaluation.get(
                                "recruiter_note", ""
                            ),
                        )

                        saved += 1

                    except ValueError as exc:
                        if "already linked" in str(exc).lower():
                            skipped += 1
                        else:
                            failed.append(f"{candidate_name}: {exc}")

                    except Exception as exc:
                        failed.append(f"{candidate_name}: {exc}")

                    progress.progress((index + 1) / total)

                progress.empty()
                status_text.empty()

                st.success(
                    f"Screening complete: {saved} application(s) saved, "
                    f"{skipped} duplicate(s) skipped."
                )

                if failed:
                    with st.expander(f"Items needing attention ({len(failed)})"):
                        for error in failed:
                            st.warning(error)

        st.divider()
        st.subheader("Existing applications for this job")

        applications = db.list_applications(job_id=job.id)

        if not applications:
            st.info("No candidates have been screened for this job yet.")
        else:
            applications.sort(
                key=lambda item: (
                    item.match_score is not None,
                    item.match_score or 0,
                ),
                reverse=True,
            )

            rows = []

            for application in applications:
                rows.append({
                    "Candidate": application.candidate.name,
                    "Stage": application.status,
                    "Match score": get_score_label(application),
                    "Assessment": display(application.assessment_status),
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


# ---------------------------------------------------------------------
# CANDIDATE PIPELINE
# ---------------------------------------------------------------------

elif page == "Candidate Pipeline":
    st.subheader("Candidate Pipeline")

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
                    job.title for job in jobs if job.id == job_id
                )
            ),
        )

        applications = db.list_applications(job_id=selected_job_id)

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

            applications.sort(
                key=lambda item: (
                    item.match_score is not None,
                    item.match_score or 0,
                ),
                reverse=True,
            )

            st.caption(f"{len(applications)} application(s)")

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
                    f"{candidate.name} | {job.title} | "
                    f"{application.status} | {get_score_label(application)}"
                ):
                    show_application_summary(application)

                    st.divider()
                    st.markdown("#### Update recruitment stage")

                    with st.form(
                        f"stage_form_{application.id}"
                    ):
                        new_status = st.selectbox(
                            "Pipeline stage",
                            db.APPLICATION_STATUSES,
                            index=(
                                db.APPLICATION_STATUSES.index(application.status)
                                if application.status in db.APPLICATION_STATUSES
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


# ---------------------------------------------------------------------
# INTERVIEWS AND OFFERS
# ---------------------------------------------------------------------

elif page == "Interviews & Offers":
    st.subheader("Interviews & Offers")

    applications = get_application_options()

    if not applications:
        st.info("Screen candidates before managing interviews and offers.")
    else:
        selected_application_id = st.selectbox(
            "Select candidate application",
            [application.id for application in applications],
            format_func=lambda application_id: next(
                f"{application.candidate.name} — {application.job.title} "
                f"({application.status})"
                for application in applications
                if application.id == application_id
            ),
        )

        application = db.get_application(selected_application_id)
        candidate = application.candidate

        st.markdown(f"### {candidate.name}")
        st.caption(application.job.title)

        interview_tab, offer_tab, joining_tab = st.tabs(
            ["Interview management", "Offer & pre-joining", "Joining confirmation"]
        )

        # Interview management
        with interview_tab:
            st.markdown("#### Schedule an interview")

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
                    round_name = st.text_input("Enter round name")

                interviewer = st.text_input("Interviewer")

                interview_date = st.date_input(
                    "Interview date",
                    value=datetime.now().date(),
                )

                interview_time = st.time_input(
                    "Interview time",
                    value=time(10, 0),
                )

                create_interview_button = st.form_submit_button(
                    "Schedule interview",
                    type="primary",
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
            st.markdown("#### Interview history")

            interviews = db.list_interviews(application.id)

            if not interviews:
                st.info("No interviews scheduled.")
            else:
                for interview in interviews:
                    with st.expander(
                        f"{interview.round_name} — {interview.status}"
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
                                    interview_status_options.index(interview.status)
                                    if interview.status in interview_status_options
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
                                "Save interview feedback"
                            )

                            if save_feedback:
                                db.update_interview(
                                    interview.id,
                                    status=interview_status,
                                    rating=rating or None,
                                    feedback=feedback,
                                )

                                st.success("Interview feedback saved.")
                                st.rerun()

        # Offer and pre-joining
        with offer_tab:
            st.markdown("#### Offer management")

            offer = db.get_offer(application.id)

            with st.form("offer_form"):
                offered_ctc = st.number_input(
                    "Offered annual CTC (₹)",
                    min_value=0.0,
                    value=float(offer.offered_ctc or 0) if offer else 0.0,
                    step=50000.0,
                )

                offer_date = st.date_input(
                    "Offer date",
                    value=(
                        offer.offer_date.date()
                        if offer and offer.offer_date
                        else datetime.now().date()
                    ),
                )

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

                current_offer_status = offer.status if offer else "Draft"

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
                    "\n".join(offer.pre_joining_documents or [])
                    if offer else ""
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
                            offer_date, time.min
                        ),
                        expected_joining_date=datetime.combine(
                            expected_joining, time.min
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
                st.markdown("#### Pre-joining checklist")

                for document in offer.pre_joining_documents or []:
                    st.write(f"• {document}")

                st.caption(
                    "This is a tracking checklist only. "
                    "Actual document collection and verification must be "
                    "handled through an authorized secure process."
                )

        # Actual joining
        with joining_tab:
            st.markdown("#### Confirm actual joining")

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
                ):
                    db.record_joining(
                        application.id,
                        datetime.combine(joining_date, time.min),
                    )

                    st.success("Candidate marked as Joined.")
                    st.rerun()


# ---------------------------------------------------------------------
# ACTIVITY HISTORY
# ---------------------------------------------------------------------

elif page == "Activity History":
    st.subheader("Recruitment Activity History")

    jobs = get_job_options()

    selected_job_id = st.selectbox(
        "Filter activity by job",
        [None] + [job.id for job in jobs],
        format_func=lambda job_id: (
            "All jobs"
            if job_id is None
            else next(
                job.title for job in jobs if job.id == job_id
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
        for activity in activities:
            with st.container(border=True):
                st.write(f"**{activity.action}**")
                st.write(activity.description)
                st.caption(
                    f"{activity.created_at} · "
                    f"Job ID: {display(activity.job_id)} · "
                    f"Application ID: {display(activity.application_id)}"
                )


# ---------------------------------------------------------------------
# FOOTER
# ---------------------------------------------------------------------

st.divider()

st.caption(
    "TalentAI Scout | Persistent recruitment workspace | "
    "Evidence-led AI screening | Human-led hiring decisions"
)

st.caption(
    "AI assessments may be incomplete or incorrect. Verify candidate "
    "information against original documents. Match scores are decision "
    "support, not automatic hiring decisions."
)
