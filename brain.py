"""Core logic for TalentAI Scout.

Deterministic, evidence-led candidate evaluation with optional Gemini assistance
for candidate-response sentiment. Job Match Score is independent of interest.
"""
from __future__ import annotations

import json
import os
import re
from typing import Any

try:
    import google.generativeai as genai  # optional dependency
except Exception:  # pragma: no cover - optional integration
    genai = None

MODEL_NAME = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")

# Keep this list focused on commonly encountered, explicitly nameable skills.
KNOWN_SKILLS = [
    "Python", "Java", "JavaScript", "TypeScript", "C", "C++", "C#", "SQL",
    "HTML", "CSS", "React", "Angular", "Vue", "Node.js", "Django", "Flask",
    "FastAPI", "REST API", "REST APIs", "GraphQL", "Spring Boot", ".NET",
    "Machine Learning", "Deep Learning", "Generative AI", "LLM", "NLP",
    "Data Analysis", "Data Analytics", "Power BI", "Tableau", "Excel",
    "Statistics", "Pandas", "NumPy", "scikit-learn", "TensorFlow", "PyTorch",
    "AWS", "Azure", "Google Cloud", "GCP", "Docker", "Kubernetes", "Git",
    "Linux", "CI/CD", "Agile", "Project Management", "Communication",
    "Problem Solving", "Sales", "Marketing", "Recruitment", "Talent Acquisition",
    "Financial Analysis", "Accounting", "Customer Support", "Cybersecurity",
    "Networking", "Data Structures", "Algorithms", "MongoDB", "PostgreSQL",
    "MySQL", "SQLite", "Spark", "Hadoop", "ETL", "Data Engineering",
]

ALIASES = {
    "js": "JavaScript", "javascript": "JavaScript", "ts": "TypeScript",
    "py": "Python", "postgres": "PostgreSQL", "postgresql": "PostgreSQL",
    "powerbi": "Power BI", "power bi": "Power BI", "ml": "Machine Learning",
    "ai": "Artificial Intelligence", "nlp": "NLP", "restful api": "REST API",
    "rest apis": "REST API", "scikit learn": "scikit-learn",
    "sklearn": "scikit-learn", "gcp": "Google Cloud", "aws cloud": "AWS",
}

INTEREST_QUESTIONS = [
    "Are you currently open to exploring this opportunity?",
    "Would you be willing to relocate or commute if the role requires it?",
    "What is your current CTC and expected package?",
    "What is your notice period or earliest possible joining date?",
    "What interests you most about this role?",
]


def _text(value: Any) -> str:
    return str(value or "").replace("\r\n", "\n").replace("\r", "\n")


def _preserve_lines(value: Any) -> str:
    lines = [_re.sub(r"[\t ]+", " ", line).strip() for line in _text(value).split("\n")]
    return "\n".join(line for line in lines if line)


# Local alias avoids leaking a module-level regex dependency in helper calls.
_re = re


def _norm(value: Any) -> str:
    value = _text(value).lower().strip()
    value = re.sub(r"[^a-z0-9+#.]+", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def _canonical_skill(value: str) -> str:
    key = _norm(value)
    if key in ALIASES:
        return ALIASES[key]
    for skill in KNOWN_SKILLS:
        if _norm(skill) == key:
            return skill
    return value.strip()


def _extract_skills(text: str) -> list[str]:
    source = _text(text)
    found: list[str] = []
    for skill in sorted(KNOWN_SKILLS, key=len, reverse=True):
        pattern = r"(?<![A-Za-z0-9])" + re.escape(skill) + r"(?![A-Za-z0-9])"
        if re.search(pattern, source, flags=re.IGNORECASE):
            canonical = _canonical_skill(skill)
            if canonical not in found:
                found.append(canonical)
    # Alias-only spellings
    for alias, canonical in ALIASES.items():
        if re.search(r"(?<![A-Za-z0-9])" + re.escape(alias) + r"(?![A-Za-z0-9])", source, re.I):
            if canonical not in found:
                found.append(canonical)
    return found


def _extract_experience(text: str) -> tuple[float | None, float | None]:
    source = _text(text)
    patterns = [
        r"(?:minimum|min\.?|at least)\s*(\d+(?:\.\d+)?)\s*(?:\+\s*)?(?:years?|yrs?)",
        r"(\d+(?:\.\d+)?)\s*(?:-|–|—|to)\s*(\d+(?:\.\d+)?)\s*(?:years?|yrs?)",
        r"(\d+(?:\.\d+)?)\s*\+\s*(?:years?|yrs?)",
        r"(\d+(?:\.\d+)?)\s*(?:years?|yrs?)\s+(?:of\s+)?experience",
    ]
    for index, pattern in enumerate(patterns):
        match = re.search(pattern, source, flags=re.I)
        if not match:
            continue
        if index == 1:
            low, high = float(match.group(1)), float(match.group(2))
            return min(low, high), max(low, high)
        low = float(match.group(1))
        return low, None
    return None, None


def _section_requirements(jd_text: str) -> tuple[list[str], list[str]]:
    required: list[str] = []
    preferred: list[str] = []
    section = "required"
    for raw_line in _preserve_lines(jd_text).splitlines():
        line = raw_line.strip()
        low = line.lower().strip(" :")
        # Experience is parsed independently and must never become a skill.
        if re.match(r"^(?:minimum\s+)?experience\s*[:\-]", low):
            continue
        if re.search(r"\b(preferred|desirable|good to have|nice to have)\b", low):
            section = "preferred"
            line = re.sub(r"^.*?\b(?:preferred(?: skills| qualifications)?|desirable(?: skills)?|good to have|nice to have)\b\s*[:\-]?\s*", "", line, flags=re.I)
            if not line.strip():
                continue
        elif re.search(r"\b(required|mandatory|must have|minimum qualifications|requirements)\b", low):
            section = "required"
            line = re.sub(r"^.*?\b(?:required(?: skills| qualifications)?|mandatory(?: skills| qualifications)?|must have|minimum qualifications|requirements)\b\s*[:\-]?\s*", "", line, flags=re.I)
            if not line.strip():
                continue
        if re.match(r"^(responsibilities|what you will do|benefits|about us|company overview)\b", line, re.I):
            section = "ignore"
            continue
        if section == "ignore":
            continue
        cleaned = re.sub(r"^\s*(?:[-*•▪]|\d+[.)])\s*", "", line)
        if len(cleaned) < 2:
            continue
        skills = _extract_skills(cleaned)
        # Preserve explicit requirement statements when no known skill token is found.
        candidates = skills or ([cleaned] if re.search(r"\b(required|must|experience|proficient|knowledge|ability)\b", cleaned, re.I) else [])
        target = preferred if section == "preferred" else required
        for item in candidates:
            if item not in target:
                target.append(item)
    if not required:
        required = _extract_skills(jd_text)
    return required, preferred


def extract_requirement_details(jd_text: str) -> dict:
    """Extract role, mandatory/preferred requirements and explicit experience."""
    source = _preserve_lines(jd_text)
    if not source:
        raise ValueError("The job description is empty.")
    required, preferred = _section_requirements(source)
    role = "Not identified"
    for line in source.splitlines()[:15]:
        match = re.search(r"(?:job title|role|position)\s*[:\-]\s*(.+)", line, re.I)
        if match:
            role = match.group(1).strip()
            break
    if role == "Not identified":
        first = source.splitlines()[0].strip()
        if len(first) <= 90 and not re.search(r"\b(experience|required|responsibilities)\b", first, re.I):
            role = first
    exp_min, exp_max = _extract_experience(source)
    return {
        "role": role,
        "required_requirements": required,
        "preferred_requirements": preferred,
        "exp_min": exp_min,
        "exp_max": exp_max,
        "extraction_method": "deterministic",
    }


def extract_requirements(jd_text: str) -> list[str]:
    """Backward-compatible helper returning mandatory requirements."""
    return extract_requirement_details(jd_text)["required_requirements"]


def _extract_name(text: str, filename: str | None = None) -> str:
    lines = [line.strip() for line in _preserve_lines(text).splitlines() if line.strip()]
    for line in lines[:5]:
        if len(line) <= 55 and not re.search(r"@|\d{3}|resume|curriculum vitae|profile", line, re.I):
            if len(line.split()) in (2, 3, 4) and re.fullmatch(r"[A-Za-z][A-Za-z .'-]+", line):
                return line
    if filename:
        return os.path.splitext(os.path.basename(filename))[0].replace("_", " ").replace("-", " ").strip()
    return "Candidate"


def _extract_experience_years(text: str) -> float | None:
    source = _text(text)
    patterns = [
        r"(?:total\s+)?experience\s*[:\-]?\s*(\d+(?:\.\d+)?)\s*(?:\+\s*)?(?:years?|yrs?)",
        r"(\d+(?:\.\d+)?)\s*(?:\+\s*)?(?:years?|yrs?)\s+(?:of\s+)?experience",
    ]
    for pattern in patterns:
        match = re.search(pattern, source, re.I)
        if match:
            return float(match.group(1))
    return None


def extract_candidate_profile(resume_text: str, filename: str | None = None) -> dict:
    """Extract only information explicitly present in the supplied resume text."""
    source = _preserve_lines(resume_text)
    if not source:
        raise ValueError("Resume text is empty or unreadable.")
    email_match = re.search(r"[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}", source, re.I)
    phone_match = re.search(r"(?:\+?\d[\d ()-]{7,}\d)", source)
    location = None
    for line in source.splitlines()[:20]:
        if re.search(r"\b(location|based in|address)\s*[:\-]", line, re.I):
            location = re.split(r"[:\-]", line, maxsplit=1)[-1].strip()
            break
    notice = None
    expected_ctc = None
    for line in source.splitlines():
        if re.search(r"notice\s*period", line, re.I):
            notice = re.split(r"[:\-]", line, maxsplit=1)[-1].strip()
        if re.search(r"expected\s*(?:ctc|salary|package)", line, re.I):
            expected_ctc = re.split(r"[:\-]", line, maxsplit=1)[-1].strip()
    return {
        "name": _extract_name(source, filename),
        "skills": _extract_skills(source),
        "experience": _extract_experience_years(source),
        "location": location,
        "notice_period": notice,
        "expected_ctc": expected_ctc,
        "email": email_match.group(0) if email_match else None,
        "phone": phone_match.group(0).strip() if phone_match else None,
        "extraction_warning": "Deterministic text extraction; verify profile fields against the original resume.",
        "source_file": filename or "Pasted resume text",
        "resume_text": source,
    }


def _candidate_evidence(candidate: dict) -> str:
    return _text(candidate.get("resume_text") or candidate.get("skills_text") or "")


def _candidate_skill_list(candidate: dict) -> list[str]:
    skills = candidate.get("skills", [])
    if isinstance(skills, str):
        skills = re.split(r"[,;|\n]", skills)
    elif not isinstance(skills, (list, tuple, set)):
        skills = []
    normalized = []
    for skill in skills or []:
        value = _canonical_skill(str(skill).strip())
        if value and value not in normalized:
            normalized.append(value)
    evidence_skills = _extract_skills(_candidate_evidence(candidate))
    for skill in evidence_skills:
        if skill not in normalized:
            normalized.append(skill)
    return normalized


def _experience_points(candidate_exp: Any, exp_min: float | None, exp_max: float | None) -> float:
    if candidate_exp is None or candidate_exp == "" or exp_min is None:
        return 0.0
    try:
        years = float(candidate_exp)
    except (TypeError, ValueError):
        return 0.0
    if years < exp_min:
        # Partial credit proportional to the minimum threshold, capped below full credit.
        return max(0.0, min(30.0, 30.0 * years / exp_min)) if exp_min > 0 else 30.0
    if exp_max is not None and years > exp_max:
        return 30.0
    return 30.0


def analyze_candidate(candidate: dict, required_requirements: list[str], exp_range: tuple, role: str = "Not identified") -> dict:
    """Score candidate deterministically: requirements 70 + explicit experience 30.

    If the JD has no explicit minimum experience, requirement points are normalized
    to 100. Preferred requirements never affect the score.
    """
    if not isinstance(candidate, dict):
        raise TypeError("candidate must be a dictionary")
    required = list(dict.fromkeys(str(x).strip() for x in (required_requirements or []) if str(x).strip()))
    if not required:
        raise ValueError("No mandatory requirements were identified in the job description.")
    try:
        exp_min, exp_max = exp_range
    except Exception:
        exp_min, exp_max = None, None
    skills = _candidate_skill_list(candidate)
    evidence_text = _norm(_candidate_evidence(candidate))
    skill_norms = {_norm(x) for x in skills}
    matched, partial, missing, details = [], [], [], []
    points_per_requirement = 70.0 / len(required)
    requirement_points = 0.0
    for requirement in required:
        req = _canonical_skill(requirement)
        req_norm = _norm(req)
        exact = req_norm in skill_norms
        in_text = bool(req_norm and re.search(r"(?<![a-z0-9])" + re.escape(req_norm) + r"(?![a-z0-9])", evidence_text))
        if exact or in_text:
            status = "matched"
            matched.append(req)
            requirement_points += points_per_requirement
            evidence = req if exact and not in_text else "Found in supplied resume text"
        else:
            # Conservative partial match: shared meaningful token, never infer full competence.
            tokens = [t for t in req_norm.split() if len(t) > 3]
            candidate_text = " ".join(skill_norms) + " " + evidence_text
            if len(tokens) > 1 and any(token in candidate_text for token in tokens):
                status = "partial"
                partial.append(req)
                requirement_points += points_per_requirement * 0.5
                evidence = "Related wording found; recruiter verification required"
            else:
                status = "missing"
                missing.append(req)
                evidence = ""
        details.append({"requirement": req, "status": status, "evidence": evidence})
    has_exp_requirement = exp_min is not None
    if has_exp_requirement:
        exp_points = _experience_points(candidate.get("experience", candidate.get("experience_years")), exp_min, exp_max)
        total = requirement_points + exp_points
        breakdown = {"skills": round(requirement_points, 2), "experience": round(exp_points, 2), "total_possible": 100}
    else:
        exp_points = None
        total = (requirement_points / 70.0) * 100.0
        breakdown = {"skills": round(total, 2), "experience": None, "total_possible": 100}
    score = round(max(0.0, min(100.0, total)), 2)
    note = (
        f"Matched {len(matched)} of {len(required)} mandatory requirements; "
        f"{len(partial)} partial and {len(missing)} without identified evidence. "
        + ("Experience was scored against the explicit minimum. " if has_exp_requirement else "No explicit experience minimum was found; mandatory requirement points were normalized to 100. ")
        + "Verify all evidence against the original resume."
    )
    return {
        "match_score": score,
        "matched": matched,
        "partial": partial,
        "missing": missing,
        "requirement_details": details,
        "score_breakdown": breakdown,
        "recruiter_note": note,
        "role": role or "Not identified",
    }


def analyze(jd_text: str, resume_text: str) -> dict:
    """Evaluate a resume against a JD and return the common evaluation schema."""
    jd = extract_requirement_details(jd_text)
    profile = extract_candidate_profile(resume_text)
    evaluation = analyze_candidate(
        profile,
        jd["required_requirements"],
        (jd["exp_min"], jd["exp_max"]),
        jd.get("role", "Not identified"),
    )
    return {
        **evaluation,
        "candidate_profile": profile,
        "role": jd.get("role", "Not identified"),
        "recruiter_note": evaluation["recruiter_note"],
        "jd_details": jd,
    }


def _gemini_client_available() -> bool:
    key = os.getenv("GEMINI_API_KEY")
    return bool(key and genai is not None)


def gemini_available() -> bool:
    """Whether the optional Gemini SDK and API key are configured."""
    return _gemini_client_available()


def ai_assess_interest(candidate_name: str, question: str, answer: str, history: list | None = None) -> dict:
    """Assess an actual candidate response; never used in job-match scoring."""
    clean_answer = _text(answer).strip()
    if not clean_answer:
        raise ValueError("Candidate response is empty.")
    fallback = _fallback_interest(clean_answer)
    if not _gemini_client_available():
        return fallback
    try:  # optional AI enhancement; deterministic fallback remains available
        genai.configure(api_key=os.getenv("GEMINI_API_KEY"))
        model = genai.GenerativeModel(MODEL_NAME)
        prompt = (
            "Assess only the candidate's stated response. Do not infer protected traits, "
            "personality, competence, or facts not stated. Return valid JSON with keys "
            "sentiment (positive/neutral/negative/mixed), interest_delta (integer -10 to 10), "
            "ai_followup (one concise neutral follow-up). This is a qualitative aid only.\n"
            f"Candidate: {candidate_name}\nQuestion: {question}\nResponse: {clean_answer}\n"
            f"Previous conversation: {json.dumps(history or [], ensure_ascii=False)[:3000]}"
        )
        response = model.generate_content(prompt)
        raw = (getattr(response, "text", "") or "").strip()
        raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.I)
        parsed = json.loads(raw)
        sentiment = str(parsed.get("sentiment", "neutral")).lower()
        if sentiment not in {"positive", "neutral", "negative", "mixed"}:
            sentiment = "neutral"
        delta = max(-10, min(10, int(parsed.get("interest_delta", 0))))
        return {
            "sentiment": sentiment,
            "interest_delta": delta,
            "ai_followup": str(parsed.get("ai_followup") or "Thank you. Is there anything else you would like to clarify?")[:500],
            "assessment_method": "Gemini",
        }
    except Exception:
        return fallback


def _fallback_interest(answer: str) -> dict:
    """Conservative keyword fallback; does not make hiring recommendations."""
    text = answer.lower()
    positive = ("interested", "open to", "yes", "excited", "willing", "available", "looking forward")
    negative = ("not interested", "not open", "no", "unwilling", "cannot", "unable")
    has_positive = any(term in text for term in positive)
    has_negative = any(term in text for term in negative)
    if has_positive and has_negative:
        sentiment, delta = "mixed", 0
    elif has_negative:
        sentiment, delta = "negative", -3
    elif has_positive:
        sentiment, delta = "positive", 3
    else:
        sentiment, delta = "neutral", 0
    return {
        "sentiment": sentiment,
        "interest_delta": delta,
        "ai_followup": "Thank you for sharing. Could you clarify any conditions or details that are important to your decision?",
        "assessment_method": "Deterministic fallback",
    }


def interest_score(candidate_name: str, question: str, answer: str, history: list | None = None) -> dict:
    """Backward-compatible alias for the separate interest assessment."""
    return ai_assess_interest(candidate_name, question, answer, history)
