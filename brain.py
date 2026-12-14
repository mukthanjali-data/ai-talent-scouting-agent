"""TalentAI Scout — evidence-led recruitment intelligence engine.

Responsibilities:
- Extract job requirements and explicit experience criteria.
- Extract candidate profile information from resume text.
- Match candidates against mandatory job requirements.
- Provide transparent, evidence-backed scoring.
- Assess candidate interest separately from job suitability.

Important:
- Scores are decision-support indicators, not hiring decisions.
- Missing information is not treated as proof of a missing qualification.
- Internship experience is stored separately from professional experience.
- Candidate interest never changes the job match score.
"""

from __future__ import annotations

import json
import os
import re
from typing import Any


# ---------------------------------------------------------------------
# OPTIONAL GEMINI INTEGRATION
# ---------------------------------------------------------------------

try:
    import google.generativeai as genai
except Exception:
    genai = None


MODEL_NAME = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")


# ---------------------------------------------------------------------
# SKILL DICTIONARY
# ---------------------------------------------------------------------

KNOWN_SKILLS = [
    "Python", "Java", "JavaScript", "TypeScript", "C", "C++", "C#",
    "SQL", "HTML", "CSS", "React", "Angular", "Vue", "Node.js",
    "Django", "Flask", "FastAPI", "REST API", "GraphQL", "Spring Boot",
    ".NET", "Machine Learning", "Deep Learning", "Generative AI", "LLM",
    "NLP", "Artificial Intelligence", "Data Analysis", "Data Analytics",
    "Data Visualization", "Power BI", "Tableau", "Excel", "Statistics",
    "Pandas", "NumPy", "scikit-learn", "TensorFlow", "PyTorch",
    "AWS", "Azure", "Google Cloud", "Docker", "Kubernetes", "Git",
    "Linux", "CI/CD", "Agile", "Project Management", "Communication",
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
    "ms excel": "Excel",
    "microsoft excel": "Excel",
    "ms word": "Word",
    "microsoft word": "Word",
}


INTEREST_QUESTIONS = [
    "Are you currently open to exploring this opportunity?",
    "Would you be willing to relocate or commute if the role requires it?",
    "What is your current CTC and expected package?",
    "What is your notice period or earliest possible joining date?",
    "What interests you most about this role?",
]


# ---------------------------------------------------------------------
# GENERAL TEXT HELPERS
# ---------------------------------------------------------------------

def _text(value: Any) -> str:
    """Convert an input into normalized text safely."""
    if value is None:
        return ""

    return str(value).replace("\r\n", "\n").replace("\r", "\n")


def _preserve_lines(value: Any) -> str:
    """Normalize whitespace while preserving meaningful line breaks."""
    lines = [
        re.sub(r"[\t ]+", " ", line).strip()
        for line in _text(value).split("\n")
    ]

    return "\n".join(line for line in lines if line)


def _norm(value: Any) -> str:
    """Normalize text for comparisons."""
    value = _text(value).lower().strip()
    value = re.sub(r"[^a-z0-9+#.]+", " ", value)

    return re.sub(r"\s+", " ", value).strip()


def _unique_strings(values: Any) -> list[str]:
    """Return unique non-empty strings while preserving their order."""
    if not isinstance(values, (list, tuple, set)):
        return []

    output = []
    seen = set()

    for value in values:
        item = _text(value).strip()

        if not item:
            continue

        key = _norm(item)

        if key not in seen:
            output.append(item)
            seen.add(key)

    return output


# ---------------------------------------------------------------------
# SKILL EXTRACTION
# ---------------------------------------------------------------------

def _canonical_skill(value: str) -> str:
    """Convert common skill aliases into consistent names."""
    key = _norm(value)

    if key in ALIASES:
        return ALIASES[key]

    for skill in KNOWN_SKILLS:
        if _norm(skill) == key:
            return skill

    return value.strip()


def _skill_pattern(skill: str) -> re.Pattern:
    """Create a boundary-aware skill matching expression."""
    return re.compile(
        r"(?<![A-Za-z0-9])"
        + re.escape(skill)
        + r"(?![A-Za-z0-9])",
        re.I,
    )


def _extract_skills(text: str) -> list[str]:
    """Extract recognized skills from resume or job-description text."""
    source = _text(text)
    found = []

    for skill in sorted(KNOWN_SKILLS, key=len, reverse=True):
        if _skill_pattern(skill).search(source):
            canonical = _canonical_skill(skill)

            if canonical not in found:
                found.append(canonical)

    for alias, canonical in sorted(
        ALIASES.items(),
        key=lambda item: len(item[0]),
        reverse=True,
    ):
        if _skill_pattern(alias).search(source):
            if canonical not in found:
                found.append(canonical)

    return found


# ---------------------------------------------------------------------
# JOB DESCRIPTION EXPERIENCE EXTRACTION
# ---------------------------------------------------------------------

def _extract_experience(
    text: str,
) -> tuple[float | None, float | None]:
    """
    Extract an explicitly stated experience requirement.

    Examples:
    - Minimum 2 years -> (2, None)
    - At least 3 years -> (3, None)
    - 2-5 years -> (2, 5)
    - 3+ years -> (3, None)
    - 4 years of experience -> (4, None)

    Returns (None, None) when no reliable requirement is identified.
    """
    source = _text(text)

    patterns = [
        (
            0,
            r"\b(?:minimum|min\.?|at least)\s*"
            r"(\d+(?:\.\d+)?)\s*(?:\+\s*)?"
            r"(?:years?|yrs?)\b"
        ),
        (
            1,
            r"\b(\d+(?:\.\d+)?)\s*(?:-|–|—|to)\s*"
            r"(\d+(?:\.\d+)?)\s*(?:years?|yrs?)\b"
        ),
        (
            2,
            r"\b(\d+(?:\.\d+)?)\s*\+\s*(?:years?|yrs?)\b"
        ),
        (
            3,
            r"\b(\d+(?:\.\d+)?)\s*(?:years?|yrs?)"
            r"(?:\s+of)?(?:\s+professional)?"
            r"(?:\s+work)?\s+experience\b"
        ),
        (
            4,
            r"\bexperience\s*[:\-]\s*"
            r"(\d+(?:\.\d+)?)\s*(?:years?|yrs?)\b"
        ),
    ]

    for pattern_type, pattern in patterns:
        match = re.search(pattern, source, re.I)

        if not match:
            continue

        if pattern_type == 1:
            low = float(match.group(1))
            high = float(match.group(2))

            return min(low, high), max(low, high)

        return float(match.group(1)), None

    return None, None


# ---------------------------------------------------------------------
# JOB REQUIREMENT EXTRACTION
# ---------------------------------------------------------------------

def _section_requirements(
    jd_text: str,
) -> tuple[list[str], list[str]]:
    """Extract mandatory and preferred requirements from JD sections."""
    required: list[str] = []
    preferred: list[str] = []

    section = "ignore"

    required_headers = re.compile(
        r"^(required skills|mandatory skills|required qualifications|"
        r"minimum qualifications|requirements|must have|"
        r"essential skills|essential requirements)\s*[:\-]?$",
        re.I,
    )

    preferred_headers = re.compile(
        r"^(preferred skills|preferred qualifications|"
        r"desirable skills|good to have|nice to have|"
        r"additional skills)\s*[:\-]?$",
        re.I,
    )

    ignored_headers = re.compile(
        r"^(responsibilities|what you will do|benefits|about us|"
        r"company overview|job summary|role overview|"
        r"what we offer|key responsibilities|"
        r"job description)\s*[:\-]?$",
        re.I,
    )

    for raw_line in _preserve_lines(jd_text).splitlines():
        line = raw_line.strip()
        low = line.lower().strip(" :")

        if required_headers.match(low):
            section = "required"
            continue

        if preferred_headers.match(low):
            section = "preferred"
            continue

        if ignored_headers.match(low):
            section = "ignore"
            continue

        if re.match(
            r"^(experience|work experience|education)\s*[:\-]",
            low,
        ):
            section = "ignore"
            continue

        if section == "ignore":
            continue

        cleaned = re.sub(
            r"^\s*(?:[-*•▪]|\d+[.)])\s*",
            "",
            line,
        ).strip(" .;")

        if len(cleaned) < 2:
            continue

        # Extract recognized skills when possible.
        # Otherwise retain the full requirement as written.
        candidates = _extract_skills(cleaned) or [cleaned]

        target = preferred if section == "preferred" else required

        for item in candidates:
            if _norm(item) not in {_norm(x) for x in target}:
                target.append(item)

    # Fallback for descriptions without structured headings.
    if not required:
        required = _extract_skills(jd_text)

    return required, preferred


def extract_requirement_details(jd_text: str) -> dict:
    """Extract role, requirements and experience from a job description."""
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
            candidate_role = match.group(1).strip()

            if candidate_role:
                role = candidate_role

            break

    if role == "Not identified":
        for line in source.splitlines()[:5]:
            first = line.strip()

            if (
                len(first) <= 90
                and not re.search(
                    r"\b(experience|required|responsibilities|"
                    r"qualifications|skills)\b",
                    first,
                    re.I,
                )
            ):
                role = first
                break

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


# ---------------------------------------------------------------------
# CANDIDATE PROFILE EXTRACTION
# ---------------------------------------------------------------------

def _clean_name_candidate(value: str) -> str | None:
    """Clean and validate a possible candidate name."""
    value = value.strip()

    value = re.split(
        r"\s*(?:\||•|·)\s*|"
        r"\s+(?=(?:phone|mobile|email|e-mail|linkedin|github)"
        r"\s*[:|])",
        value,
        maxsplit=1,
        flags=re.I,
    )[0].strip(" ,;:-")

    value = re.sub(r"\s+", " ", value)

    if not value or len(value) > 55:
        return None

    if re.search(
        r"@|\d|resume|curriculum vitae|profile|phone|email|"
        r"linkedin|github|www\.|http",
        value,
        re.I,
    ):
        return None

    if not re.fullmatch(r"[A-Za-z][A-Za-z .'-]+", value):
        return None

    words = value.split()

    if not 2 <= len(words) <= 4:
        return None

    excluded = {
        "resume",
        "curriculum vitae",
        "professional summary",
        "work experience",
        "career objective",
        "software engineer",
        "data analyst",
        "project manager",
        "contact details",
        "personal details",
        "profile summary",
        "technical skills",
    }

    if value.lower().strip() in excluded:
        return None

    return value


def _extract_name(
    text: str,
    filename: str | None = None,
) -> str:
    """Extract a likely candidate name without trusting filenames."""
    lines = [
        line.strip()
        for line in _preserve_lines(text).splitlines()
        if line.strip()
    ]

    # Explicitly labelled name.
    for line in lines[:15]:
        labelled = re.match(
            r"^(?:name|candidate name|full name)"
            r"\s*[:\-]\s*(.+)$",
            line,
            re.I,
        )

        if labelled:
            cleaned = _clean_name_candidate(labelled.group(1))

            if cleaned:
                return cleaned

    # Inspect the first few lines of the resume.
    for line in lines[:8]:
        cleaned = _clean_name_candidate(line)

        if cleaned:
            return cleaned

    return "Name not identified"


def _extract_phone(text: str) -> str | None:
    """Extract a plausible telephone number."""
    source = _text(text)

    patterns = [
        (
            r"(?:phone|mobile|contact|tel)"
            r"\s*[:\-]?\s*(\+?\d[\d\s().\-]{7,}\d)"
        ),
        (
            r"(?<!\w)(\+\d{1,3}[\s.-]?)?"
            r"(\(?\d{2,4}\)?[\s.-]?)"
            r"\d{3,4}[\s.-]?\d{3,4}(?!\w)"
        ),
    ]

    for index, pattern in enumerate(patterns):
        for match in re.finditer(pattern, source, re.I):
            candidate = (
                match.group(1)
                if index == 0
                else match.group(0)
            )

            digits = re.sub(r"\D", "", candidate)

            if 10 <= len(digits) <= 15:
                return re.sub(r"\s+", " ", candidate).strip()

    return None


def _extract_experience_years(
    text: str,
) -> float | None:
    """
    Extract explicitly stated professional experience.

    Does not infer professional experience from:
    - Academic projects.
    - Graduation dates.
    - Internship dates.
    - Arbitrary year references.
    """
    source = _text(text)

    patterns = [
        r"\b(?:total\s+)?professional\s+experience"
        r"\s*[:\-]?\s*(\d+(?:\.\d+)?)\s*"
        r"(?:\+\s*)?(?:years?|yrs?)\b",

        r"\b(?:total\s+)?work\s+experience"
        r"\s*[:\-]?\s*(\d+(?:\.\d+)?)\s*"
        r"(?:\+\s*)?(?:years?|yrs?)\b",

        r"\b(?:total\s+)?experience"
        r"\s*[:\-]?\s*(\d+(?:\.\d+)?)\s*"
        r"(?:\+\s*)?(?:years?|yrs?)\b",

        r"\b(\d+(?:\.\d+)?)\s*(?:\+\s*)?"
        r"(?:years?|yrs?)\s+(?:of\s+)?"
        r"professional\s+experience\b",

        r"\b(\d+(?:\.\d+)?)\s*(?:\+\s*)?"
        r"(?:years?|yrs?)\s+(?:of\s+)?"
        r"work\s+experience\b",
    ]

    for pattern in patterns:
        match = re.search(pattern, source, re.I)

        if match:
            return float(match.group(1))

    return None


def _extract_internship_experience(
    text: str,
) -> float | None:
    """Extract explicitly stated internship duration in years."""
    source = _text(text)

    match = re.search(
        r"\binternship\s+(?:experience|duration)"
        r"\s*[:\-]?\s*(\d+(?:\.\d+)?)\s*"
        r"(months?|years?|yrs?)\b",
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
    """Extract candidate information from resume text."""
    source = _preserve_lines(resume_text)

    if not source:
        raise ValueError(
            "Resume text is empty or unreadable."
        )

    email_match = re.search(
        r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b",
        source,
        re.I,
    )

    location = None
    notice = None
    expected_ctc = None

    for line in source.splitlines()[:25]:
        if re.search(
            r"\b(location|based in|address)\s*[:\-]",
            line,
            re.I,
        ):
            location = re.split(
                r"[:\-]",
                line,
                maxsplit=1,
            )[-1].strip()

            break

    for line in source.splitlines():
        if re.search(r"\bnotice\s*period\b", line, re.I):
            notice = re.split(
                r"[:\-]",
                line,
                maxsplit=1,
            )[-1].strip()

        if re.search(
            r"\bexpected\s*(?:ctc|salary|package)\b",
            line,
            re.I,
        ):
            expected_ctc = re.split(
                r"[:\-]",
                line,
                maxsplit=1,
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
            "the original resume. Professional experience is only "
            "populated when explicitly stated in the resume."
        ),
        "source_file": filename or "Pasted resume text",
        "resume_text": source,
    }


# ---------------------------------------------------------------------
# CANDIDATE EVIDENCE AND SKILL NORMALIZATION
# ---------------------------------------------------------------------

def _candidate_evidence(candidate: dict) -> str:
    """Get the text used for evidence-based evaluation."""
    return _text(
        candidate.get("resume_text")
        or candidate.get("skills_text")
        or ""
    )


def _candidate_skill_list(candidate: dict) -> list[str]:
    """Combine structured skills and skills extracted from resume text."""
    skills = candidate.get("skills", [])

    if isinstance(skills, str):
        skills = re.split(r"[,;|\n]", skills)

    elif not isinstance(skills, (list, tuple, set)):
        skills = []

    normalized = []

    for skill in skills:
        value = _canonical_skill(str(skill).strip())

        if value and _norm(value) not in {
            _norm(existing) for existing in normalized
        }:
            normalized.append(value)

    for skill in _extract_skills(_candidate_evidence(candidate)):
        if _norm(skill) not in {
            _norm(existing) for existing in normalized
        }:
            normalized.append(skill)

    return normalized


def _find_evidence(
    text: str,
    requirement: str,
) -> str:
    """Find a resume line supporting a requirement."""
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


# ---------------------------------------------------------------------
# EXPERIENCE SCORING
# ---------------------------------------------------------------------

def _experience_points(
    candidate_exp: Any,
    exp_min: float | None,
    exp_max: float | None,
) -> float | None:
    """
    Evaluate explicitly stated professional experience.

    Scoring:
    - Within required range: 30 points.
    - Below minimum: proportional points.
    - Above maximum: reduced points, not automatic rejection.
    - Missing or invalid experience: None.
    """
    if candidate_exp is None or candidate_exp == "":
        return None

    try:
        years = float(candidate_exp)
    except (TypeError, ValueError):
        return None

    if years < 0:
        return None

    minimum = (
        float(exp_min)
        if exp_min is not None
        else 0.0
    )

    maximum = (
        float(exp_max)
        if exp_max is not None
        else None
    )

    if minimum < 0 or (maximum is not None and maximum < 0):
        return None

    if maximum is not None and minimum > maximum:
        minimum, maximum = maximum, minimum

    if years < minimum:
        if minimum <= 0:
            return 30.0

        return round(
            max(0.0, 30.0 * years / minimum),
            2,
        )

    if maximum is not None and years > maximum:
        if maximum <= 0:
            return 15.0

        return round(
            max(15.0, 30.0 * maximum / years),
            2,
        )

    return 30.0


# ---------------------------------------------------------------------
# CANDIDATE MATCHING ENGINE
# ---------------------------------------------------------------------

def analyze_candidate(
    candidate: dict,
    required_requirements: list[str],
    exp_range: tuple,
    role: str = "Not identified",
) -> dict:
    """
    Evaluate a candidate against mandatory requirements.

    Scoring:
    - Mandatory requirements: 70 points.
    - Explicit experience requirement: 30 points.
    - Without an experience requirement, score is out of 70.

    Preferred requirements and candidate interest do not affect
    the mandatory qualification score.
    """
    if not isinstance(candidate, dict):
        raise TypeError(
            "candidate must be a dictionary."
        )

    required = []

    seen = set()

    for item in required_requirements or []:
        value = _text(item).strip()

        if not value:
            continue

        key = _norm(value)

        if key not in seen:
            required.append(value)
            seen.add(key)

    if not required:
        raise ValueError(
            "No mandatory requirements were identified."
        )

    try:
        exp_min, exp_max = exp_range
    except (TypeError, ValueError):
        exp_min, exp_max = None, None

    skills = _candidate_skill_list(candidate)
    evidence_text = _candidate_evidence(candidate)

    normalized_skills = {
        _norm(skill)
        for skill in skills
    }

    matched = []
    partial = []
    missing = []
    details = []

    points_per_requirement = 70.0 / len(required)
    requirement_points = 0.0

    normalized_candidate_text = (
        " ".join(normalized_skills)
        + " "
        + _norm(evidence_text)
    )

    for requirement in required:
        req = _canonical_skill(requirement)
        req_norm = _norm(req)

        exact = req_norm in normalized_skills
        evidence = _find_evidence(
            evidence_text,
            req,
        )

        if exact or evidence:
            status = "matched"

            matched.append(req)
            requirement_points += points_per_requirement

            if not evidence:
                evidence = (
                    "Listed in the structured candidate profile. "
                    "Verify against the original resume."
                )

        else:
            tokens = [
                token
                for token in req_norm.split()
                if len(token) > 3
            ]

            related = (
                len(tokens) > 1
                and any(
                    re.search(
                        r"(?<![a-z0-9])"
                        + re.escape(token)
                        + r"(?![a-z0-9])",
                        normalized_candidate_text,
                    )
                    for token in tokens
                )
            )

            if related:
                status = "partial"
                partial.append(req)

                requirement_points += (
                    points_per_requirement * 0.5
                )

                evidence = (
                    "Related terminology identified. "
                    "Recruiter verification required."
                )

            else:
                status = "not_evidenced"
                missing.append(req)

                evidence = (
                    "No supporting evidence identified "
                    "in the supplied resume."
                )

        details.append({
            "requirement": req,
            "status": status,
            "evidence": evidence,
        })

    # Experience is assessed only when the JD explicitly specifies it.
    has_exp_requirement = (
        exp_min is not None
        or exp_max is not None
    )

    candidate_exp = candidate.get(
        "experience",
        candidate.get("experience_years"),
    )

    if has_exp_requirement:
        exp_points = _experience_points(
            candidate_exp,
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
                round(exp_points, 2)
                if exp_points is not None
                else None
            ),
            "total_possible": 100,
        }

        coverage = (
            70.0
            if exp_points is None
            else 100.0
        )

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

    score = round(
        max(0.0, min(100.0, score)),
        2,
    )

    # Recruiter-facing explanation.
    if assessment_status == "incomplete":
        note = (
            "Assessment incomplete: the resume did not provide enough "
            "information to assess the stated experience requirement. "
            "The displayed score reflects available requirement evidence "
            "only. Verify experience with the candidate."
        )

    else:
        note = (
            f"Evidence identified for {len(matched)} of "
            f"{len(required)} mandatory requirements; "
            f"{len(partial)} partial and "
            f"{len(missing)} not evidenced. "
            "Verify supporting information against the original resume."
        )

    try:
        candidate_years = (
            float(candidate_exp)
            if candidate_exp is not None
            else None
        )
    except (TypeError, ValueError):
        candidate_years = None

    if (
        exp_points is not None
        and exp_max is not None
        and candidate_years is not None
        and candidate_years > float(exp_max)
    ):
        note += (
            " Candidate experience exceeds the stated maximum. "
            "Review role fit with the candidate rather than "
            "automatically rejecting based on this score."
        )

    coverage_details = {
        "mandatory_requirements": len(required),
        "assessed_requirements": len(required),
        "matched_requirements": len(matched),
        "partial_requirements": len(partial),
        "not_evidenced_requirements": len(missing),
        "experience_assessed": (
            exp_points is not None
            if has_exp_requirement
            else False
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


# ---------------------------------------------------------------------
# COMPLETE JD + RESUME ANALYSIS
# ---------------------------------------------------------------------

def analyze(
    jd_text: str,
    resume_text: str,
) -> dict:
    """Analyze a resume against a job description."""
    jd = extract_requirement_details(jd_text)

    profile = extract_candidate_profile(resume_text)

    evaluation = analyze_candidate(
        profile,
        jd["required_requirements"],
        (
            jd["exp_min"],
            jd["exp_max"],
        ),
        jd.get("role", "Not identified"),
    )

    return {
        **evaluation,
        "candidate_profile": profile,
        "role": jd.get("role", "Not identified"),
        "recruiter_note": evaluation["recruiter_note"],
        "jd_details": jd,
    }


# ---------------------------------------------------------------------
# GEMINI AVAILABILITY
# ---------------------------------------------------------------------

def _gemini_client_available() -> bool:
    """Check whether the Gemini SDK and API key are available."""
    return bool(
        os.getenv("GEMINI_API_KEY")
        and genai is not None
    )


def gemini_available() -> bool:
    """Public compatibility helper used by the application."""
    return _gemini_client_available()


# ---------------------------------------------------------------------
# CANDIDATE INTEREST ASSESSMENT
# ---------------------------------------------------------------------

def _contains_phrase(
    text: str,
    phrase: str,
) -> bool:
    """Match a phrase without accidental substring matches."""
    pattern = (
        r"(?<![a-z0-9])"
        + re.escape(phrase.lower())
        + r"(?![a-z0-9])"
    )

    return bool(
        re.search(pattern, text.lower())
    )


def _fallback_interest(answer: str) -> dict:
    """
    Conservative interest assessment without Gemini.

    This is a simple response signal, not a prediction of candidate
    behaviour or suitability.
    """
    text = _text(answer).lower().strip()

    negative = (
        "not interested",
        "not open",
        "no",
        "unwilling",
        "cannot",
        "can't",
        "unable",
        "not available",
        "not willing",
    )

    positive = (
        "interested",
        "open to",
        "yes",
        "excited",
        "willing",
        "available",
        "looking forward",
    )

    has_negative = any(
        _contains_phrase(text, term)
        for term in negative
    )

    has_positive = any(
        _contains_phrase(text, term)
        for term in positive
    )

    if has_negative and has_positive:
        sentiment = "mixed"
        delta = 0

    elif has_negative:
        sentiment = "negative"
        delta = -3

    elif has_positive:
        sentiment = "positive"
        delta = 3

    else:
        sentiment = "neutral"
        delta = 0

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
    """
    Assess a candidate's stated interest separately.

    This function never changes the job match score.

    Gemini output is treated as untrusted and validated before use.
    If the API is unavailable or fails, a deterministic fallback
    is returned.
    """
    clean_answer = _text(answer).strip()

    if not clean_answer:
        raise ValueError(
            "Candidate response is empty."
        )

    fallback = _fallback_interest(clean_answer)

    if not _gemini_client_available():
        return fallback

    try:
        genai.configure(
            api_key=os.getenv("GEMINI_API_KEY")
        )

        model = genai.GenerativeModel(MODEL_NAME)

        safe_history = history or []

        prompt = (
            "You are assisting a recruiter with a qualitative "
            "candidate-interest assessment.\n\n"
            "Assess only the candidate's explicitly stated response. "
            "Do not infer protected traits, personality, competence, "
            "reliability, or unstated facts. Do not make hiring "
            "recommendations.\n\n"
            "Return valid JSON with these keys:\n"
            "- sentiment: positive, neutral, negative, or mixed\n"
            "- interest_delta: integer between -10 and 10\n"
            "- ai_followup: one concise, neutral follow-up question\n\n"
            "The result is a qualitative aid only. "
            "Candidate interest must remain separate from "
            "qualification matching.\n\n"
            f"Question: {_text(question)[:1000]}\n"
            f"Candidate response: {clean_answer[:4000]}\n"
            "Previous conversation: "
            f"{json.dumps(safe_history, ensure_ascii=False, default=str)[:3000]}\n"
        )

        response = model.generate_content(prompt)

        raw = (
            getattr(response, "text", "")
            or ""
        ).strip()

        raw = re.sub(
            r"^```(?:json)?\s*|\s*```$",
            "",
            raw,
            flags=re.I,
        ).strip()

        parsed = json.loads(raw)

        if not isinstance(parsed, dict):
            return fallback

        sentiment = str(
            parsed.get("sentiment", "neutral")
        ).lower().strip()

        if sentiment not in {
            "positive",
            "neutral",
            "negative",
            "mixed",
        }:
            sentiment = "neutral"

        try:
            delta = int(parsed.get("interest_delta", 0))
        except (TypeError, ValueError):
            delta = 0

        delta = max(-10, min(10, delta))

        followup = _text(
            parsed.get("ai_followup")
        ).strip()

        if not followup:
            followup = fallback["ai_followup"]

        return {
            "sentiment": sentiment,
            "interest_delta": delta,
            "ai_followup": followup[:1000],
            "assessment_method": "Gemini",
        }

    except Exception:
        # Never interrupt recruitment workflows because an optional
        # AI interest-assessment request failed.
        return fallback
