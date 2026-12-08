
"""TalentAI Scout — candidate matching and assessment engine.

Features:
- Normalized job-match scoring
- Evidence-based candidate extraction
- Gemini integration with deterministic fallbacks
- Separate candidate-interest assessment
- No interest-based changes to job-match rankings
"""

import json
import os
import re

from dotenv import load_dotenv

load_dotenv()


# =========================================================
# 1. GEMINI CONFIGURATION
# =========================================================

try:
    from google import genai
except ImportError:
    genai = None


API_KEY = (
    os.getenv("GEMINI_API_KEY")
    or os.getenv("GOOGLE_API_KEY")
)

MODEL_NAME = os.getenv(
    "GEMINI_MODEL",
    "gemini-2.5-flash"
)

client = None

if genai and API_KEY:
    try:
        client = genai.Client(api_key=API_KEY)
    except Exception:
        client = None


def gemini_available():
    """Check whether Gemini is configured."""

    return client is not None


def _generate(prompt):
    """Generate text with Gemini."""

    if client is None:
        raise RuntimeError(
            "Gemini is unavailable. Check the API key and package."
        )

    response = client.models.generate_content(
        model=MODEL_NAME,
        contents=prompt
    )

    text = getattr(response, "text", None)

    if not text:
        raise ValueError("Gemini returned an empty response.")

    return text.strip()


def _parse_json(raw):
    """Safely parse a JSON object returned by Gemini."""

    raw = str(raw or "").strip()

    raw = re.sub(
        r"^```(?:json)?\s*",
        "",
        raw,
        flags=re.IGNORECASE
    )

    raw = re.sub(r"\s*```$", "", raw)

    try:
        data = json.loads(raw)

    except json.JSONDecodeError:
        start = raw.find("{")
        end = raw.rfind("}")

        if start == -1 or end <= start:
            raise ValueError("Gemini did not return valid JSON.")

        data = json.loads(raw[start:end + 1])

    if not isinstance(data, dict):
        raise ValueError("Expected a JSON object.")

    return data


def _safe_float(value):
    """Convert a value to a valid non-negative number."""

    if value is None or isinstance(value, bool):
        return None

    try:
        number = float(value)

        if number < 0:
            return None

        return number

    except (TypeError, ValueError):
        return None


def _safe_text(value, fallback="Not provided"):
    """Return clean text without accepting empty values."""

    if value is None:
        return fallback

    text = re.sub(r"\s+", " ", str(value)).strip()

    if not text or text.lower() in (
        "none",
        "null",
        "n/a",
        "not available"
    ):
        return fallback

    return text[:500]


# =========================================================
# 2. SKILL NORMALIZATION
# =========================================================

ALIASES = {
    "powerbi": "power bi",
    "power-bi": "power bi",
    "ms excel": "excel",
    "microsoft excel": "excel",
    "ml": "machine learning",
    "data analytics": "data analysis",
    "customer relationship management": "crm",
    "client relationship management": "crm",
    "recruiting": "recruitment",
    "talent sourcing": "recruitment",
    "nlp": "natural language processing",
    "natural language processing (nlp)": "natural language processing",
    "microsoft power bi": "power bi",
    "postgres": "postgresql",
    "js": "javascript",
}


KNOWN_SKILLS = [
    "natural language processing",
    "machine learning",
    "deep learning",
    "stakeholder management",
    "project management",
    "business analysis",
    "data visualization",
    "data analysis",
    "campaign management",
    "talent acquisition",
    "process management",
    "target achievement",
    "client handling",
    "lead generation",
    "field sales",
    "digital marketing",
    "social media",
    "communication",
    "leadership",
    "statistics",
    "recruitment",
    "interviewing",
    "documentation",
    "reporting",
    "operations",
    "negotiation",
    "screening",
    "analytics",
    "javascript",
    "postgresql",
    "kubernetes",
    "power bi",
    "tableau",
    "mongodb",
    "docker",
    "python",
    "excel",
    "react",
    "node.js",
    "java",
    "aws",
    "sql",
    "seo",
    "sales",
    "crm",
    "hr",
]


def _normalise_skill(skill):
    """Normalize skill names and aliases."""

    value = re.sub(
        r"\s+",
        " ",
        str(skill or "").strip().lower()
    )

    value = value.strip(" ,.;:")

    return ALIASES.get(value, value)


def _clean_skills(skills):
    """Remove empty, invalid and duplicate skills."""

    if not isinstance(skills, list):
        return []

    result = []
    seen = set()

    for skill in skills:

        if not isinstance(skill, str):
            continue

        value = _normalise_skill(skill)

        if value and value not in seen:
            result.append(value)
            seen.add(value)

    return result[:50]


def _fallback_skills(text):
    """Find known skills using conservative text matching."""

    text = str(text or "").lower()

    found = []

    for skill in KNOWN_SKILLS:

        pattern = (
            r"(?<![a-z0-9+#.])"
            + re.escape(skill)
            + r"(?![a-z0-9+#.])"
        )

        if re.search(pattern, text):
            found.append(skill)

    return _clean_skills(found)


# =========================================================
# 3. EXPERIENCE AND ROLE EXTRACTION
# =========================================================

def _fallback_exp(text):
    """Extract an explicitly stated experience range."""

    text = str(text or "").lower()

    range_match = re.search(
        r"(\d+(?:\.\d+)?)\s*"
        r"(?:-|–|—|to)\s*"
        r"(\d+(?:\.\d+)?)\s*years?",
        text
    )

    if range_match:

        minimum = float(range_match.group(1))
        maximum = float(range_match.group(2))

        return (
            min(minimum, maximum),
            max(minimum, maximum)
        )

    single_match = re.search(
        r"(\d+(?:\.\d+)?)\s*\+?\s*years?",
        text
    )

    if single_match:

        years = float(single_match.group(1))

        return years, years

    return None, None


def _fallback_role(text):
    """Identify a role from common job-title keywords."""

    text = str(text or "").lower()

    roles = [
        ("Data Analyst", "data analyst"),
        ("Sales Executive", "sales executive"),
        ("HR / Recruiter", "recruiter"),
        ("Digital Marketing", "digital marketing"),
        ("Business Analyst", "business analyst"),
        ("Software Developer", "software developer"),
        ("Data Scientist", "data scientist"),
        ("Project Manager", "project manager"),
    ]

    for role, keyword in roles:

        if keyword in text:
            return role

    return "Role not identified"


# =========================================================
# 4. JOB DESCRIPTION EXTRACTION
# =========================================================

def extract_requirements(jd_text):
    """Extract job skills, experience and role."""

    jd_text = str(jd_text or "").strip()

    fallback_skills = _fallback_skills(jd_text)
    fallback_exp = _fallback_exp(jd_text)
    fallback_role = _fallback_role(jd_text)

    if not jd_text:
        return [], (None, None), fallback_role

    prompt = f"""
You are a job-description analysis assistant.

Extract only requirements explicitly stated in the job description.

Return only valid JSON:
{{
    "role": "job title",
    "skills": [],
    "exp_min": null,
    "exp_max": null
}}

Rules:
- Include technical and relevant professional skills.
- Do not invent qualifications.
- Do not include generic words as skills.
- Experience must be numeric.
- Use null when experience is not specified.
- Do not confuse candidate benefits with requirements.

JOB DESCRIPTION:
{jd_text[:12000]}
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

        role = _safe_text(
            data.get("role"),
            fallback_role
        )

        return skills[:20], (minimum, maximum), role

    except Exception:

        return (
            fallback_skills[:20],
            fallback_exp,
            fallback_role
        )


# =========================================================
# 5. CANDIDATE PROFILE EXTRACTION
# =========================================================

def extract_candidate_profile(
    resume_text,
    filename="Candidate"
):
    """Extract candidate details from resume text."""

    resume_text = str(resume_text or "").strip()

    fallback_name = os.path.splitext(
        os.path.basename(filename)
    )[0]

    fallback = {
        "candidate_id": "",
        "name": fallback_name or "Candidate",
        "skills": _fallback_skills(resume_text),
        "experience": None,
        "location": "Not provided",
        "notice_period": "Not provided",
        "expected_ctc": "Not provided",
    }

    fallback_exp = _fallback_exp(resume_text)

    if fallback_exp[0] is not None:
        fallback["experience"] = fallback_exp[0]

    if not resume_text:
        return fallback

    prompt = f"""
You are a resume information extraction assistant.

Extract information explicitly stated in this resume.

Return only valid JSON:
{{
    "name": "",
    "skills": [],
    "experience": null,
    "location": "Not provided",
    "notice_period": "Not provided",
    "expected_ctc": "Not provided"
}}

Rules:
- Do not invent information.
- Extract skills only when supported by resume content.
- Experience must be total professional experience in years.
- Do not mistake graduation year for experience.
- Use null if total experience cannot be determined.
- Use "Not provided" for missing information.
- Do not infer location, salary or notice period.

RESUME:
{resume_text[:14000]}
"""

    try:

        data = _parse_json(_generate(prompt))

        skills = _clean_skills(data.get("skills", []))

        experience = _safe_float(
            data.get("experience")
        )

        if experience is None:
            experience = fallback["experience"]

        return {
            "candidate_id": "",
            "name": _safe_text(
                data.get("name"),
                fallback["name"]
            ),
            "skills": skills or fallback["skills"],
            "experience": experience,
            "location": _safe_text(data.get("location")),
            "notice_period": _safe_text(
                data.get("notice_period")
            ),
            "expected_ctc": _safe_text(
                data.get("expected_ctc")
            ),
        }

    except Exception:

        return fallback


# =========================================================
# 6. NORMALIZED MATCH SCORING
# =========================================================

def _experience_points(candidate_exp, exp_range):
    """Return an experience score out of 30.

    Unknown experience is None, not zero.
    Meeting the minimum requirement earns full points.
    Experience above the minimum is not automatically penalized.
    """

    years = _safe_float(candidate_exp)

    if years is None:
        return None

    minimum, maximum = exp_range

    if minimum is None and maximum is None:
        return None

    if minimum is not None and years < minimum:

        if minimum <= 0:
            return 30.0

        return round(
            30 * years / minimum,
            2
        )

    return 30.0


def _score(
    required_skills,
    exp_range,
    candidate_skills,
    candidate_exp
):
    """Calculate a normalized job-match score.

    When both skill and experience requirements are available:
        Skills = 70%
        Experience = 30%

    If experience is unknown or not required, available
    components are normalized rather than treating unknown
    information as a zero score.
    """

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

    skill_coverage = (
        len(matched) / len(required)
        if required else None
    )

    experience_points = _experience_points(
        candidate_exp,
        exp_range or (None, None)
    )

    skill_points = (
        round(70 * skill_coverage, 2)
        if skill_coverage is not None
        else None
    )

    if skill_coverage is not None and experience_points is not None:

        score = skill_points + experience_points

    elif skill_coverage is not None:

        # Normalize the available skill component to 100.
        score = skill_coverage * 100

    elif experience_points is not None:

        # Normalize the available experience component to 100.
        score = experience_points / 30 * 100

    else:

        # No usable requirements were extracted.
        score = 0.0

    score = round(
        max(0.0, min(100.0, score)),
        2
    )

    breakdown = {
        "skills": skill_points,
        "experience": experience_points,
        "skill_coverage": (
            round(skill_coverage * 100, 2)
            if skill_coverage is not None
            else None
        ),
    }

    return score, matched, missing, breakdown


# =========================================================
# 7. RECRUITER INSIGHTS
# =========================================================

def _ai_note(
    role,
    req_skills,
    candidate_name,
    candidate_skills,
    candidate_exp,
    match_score,
    matched=None,
    missing=None
):
    """Generate evidence-based recruiter notes."""

    matched = matched or []
    missing = missing or []

    fallback = (
        f"{candidate_name} has a {match_score:.1f}% "
        f"job match for {role}. "
        f"Matched skills: "
        f"{', '.join(matched) or 'None identified'}. "
        f"Skills to verify: "
        f"{', '.join(missing) or 'None identified'}."
    )

    prompt = f"""
Write two concise recruiter-insight sentences.

Use only the evidence supplied below.
Do not invent qualifications.
Do not make a hiring decision.
Do not infer personality or protected characteristics.

Role: {role}
Required skills: {req_skills}
Candidate skills: {candidate_skills}
Experience: {candidate_exp}
Matched skills: {matched}
Missing skills: {missing}
Job match score: {match_score}/100

Mention relevant strengths and skills to verify.
"""

    try:

        note = _generate(prompt)

        if len(note) > 20:
            return note[:1200]

        return fallback

    except Exception:

        return fallback


# =========================================================
# 8. CANDIDATE ANALYSIS
# =========================================================

def analyze_candidate(*args):
    """Analyze a candidate.

    Supported signatures:
        analyze_candidate(candidate, skills, exp_range, role)
        analyze_candidate(old_argument, candidate, skills, exp_range, role)
        analyze_candidate(jd_text, candidate)
    """

    if len(args) == 5:

        _, candidate, skills, exp_range, role = args

    elif len(args) == 4:

        candidate, skills, exp_range, role = args

    elif len(args) == 2:

        jd_text, candidate = args

        skills, exp_range, role = extract_requirements(
            jd_text
        )

    else:

        raise ValueError(
            "Invalid analyze_candidate arguments."
        )

    if not isinstance(candidate, dict):
        raise TypeError("Candidate must be a dictionary.")

    score, matched, missing, breakdown = _score(
        skills or [],
        exp_range or (None, None),
        candidate.get("skills", []),
        candidate.get("experience")
    )

    name = _safe_text(
        candidate.get("name"),
        "Candidate"
    )

    note = _ai_note(
        role,
        skills or [],
        name,
        candidate.get("skills", []),
        candidate.get("experience"),
        score,
        matched,
        missing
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
    """Evaluate one resume against a job description."""

    skills, exp_range, role = extract_requirements(
        jd_text
    )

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


# =========================================================
# 9. CANDIDATE INTEREST CLASSIFICATION
# =========================================================

def _fallback_interest_assessment(answer):
    """Classify explicit positive, negative or neutral wording."""

    text = re.sub(
        r"\s+",
        " ",
        str(answer or "").strip().lower()
    )

    if not text:

        return {
            "interest_delta": 0,
            "sentiment": "neutral",
            "ai_followup": "Please share your response when ready."
        }

    negative_patterns = [
        r"\bnot interested\b",
        r"\bno longer interested\b",
        r"\bnot looking\b",
        r"\bdecline\b",
        r"\bdo not want\b",
        r"\bdon't want\b",
        r"\bnot open to\b",
        r"\bnot willing\b",
        r"\bno thanks\b",
        r"\bnot considering\b",
    ]

    positive_patterns = [
        r"\bvery interested\b",
        r"\bi am interested\b",
        r"\bi'm interested\b",
        r"\binterested in the role\b",
        r"\binterested because\b",
        r"\bkeen to proceed\b",
        r"\bopen to discussing\b",
        r"\bexcited about\b",
        r"\blooking forward to\b",
        r"\bi would like to know more\b",
        r"\bi would love to\b",
    ]

    # Negative statements take priority.
    if any(
        re.search(pattern, text)
        for pattern in negative_patterns
    ):

        return {
            "interest_delta": -10,
            "sentiment": "negative",
            "ai_followup": (
                "Thank you for clarifying. "
                "Would you like to share any preferences?"
            )
        }

    if any(
        re.search(pattern, text)
        for pattern in positive_patterns
    ):

        return {
            "interest_delta": 10,
            "sentiment": "positive",
            "ai_followup": (
                "Thank you for sharing your interest. "
                "We appreciate your response."
            )
        }

    # Clear yes/no answers are useful for the first question.
    if re.match(r"^(yes|yeah|yep|sure|absolutely)\b", text):

        return {
            "interest_delta": 10,
            "sentiment": "positive",
            "ai_followup": "Thank you for confirming your interest."
        }

    if re.match(r"^(no|nope|never)\b", text):

        return {
            "interest_delta": -10,
            "sentiment": "negative",
            "ai_followup": "Thank you for letting us know."
        }

    return {
        "interest_delta": 0,
        "sentiment": "neutral",
        "ai_followup": (
            "Thank you for sharing. "
            "Could you tell us a little more about your interest?"
        )
    }


def _is_interest_question(question):
    """Only score answers to direct interest questions."""

    question = str(question or "").lower()

    interest_phrases = [
        "open to exploring new opportunities",
        "what interests you most",
        "interested in this role",
        "interest in this opportunity",
        "why are you interested",
    ]

    return any(
        phrase in question
        for phrase in interest_phrases
    )


def ai_assess_interest(
    name,
    question,
    answer,
    history=None
):
    """Assess candidate interest separately from job matching.

    Relocation, salary and notice-period answers do not
    change the interest score.
    """

    if not _is_interest_question(question):

        return {
            "interest_delta": 0,
            "sentiment": "neutral",
            "ai_followup": "Thank you for sharing that!"
        }

    # Deterministic assessment avoids an inconsistent
    # Gemini neutral response overriding clear wording.
    return _fallback_interest_assessment(answer)


def interest_score(answer):
    """Return a standalone interest indicator for compatibility."""

    assessment = _fallback_interest_assessment(answer)

    if assessment["sentiment"] == "positive":
        return 75

    if assessment["sentiment"] == "negative":
        return 20

    return None
