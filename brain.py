
"""TalentAI Scout — candidate matching and assessment engine.

Features:
- Gemini-powered extraction with deterministic fallbacks.
- Normalized job-match scoring.
- Separate candidate-interest assessment.
- No interest contribution to job-match ranking.
- Evidence-based recruiter notes.
"""

import json
import os
import re

from dotenv import load_dotenv

load_dotenv()

# --------------------------------------------------
# GEMINI CONFIGURATION
# --------------------------------------------------

try:
    from google import genai
except ImportError:
    genai = None

API_KEY = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
MODEL_NAME = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

client = None

if genai and API_KEY:
    try:
        client = genai.Client(api_key=API_KEY)
    except Exception:
        client = None


def gemini_available():
    return client is not None


def _generate(prompt):
    if client is None:
        raise RuntimeError("Gemini is unavailable or API key is missing.")

    response = client.models.generate_content(
        model=MODEL_NAME,
        contents=prompt
    )

    result = getattr(response, "text", None)

    if not result:
        raise ValueError("Gemini returned an empty response.")

    return result.strip()


def _parse_json(raw):
    raw = str(raw or "").strip()

    raw = re.sub(
        r"^```(?:json)?\s*",
        "",
        raw,
        flags=re.IGNORECASE
    )

    raw = re.sub(r"\s*```$", "", raw)

    data = json.loads(raw)

    if not isinstance(data, dict):
        raise ValueError("Expected a JSON object.")

    return data


def _safe_float(value):
    if value is None or isinstance(value, bool):
        return None

    try:
        number = float(value)

        if number < 0:
            return None

        return number

    except (TypeError, ValueError):
        return None


# --------------------------------------------------
# SKILL NORMALIZATION
# --------------------------------------------------

ALIASES = {
    "powerbi": "power bi",
    "power-bi": "power bi",
    "ms excel": "excel",
    "microsoft excel": "excel",
    "ml": "machine learning",
    "data analytics": "data analysis",
    "data analyst": "data analysis",
    "customer relationship management": "crm",
    "client relationship management": "crm",
    "recruiting": "recruitment",
    "talent sourcing": "recruitment",
    "nlp": "natural language processing",
    "ms office": "microsoft office",
    "microsoft word": "ms word",
    "human resource management": "hr",
    "human resources": "hr",
    "human resource": "hr",
    "talent acquisition": "recruitment",
    "candidate sourcing": "recruitment",
    "candidate screening": "screening",
    "interview coordination": "interviewing",
    "report generation": "reporting",
    "data visualization": "data visualization",
}

KNOWN_SKILLS = [
    "python", "sql", "excel", "advanced excel",
    "power bi", "tableau", "microsoft office",
    "ms word", "machine learning", "deep learning",
    "natural language processing", "java", "javascript",
    "react", "node.js", "aws", "docker", "kubernetes",
    "mongodb", "postgresql", "data analysis",
    "data visualization", "statistics", "communication",
    "leadership", "project management", "sales", "crm",
    "lead generation", "negotiation", "field sales",
    "digital marketing", "seo", "social media",
    "campaign management", "hr", "recruitment",
    "talent acquisition", "screening", "interviewing",
    "business analysis", "stakeholder management",
    "documentation", "reporting", "operations",
    "process management", "data entry", "analytics",
    "client handling", "target achievement",
    "employee engagement", "payroll",
    "performance management", "onboarding",
    "human resource management", "training",
    "administration", "recruitment coordination",
    "customer service", "problem solving",
    "teamwork", "time management",
]


def _normalise_skill(skill):
    value = re.sub(
        r"\s+",
        " ",
        str(skill or "").strip().lower()
    )

    return ALIASES.get(value, value)


def _clean_skills(skills):
    if not isinstance(skills, list):
        return []

    result = []
    seen = set()

    for skill in skills:
        value = _normalise_skill(skill)

        if value and value not in seen:
            result.append(value)
            seen.add(value)

    return result


def _fallback_skills(text):
    text = str(text or "").lower()

    found = []

    for skill in sorted(KNOWN_SKILLS, key=len, reverse=True):

        pattern = (
            r"(?<![a-z0-9+#.])"
            + re.escape(skill)
            + r"(?![a-z0-9+#.])"
        )

        if re.search(pattern, text):
            found.append(skill)

    return _clean_skills(found)


# --------------------------------------------------
# EXPERIENCE EXTRACTION
# --------------------------------------------------

def _fallback_exp(text):
    """Extract a conservative experience range or single value."""

    text = str(text or "").lower()

    range_patterns = [
        r"(\d+(?:\.\d+)?)\s*(?:-|to)\s*(\d+(?:\.\d+)?)\s*years?",
        r"(\d+(?:\.\d+)?)\s*-\s*(\d+(?:\.\d+)?)\s*yrs?",
    ]

    for pattern in range_patterns:
        match = re.search(pattern, text)

        if match:
            first = float(match.group(1))
            second = float(match.group(2))

            return min(first, second), max(first, second)

    patterns = [
        r"(\d+(?:\.\d+)?)\s*\+?\s*years?\s+of\s+experience",
        r"experience\s+of\s+(\d+(?:\.\d+)?)\s*\+?\s*years?",
        r"(\d+(?:\.\d+)?)\s*\+?\s*years?\s+experience",
        r"(\d+(?:\.\d+)?)\s*\+?\s*yrs?\s+experience",
    ]

    for pattern in patterns:
        match = re.search(pattern, text)

        if match:
            years = float(match.group(1))
            return years, years

    return None, None


def _candidate_experience(text):
    minimum, maximum = _fallback_exp(text)

    if minimum is None:
        return None

    # For a resume range, use the lower bound conservatively.
    return minimum


# --------------------------------------------------
# JOB ROLE EXTRACTION
# --------------------------------------------------

ROLE_KEYWORDS = [
    ("HR Assistant", ["hr assistant", "human resources assistant"]),
    ("HR Executive", ["hr executive", "human resource executive"]),
    ("HR Manager", ["hr manager", "human resources manager"]),
    ("Recruiter", ["recruiter", "talent acquisition specialist"]),
    ("Recruitment Coordinator", ["recruitment coordinator"]),
    ("Data Analyst", ["data analyst", "data analytics"]),
    ("Business Analyst", ["business analyst"]),
    ("Sales Executive", ["sales executive", "sales representative"]),
    ("Digital Marketing Executive", ["digital marketing executive"]),
    ("Digital Marketing", ["digital marketing"]),
    ("Software Developer", ["software developer", "software engineer"]),
    ("Python Developer", ["python developer"]),
    ("Frontend Developer", ["frontend developer", "front-end developer"]),
    ("Backend Developer", ["backend developer", "back-end developer"]),
    ("Customer Support Executive", ["customer support executive"]),
    ("Accountant", ["accountant", "accounting executive"]),
    ("Administrative Assistant", ["administrative assistant"]),
    ("Operations Executive", ["operations executive"]),
]


def _fallback_role(text):
    text = str(text or "").lower()

    # Look for explicit job-title labels first.
    title_patterns = [
        r"job\s*title\s*:\s*([^\n\r]+)",
        r"position\s*:\s*([^\n\r]+)",
        r"role\s*:\s*([^\n\r]+)",
        r"designation\s*:\s*([^\n\r]+)",
    ]

    for pattern in title_patterns:
        match = re.search(pattern, text)

        if match:
            title = match.group(1).strip(" .:-")

            if title:
                return title.title()

    for role, keywords in ROLE_KEYWORDS:
        if any(keyword in text for keyword in keywords):
            return role

    return "Role not identified"


# --------------------------------------------------
# JOB DESCRIPTION EXTRACTION
# --------------------------------------------------

def extract_requirements(jd_text):
    jd_text = str(jd_text or "").strip()

    fallback_skills = _fallback_skills(jd_text)
    fallback_exp = _fallback_exp(jd_text)
    fallback_role = _fallback_role(jd_text)

    if not jd_text:
        return [], (None, None), fallback_role

    prompt = f"""
Analyze the following job description.

Return only valid JSON:
{{
    "role": "job title",
    "skills": [],
    "exp_min": null,
    "exp_max": null
}}

Rules:
- Extract the actual job title if present.
- Extract explicitly required skills.
- Normalize similar skill names.
- Do not invent requirements.
- Experience values must be numeric or null.
- Do not treat candidate experience examples as job requirements.

JOB DESCRIPTION:
{jd_text[:14000]}
"""

    try:
        data = _parse_json(_generate(prompt))

        skills = _clean_skills(data.get("skills", []))

        if not skills:
            skills = fallback_skills

        minimum = _safe_float(data.get("exp_min"))
        maximum = _safe_float(data.get("exp_max"))

        if minimum is None:
            minimum = fallback_exp[0]

        if maximum is None:
            maximum = fallback_exp[1]

        if (
            minimum is not None
            and maximum is not None
            and maximum < minimum
        ):
            minimum, maximum = maximum, minimum

        role = str(
            data.get("role") or fallback_role
        ).strip()

        if not role or role.lower() == "unknown":
            role = fallback_role

        return skills[:30], (minimum, maximum), role

    except Exception:
        return fallback_skills[:30], fallback_exp, fallback_role


# --------------------------------------------------
# CANDIDATE PROFILE EXTRACTION
# --------------------------------------------------

def extract_candidate_profile(resume_text, filename="Candidate"):
    resume_text = str(resume_text or "").strip()

    fallback_name = os.path.splitext(
        os.path.basename(filename)
    )[0]

    fallback = {
        "candidate_id": "",
        "name": fallback_name or "Candidate",
        "skills": _fallback_skills(resume_text),
        "experience": _candidate_experience(resume_text),
        "location": "Not provided",
        "notice_period": "Not provided",
        "expected_ctc": "Not provided",
    }

    if not resume_text:
        return fallback

    prompt = f"""
Extract candidate information from this resume.

Return only valid JSON:
{{
    "name": null,
    "skills": [],
    "experience": null,
    "location": null,
    "notice_period": null,
    "expected_ctc": null
}}

Rules:
- Use the actual candidate name if explicitly stated.
- Do not use the filename as the candidate's real name.
- Experience must be total professional work experience in years.
- Do not count education duration as work experience.
- Do not infer missing information.
- Use null when information is unavailable.
- Extract only skills supported by the resume.

RESUME:
{resume_text[:16000]}
"""

    try:
        data = _parse_json(_generate(prompt))

        skills = _clean_skills(data.get("skills", []))

        experience = _safe_float(data.get("experience"))

        name = str(
            data.get("name") or fallback["name"]
        ).strip()

        if not name or name.lower() in ("null", "unknown", "none"):
            name = fallback["name"]

        def clean_field(value):
            if value is None:
                return "Not provided"

            value = str(value).strip()

            if value.lower() in ("", "null", "none", "unknown"):
                return "Not provided"

            return value

        return {
            "candidate_id": "",
            "name": name,
            "skills": skills or fallback["skills"],
            "experience": (
                experience
                if experience is not None
                else fallback["experience"]
            ),
            "location": clean_field(data.get("location")),
            "notice_period": clean_field(data.get("notice_period")),
            "expected_ctc": clean_field(data.get("expected_ctc")),
        }

    except Exception:
        return fallback


# --------------------------------------------------
# MATCH SCORING
# --------------------------------------------------

def _experience_points(candidate_exp, exp_range):
    years = _safe_float(candidate_exp)

    if years is None:
        return None

    minimum, maximum = exp_range

    if minimum is None and maximum is None:
        return None

    minimum = minimum if minimum is not None else 0

    if maximum is not None and years > maximum:
        # Meeting the maximum is not a strict penalty.
        # Experience above the requirement remains eligible.
        return 30.0

    if years < minimum:
        if minimum <= 0:
            return 30.0

        return round(30.0 * years / minimum, 2)

    return 30.0


def _score(required_skills, exp_range, candidate_skills, candidate_exp):
    required = _clean_skills(required_skills)
    candidate = _clean_skills(candidate_skills)

    candidate_set = set(candidate)

    matched = [
        skill for skill in required
        if skill in candidate_set
    ]

    missing = [
        skill for skill in required
        if skill not in candidate_set
    ]

    # Skill component: 70 points.
    if required:
        skill_points = 70.0 * len(matched) / len(required)
    else:
        skill_points = None

    # Experience component: 30 points.
    exp_points = _experience_points(candidate_exp, exp_range)

    # Normalize only across available dimensions.
    available_points = []
    maximum_points = []

    if skill_points is not None:
        available_points.append(skill_points)
        maximum_points.append(70.0)

    if exp_points is not None:
        available_points.append(exp_points)
        maximum_points.append(30.0)

    if not available_points:
        score = 0.0
    else:
        score = (
            sum(available_points)
            / sum(maximum_points)
        ) * 100

    score = round(max(0.0, min(100.0, score)), 2)

    breakdown = {
        "skills": (
            round(skill_points, 2)
            if skill_points is not None
            else None
        ),
        "experience": exp_points,
    }

    return score, matched, missing, breakdown


# --------------------------------------------------
# RECRUITER NOTE
# --------------------------------------------------

def _ai_note(
    role,
    req_skills,
    candidate_name,
    candidate_skills,
    candidate_exp,
    match_score,
    matched=None,
    missing=None,
):
    matched = matched or []
    missing = missing or []

    fallback = (
        f"{candidate_name} has a {match_score:.1f}% "
        f"job match for {role}. "
        f"Matched skills: {', '.join(matched) or 'None identified'}. "
        f"Skills to verify: {', '.join(missing) or 'None identified'}."
    )

    prompt = f"""
Write two concise recruiter observations based only on evidence.

Do not invent facts.
Do not make a hiring decision.
Do not infer personality or protected characteristics.

Role: {role}
Required skills: {req_skills}
Candidate skills: {candidate_skills}
Experience: {candidate_exp}
Matched skills: {matched}
Missing skills: {missing}
Job match score: {match_score}/100
"""

    try:
        note = _generate(prompt)

        if len(note) > 20:
            return note

    except Exception:
        pass

    return fallback


# --------------------------------------------------
# CANDIDATE ANALYSIS
# --------------------------------------------------

def analyze_candidate(*args):
    """Support the calling formats used by the app."""

    if len(args) == 5:
        _, candidate, skills, exp_range, role = args

    elif len(args) == 4:
        candidate, skills, exp_range, role = args

    elif len(args) == 2:
        jd_text, candidate = args
        skills, exp_range, role = extract_requirements(jd_text)

    else:
        raise ValueError("Invalid analyze_candidate arguments.")

    if not isinstance(candidate, dict):
        raise TypeError("Candidate must be a dictionary.")

    score, matched, missing, breakdown = _score(
        skills or [],
        exp_range or (None, None),
        candidate.get("skills", []),
        candidate.get("experience"),
    )

    name = candidate.get("name") or "Candidate"

    note = _ai_note(
        role or "Role not identified",
        skills or [],
        name,
        candidate.get("skills", []),
        candidate.get("experience"),
        score,
        matched,
        missing,
    )

    return {
        "match_score": score,
        "matched": matched,
        "missing": missing,
        "score_breakdown": breakdown,
        "recruiter_note": note,
        "role": role,
    }


def analyze(jd_text, resume_text):
    skills, exp_range, role = extract_requirements(jd_text)

    profile = extract_candidate_profile(
        resume_text,
        "Candidate"
    )

    result = analyze_candidate(
        profile,
        skills,
        exp_range,
        role
    )

    result["candidate_profile"] = profile

    return result


# --------------------------------------------------
# CANDIDATE INTEREST ASSESSMENT
# --------------------------------------------------

def _fallback_interest_assessment(answer):
    text = re.sub(
        r"\s+",
        " ",
        str(answer or "").strip().lower()
    )

    negative = [
        r"\bnot interested\b",
        r"\bno longer interested\b",
        r"\bnot looking\b",
        r"\bdecline\b",
        r"\bdo not want\b",
        r"\bnot open to\b",
        r"\bnot willing\b",
        r"\bno thanks\b",
    ]

    positive = [
        r"\bvery interested\b",
        r"\bi am interested\b",
        r"\bi'm interested\b",
        r"\binterested in the role\b",
        r"\binterested because\b",
        r"\bkeen to proceed\b",
        r"\bopen to exploring\b",
        r"\bopen to discussing\b",
        r"\bexcited about\b",
        r"\bwould like to know more\b",
        r"\bkeen to learn more\b",
    ]

    # Check negative wording first to avoid false positives.
    if any(re.search(pattern, text) for pattern in negative):
        return {
            "interest_delta": -10,
            "sentiment": "negative",
            "ai_followup": (
                "Thank you for clarifying. "
                "Would you like to share any preferences?"
            ),
        }

    if any(re.search(pattern, text) for pattern in positive):
        return {
            "interest_delta": 10,
            "sentiment": "positive",
            "ai_followup": (
                "Thank you for sharing your interest. "
                "What interests you most about this role?"
            ),
        }

    return {
        "interest_delta": 0,
        "sentiment": "neutral",
        "ai_followup": (
            "Thank you for sharing. "
            "Could you tell us a little more about your interest?"
        ),
    }


def ai_assess_interest(name, question, answer, history=None):
    """Assess interest only from direct interest questions."""

    question_text = str(question or "").lower()

    is_interest_question = (
        "open to exploring new opportunities" in question_text
        or "what interests you most" in question_text
        or "interested in this opportunity" in question_text
        or "interest in this role" in question_text
    )

    if not is_interest_question:
        return {
            "interest_delta": 0,
            "sentiment": "neutral",
            "ai_followup": "Thank you for sharing that!",
        }

    # Deterministic assessment ensures clear positive and negative
    # wording is not overridden by an inconsistent AI response.
    return _fallback_interest_assessment(answer)


def interest_score(answer):
    """Compatibility helper for the single-candidate app tab."""

    assessment = _fallback_interest_assessment(answer)

    if assessment["sentiment"] == "positive":
        return 75

    if assessment["sentiment"] == "negative":
        return 20

    return None
