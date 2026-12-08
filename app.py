
import csv
import io
import json
import os
import hashlib

import streamlit as st
from docx import Document
from pypdf import PdfReader

from brain import (
    analyze,
    analyze_candidate,
    extract_requirements,
    extract_candidate_profile,
    ai_assess_interest,
)

# --------------------------------------------------
# PAGE CONFIGURATION
# --------------------------------------------------

st.set_page_config(
    page_title="TalentAI Scout",
    layout="wide",
    page_icon="🤖",
)

st.markdown("""
<style>
.stApp {
    background-color: #0f172a;
}
section[data-testid="stSidebar"] {
    background-color: #1e293b;
}
div[data-testid="stMetric"] {
    background-color: #1e293b;
    padding: 14px;
    border-radius: 10px;
}
button[kind="primary"] {
    background: #4f46e5 !important;
    color: white !important;
}
</style>
""", unsafe_allow_html=True)


# --------------------------------------------------
# SESSION STATE
# --------------------------------------------------

DEFAULTS = {
    "results": [],
    "jd_cache": "",
    "req_skills": [],
    "req_exp": (None, None),
    "req_role": "",
    "chat_step": {},
    "chat_history": {},
    "interest_scores": {},
    "active_chat": None,
    "eval_result": None,
    "eval_interest": None,
}

for key, value in DEFAULTS.items():
    if key not in st.session_state:
        st.session_state[key] = value


# --------------------------------------------------
# HELPER FUNCTIONS
# --------------------------------------------------

def display_value(value):
    if value is None or value == "":
        return "Not provided"
    return str(value)


def display_experience(value):
    if value is None:
        return "Not provided"
    return f"{value:g} years"


def read_file(uploaded_file):
    """Extract text from PDF, DOCX or TXT files."""

    if uploaded_file is None:
        return ""

    extension = os.path.splitext(uploaded_file.name)[1].lower()

    try:
        uploaded_file.seek(0)

        if extension == ".pdf":
            reader = PdfReader(uploaded_file)
            return "\n".join(
                page.extract_text() or ""
                for page in reader.pages
            )

        if extension == ".docx":
            document = Document(uploaded_file)
            paragraphs = [p.text for p in document.paragraphs]

            for table in document.tables:
                for row in table.rows:
                    paragraphs.append(
                        " | ".join(cell.text for cell in row.cells)
                    )

            return "\n".join(paragraphs)

        if extension == ".txt":
            return uploaded_file.read().decode(
                "utf-8",
                errors="replace"
            )

        return ""

    except Exception as error:
        st.warning(
            f"Could not read {uploaded_file.name}: {error}"
        )
        return ""


def make_candidate_id(candidate, index):
    """Create a unique identifier, even for duplicate names."""

    original = candidate.get("candidate_id")

    if original:
        return str(original)

    identity = (
        f"{candidate.get('name', 'Candidate')}-"
        f"{candidate.get('source_file', 'demo')}-"
        f"{index}"
    )

    return hashlib.sha256(
        identity.encode("utf-8")
    ).hexdigest()[:16]


def load_demo_candidates():
    """Load the synthetic demonstration dataset."""

    path = "candidates.json"

    if not os.path.exists(path):
        raise FileNotFoundError(
            "candidates.json was not found in the repository."
        )

    with open(path, "r", encoding="utf-8") as file:
        data = json.load(file)

    if isinstance(data, dict):
        data = data.get("candidates", [])

    if not isinstance(data, list):
        raise ValueError(
            "candidates.json must contain a list of candidates."
        )

    return data


def format_experience_range(exp_range):
    minimum, maximum = exp_range

    if minimum is None and maximum is None:
        return "Not specified"

    if minimum is None:
        return f"Up to {maximum:g} years"

    if maximum is None:
        return f"{minimum:g}+ years"

    if minimum == maximum:
        return f"{minimum:g} years"

    return f"{minimum:g}–{maximum:g} years"


def reset_chat_state():
    st.session_state.chat_step = {}
    st.session_state.chat_history = {}
    st.session_state.interest_scores = {}
    st.session_state.active_chat = None


def build_csv(results):
    output = io.StringIO()

    fields = [
        "rank",
        "name",
        "match_score",
        "interest_score",
        "experience",
        "location",
        "notice_period",
        "expected_ctc",
        "matched_skills",
        "missing_skills",
        "recruiter_note",
    ]

    writer = csv.DictWriter(
        output,
        fieldnames=fields
    )

    writer.writeheader()

    for rank, candidate in enumerate(results, 1):
        writer.writerow({
            "rank": rank,
            "name": candidate["name"],
            "match_score": candidate["match_score"],
            "interest_score": (
                candidate["interest_score"]
                if candidate["interest_score"] is not None
                else "Not assessed"
            ),
            "experience": display_value(candidate["experience"]),
            "location": display_value(candidate["location"]),
            "notice_period": display_value(candidate["notice_period"]),
            "expected_ctc": display_value(candidate["expected_ctc"]),
            "matched_skills": ", ".join(candidate["matched"]),
            "missing_skills": ", ".join(candidate["missing"]),
            "recruiter_note": candidate["note"],
        })

    return output.getvalue()


# --------------------------------------------------
# HEADER
# --------------------------------------------------

st.title("🤖 TalentAI Scout")

st.caption(
    "AI-powered intelligent hiring and candidate matching system"
)

st.markdown(
    "📄 Job Description → 🧠 AI Parsing → "
    "🎯 Job Matching → 💬 Candidate Engagement → 📊 Interest Assessment"
)

st.info(
    "Candidate rankings are based only on job-match scores. "
    "Interest is assessed separately after candidate responses. "
    "All AI results require human recruiter review."
)

st.divider()

tab1, tab2 = st.tabs([
    "🔍 Find & Rank Candidates",
    "🎯 Evaluate Single Candidate"
])


# ==================================================
# TAB 1 — MULTIPLE CANDIDATE SCREENING
# ==================================================

with tab1:

    if st.session_state.active_chat:

        candidate_id = st.session_state.active_chat

        candidate = next(
            (
                item for item in st.session_state.results
                if item["candidate_id"] == candidate_id
            ),
            None
        )

        if candidate is None:
            st.session_state.active_chat = None
            st.rerun()

        st.subheader(
            f"💬 Candidate Engagement: {candidate['name']}"
        )

        st.write(
            f"Job Match: {candidate['match_score']}% | "
            f"Experience: {display_experience(candidate['experience'])} | "
            f"Location: {display_value(candidate['location'])}"
        )

        st.divider()

        questions = [
            "Are you currently open to exploring new opportunities?",
            "Would you be open to relocating for this role?",
            "What is your current CTC and expected package?",
            "What is your notice period or earliest joining date?",
            "What interests you most about this role?",
        ]

        step = st.session_state.chat_step.get(candidate_id, 0)

        history = st.session_state.chat_history.get(
            candidate_id, []
        )

        for message in history:
            if message["role"] == "user":
                st.chat_message("user").write(message["text"])
            else:
                st.chat_message("assistant").write(message["text"])

        if step < len(questions):

            question = questions[step]

            st.chat_message("assistant").write(
                f"Question {step + 1}/{len(questions)}: {question}"
            )

            with st.form(
                key=f"chat_form_{candidate_id}_{step}",
                clear_on_submit=True
            ):

                answer = st.text_input(
                    "Candidate response",
                    placeholder="Type the candidate's response..."
                )

                send = st.form_submit_button(
                    "Send response",
                    type="primary"
                )

            if send:

                if not answer.strip():
                    st.warning("Please enter a response.")
                else:

                    with st.spinner("Assessing candidate response..."):

                        assessment = ai_assess_interest(
                            candidate["name"],
                            question,
                            answer,
                            history
                        )

                    # Start the interest score only after
                    # the first actual candidate response.
                    previous_score = st.session_state.interest_scores.get(
                        candidate_id, 50
                    )

                    delta = assessment.get("interest_delta", 0)

                    new_score = max(
                        0,
                        min(100, previous_score + delta)
                    )

                    st.session_state.interest_scores[
                        candidate_id
                    ] = new_score

                    history.append({
                        "role": "user",
                        "text": f"{question}\n{answer}"
                    })

                    history.append({
                        "role": "assistant",
                        "text": assessment.get(
                            "ai_followup",
                            "Thank you for sharing."
                        )
                    })

                    st.session_state.chat_history[
                        candidate_id
                    ] = history

                    st.session_state.chat_step[
                        candidate_id
                    ] = step + 1

                    for item in st.session_state.results:
                        if item["candidate_id"] == candidate_id:
                            item["interest_score"] = new_score
                            break

                    st.rerun()

        else:

            score = st.session_state.interest_scores.get(
                candidate_id
            )

            st.success("Candidate engagement completed.")

            if score is not None:
                st.metric("Separate Interest Assessment", f"{score}%")

            st.caption(
                "This assessment does not change the job-match ranking."
            )

        if st.button(
            "⬅️ Back to Candidate Results",
            key="back_to_results"
        ):
            st.session_state.active_chat = None
            st.rerun()

    else:

        col1, col2 = st.columns([2, 1])

        with col1:

            st.subheader("📄 Job Description")

            jd_file = st.file_uploader(
                "Upload JD (PDF / DOCX / TXT)",
                type=["pdf", "docx", "txt"],
                key="jd_upload"
            )

            jd_text = st.text_area(
                "Or paste the job description",
                height=180,
                key="jd_paste",
                placeholder="Paste the complete job description here..."
            )

            jd = read_file(jd_file) if jd_file else jd_text

            st.subheader("📋 Candidate Resumes")

            resume_files = st.file_uploader(
                "Upload multiple resumes",
                type=["pdf", "docx", "txt"],
                accept_multiple_files=True,
                key="bulk_resume_upload"
            )

        with col2:

            st.subheader("⚙️ Settings")

            top_n = st.slider(
                "Top N candidates",
                min_value=3,
                max_value=20,
                value=10
            )

            min_score = st.slider(
                "Minimum job-match score",
                min_value=0,
                max_value=100,
                value=0
            )

            st.caption(
                "If no resumes are uploaded, synthetic demo candidates "
                "from candidates.json will be used."
            )

        if st.button(
            "🔍 Find & Rank Candidates",
            type="primary",
            key="find_btn"
        ):

            if not jd or not jd.strip():
                st.warning("Please provide a job description.")

            else:

                try:

                    with st.spinner(
                        "Parsing job description and evaluating candidates..."
                    ):

                        req_skills, req_exp, req_role = (
                            extract_requirements(jd)
                        )

                        st.session_state.req_skills = req_skills
                        st.session_state.req_exp = req_exp
                        st.session_state.req_role = req_role
                        st.session_state.jd_cache = jd

                        if resume_files:

                            candidates = []

                            for file in resume_files:

                                resume_text = read_file(file)

                                if not resume_text.strip():
                                    st.warning(
                                        f"No readable text found in {file.name}. "
                                        "The file was skipped."
                                    )
                                    continue

                                profile = extract_candidate_profile(
                                    resume_text,
                                    file.name
                                )

                                profile["source_file"] = file.name

                                if (
                                    not profile.get("skills")
                                    and profile.get("experience") is None
                                ):
                                    st.warning(
                                        f"Insufficient candidate information "
                                        f"extracted from {file.name}."
                                    )

                                candidates.append(profile)

                        else:
                            candidates = load_demo_candidates()

                        if not candidates:
                            st.error("No candidates were available.")
                            st.stop()

                        results = []
                        progress = st.progress(0)

                        for index, candidate in enumerate(candidates):

                            candidate = dict(candidate)

                            candidate_id = make_candidate_id(
                                candidate,
                                index
                            )

                            evaluation = analyze_candidate(
                                candidate,
                                req_skills,
                                req_exp,
                                req_role
                            )

                            results.append({
                                "candidate_id": candidate_id,
                                "name": candidate.get(
                                    "name", "Candidate"
                                ),
                                "experience": candidate.get(
                                    "experience"
                                ),
                                "location": candidate.get(
                                    "location", "Not provided"
                                ),
                                "notice_period": candidate.get(
                                    "notice_period", "Not provided"
                                ),
                                "expected_ctc": candidate.get(
                                    "expected_ctc", "Not provided"
                                ),
                                "match_score": evaluation["match_score"],
                                "interest_score": None,
                                "matched": evaluation["matched"],
                                "missing": evaluation["missing"],
                                "score_breakdown": evaluation.get(
                                    "score_breakdown", {}
                                ),
                                "note": evaluation["recruiter_note"],
                            })

                            progress.progress(
                                (index + 1) / len(candidates)
                            )

                        # Ranking uses ONLY the job-match score.
                        results.sort(
                            key=lambda item: item["match_score"],
                            reverse=True
                        )

                        st.session_state.results = results

                        reset_chat_state()

                        progress.empty()

                    st.success(
                        f"Successfully evaluated {len(results)} candidates."
                    )

                    st.rerun()

                except Exception as error:

                    st.error(
                        f"Candidate evaluation failed: {error}"
                    )

        # --------------------------------------------------
        # RESULTS
        # --------------------------------------------------

        if st.session_state.results:

            results = st.session_state.results

            filtered = [
                item for item in results
                if item["match_score"] >= min_score
            ][:top_n]

            st.divider()

            st.subheader(
                f"🏆 Candidate Shortlist ({len(filtered)} shown)"
            )

            c1, c2, c3, c4 = st.columns(4)

            c1.metric("Total Analyzed", len(results))

            c2.metric(
                "Highest Match",
                f"{results[0]['match_score']}%"
            )

            average = (
                sum(item["match_score"] for item in filtered)
                / len(filtered)
                if filtered else 0
            )

            c3.metric("Average Match", f"{average:.1f}%")

            c4.metric(
                "Above 70% Match",
                sum(
                    1 for item in filtered
                    if item["match_score"] > 70
                )
            )

            st.download_button(
                "⬇️ Download Results as CSV",
                data=build_csv(filtered),
                file_name="talentai_candidate_results.csv",
                mime="text/csv"
            )

            if not filtered:
                st.info(
                    "No candidates meet the selected minimum score."
                )

            for rank, item in enumerate(filtered, 1):

                medal = (
                    "🥇" if rank == 1
                    else "🥈" if rank == 2
                    else "🥉" if rank == 3
                    else f"#{rank}"
                )

                interest = (
                    f"{item['interest_score']}%"
                    if item["interest_score"] is not None
                    else "Not assessed"
                )

                with st.expander(
                    f"{medal} {item['name']} | "
                    f"Match: {item['match_score']}% | "
                    f"Interest: {interest}"
                ):

                    a, b, c = st.columns(3)

                    a.metric(
                        "🎯 Job Match",
                        f"{item['match_score']}%"
                    )

                    b.metric(
                        "💡 Interest",
                        interest
                    )

                    c.metric(
                        "📅 Experience",
                        display_experience(item["experience"])
                    )

                    st.write("**Recruiter Insight**")
                    st.write(item["note"])

                    st.write(
                        "**Location:**",
                        display_value(item["location"])
                    )

                    st.write(
                        "**Notice Period:**",
                        display_value(item["notice_period"])
                    )

                    st.write(
                        "**Expected CTC:**",
                        display_value(item["expected_ctc"])
                    )

                    st.write("**Matched Skills**")
                    st.write(
                        ", ".join(item["matched"])
                        if item["matched"]
                        else "None identified"
                    )

                    st.write("**Skills to Verify / Missing**")
                    st.write(
                        ", ".join(item["missing"])
                        if item["missing"]
                        else "None identified"
                    )

                    st.write("**Score Breakdown**")

                    breakdown = item["score_breakdown"]

                    st.write(
                        f"Skills: {breakdown.get('skills', 0)} points"
                    )

                    exp_points = breakdown.get("experience")

                    st.write(
                        "Experience: "
                        + (
                            f"{exp_points} points"
                            if exp_points is not None
                            else "Not available"
                        )
                    )

                    if st.button(
                        f"💬 Engage with {item['name']}",
                        key=f"engage_{item['candidate_id']}"
                    ):

                        st.session_state.active_chat = (
                            item["candidate_id"]
                        )

                        st.rerun()


# ==================================================
# TAB 2 — SINGLE CANDIDATE EVALUATION
# ==================================================

with tab2:

    st.subheader("🎯 Evaluate a Single Candidate")

    left, right = st.columns(2)

    with left:

        st.write("**📄 Job Description**")

        jd2_file = st.file_uploader(
            "Upload job description",
            type=["pdf", "docx", "txt"],
            key="jd2_upload"
        )

        jd2_text = st.text_area(
            "Or paste job description",
            height=180,
            key="jd2_paste"
        )

        jd2 = read_file(jd2_file) if jd2_file else jd2_text

    with right:

        st.write("**📋 Candidate Resume**")

        resume_file = st.file_uploader(
            "Upload candidate resume",
            type=["pdf", "docx", "txt"],
            key="res_upload"
        )

        resume_text = st.text_area(
            "Or paste resume",
            height=180,
            key="res_paste"
        )

        resume = (
            read_file(resume_file)
            if resume_file
            else resume_text
        )

    if st.button(
        "🎯 Evaluate Candidate",
        type="primary",
        key="eval_btn"
    ):

        if not jd2.strip() or not resume.strip():
            st.warning(
                "Please provide both the job description and resume."
            )

        else:

            try:

                with st.spinner("Evaluating candidate..."):

                    result = analyze(jd2, resume)

                    st.session_state.eval_result = result
                    st.session_state.eval_interest = None

            except Exception as error:

                st.error(f"Evaluation failed: {error}")

    if st.session_state.eval_result:

        result = st.session_state.eval_result

        st.divider()

        st.success("Candidate evaluation completed.")

        a, b = st.columns(2)

        a.metric(
            "🎯 Job Match Score",
            f"{result['match_score']}%"
        )

        b.metric(
            "Detected Role",
            result.get("role", "Not identified")
        )

        st.write("**Recruiter Insight**")
        st.write(result["recruiter_note"])

        profile = result.get("candidate_profile", {})

        st.write("**Candidate:**", profile.get("name", "Candidate"))

        st.write(
            "**Experience:**",
            display_experience(profile.get("experience"))
        )

        st.write("**Matched Skills**")
        st.write(", ".join(result["matched"]) or "None identified")

        st.write("**Missing Skills**")
        st.write(", ".join(result["missing"]) or "None identified")

        st.divider()

        st.subheader("💬 Separate Interest Assessment")

        st.caption(
            "Enter an actual candidate response. Interest does not "
            "change the job-match score."
        )

        with st.form("single_interest_form"):

            answer = st.text_input(
                "Candidate response to: Are you open to this opportunity?"
            )

            submitted = st.form_submit_button(
                "Assess Interest"
            )

        if submitted:

            if not answer.strip():
                st.warning("Please enter the candidate's response.")

            else:

                assessment = ai_assess_interest(
                    profile.get("name", "Candidate"),
                    "Are you open to this opportunity?",
                    answer,
                    []
                )

                st.session_state.eval_interest = assessment

        if st.session_state.eval_interest:

            assessment = st.session_state.eval_interest

            st.write(
                "**Interest assessment:**",
                assessment.get("sentiment", "neutral").title()
            )

            st.write(
                "**Follow-up:**",
                assessment.get("ai_followup", "")
            )

            st.caption(
                "This is a separate qualitative assessment, "
                "not part of the match score."
            )

        if st.button(
            "🔄 Clear Evaluation",
            key="clear_eval"
        ):

            st.session_state.eval_result = None
            st.session_state.eval_interest = None
            st.rerun()


# --------------------------------------------------
# FOOTER
# --------------------------------------------------

st.divider()

st.caption(
    "TalentAI Scout | Built for Catalyst Hackathon "
    "by Mukthanjali Bonala | Powered by Google Gemini AI"
)
