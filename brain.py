
"""TalentAI Scout — candidate matching and assessment engine."""

import json
import os
import re

from dotenv import load_dotenv

load_dotenv()

# Use the google-genai package listed in requirements.txt.
try:
    from google import genai
except ImportError:
    genai = None

API_KEY = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
MODEL_NAME = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

client = genai.Client(api_key=API_KEY) if genai and API_KEY else None


def gemini_available():
    return client is not None


def _generate(prompt):
    if client is None:
        raise RuntimeError("Gemini API key is not configured.")

    response = client.models.generate_content(
        model=MODEL_NAME,
        contents=prompt
    )

    if not response.text:
        raise ValueError("Gemini returned an empty response.")

    return response.text.strip()


def _parse_json(raw):
    raw = re.sub(r"^```(?:json)?\s*", "", raw.strip(), flags=re.I)
    raw = re.sub(r"\s*```$", "", raw)
    data = json.loads(raw)

    if not isinstance(data, dict):
        raise ValueError("Expected a JSON object.")

    return data


ALIASES = {
    "powerbi": "power bi",
    "power-bi": "power bi",
    "ms excel": "excel",
    "microsoft excel": "excel",
    "ml": "machine learning",
    "data analytics": "data analysis",
    "data visualization": "data visualization",
    "customer relationship management": "crm",
    "client relationship management": "crm",
    "recruiting": "recruitment",
    "talent sourcing": "recruitment",
    "nlp": "natural language processing",
}

KNOWN_SKILLS = [
    "python", "sql", "excel", "power bi", "tableau",
    "machine learning", "deep learning",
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
    "client handling", "target achievement"
]


def _normalise_skill(skill):
    value = re.sub(r"\s+", " ", str(skill or "").strip().lower())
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

    for skill in KNOWN_SKILLS:
        pattern = r"(?<![a-z0-9+#.])" + re.escape(skill) + r"(?![a-z0-9+#.])"

        if re.search(pattern, text):
            found.append(skill)

    return _clean_skills(found)


def _fallback_exp(text):
    text = str(text or "").lower()

    match = re.search(
        r"(\d+(?:\.\d+)?)\s*(?:-|to)\s*(\d+(?:\.\d+)?)\s*years?",
        text
    )

    if match:
        return float(match.group(1)), float(match.group(2))

    match = re.search(r"(\d+(?:\.\d+)?)\s*\+?\s*years?", text)

    if match:
        years = float(match.group(1))
        return years, years

    return None, None


def _fallback_role(text):
    text = str(text or "").lower()

    roles = [
        ("Data Analyst", "data analyst"),
        ("Sales Executive", "sales executive"),
        ("HR / Recruiter", "recruiter"),
        ("Digital Marketing", "digital marketing"),
        ("Business Analyst", "business analyst"),
        ("Software Developer", "software developer")
    ]

    for role, keyword in roles:
        if keyword in text:
            return role

    return "Role not identified"


def extract_requirements(jd_text):
    jd_text = str(jd_text or "").strip()

    fallback_skills = _fallback_skills(jd_text)
    fallback_exp = _fallback_exp(jd_text)
    fallback_role = _fallback_role(jd_text)

    if not jd_text:
        return [], (None, None), fallback_role

    prompt = f"""
Extract job requirements from this description.

Return only valid JSON:
{{
  "role": "job title",
  "skills": [],
  "exp_min": null,
  "exp_max": null
}}

Only include explicitly stated requirements.
Use null for unspecified experience.

JOB DESCRIPTION:
{jd_text[:12000]}
"""

    try:
        data = _parse_json(_generate(prompt))

        skills = _clean_skills(data.get("skills", []))
        if not skills:
            skills = fallback_skills

        minimum = data.get("exp_min")
        maximum = data.get("exp_max")

        minimum = float(minimum) if minimum is not None else fallback_exp[0]
        maximum = float(maximum) if maximum is not None else fallback_exp[1]

        if minimum is not None and maximum is not None and maximum < minimum:
            minimum, maximum = maximum, minimum

        role = str(data.get("role") or fallback_role).strip()

        return skills[:20], (minimum, maximum), role

    except Exception:
        return fallback_skills[:20], fallback_exp, fallback_role


def extract_candidate_profile(resume_text, filename="Candidate"):
    resume_text = str(resume_text or "").strip()

    fallback_name = os.path.splitext(os.path.basename(filename))[0]

    fallback = {
        "candidate_id": "",
        "name": fallback_name or "Candidate",
        "skills": _fallback_skills(resume_text),
        "experience": None,
        "location": "Not provided",
        "notice_period": "Not provided",
        "expected_ctc": "Not provided"
    }

    exp_min, _ = _fallback_exp(resume_text)

    if exp_min is not None:
        fallback["experience"] = exp_min

    if not resume_text:
        return fallback

    prompt = f"""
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

Do not invent information.
Use null when experience is unclear.

RESUME:
{resume_text[:14000]}
"""

    try:
        data = _parse_json(_generate(prompt))

        skills = _clean_skills(data.get("skills", []))

        experience = data.get("experience")

        try:
            experience = float(experience) if experience is not None else None
            if experience is not None and experience < 0:
                experience = None
        except (TypeError, ValueError):
            experience = None

        return {
            "candidate_id": "",
            "name": str(data.get("name") or fallback["name"]),
            "skills": skills or fallback["skills"],
            "experience": experience if experience is not None else fallback["experience"],
            "location": str(data.get("location") or "Not provided"),
            "notice_period": str(data.get("notice_period") or "Not provided"),
            "expected_ctc": str(data.get("expected_ctc") or "Not provided")
        }

    except Exception:
        return fallback


def _experience_points(candidate_exp, exp_range):
    if candidate_exp is None:
        return None

    try:
        years = float(candidate_exp)
    except (TypeError, ValueError):
        return None

    if years < 0:
        return None

    minimum, maximum = exp_range

    if minimum is None and maximum is None:
        return 30.0

    minimum = minimum if minimum is not None else 0
    maximum = maximum if maximum is not None else minimum

    if years < minimum:
        if minimum <= 0:
            return 30.0

        return round(30 * years / minimum, 2)

    return 30.0


def _score(required_skills, exp_range, candidate_skills, candidate_exp):
    required = _clean_skills(required_skills)
    candidate = _clean_skills(candidate_skills)

    candidate_set = set(candidate)

    matched = [skill for skill in required if skill in candidate_set]
    missing = [skill for skill in required if skill not in candidate_set]

    skill_points = (
        70 * len(matched) / len(required)
        if required else 70
    )

    exp_points = _experience_points(candidate_exp, exp_range)

    if exp_points is None:
        # Unknown experience is not treated as zero.
        score = skill_points / 70 * 100
    else:
        score = skill_points + exp_points

    score = round(max(0, min(100, score)), 2)

    breakdown = {
        "skills": round(skill_points, 2),
        "experience": exp_points
    }

    return score, matched, missing, breakdown


def _ai_note(role, req_skills, candidate_name,
             candidate_skills, candidate_exp, match_score,
             matched=None, missing=None):

    matched = matched or []
    missing = missing or []

    fallback = (
        f"{candidate_name} has a {match_score:.1f}% match for {role}. "
        f"Matched skills: {', '.join(matched) or 'None identified'}. "
        f"Skills to verify: {', '.join(missing) or 'None identified'}."
    )

    prompt = f"""
Write two concise, evidence-based recruiter sentences.
Do not invent facts or make a hiring decision.

Role: {role}
Required skills: {req_skills}
Candidate skills: {candidate_skills}
Experience: {candidate_exp}
Matched skills: {matched}
Missing skills: {missing}
Match score: {match_score}/100
"""

    try:
        note = _generate(prompt)
        return note if len(note) > 20 else fallback
    except Exception:
        return fallback


def analyze_candidate(*args):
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
        candidate.get("experience")
    )

    name = candidate.get("name", "Candidate")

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
        "role": role
    }


def analyze(jd_text, resume_text):
    skills, exp_range, role = extract_requirements(jd_text)

    profile = extract_candidate_profile(resume_text, "Candidate")

    result = analyze_candidate(profile, skills, exp_range, role)

    result["candidate_profile"] = profile

    return result


def _fallback_interest_assessment(answer):
    text = re.sub(r"\s+", " ", str(answer or "").strip().lower())

    negative = [
        r"\bnot interested\b",
        r"\bno longer interested\b",
        r"\bnot looking\b",
        r"\bdecline\b",
        r"\bdo not want\b"
    ]

    positive = [
        r"\bvery interested\b",
        r"\bkeen to proceed\b",
        r"\binterested in the role\b",
        r"\bopen to discussing\b",
        r"\bexcited about\b"
    ]

    if any(re.search(pattern, text) for pattern in negative):
        return {
            "interest_delta": -10,
            "sentiment": "negative",
            "ai_followup": "Thank you for clarifying. Would you like to share any preferences?"
        }

    if any(re.search(pattern, text) for pattern in positive):
        return {
            "interest_delta": 10,
            "sentiment": "positive",
            "ai_followup": "Thank you. What interests you most about this role?"
        }

    return {
        "interest_delta": 0,
        "sentiment": "neutral",
        "ai_followup": "Could you tell us a little more about your interest?"
    }


def ai_assess_interest(name, question, answer, history=None):
    fallback = _fallback_interest_assessment(answer)

    prompt = f"""
Assess only the candidate's expressed interest.
Consider the question, answer and conversation history.
Do not infer interest from personal or demographic details.
Do not make a hiring recommendation.

Return only valid JSON:
{{
  "interest_delta": 0,
  "sentiment": "neutral",
  "ai_followup": "One neutral follow-up question"
}}

interest_delta must be -10, 0 or 10.
sentiment must be positive, neutral or negative.

Candidate: {name}
Question: {question}
Answer: {answer}
History: {json.dumps(history or [])[:5000]}
"""

    try:
        data = _parse_json(_generate(prompt))

        delta = int(data.get("interest_delta", 0))

        if delta not in (-10, 0, 10):
            delta = fallback["interest_delta"]

        sentiment = str(data.get("sentiment", "neutral")).lower()

        if sentiment not in ("positive", "neutral", "negative"):
            sentiment = fallback["sentiment"]

        return {
            "interest_delta": delta,
            "sentiment": sentiment,
            "ai_followup": str(data.get("ai_followup") or fallback["ai_followup"])
        }

    except Exception:
        return fallback


def interest_score(answer):
    assessment = _fallback_interest_assessment(answer)

    if assessment["sentiment"] == "positive":
        return 75

    if assessment["sentiment"] == "negative":
        return 20

    return None
