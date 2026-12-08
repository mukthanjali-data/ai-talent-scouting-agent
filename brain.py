
"""TalentAI Scout — evidence-based candidate matching engine.

Features:
- Gemini-powered extraction with deterministic fallbacks.
- HR skills and competency extraction.
- Evidence-based matched, partial and missing assessments.
- Normalized job-match scoring.
- Separate candidate-interest assessment.
- Human recruiter review remains essential.
"""

import json
import os
import re

from dotenv import load_dotenv

load_dotenv()

# ==================================================
# 1. GEMINI CONFIGURATION
# ==================================================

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
        raise RuntimeError("Gemini is unavailable or the API key is missing.")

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

    # Handle JSON surrounded by explanatory text.
    start = raw.find("{")
    end = raw.rfind("}")

    if start == -1 or end == -1:
        raise ValueError("No JSON object found.")

    data = json.loads(raw[start:end + 1])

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


def _clean_text(value, default="Not provided"):
    if value is None:
        return default

    value = str(value).strip()

    if value.lower() in ("", "none", "null", "unknown", "n/a"):
        return default

    return value


# ==================================================
# 2. NORMALIZATION AND REQUIREMENT VOCABULARY
# ==================================================

ALIASES = {
    "microsoft excel": "excel",
    "ms excel": "excel",
    "microsoft word": "ms word",
    "ms word": "ms word",
    "microsoft office": "microsoft office",
    "ms office": "microsoft office",

    "human resources": "hr",
    "human resource": "hr",
    "human resource management": "hr",
    "hr management": "hr",

    "recruiting": "recruitment",
    "talent acquisition": "recruitment",
    "candidate sourcing": "recruitment",

    "human resources information system": "hris",
    "human resource information system": "hris",
    "hr information system": "hris",
    "hris database management": "hris",

    "record keeping": "recordkeeping",
    "records management": "recordkeeping",
    "employee records management": "recordkeeping",

    "oral and written communication": "communication",
    "verbal communication": "communication",
    "written communication": "communication",

    "employee orientation": "orientation",
    "new employee orientation": "orientation",
    "employee onboarding": "onboarding",

    "training and development": "training",
    "employee training": "training",

    "employee benefits": "benefits",
    "benefit administration": "benefits",

    "employment laws": "employment law",
    "labor law": "employment law",
    "labour law": "employment law",

    "data management": "data management",
    "data entry": "data entry",

    "report generation": "reporting",
    "report preparation": "reporting",

    "employee engagement initiatives": "employee engagement",
    "employee relations management": "employee relations",

    "interview coordination": "interview coordination",
    "interview scheduling": "interview coordination",

    "confidential handling of information": "confidentiality",
    "handling confidential information": "confidentiality",

    "problem-solving": "problem solving",
}


KNOWN_REQUIREMENTS = [
    "advanced excel",
    "microsoft office",
    "employment law",
    "employee relations",
    "employee engagement",
    "employee benefits",
    "confidentiality",
    "communication",
    "recordkeeping",
    "interview coordination",
    "recruitment",
    "orientation",
    "onboarding",
    "training",
    "benefits",
    "compensation",
    "organization development",
    "organizational development",
    "hris",
    "database management",
    "data management",
    "data entry",
    "reporting",
    "payroll",
    "performance management",
    "administration",
    "compliance",
    "employee support",
    "safety",
    "wellness",
    "health reporting",
    "documentation",
    "excel",
    "ms word",
    "python",
    "sql",
    "power bi",
    "tableau",
    "project management",
    "leadership",
    "stakeholder management",
    "customer service",
    "problem solving",
    "teamwork",
    "time management",
]


def _normalise(value):
    value = re.sub(
        r"\s+",
        " ",
        str(value or "").strip().lower()
    )

    value = value.strip(" .,:;-/")

    return ALIASES.get(value, value)


def _clean_list(values):
    if not isinstance(values, list):
        return []

    result = []
    seen = set()

    for item in values:
        if isinstance(item, dict):
            item = item.get("name") or item.get("requirement")

        value = _normalise(item)

        if value and value not in seen:
            result.append(value)
            seen.add(value)

    return result


def _contains_phrase(text, phrase):
    pattern = (
        r"(?<![a-z0-9+#])"
        + re.escape(phrase.lower())
        + r"(?![a-z0-9+#])"
    )
    return bool(re.search(pattern, text.lower()))


def _fallback_requirements(text):
    """Extract known requirements actually mentioned in the JD."""

    text = str(text or "").lower()
    found = []

    for requirement in sorted(
        KNOWN_REQUIREMENTS,
        key=len,
        reverse=True
    ):
        if _contains_phrase(text, requirement):
            found.append(_normalise(requirement))

    # Keep only unique normalized requirements.
    return _clean_list(found)


# ==================================================
# 3. EXPERIENCE EXTRACTION
# ==================================================

def _fallback_exp(text):
    """Extract an explicit experience requirement or resume claim."""

    text = str(text or "").lower()

    patterns = [
        r"(\d+(?:\.\d+)?)\s*(?:-|to)\s*(\d+(?:\.\d+)?)\s*years?",
        r"(\d+(?:\.\d+)?)\s*-\s*(\d+(?:\.\d+)?)\s*yrs?",
    ]

    for pattern in patterns:
        match = re.search(pattern, text)

        if match:
            first = float(match.group(1))
            second = float(match.group(2))
            return min(first, second), max(first, second)

    single_patterns = [
        r"(\d+(?:\.\d+)?)\s*\+?\s*years?\s+of\s+experience",
        r"experience\s+of\s+(\d+(?:\.\d+)?)\s*\+?\s*years?",
        r"(\d+(?:\.\d+)?)\s*\+?\s*years?\s+experience",
        r"(\d+(?:\.\d+)?)\s*\+?\s*yrs?\s+experience",
    ]

    for pattern in single_patterns:
        match = re.search(pattern, text)

        if match:
            years = float(match.group(1))
            return years, years

    return None, None


def _candidate_experience(text):
    minimum, maximum = _fallback_exp(text)

    if minimum is None:
        return None

    return minimum


# ==================================================
# 4. JOB ROLE EXTRACTION
# ==================================================

ROLE_KEYWORDS = [
    ("Human Resources Assistant", [
        "human resources assistant",
        "human resource assistant",
        "hr assistant"
    ]),
    ("HR Executive", ["hr executive", "human resource executive"]),
    ("HR Manager", ["hr manager", "human resources manager"]),
    ("Recruiter", ["recruiter", "talent acquisition specialist"]),
    ("Recruitment Coordinator", ["recruitment coordinator"]),
    ("Data Analyst", ["data analyst", "data analytics"]),
    ("Business Analyst", ["business analyst"]),
    ("Sales Executive", ["sales executive", "sales representative"]),
    ("Digital Marketing Executive", ["digital marketing executive"]),
    ("Software Developer", ["software developer", "software engineer"]),
    ("Python Developer", ["python developer"]),
    ("Frontend Developer", ["frontend developer", "front-end developer"]),
    ("Backend Developer", ["backend developer", "back-end developer"]),
    ("Accountant", ["accountant", "accounting executive"]),
    ("Administrative Assistant", ["administrative assistant"]),
    ("Operations Executive", ["operations executive"]),
]


def _fallback_role(text):
    text = str(text or "")

    patterns = [
        r"job\s*title\s*:\s*([^\n\r]+)",
        r"position\s*:\s*([^\n\r]+)",
        r"designation\s*:\s*([^\n\r]+)",
    ]

    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)

        if match:
            title = match.group(1).strip(" .:-")
            if title:
                return title.title()

    lower = text.lower()

    for role, keywords in ROLE_KEYWORDS:
        if any(keyword in lower for keyword in keywords):
            return role

    return "Role not identified"


# ==================================================
# 5. JOB DESCRIPTION EXTRACTION
# ==================================================

def extract_requirements(jd_text):
    """Return required items, experience range and job role."""

    jd_text = str(jd_text or "").strip()

    fallback_items = _fallback_requirements(jd_text)
    fallback_exp = _fallback_exp(jd_text)
    fallback_role = _fallback_role(jd_text)

    if not jd_text:
        return [], (None, None), fallback_role

    prompt = f"""
You are an experienced HR recruitment analyst.

Analyze this job description and extract the actual job requirements.

Return ONLY valid JSON in this format:

{{
  "role": "job title",
  "required_requirements": [
    "Microsoft Word",
    "Excel",
    "Employment law",
    "Confidentiality",
    "Communication",
    "HRIS",
    "Recordkeeping"
  ],
  "exp_min": null,
  "exp_max": null
}}

IMPORTANT RULES:

1. Extract requirements from qualifications and specific job responsibilities.
2. Include relevant skills and competencies.
3. Do not treat hobbies, benefits offered by the employer, or general company
   marketing language as requirements.
4. Do not treat skills the candidate will learn as mandatory existing skills.
5. Do not invent requirements.
6. Keep distinct requirements separate. For example, Excel and Microsoft Word
   must not be merged into one requirement.
7. Normalize equivalent wording without changing the meaning.
8. Only extract experience years if the employer explicitly specifies them.
9. If no experience requirement is stated, use null for both experience values.
10. Do not infer experience requirements from the job title.

JOB DESCRIPTION:
{jd_text[:18000]}
"""

    try:
        data = _parse_json(_generate(prompt))

        items = _clean_list(
            data.get("required_requirements", [])
        )

        if not items:
            items = fallback_items

        minimum = _safe_float(data.get("exp_min"))
        maximum = _safe_float(data.get("exp_max"))

        # Use fallback only when the JD contains a clear experience statement.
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

        role = _clean_text(
            data.get("role"),
            fallback_role
        )

        if role == "Not provided":
            role = fallback_role

        # Include explicit fallback requirements that Gemini may have missed.
        for item in fallback_items:
            if item not in items:
                items.append(item)

        return items[:40], (minimum, maximum), role

    except Exception:
        return fallback_items[:40], fallback_exp, fallback_role


# ==================================================
# 6. CANDIDATE NAME AND PROFILE EXTRACTION
# ==================================================

def _fallback_name(text, filename="Candidate"):
    """Try to identify a likely name near the beginning of a resume."""

    lines = [
        re.sub(r"\s+", " ", line).strip()
        for line in str(text or "").splitlines()
    ]

    for line in lines[:8]:
        if not line or len(line) > 55:
            continue

        if "@" in line or re.search(r"\d", line):
            continue

        if any(
            word in line.lower()
            for word in [
                "resume", "curriculum vitae", "profile",
                "professional summary", "hr assistant"
            ]
        ):
            continue

        # All-uppercase names, e.g. ETHAN MARTINEZ.
        if re.fullmatch(r"[A-Z][A-Z .'-]{2,45}", line):
            return line.title()

    # Filename is a last resort, not a candidate-name source.
    name = os.path.splitext(
        os.path.basename(filename)
    )[0]

    name = re.sub(r"[-_]+", " ", name).strip()

    return name.title() if name else "Candidate"


def _fallback_candidate_items(text):
    """Extract evidence terms from a resume."""

    text = str(text or "").lower()
    found = []

    for requirement in sorted(
        KNOWN_REQUIREMENTS,
        key=len,
        reverse=True
    ):
        if _contains_phrase(text, requirement):
            found.append(_normalise(requirement))

    # Evidence-based equivalents.
    evidence_rules = {
        "confidentiality": [
            "maintaining confidentiality",
            "confidential employee records",
            "confidential information",
        ],
        "recordkeeping": [
            "employee records",
            "maintaining employee records",
            "record retention",
            "filing and retention",
        ],
        "communication": [
            "communication with candidates",
            "employee inquiries",
            "respond to employee inquiries",
            "oral and written",
        ],
        "hris": [
            "hris system",
            "hris database",
            "human resources information system",
        ],
        "training": [
            "training sessions",
            "training programs",
            "initial training",
        ],
        "orientation": [
            "employee orientation",
            "orientation materials",
        ],
        "benefits": [
            "employee benefit meetings",
            "employee benefits",
            "benefit administration",
        ],
        "employee relations": [
            "employee inquiries",
            "employee engagement",
            "employee relations",
        ],
        "employment law": [
            "employment law",
            "labor law",
            "labour law",
        ],
    }

    for requirement, phrases in evidence_rules.items():
        if any(phrase in text for phrase in phrases):
            found.append(requirement)

    return _clean_list(found)


def extract_candidate_profile(resume_text, filename="Candidate"):
    resume_text = str(resume_text or "").strip()

    fallback = {
        "candidate_id": "",
        "name": _fallback_name(resume_text, filename),
        "skills": _fallback_candidate_items(resume_text),
        "competencies": [],
        "experience": _candidate_experience(resume_text),
        "location": "Not provided",
        "notice_period": "Not provided",
        "expected_ctc": "Not provided",
        "evidence": {},
    }

    if not resume_text:
        return fallback

    prompt = f"""
You are an HR resume analyst.

Extract factual information from this resume.

Return ONLY valid JSON:

{{
  "name": null,
  "skills": [],
  "competencies": [],
  "experience": null,
  "location": null,
  "notice_period": null,
  "expected_ctc": null,
  "evidence": {{
    "confidentiality": "short supporting resume evidence",
    "hris": "short supporting resume evidence"
  }}
}}

RULES:

1. Extract the actual candidate name from the resume.
2. Never use the uploaded filename as the candidate's name.
3. Extract total professional experience in years when explicitly stated.
4. Do not count education duration as work experience.
5. Do not invent Excel, Word, software, or other skills.
6. Separate technical skills from professional competencies.
7. Extract competencies such as communication, confidentiality,
   employee relations, training and recordkeeping when supported by evidence.
8. Evidence must be short phrases from the resume, not invented explanations.
9. Use null for information that is not available.
10. Do not infer salary, notice period or location.

RESUME:
{resume_text[:20000]}
"""

    try:
        data = _parse_json(_generate(prompt))

        skills = _clean_list(data.get("skills", []))
        competencies = _clean_list(data.get("competencies", []))

        # Add deterministic terms found in the resume.
        fallback_items = fallback["skills"]

        combined = _clean_list(
            skills + competencies + fallback_items
        )

        experience = _safe_float(data.get("experience"))

        if experience is None:
            experience = fallback["experience"]

        name = _clean_text(data.get("name"), fallback["name"])

        if name == "Not provided":
            name = fallback["name"]

        evidence = data.get("evidence", {})

        if not isinstance(evidence, dict):
            evidence = {}

        return {
            "candidate_id": "",
            "name": name,
            "skills": combined,
            "competencies": competencies,
            "experience": experience,
            "location": _clean_text(data.get("location")),
            "notice_period": _clean_text(data.get("notice_period")),
            "expected_ctc": _clean_text(data.get("expected_ctc")),
            "evidence": evidence,
        }

    except Exception:
        return fallback


# ==================================================
# 7. REQUIREMENT MATCHING
# ==================================================

# These relationships provide partial evidence, not automatic full matches.
PARTIAL_EVIDENCE = {
    "employment law": [
        "compliance",
        "regulations",
        "legal compliance",
    ],
    "employee relations": [
        "employee engagement",
        "employee inquiries",
        "employee support",
    ],
    "excel": [
        "data management",
        "reporting",
    ],
    "ms word": [
        "documentation",
        "reporting",
    ],
    "compensation": [
        "payroll",
        "benefits",
    ],
    "hris": [
        "database management",
        "data management",
    ],
    "communication": [
        "customer service",
        "client handling",
    ],
    "orientation": [
        "onboarding",
        "training",
    ],
    "recordkeeping": [
        "documentation",
        "data entry",
    ],
}


def _requirement_status(requirement, candidate_items):
    requirement = _normalise(requirement)
    candidate_set = set(_clean_list(candidate_items))

    if requirement in candidate_set:
        return "matched"

    partial_terms = PARTIAL_EVIDENCE.get(requirement, [])

    if any(
        _normalise(term) in candidate_set
        for term in partial_terms
    ):
        return "partial"

    return "missing"


# ==================================================
# 8. NORMALIZED JOB MATCH SCORING
# ==================================================

def _experience_points(candidate_exp, exp_range):
    years = _safe_float(candidate_exp)

    minimum, maximum = exp_range or (None, None)

    if years is None:
        return None

    if minimum is None and maximum is None:
        return None

    minimum = minimum if minimum is not None else 0

    if years < minimum:
        if minimum <= 0:
            return 30.0

        return round(30.0 * years / minimum, 2)

    # Meeting or exceeding the requirement earns full points.
    return 30.0


def _score(required_skills, exp_range, candidate_skills, candidate_exp):
    required = _clean_list(required_skills)
    candidate = _clean_list(candidate_skills)

    matched = []
    partial = []
    missing = []

    for requirement in required:
        status = _requirement_status(requirement, candidate)

        if status == "matched":
            matched.append(requirement)
        elif status == "partial":
            partial.append(requirement)
        else:
            missing.append(requirement)

    # Requirement component: 70 points.
    if required:
        requirement_points = (
            70.0 * (
                len(matched) + 0.5 * len(partial)
            ) / len(required)
        )
    else:
        requirement_points = None

    # Experience component: 30 points, only if required by the JD.
    exp_points = _experience_points(candidate_exp, exp_range)

    available_points = []
    maximum_points = []

    if requirement_points is not None:
        available_points.append(requirement_points)
        maximum_points.append(70.0)

    if exp_points is not None:
        available_points.append(exp_points)
        maximum_points.append(30.0)

    if not available_points:
        score = 0.0
    else:
        score = (
            sum(available_points) / sum(maximum_points)
        ) * 100

    score = round(max(0.0, min(100.0, score)), 2)

    breakdown = {
        "skills": (
            round(requirement_points, 2)
            if requirement_points is not None
            else None
        ),
        "experience": exp_points,
        "matched_count": len(matched),
        "partial_count": len(partial),
        "missing_count": len(missing),
        "total_requirements": len(required),
    }

    return score, matched, partial, missing, breakdown


# ==================================================
# 9. RECRUITER INSIGHT
# ==================================================

def _ai_note(
    role,
    req_skills,
    candidate_name,
    candidate_skills,
    candidate_exp,
    match_score,
    matched=None,
    missing=None,
    partial=None,
):
    matched = matched or []
    missing = missing or []
    partial = partial or []

    fallback = (
        f"{candidate_name} has a {match_score:.1f}% "
        f"job match for {role}. "
        f"Matched: {', '.join(matched) or 'None'}. "
        f"Partial evidence: {', '.join(partial) or 'None'}. "
        f"Missing or unverified: {', '.join(missing) or 'None'}."
    )

    # Deterministic fallback is always available.
    if client is None:
        return fallback

    prompt = f"""
Write two concise, neutral recruiter observations.

Use only the supplied evidence.
Do not invent qualifications or facts.
Do not make a hiring decision.
Do not infer personality or protected characteristics.

Role: {role}
Requirements: {req_skills}
Candidate evidence: {candidate_skills}
Experience stated: {candidate_exp}
Matched requirements: {matched}
Partial evidence: {partial}
Missing or unverified: {missing}
Job match score: {match_score}/100

Clearly distinguish partial evidence from confirmed evidence.
"""

    try:
        note = _generate(prompt)

        if len(note) > 20:
            return note

    except Exception:
        pass

    return fallback


# ==================================================
# 10. CANDIDATE ANALYSIS
# ==================================================

def analyze_candidate(*args):
    """Support existing app.py calling formats."""

    if len(args) == 5:
        _, candidate, requirements, exp_range, role = args

    elif len(args) == 4:
        candidate, requirements, exp_range, role = args

    elif len(args) == 2:
        jd_text, candidate = args
        requirements, exp_range, role = extract_requirements(jd_text)

    else:
        raise ValueError("Invalid analyze_candidate arguments.")

    if not isinstance(candidate, dict):
        raise TypeError("Candidate must be a dictionary.")

    candidate_items = _clean_list(
        candidate.get("skills", [])
        + candidate.get("competencies", [])
    )

    (
        score,
        matched,
        partial,
        missing,
        breakdown
    ) = _score(
        requirements or [],
        exp_range or (None, None),
        candidate_items,
        candidate.get("experience"),
    )

    name = candidate.get("name") or "Candidate"

    note = _ai_note(
        role or "Role not identified",
        requirements or [],
        name,
        candidate_items,
        candidate.get("experience"),
        score,
        matched,
        missing,
        partial,
    )

    requirement_details = []

    for requirement in _clean_list(requirements or []):
        status = _requirement_status(
            requirement,
            candidate_items
        )

        requirement_details.append({
            "requirement": requirement,
            "status": status,
        })

    return {
        "match_score": score,
        "matched": matched,
        "partial": partial,
        "missing": missing,
        "score_breakdown": breakdown,
        "requirement_details": requirement_details,
        "recruiter_note": note,
        "role": role,
    }


def analyze(jd_text, resume_text):
    requirements, exp_range, role = extract_requirements(jd_text)

    profile = extract_candidate_profile(
        resume_text,
        "Candidate"
    )

    result = analyze_candidate(
        profile,
        requirements,
        exp_range,
        role
    )

    result["candidate_profile"] = profile

    return result


# ==================================================
# 11. CANDIDATE INTEREST ASSESSMENT
# ==================================================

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
        r"\bdon't want\b",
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

    return _fallback_interest_assessment(answer)


def interest_score(answer):
    """Compatibility helper for the single-candidate app tab."""

    assessment = _fallback_interest_assessment(answer)

    if assessment["sentiment"] == "positive":
        return 75

    if assessment["sentiment"] == "negative":
        return 20

    return None
