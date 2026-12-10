"""TalentAI Scout — evidence-led recruitment intelligence engine."""

from __future__ import annotations

import json
import os
import re
from typing import Any

try:
    import google.generativeai as genai
except Exception:
    genai = None


MODEL_NAME = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")

KNOWN_SKILLS = [
    "Python", "Java", "JavaScript", "TypeScript", "C", "C++", "C#",
    "SQL", "HTML", "CSS", "React", "Angular", "Vue", "Node.js",
    "Django", "Flask", "FastAPI", "REST API", "GraphQL", "Spring Boot",
    ".NET", "Machine Learning", "Deep Learning", "Generative AI", "LLM",
    "NLP", "Data Analysis", "Data Analytics", "Data Visualization",
    "Power BI", "Tableau", "Excel", "Statistics", "Pandas", "NumPy",
    "scikit-learn", "TensorFlow", "PyTorch", "AWS", "Azure",
    "Google Cloud", "GCP", "Docker", "Kubernetes", "Git", "Linux",
    "CI/CD", "Agile", "Project Management", "Communication",
    "Problem Solving", "Sales", "Marketing", "Recruitment",
    "Talent Acquisition", "Financial Analysis", "Accounting",
    "Customer Support", "Cybersecurity", "Networking",
    "Data Structures", "Algorithms", "MongoDB", "PostgreSQL",
    "MySQL", "SQLite", "Spark", "Hadoop", "ETL", "Data Engineering",
    "Reporting", "PowerPoint", "Word", "Leadership",
]

ALIASES = {
    "js": "JavaScript",
    "ts": "TypeScript",
    "py": "Python",
    "postgres": "PostgreSQL",
    "powerbi": "Power BI",
    "ml": "Machine Learning",
    "ai": "Artificial Intelligence",
    "restful api": "REST API",
    "rest apis": "REST API",
    "scikit learn": "scikit-learn",
    "sklearn": "scikit-learn",
    "gcp": "Google Cloud",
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
    lines = [
        re.sub(r"[\t ]+", " ", line).strip()
        for line in _text(value).split("\n")
    ]
    return "\n".join(line for line in lines if line)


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
    found = []

    for skill in sorted(KNOWN_SKILLS, key=len, reverse=True):
        pattern = (
            r"(?<![A-Za-z0-9])"
            + re.escape(skill)
            + r"(?![A-Za-z0-9])"
        )

        if re.search(pattern, source, re.I):
            canonical = _canonical_skill(skill)
            if canonical not in found:
                found.append(canonical)

    for alias, canonical in ALIASES.items():
        pattern = (
            r"(?<![A-Za-z0-9])"
            + re.escape(alias)
            + r"(?![A-Za-z0-9])"
        )
        if re.search(pattern, source, re.I) and canonical not in found:
            found.append(canonical)

    return found


def _extract_experience(text: str) -> tuple[float | None, float | None]:
    """Extract an experience requirement from a job description."""
    source = _text(text)

    patterns = [
        r"(?:minimum|min\.?|at least)\s*(\d+(?:\.\d+)?)\s*"
        r"(?:\+\s*)?(?:years?|yrs?)",
        r"(\d+(?:\.\d+)?)\s*(?:-|–|—|to)\s*"
        r"(\d+(?:\.\d+)?)\s*(?:years?|yrs?)",
        r"(\d+(?:\.\d+)?)\s*\+\s*(?:years?|yrs?)",
        r"(\d+(?:\.\d+)?)\s*(?:years?|yrs?)"
        r"(?:\s+of)?(?:\s+experience)?",
    ]

    for index, pattern in enumerate(patterns):
        match = re.search(pattern, source, re.I)
        if not match:
            continue

        if index == 1:
            low = float(match.group(1))
            high = float(match.group(2))
            return min(low, high), max(low, high)

        return float(match.group(1)), None

    return None, None


def _section_requirements(jd_text: str) -> tuple[list[str], list[str]]:
    required: list[str] = []
    preferred: list[str] = []
    section = "ignore"

    for raw_line in _preserve_lines(jd_text).splitlines():
        line = raw_line.strip()
        low = line.lower().strip(" :")

        if re.match(
            r"^(required skills|mandatory skills|required qualifications|"
            r"minimum qualifications|requirements|must have)\s*[:\-]?$",
            low,
        ):
            section = "required"
            continue

        if re.match(
            r"^(preferred skills|preferred qualifications|"
            r"desirable skills|good to have|nice to have)\s*[:\-]?$",
            low,
        ):
            section = "preferred"
            continue

        if re.match(
            r"^(responsibilities|what you will do|benefits|about us|"
            r"company overview|job summary|role overview|job summary)\s*[:\-]?$",
            low,
        ):
            section = "ignore"
            continue

        if re.match(r"^(experience|work experience)\s*[:\-]", low):
            continue

        if section == "ignore":
            continue

        cleaned = re.sub(
            r"^\s*(?:[-*•▪]|\d+[.)])\s*", "", line
        ).strip(" .;")

        if len(cleaned) < 2:
            continue

        candidates = _extract_skills(cleaned) or [cleaned]
        target = preferred if section == "preferred" else required

        for item in candidates:
            if item not in target:
                target.append(item)

    if not required:
        required = _extract_skills(jd_text)

    return required, preferred


def extract_requirement_details(jd_text: str) -> dict:
    source = _preserve_lines(jd_text)

    if not source:
        raise ValueError("The job description is empty.")

    required, preferred = _section_requirements(source)
    role = "Not identified"

    for line in source.splitlines()[:15]:
        match = re.search(
            r"(?:job title|role|position)\s*[:\-]\s*(.+)",
            line,
            re.I,
        )
        if match:
            role = match.group(1).strip()
            break

    if role == "Not identified":
        first = source.splitlines()[0].strip()
        if len(first) <= 90 and not re.search(
            r"\b(experience|required|responsibilities)\b", first, re.I
        ):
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
    return extract_requirement_details(jd_text)["required_requirements"]


def _clean_name_candidate(value: str) -> str | None:
    """Remove contact details that appear on the same line as a name."""
    value = value.strip()

    # Contact information often follows the name after a pipe or separator.
    value = re.split(
        r"\s*(?:\||•|·)\s*|"
        r"\s+(?=(?:phone|mobile|email|e-mail|linkedin|github)\s*[:|])",
        value,
        maxsplit=1,
        flags=re.I,
    )[0].strip(" ,;:-")

    value = re.sub(r"\s+", " ", value)

    if not value or len(value) > 55:
        return None

    if re.search(
        r"@|\d|resume|curriculum vitae|profile|phone|email|linkedin|github",
        value,
        re.I,
    ):
        return None

    if not re.fullmatch(r"[A-Za-z][A-Za-z .'-]+", value):
        return None

    if not 2 <= len(value.split()) <= 4:
        return None

    return value


def _extract_name(text: str, filename: str | None = None) -> str:
    lines = [
        line.strip()
        for line in _preserve_lines(text).splitlines()
        if line.strip()
    ]

    # First, look for an explicitly labelled name.
    for line in lines[:12]:
        labelled = re.match(
            r"^(?:name|candidate name)\s*[:\-]\s*(.+)$",
            line,
            re.I,
        )
        if labelled:
            cleaned = _clean_name_candidate(labelled.group(1))
            if cleaned:
                return cleaned

    # Then inspect the first few lines, including name + contact on one line.
    for line in lines[:8]:
        cleaned = _clean_name_candidate(line)
        if cleaned:
            return cleaned

    # Do not silently treat a filename as a verified candidate name.
    return "Name not identified"


def _extract_phone(text: str) -> str | None:
    """Extract a plausible phone number without capturing unrelated numbers."""
    source = _text(text)

    patterns = [
        r"(?:phone|mobile|contact|tel)\s*[:\-]?\s*"
        r"(\+?\d[\d\s().\-]{7,}\d)",
        r"(?<!\w)(\+\d{1,3}[\s.-]?)?"
        r"(\(?\d{2,4}\)?[\s.-]?)"
        r"\d{3,4}[\s.-]?\d{3,4}(?!\w)",
    ]

    for index, pattern in enumerate(patterns):
        for match in re.finditer(pattern, source, re.I):
            candidate = match.group(1) if index == 0 else match.group(0)
            digits = re.sub(r"\D", "", candidate)

            if 10 <= len(digits) <= 15:
                return re.sub(r"\s+", " ", candidate).strip()

    return None


def _extract_experience_years(text: str) -> float | None:
    """
    Extract explicitly stated professional experience.

    Deliberately does not infer experience from arbitrary year references,
    academic project dates, graduation dates, or internship dates.
    """
    source = _text(text)

    patterns = [
        r"(?:total\s+)?professional\s+experience\s*[:\-]?\s*"
        r"(\d+(?:\.\d+)?)\s*(?:\+\s*)?(?:years?|yrs?)",
        r"(?:total\s+)?work\s+experience\s*[:\-]?\s*"
        r"(\d+(?:\.\d+)?)\s*(?:\+\s*)?(?:years?|yrs?)",
        r"(?:total\s+)?experience\s*[:\-]?\s*"
        r"(\d+(?:\.\d+)?)\s*(?:\+\s*)?(?:years?|yrs?)",
        r"(\d+(?:\.\d+)?)\s*(?:\+\s*)?(?:years?|yrs?)\s+"
        r"(?:of\s+)?professional\s+experience",
        r"(\d+(?:\.\d+)?)\s*(?:\+\s*)?(?:years?|yrs?)\s+"
        r"(?:of\s+)?work\s+experience",
    ]

    for pattern in patterns:
        match = re.search(pattern, source, re.I)
        if match:
            return float(match.group(1))

    return None


def _extract_internship_experience(text: str) -> float | None:
    """Return an explicitly stated internship duration, separately."""
    source = _text(text)

    match = re.search(
        r"internship\s+(?:experience|duration)\s*[:\-]?\s*"
        r"(\d+(?:\.\d+)?)\s*(months?|years?|yrs?)",
        source,
        re.I,
    )

    if not match:
        return None

    value = float(match.group(1))
    unit = match.group(2).lower()

    if unit.startswith("month"):
        return round(value / 12, 2)

    return value


def extract_candidate_profile(
    resume_text: str,
    filename: str | None = None,
) -> dict:
    source = _preserve_lines(resume_text)

    if not source:
        raise ValueError("Resume text is empty or unreadable.")

    email_match = re.search(
        r"[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}",
        source,
        re.I,
    )

    location = None
    notice = None
    expected_ctc = None

    for line in source.splitlines()[:25]:
        if re.search(r"\b(location|based in|address)\s*[:\-]", line, re.I):
            location = re.split(r"[:\-]", line, maxsplit=1)[-1].strip()
            break

    for line in source.splitlines():
        if re.search(r"notice\s*period", line, re.I):
            notice = re.split(r"[:\-]", line, maxsplit=1)[-1].strip()

        if re.search(
            r"expected\s*(?:ctc|salary|package)", line, re.I
        ):
            expected_ctc = re.split(
                r"[:\-]", line, maxsplit=1
            )[-1].strip()

    return {
        "name": _extract_name(source, filename),
        "skills": _extract_skills(source),
        "experience": _extract_experience_years(source),
        "internship_experience": _extract_internship_experience(source),
        "location": location,
        "notice_period": notice,
        "expected_ctc": expected_ctc,
        "email": email_match.group(0) if email_match else None,
        "phone": _extract_phone(source),
        "extraction_warning": (
            "Automated extraction. Verify all profile details against "
            "the original resume. Professional experience is only populated "
            "when explicitly stated in the resume."
        ),
        "source_file": filename or "Pasted resume text",
        "resume_text": source,
    }


def _candidate_evidence(candidate: dict) -> str:
    return _text(
        candidate.get("resume_text")
        or candidate.get("skills_text")
        or ""
    )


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

    for skill in _extract_skills(_candidate_evidence(candidate)):
        if skill not in normalized:
            normalized.append(skill)

    return normalized


def _find_evidence(text: str, requirement: str) -> str:
    req_norm = _norm(requirement)

    if not req_norm:
        return ""

    for line in _preserve_lines(text).splitlines():
        line_norm = _norm(line)

        if re.search(
            r"(?<![a-z0-9])"
            + re.escape(req_norm)
            + r"(?![a-z0-9])",
            line_norm,
        ):
            return line[:350]

    return ""


def _experience_points(
    candidate_exp: Any,
    exp_min: float | None,
    exp_max: float | None,
) -> float | None:
    """
    Score experience on a 30-point scale.

    - Within the required range: full points.
    - Below the minimum: proportional points.
    - Above the maximum: gradually reduced points.
    - Missing experience: None (not zero).
    """
    if candidate_exp is None or candidate_exp == "":
        return None

    try:
        years = float(candidate_exp)
    except (TypeError, ValueError):
        return None

    if years < 0:
        return None

    minimum = float(exp_min) if exp_min is not None else 0.0
    maximum = float(exp_max) if exp_max is not None else None

    if years < minimum:
        if minimum <= 0:
            return 30.0
        return round(max(0.0, 30.0 * years / minimum), 2)

    if maximum is not None and years > maximum:
        if maximum <= 0:
            # A zero-year role: experience beyond zero is not an automatic
            # rejection, but the mismatch is shown in the score.
            return 15.0
        return round(max(15.0, 30.0 * maximum / years), 2)

    return 30.0


def analyze_candidate(
    candidate: dict,
    required_requirements: list[str],
    exp_range: tuple,
    role: str = "Not identified",
) -> dict:
    if not isinstance(candidate, dict):
        raise TypeError("candidate must be a dictionary")

    required = list(
        dict.fromkeys(
            str(item).strip()
            for item in (required_requirements or [])
            if str(item).strip()
        )
    )

    if not required:
        raise ValueError("No mandatory requirements were identified.")

    try:
        exp_min, exp_max = exp_range
    except Exception:
        exp_min, exp_max = None, None

    skills = _candidate_skill_list(candidate)
    evidence_text = _candidate_evidence(candidate)
    normalized_skills = {_norm(skill) for skill in skills}

    matched = []
    partial = []
    missing = []
    details = []

    points_per_requirement = 70.0 / len(required)
    requirement_points = 0.0

    for requirement in required:
        req = _canonical_skill(requirement)
        req_norm = _norm(req)
        exact = req_norm in normalized_skills
        evidence = _find_evidence(evidence_text, req)

        if exact or evidence:
            status = "matched"
            matched.append(req)
            requirement_points += points_per_requirement

            if not evidence:
                evidence = (
                    "Listed in the structured candidate profile; "
                    "verify against the original resume."
                )
        else:
            tokens = [
                token for token in req_norm.split() if len(token) > 3
            ]
            candidate_text = (
                " ".join(normalized_skills) + " " + _norm(evidence_text)
            )

            related = (
                len(tokens) > 1
                and any(
                    re.search(
                        r"(?<![a-z0-9])"
                        + re.escape(token)
                        + r"(?![a-z0-9])",
                        candidate_text,
                    )
                    for token in tokens
                )
            )

            if related:
                status = "partial"
                partial.append(req)
                requirement_points += points_per_requirement * 0.5
                evidence = (
                    "Related terminology found. Recruiter verification required."
                )
            else:
                status = "not_evidenced"
                missing.append(req)
                evidence = (
                    "No supporting evidence identified in the supplied resume."
                )

        details.append({
            "requirement": req,
            "status": status,
            "evidence": evidence,
        })

    has_exp_requirement = exp_min is not None or exp_max is not None

    if has_exp_requirement:
        exp_points = _experience_points(
            candidate.get("experience", candidate.get("experience_years")),
            exp_min,
            exp_max,
        )

        if exp_points is None:
            score = requirement_points
            assessment_status = "incomplete"
        else:
            score = requirement_points + exp_points
            assessment_status = "complete"

        breakdown = {
            "requirements": round(requirement_points, 2),
            "experience": (
                round(exp_points, 2) if exp_points is not None else None
            ),
            "total_possible": 100,
        }

        coverage = 70.0 if exp_points is None else 100.0
    else:
        exp_points = None
        score = requirement_points
        assessment_status = "complete"

        breakdown = {
            "requirements": round(requirement_points, 2),
            "experience": None,
            "total_possible": 70,
        }
        coverage = 100.0

    score = round(max(0.0, min(100.0, score)), 2)

    if assessment_status == "incomplete":
        note = (
            "Assessment incomplete: the resume did not provide enough "
            "information to assess the stated experience requirement. "
            "The displayed score reflects available requirement evidence only."
        )
    else:
        note = (
            f"Evidence identified for {len(matched)} of {len(required)} "
            f"mandatory requirements; {len(partial)} partial and "
            f"{len(missing)} not evidenced. "
            "Verify supporting information against the original resume."
        )

    if (
        exp_points is not None
        and exp_max is not None
        and candidate.get("experience") is not None
        and float(candidate["experience"]) > float(exp_max)
    ):
        note += (
            " Candidate experience exceeds the stated maximum; "
            "review role fit with the candidate rather than automatically "
            "rejecting based on this score."
        )

    coverage_details = {
        "mandatory_requirements": len(required),
        "assessed_requirements": len(required),
        "matched_requirements": len(matched),
        "partial_requirements": len(partial),
        "not_evidenced_requirements": len(missing),
        "experience_assessed": (
            exp_points is not None if has_exp_requirement else False
        ),
    }

    return {
        "match_score": score,
        "matched": matched,
        "partial": partial,
        "missing": missing,
        "requirement_details": details,
        "score_breakdown": breakdown,
        "assessment_status": assessment_status,
        "assessment_coverage": coverage,
        "assessment_coverage_details": coverage_details,
        "recruiter_note": note,
        "role": role or "Not identified",
    }


def analyze(jd_text: str, resume_text: str) -> dict:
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
    return bool(os.getenv("GEMINI_API_KEY") and genai is not None)


def gemini_available() -> bool:
    return _gemini_client_available()


def _fallback_interest(answer: str) -> dict:
    text = answer.lower()

    negative = (
        "not interested", "not open", "no", "unwilling",
        "cannot", "unable",
    )
    positive = (
        "interested", "open to", "yes", "excited",
        "willing", "available", "looking forward",
    )

    has_negative = any(term in text for term in negative)
    has_positive = any(term in text for term in positive)

    if has_negative and has_positive:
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
        "ai_followup": (
            "Thank you for sharing. Could you clarify any conditions "
            "or details that are important to your decision?"
        ),
        "assessment_method": "Deterministic fallback",
    }


def ai_assess_interest(
    candidate_name: str,
    question: str,
    answer: str,
    history: list | None = None,
) -> dict:
    """Assess a candidate's response; never changes the match score."""
    clean_answer = _text(answer).strip()

    if not clean_answer:
        raise ValueError("Candidate response is empty.")

    fallback = _fallback_interest(clean_answer)

    if not _gemini_client_available():
        return fallback

    try:
        genai.configure(api_key=os.getenv("GEMINI_API_KEY"))
        model = genai.GenerativeModel(MODEL_NAME)

        prompt = (
            "Assess only the candidate's stated response. Do not infer "
            "protected traits, personality, competence, or unstated facts. "
            "Return valid JSON with keys sentiment "
            "(positive/neutral/negative/mixed), interest_delta "
            "(integer -10 to 10), and ai_followup "
            "(one concise neutral follow-up). This is a qualitative aid only.\n"
            f"Candidate: {candidate_name}\n"
            f"Question: {question}\n"
            f"Response: {clean_answer}\n"
            f"Previous conversation: "
            f"{json.dumps(history or [], ensure_ascii=False)[:3000]}"
        )

        response = model.generate_content(prompt)
        raw = (getattr(response, "text", "") or "").strip()
        raw = re.sub(
            r"^```(?:json)?\s*|\s*```$",
            "",
            raw,
            flags=re.I,
        )

        parsed = json.loads(raw)
        sentiment = str(parsed.get("sentiment", "neutral")).lower()

        if sentiment not in {"positive", "neutral", "negative", "mixed"}:
            sentiment = "neutral"

        delta = max(-10, min(10, int(parsed.get("interest_delta", 0))))

        return {
            "sentiment": sentiment,
            "interest_delta": delta,
            "ai_followup": str(
                parsed.get("ai_followup") or fallback["ai_followup"]
            ),
            "assessment_method": "Gemini",
        }

    except Exception:
        return fallback
