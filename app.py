"""TalentAI Scout — Streamlit user interface."""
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


# ------------------------------- State ------------------------------------
DEFAULTS = {
    "results": [],
    "jd_cache": "",
    "jd_details": {},
    "chat_step": {},
    "chat_history": {},
    "interest_scores": {},
    "active_chat": None,
    "eval_result": None,
    "eval_interest": None,
}
for state_key, default_value in DEFAULTS.items():
    if state_key not in st.session_state:
        st.session_state[state_key] = default_value


# ------------------------------- Helpers ----------------------------------
def display_value(value: Any) -> str:
    return "Not provided" if value is None or value == "" else str(value)


def display_experience(value: Any) -> str:
    if value is None or value == "":
        return "Not provided"
    try:
        return f"{float(value):g} years"
    except (TypeError, ValueError):
        return str(value)


def safe_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        return [str(item) for item in value if str(item).strip()]
    if isinstance(value, str):
        return [part.strip() for part in value.split(",") if part.strip()]
    return []


def make_candidate_id(candidate: dict, index: int = 0) -> str:
    source = str(candidate.get("source_file") or candidate.get("source") or "candidate")
    identity = f"{candidate.get('name', 'Candidate')}|{source}|{index}"
    return hashlib.sha256(identity.encode("utf-8")).hexdigest()[:16]


def read_file(uploaded_file) -> str:
    """Read supported PDF, DOCX and TXT files; raise clear errors."""
    if uploaded_file is None:
        return ""
    extension = os.path.splitext(uploaded_file.name)[1].lower()
    try:
        uploaded_file.seek(0)
        if extension == ".pdf":
            reader = PdfReader(uploaded_file)
            if reader.is_encrypted:
                raise ValueError("PDF is password-protected. Upload an unlocked PDF.")
            content = "\n".join(page.extract_text() or "" for page in reader.pages).strip()
            if not content:
                raise ValueError("No selectable text found. The PDF may be scanned; OCR is not included.")
            return content
        if extension == ".docx":
            document = Document(uploaded_file)
            parts = [p.text.strip() for p in document.paragraphs if p.text.strip()]
            for table in document.tables:
                for row in table.rows:
                    cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                    if cells:
                        parts.append(" | ".join(cells))
            content = "\n".join(parts).strip()
            if not content:
                raise ValueError("No readable text found in the DOCX file.")
            return content
        if extension == ".txt":
            raw = uploaded_file.getvalue()
            try:
                content = raw.decode("utf-8-sig")
            except UnicodeDecodeError:
                content = raw.decode("latin-1")
            if not content.strip():
                raise ValueError("The TXT file is empty.")
            return content.strip()
        raise ValueError("Unsupported file type. Use PDF, DOCX or TXT.")
    except Exception as exc:
        raise ValueError(f"Could not read {uploaded_file.name}: {exc}") from exc


def load_demo_candidates() -> list[dict]:
    """Load candidates.json and label every record as synthetic demo data."""
    path = os.path.join(os.path.dirname(__file__), "candidates.json")
    if not os.path.isfile(path):
        raise FileNotFoundError("candidates.json was not found in the app repository.")
    with open(path, "r", encoding="utf-8") as file:
        data = json.load(file)
    if isinstance(data, dict):
        data = data.get("candidates", data.get("profiles", []))
    if not isinstance(data, list):
        raise ValueError("candidates.json must contain a list or a 'candidates' list.")
    output = []
    for index, item in enumerate(data):
        if not isinstance(item, dict):
            continue
        candidate = dict(item)
        candidate.setdefault("name", f"Demo Candidate {index + 1}")
        candidate.setdefault("skills", [])
        candidate["source_file"] = "candidates.json (synthetic demo data)"
        candidate["source_type"] = "Synthetic demonstration data"
        output.append(candidate)
    return output


def reset_interest_state() -> None:
    st.session_state.chat_step = {}
    st.session_state.chat_history = {}
    st.session_state.interest_scores = {}
    st.session_state.active_chat = None


def build_csv(results: list[dict]) -> bytes:
    output = io.StringIO()
    fields = [
        "rank", "candidate_id", "name", "source", "job_match_score",
        "interest_indicator", "experience", "location", "notice_period",
        "expected_ctc", "matched_requirements", "partial_requirements",
        "missing_requirements", "requirement_evidence", "score_breakdown", "recruiter_note",
    ]
    writer = csv.DictWriter(output, fieldnames=fields)
    writer.writeheader()
    for rank, item in enumerate(results, 1):
        writer.writerow({
            "rank": rank,
            "candidate_id": item.get("candidate_id", ""),
            "name": item.get("name", "Candidate"),
            "source": item.get("source_file", "Not provided"),
            "job_match_score": item.get("match_score", ""),
            "interest_indicator": item.get("interest_score") if item.get("interest_score") is not None else "Not assessed",
            "experience": display_value(item.get("experience")),
            "location": display_value(item.get("location")),
            "notice_period": display_value(item.get("notice_period")),
            "expected_ctc": display_value(item.get("expected_ctc")),
            "matched_requirements": "; ".join(safe_list(item.get("matched"))),
            "partial_requirements": "; ".join(safe_list(item.get("partial"))),
            "missing_requirements": "; ".join(safe_list(item.get("missing"))),
            "requirement_evidence": json.dumps(item.get("requirement_details", []), ensure_ascii=False),
            "score_breakdown": json.dumps(item.get("score_breakdown", {}), ensure_ascii=False),
            "recruiter_note": item.get("note", ""),
        })
    return output.getvalue().encode("utf-8-sig")


def score_breakdown(breakdown: dict) -> None:
    st.write(f"**Mandatory requirements:** {breakdown.get('skills', 0)} / {70 if breakdown.get('experience') is not None else 100} points")
    if breakdown.get("experience") is None:
        st.write("**Experience:** Not included; mandatory requirements were normalized to 100.")
    else:
        st.write(f"**Explicit experience:** {breakdown.get('experience')} / 30 points")


def show_requirement_details(details: list[dict]) -> None:
    if not details:
        st.info("No requirement-level evidence was returned.")
        return
    for detail in details:
        status = str(detail.get("status", "missing")).lower()
        icon = {"matched": "✅", "partial": "🟡", "missing": "⚪"}.get(status, "⚪")
        st.markdown(f"**{icon} {detail.get('requirement', 'Requirement')}** — {status.title()}")
        evidence = detail.get("evidence")
        if evidence:
            st.caption(f"Evidence note: {evidence}")
        elif status == "missing":
            st.caption("No supporting evidence was identified in the supplied candidate data.")


def render_interest_assessment(candidate_id: str, candidate_name: str) -> None:
    """Collect actual responses; interest never enters the ranking calculation."""
    st.markdown("#### Separate candidate interest assessment")
    st.caption("Only submit responses actually provided by the candidate. This indicator does not affect job-match score or rank.")
    questions = [str(q) for q in INTEREST_QUESTIONS]
    if not questions:
        st.warning("No interest questions are configured.")
        return
    step = st.session_state.chat_step.get(candidate_id, 0)
    history = st.session_state.chat_history.get(candidate_id, [])
    if history:
        with st.expander("View recorded candidate responses"):
            for entry in history:
                st.write(f"**Q:** {entry['question']}")
                st.write(f"**A:** {entry['answer']}")
                st.caption(f"Assessment: {entry.get('sentiment', 'Not assessed')}")
                st.write(f"Follow-up: {entry.get('followup', '')}")
    if step >= len(questions):
        score = st.session_state.interest_scores.get(candidate_id)
        if score is not None:
            st.metric("Separate interest indicator", f"{score}/100")
        st.success("Configured interest questions have been completed.")
        if st.button("Restart interest questions", key=f"restart_interest_{candidate_id}"):
            st.session_state.chat_step[candidate_id] = 0
            st.session_state.chat_history[candidate_id] = []
            st.session_state.interest_scores.pop(candidate_id, None)
            st.rerun()
        return
    question = questions[step]
    st.write(f"**Question {step + 1} of {len(questions)}:** {question}")
    with st.form(f"interest_form_{candidate_id}_{step}", clear_on_submit=True):
        answer = st.text_area("Candidate's actual response", placeholder="Enter the response given by the candidate...")
        submitted = st.form_submit_button("Submit response", type="primary")
    if submitted:
        if not answer.strip():
            st.warning("Enter the candidate's response before submitting.")
        else:
            try:
                assessment = ai_assess_interest(candidate_name, question, answer.strip(), history)
                previous = st.session_state.interest_scores.get(candidate_id, 50)
                delta = max(-10, min(10, int(assessment.get("interest_delta", 0))))
                current = max(0, min(100, previous + delta))
                history.append({
                    "question": question,
                    "answer": answer.strip(),
                    "sentiment": assessment.get("sentiment", "neutral"),
                    "followup": assessment.get("ai_followup", "Thank you for sharing."),
                })
                st.session_state.chat_history[candidate_id] = history
                st.session_state.chat_step[candidate_id] = step + 1
                st.session_state.interest_scores[candidate_id] = current
                for result in st.session_state.results:
                    if result.get("candidate_id") == candidate_id:
                        result["interest_score"] = current
                st.success(f"Response recorded. Separate interest indicator: {current}/100.")
                st.caption(f"Assessment method: {assessment.get('assessment_method', 'Fallback')}")
                st.write(assessment.get("ai_followup", "Thank you for sharing."))
                st.rerun()
            except Exception as exc:
                st.error(f"Interest assessment failed: {exc}")


def show_candidate_result(item: dict, rank: int | None = None) -> None:
    candidate_id = item["candidate_id"]
    interest = f"{item['interest_score']}/100" if item.get("interest_score") is not None else "Not assessed"
    heading = f"{('#' + str(rank) + ' ') if rank else ''}{item.get('name', 'Candidate')} | Job Match: {item.get('match_score', 0):.1f}%"
    with st.expander(heading, expanded=(rank == 1)):
        col1, col2, col3 = st.columns(3)
        col1.metric("Job Match Score", f"{item.get('match_score', 0):.1f}%")
        col2.metric("Interest (separate)", interest)
        col3.metric("Experience", display_experience(item.get("experience")))
        st.write("**Source:**", item.get("source_file", "Not provided"))
        if item.get("source_type") == "Synthetic demonstration data":
            st.warning("Synthetic demonstration profile — not a real applicant or resume.")
        st.write("**Recruiter insight**")
        st.write(item.get("note", "No explanation available."))
        left, right = st.columns(2)
        with left:
            st.write("**Matched requirements**")
            st.write(", ".join(safe_list(item.get("matched"))) or "None identified")
            st.write("**Partial requirements**")
            st.write(", ".join(safe_list(item.get("partial"))) or "None identified")
        with right:
            st.write("**Missing / not evidenced**")
            st.write(", ".join(safe_list(item.get("missing"))) or "None identified")
            st.write("**Candidate information**")
            st.write("Location:", display_value(item.get("location")))
            st.write("Notice period:", display_value(item.get("notice_period")))
            st.write("Expected CTC:", display_value(item.get("expected_ctc")))
        with st.expander("Requirement-level assessment and score breakdown"):
            show_requirement_details(item.get("requirement_details", []))
            score_breakdown(item.get("score_breakdown", {}))
        if item.get("extraction_warning"):
            st.warning(item["extraction_warning"])
        render_interest_assessment(candidate_id, item.get("name", "Candidate"))


def evaluate_one_candidate(candidate: dict, jd_details: dict) -> dict:
    evaluation = analyze_candidate(
        candidate,
        jd_details["required_requirements"],
        (jd_details.get("exp_min"), jd_details.get("exp_max")),
        jd_details.get("role", "Not identified"),
    )
    result = dict(candidate)
    result.update({
        "match_score": evaluation["match_score"],
        "interest_score": None,
        "matched": evaluation["matched"],
        "partial": evaluation["partial"],
        "missing": evaluation["missing"],
        "requirement_details": evaluation["requirement_details"],
        "score_breakdown": evaluation["score_breakdown"],
        "note": evaluation["recruiter_note"],
        "role": evaluation.get("role", "Not identified"),
    })
    result["candidate_id"] = make_candidate_id(result)
    return result


# -------------------------------- Header -----------------------------------
st.title("🤖 TalentAI Scout")
st.caption("AI-assisted job-description analysis and evidence-led candidate matching")
st.markdown("📄 Job Description → 🧠 Requirement Extraction → 🎯 Job Match → 💬 Candidate Responses → 📊 Separate Interest Assessment")
st.info("Ranking is determined by Job Match Score only. Interest is assessed separately from actual candidate responses. Human review is required.")
if gemini_available():
    st.success("Optional Gemini integration is configured. Deterministic scoring remains the basis of candidate ranking.")
else:
    st.warning("Gemini is not configured. Requirement extraction, profile extraction and scoring use deterministic logic; interest assessment uses a conservative fallback.")

tab_bulk, tab_single = st.tabs(["🔎 Find & Rank Candidates", "📄 Evaluate Single Candidate"])


# ============================ BULK SCREENING ==============================
with tab_bulk:
    if st.session_state.active_chat:
        active_id = st.session_state.active_chat
        active_candidate = next((x for x in st.session_state.results if x.get("candidate_id") == active_id), None)
        if active_candidate is None:
            st.session_state.active_chat = None
            st.rerun()
        st.subheader(f"Candidate engagement: {active_candidate.get('name', 'Candidate')}")
        st.metric("Job Match Score (unchanged by interest)", f"{active_candidate.get('match_score', 0):.1f}%")
        render_interest_assessment(active_id, active_candidate.get("name", "Candidate"))
        if st.button("← Back to candidate results", key="back_from_engagement"):
            st.session_state.active_chat = None
            st.rerun()
    else:
        left, right = st.columns([2, 1])
        with left:
            st.subheader("Job description")
            jd_file = st.file_uploader("Upload JD (PDF / DOCX / TXT)", type=["pdf", "docx", "txt"], key="bulk_jd_file")
            jd_paste = st.text_area("Or paste the job description", height=190, key="bulk_jd_text", value=st.session_state.jd_cache)
            jd_text = read_file(jd_file) if jd_file else jd_paste
            st.subheader("Candidate resumes")
            resume_files = st.file_uploader("Upload multiple resumes", type=["pdf", "docx", "txt"], accept_multiple_files=True, key="bulk_resume_files")
            use_demo = st.checkbox("Include synthetic candidates from candidates.json", value=not bool(resume_files), key="include_demo")
        with right:
            st.subheader("Screening settings")
            top_n = st.slider("Top N candidates to display", 1, 50, 10, key="bulk_top_n")
            min_score = st.slider("Minimum Job Match Score", 0, 100, 0, key="bulk_min_score")
            st.caption("Preferred requirements are reported separately and do not affect the score.")
        if st.button("🔍 Analyze Job & Rank Candidates", type="primary", use_container_width=True, key="bulk_run"):
            st.session_state.results = []
            st.session_state.jd_details = {}
            st.session_state.jd_cache = jd_text
            reset_interest_state()
            if not jd_text.strip():
                st.error("Please enter or upload a job description.")
            else:
                try:
                    jd_details = extract_requirement_details(jd_text)
                    if not jd_details.get("required_requirements"):
                        st.error("No mandatory requirements could be identified. Add clear required skills or qualifications to the job description.")
                    else:
                        candidates = []
                        if resume_files:
                            for upload in resume_files:
                                try:
                                    resume_text = read_file(upload)
                                    profile = extract_candidate_profile(resume_text, upload.name)
                                    profile["source_file"] = upload.name
                                    profile["source_type"] = "Uploaded resume"
                                    candidates.append(profile)
                                except Exception as exc:
                                    st.warning(str(exc))
                        if use_demo:
                            try:
                                candidates.extend(load_demo_candidates())
                            except Exception as exc:
                                st.warning(str(exc))
                        if not candidates:
                            st.error("No readable candidates were available. Upload resumes or enable synthetic demo candidates.")
                        else:
                            completed, failed = [], []
                            progress = st.progress(0)
                            status = st.empty()
                            for index, candidate in enumerate(candidates):
                                status.write(f"Evaluating {index + 1}/{len(candidates)}: {candidate.get('name', 'Candidate')}")
                                try:
                                    completed.append(evaluate_one_candidate(candidate, jd_details))
                                except Exception as exc:
                                    failed.append(f"{candidate.get('name', 'Candidate')}: {exc}")
                                progress.progress((index + 1) / len(candidates))
                            progress.empty()
                            status.empty()
                            # IMPORTANT: rank only by match_score; interest is not part of this key.
                            completed.sort(key=lambda x: float(x.get("match_score", 0)), reverse=True)
                            st.session_state.results = completed
                            st.session_state.jd_details = jd_details
                            if failed:
                                with st.expander(f"Candidates needing review ({len(failed)})"):
                                    for error in failed:
                                        st.warning(error)
                            if completed:
                                st.success(f"Evaluated {len(completed)} candidate(s).")
                                st.rerun()
                            else:
                                st.error("No candidates were successfully evaluated. Check the error messages and input files.")
                except Exception as exc:
                    st.error(f"Analysis failed: {exc}")

        if st.session_state.jd_details:
            with st.expander("View extracted job requirements", expanded=True):
                details = st.session_state.jd_details
                st.write("**Detected role:**", details.get("role", "Not identified"))
                exp_min, exp_max = details.get("exp_min"), details.get("exp_max")
                if exp_min is None and exp_max is None:
                    st.write("**Explicit experience requirement:** Not identified")
                elif exp_max is None:
                    st.write(f"**Explicit experience requirement:** {exp_min}+ years")
                else:
                    st.write(f"**Explicit experience requirement:** {exp_min}–{exp_max} years")
                st.write("**Mandatory requirements**")
                for requirement in details.get("required_requirements", []):
                    st.write(f"• {requirement}")
                st.write("**Preferred requirements (not scored)**")
                preferred = details.get("preferred_requirements", [])
                if preferred:
                    for requirement in preferred:
                        st.write(f"• {requirement}")
                else:
                    st.write("None identified")
                st.caption("Extraction method: deterministic. Verify that the parser captured the requirements correctly.")

        if st.session_state.results:
            results = st.session_state.results
            filtered = [item for item in results if float(item.get("match_score", 0)) >= min_score][:top_n]
            st.divider()
            st.subheader(f"🏆 Candidate shortlist ({len(filtered)} shown)")
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("Total evaluated", len(results))
            c2.metric("Highest Job Match", f"{results[0]['match_score']:.1f}%")
            c3.metric("Average shown", f"{(sum(x['match_score'] for x in filtered) / len(filtered)):.1f}%" if filtered else "—")
            c4.metric("At least 70%", sum(1 for x in filtered if x["match_score"] >= 70))
            st.download_button("⬇️ Download CSV results", data=build_csv(filtered), file_name="talentai_candidate_results.csv", mime="text/csv", key="bulk_csv")
            if not filtered:
                st.info("No candidates meet the selected minimum score.")
            for rank, item in enumerate(filtered, 1):
                show_candidate_result(item, rank)


# ============================ SINGLE CANDIDATE ============================
with tab_single:
    st.subheader("Evaluate one candidate")
    col_jd, col_resume = st.columns(2)
    with col_jd:
        jd_single_file = st.file_uploader("Upload job description", type=["pdf", "docx", "txt"], key="single_jd_file")
        jd_single_text = st.text_area("Or paste job description", height=200, key="single_jd_text")
        jd_single = read_file(jd_single_file) if jd_single_file else jd_single_text
    with col_resume:
        resume_single_file = st.file_uploader("Upload candidate resume", type=["pdf", "docx", "txt"], key="single_resume_file")
        resume_single_text = st.text_area("Or paste resume text", height=200, key="single_resume_text")
        resume_single = read_file(resume_single_file) if resume_single_file else resume_single_text
    if st.button("🎯 Evaluate candidate", type="primary", key="single_evaluate"):
        st.session_state.eval_result = None
        st.session_state.eval_interest = None
        if not jd_single.strip() or not resume_single.strip():
            st.warning("Please provide both a job description and a resume.")
        else:
            try:
                with st.spinner("Evaluating candidate..."):
                    result = analyze(jd_single, resume_single)
                    profile = result.get("candidate_profile", {})
                    result["candidate_id"] = make_candidate_id(profile)
                    result["name"] = profile.get("name", "Candidate")
                    result["source_file"] = profile.get("source_file", "Pasted/uploaded resume")
                    result["experience"] = profile.get("experience")
                    result["location"] = profile.get("location")
                    result["notice_period"] = profile.get("notice_period")
                    result["expected_ctc"] = profile.get("expected_ctc")
                    result["interest_score"] = None
                    result["note"] = result.get("recruiter_note", "No insight available.")
                    st.session_state.eval_result = result
            except Exception as exc:
                st.error(f"Evaluation failed: {exc}")
    if st.session_state.eval_result:
        result = st.session_state.eval_result
        st.divider()
        st.success("Candidate evaluation completed.")
        a, b, c = st.columns(3)
        a.metric("Job Match Score", f"{result.get('match_score', 0):.1f}%")
        b.metric("Candidate", result.get("name", "Candidate"))
        c.metric("Experience", display_experience(result.get("experience")))
        st.write("**Recruiter insight**")
        st.write(result.get("note", "No insight available."))
        st.write("**Requirement assessment**")
        show_requirement_details(result.get("requirement_details", []))
        score_breakdown(result.get("score_breakdown", {}))
        if result.get("candidate_profile", {}).get("extraction_warning"):
            st.warning(result["candidate_profile"]["extraction_warning"])
        st.divider()
        st.markdown("### Separate interest assessment")
        st.caption("This is not included in the Job Match Score.")
        with st.form("single_interest_form", clear_on_submit=True):
            single_question = st.selectbox("Question", INTEREST_QUESTIONS, key="single_interest_question")
            single_answer = st.text_area("Candidate's actual response", key="single_interest_answer")
            single_submitted = st.form_submit_button("Assess response")
        if single_submitted:
            if not single_answer.strip():
                st.warning("Enter the candidate's actual response.")
            else:
                try:
                    assessment = ai_assess_interest(result.get("name", "Candidate"), single_question, single_answer.strip(), [])
                    st.session_state.eval_interest = assessment
                    st.success(f"Sentiment: {assessment.get('sentiment', 'neutral').title()}")
                    st.write(assessment.get("ai_followup", "Thank you for sharing."))
                    st.caption("Separate qualitative indicator only; it does not change the match score.")
                except Exception as exc:
                    st.error(f"Interest assessment failed: {exc}")
        if st.session_state.eval_interest:
            st.write("**Latest response assessment:**", st.session_state.eval_interest.get("sentiment", "neutral").title())
        st.download_button("Download single-candidate CSV", data=build_csv([result]), file_name="talentai_single_candidate.csv", mime="text/csv", key="single_csv")
        if st.button("Clear evaluation", key="clear_single"):
            st.session_state.eval_result = None
            st.session_state.eval_interest = None
            st.rerun()


st.divider()
st.caption("TalentAI Scout | AI-assisted candidate evaluation | Job Match Score determines ranking | Human review required")
st.caption("AI outputs may be incomplete or incorrect. Verify candidate claims and evidence against the original resume before making decisions.")
