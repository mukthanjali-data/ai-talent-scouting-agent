
"""TalentAI Scout — general-purpose, evidence-based matching engine.

Design:
- Works across industries and job families.
- Uses Gemini for contextual requirement and resume extraction.
- Validates AI evidence against the original resume text.
- Separates mandatory and preferred requirements.
- Uses deterministic matching when Gemini is unavailable.
- Scores job requirements and explicitly required experience separately.
- Keeps candidate interest separate from job-match scoring.

Human recruiter review remains essential.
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

    start = raw.find("{")
    end = raw.rfind("}")

    if start == -1 or end == -1:
        raise ValueError("No JSON object found.")

    data = json.loads(raw[start:end + 1])

    if not isinstance(data, dict):
        raise ValueError("Expected a JSON object.")

    return data


# =========================================================
# 2. GENERAL TEXT UTILITIES
# =========================================================

def _normalise(value):
    value = str(value or "").lower()
    value = re.sub(r"[\u2010-\u2015]", "-", value)
    value = re.sub(r"\s+", " ", value)
    value = re.sub(r"[^a-z0-9+#./ -]", " ", value)
    value = re.sub(r"\s+", " ", value)
    return value.strip(" .,:;-/_")


def _normalise_evidence(value):
    """Normalize text for comparing evidence across PDF line breaks."""
    value = str(value or "").lower()
    value = re.sub(r"[\u2010-\u2015]", "-", value)
    value = re.sub(r"\s+", " ", value)
    return value.strip()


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

    if value.lower() in (
        "",
        "none",
        "null",
        "unknown",
        "n/a",
        "not available"
    ):
        return default

    return value


def _contains_phrase(text, phrase):
    text = _normalise_evidence(text)
    phrase = _normalise_evidence(phrase)

    if not text or not phrase:
        return False

    pattern = (
        r"(?<![a-z0-9+#])"
        + re.escape(phrase)
        + r"(?![a-z0-9+#])"
    )

    return bool(re.search(pattern, text))


def _clean_list(values):
    if not isinstance(values, list):
        return []

    output = []
    seen = set()

    for item in values:
        if isinstance(item, dict):
            item = (
                item.get("name")
                or item.get("requirement")
                or item.get("skill")
            )

        value = _normalise(item)

        if value and value not in seen:
            output.append(value)
            seen.add(value)

    return output


def _extract_names(values):
    """Accept either strings or structured requirement objects."""
    result = []

    if not isinstance(values, list):
        return result

    for item in values:
        if isinstance(item, dict):
            name = (
                item.get("name")
                or item.get("requirement")
                or item.get("skill")
            )
        else:
            name = item

        name = _normalise(name)

        if name and name not in result:
            result.append(name)

    return result


# =========================================================
# 3. EXPERIENCE EXTRACTION
# =========================================================

def _fallback_exp(text):
    """Find an explicitly stated experience requirement.

    Avoid interpreting general statements such as
    'the company has 10 years of experience' as a requirement.
    """

    text = str(text or "").lower()

    patterns = [
        r"(?:minimum|min\.?|at least|required|requires)"
        r"[^.\n]{0,70}?(\d+(?:\.\d+)?)\s*\+?\s*years?"
        r"(?:\s+of)?\s+experience",

        r"(\d+(?:\.\d+)?)\s*-\s*(\d+(?:\.\d+)?)"
        r"\s*years?\s+(?:of\s+)?experience",

        r"(\d+(?:\.\d+)?)\s*\+?\s*years?"
        r"\s+(?:of\s+)?experience\s+(?:required|needed|preferred)",
    ]

    for pattern in patterns:
        match = re.search(pattern, text)

        if match:
            if len(match.groups()) == 2:
                first = float(match.group(1))
                second = float(match.group(2))
                return min(first, second), max(first, second)

            years = float(match.group(1))
            return years, None

    return None, None


def _candidate_experience(text):
    """Conservative fallback for total experience stated in a resume."""

    text = str(text or "").lower()

    patterns = [
        r"(\d+(?:\.\d+)?)\s*\+?\s*years?"
        r"\s+of\s+professional\s+experience",

        r"(\d+(?:\.\d+)?)\s*\+?\s*years?"
        r"\s+of\s+work\s+experience",

        r"total\s+(?:professional\s+)?experience"
        r"[^.\n]{0,30}?(\d+(?:\.\d+)?)\s*years?",
    ]

    for pattern in patterns:
        match = re.search(pattern, text)

        if match:
            return float(match.group(1))

    return None


def _experience_points(candidate_exp, exp_range):
    """Return up to 30 points when the JD specifies experience."""

    minimum, maximum = exp_range or (None, None)
    years = _safe_float(candidate_exp)

    if minimum is None and maximum is None:
        return None

    # Unknown experience receives zero rather than being assumed.
    if years is None:
        return 0.0

    if minimum is None:
        minimum = 0

    if maximum is not None and maximum > minimum:
        if years < minimum:
            return round(30.0 * years / minimum, 2) if minimum else 30.0

        if years <= maximum:
            return 30.0

        return 30.0

    if minimum <= 0:
        return 30.0

    return round(min(30.0, 30.0 * years / minimum), 2)


# =========================================================
# 4. JOB ROLE EXTRACTION
# =========================================================

def _fallback_role(text):
    text = str(text or "")

    patterns = [
        r"job\s*title\s*:\s*([^\n\r]+)",
        r"position\s*:\s*([^\n\r]+)",
        r"role\s*:\s*([^\n\r]+)",
        r"designation\s*:\s*([^\n\r]+)",
    ]

    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)

        if match:
            title = match.group(1).strip(" .:-")

            if title and len(title) < 100:
                return title

    return "Role not identified"


# =========================================================
# 5. JOB DESCRIPTION REQUIREMENT EXTRACTION
# =========================================================

def _fallback_requirement_details(jd_text):
    """Limited offline fallback.

    This does not attempt to understand every job description.
    It extracts explicit requirement-like lines and labels them
    as mandatory only when the wording is reasonably clear.
    """

    lines = [
        re.sub(r"\s+", " ", line).strip(" \t-•*")
        for line in str(jd_text or "").splitlines()
    ]

    mandatory = []
    preferred = []

    mandatory_words = (
        "required",
        "must have",
        "minimum qualification",
        "qualifications",
        "proficient in",
        "proficiency in",
        "experience with",
        "ability to",
        "knowledge of",
        "strong skills in",
    )

    preferred_words = (
        "preferred",
        "nice to have",
        "desirable",
        "an advantage",
        "bonus",
    )

    heading_words = (
        "requirement",
        "qualification",
        "what you will do",
        "responsibilities",
        "what you'll do",
        "skills",
        "experience",
    )

    active_section = False

    for line in lines:
        if not line:
            continue

        lower = line.lower().strip(": ")

        if len(lower) < 65 and any(
            word in lower for word in heading_words
        ):
            active_section = True
            continue

        if len(lower) < 65 and (
            lower.endswith(":")
            or lower in ("about us", "company overview", "benefits")
        ):
            active_section = False

        is_preferred = any(
            word in lower for word in preferred_words
        )

        is_mandatory = (
            any(word in lower for word in mandatory_words)
            or active_section
        )

        if is_preferred:
            preferred.append(line)
        elif is_mandatory and len(line) > 12:
            mandatory.append(line)

    return {
        "role": _fallback_role(jd_text),
        "required_requirements": mandatory[:30],
        "preferred_requirements": preferred[:20],
        "exp_min": None,
        "exp_max": None,
        "extraction_method": "deterministic_fallback",
    }


def extract_requirement_details(jd_text):
    """Extract mandatory and preferred requirements from any JD."""

    jd_text = str(jd_text or "").strip()

    fallback = _fallback_requirement_details(jd_text)
    fallback_exp = _fallback_exp(jd_text)

    if not jd_text:
        return fallback

    prompt = f"""
You are a careful, evidence-based recruitment analyst.

Analyze the job description below.

Return ONLY valid JSON in this structure:

{{
  "role": "exact job title",
  "required_requirements": [
    "A specific mandatory skill, qualification or responsibility"
  ],
  "preferred_requirements": [
    "A specific desirable but non-mandatory skill"
  ],
  "exp_min": null,
  "exp_max": null
}}

IMPORTANT INSTRUCTIONS:

1. Identify the actual role and its requirements.
2. Separate mandatory requirements from preferred requirements.
3. Include explicit qualifications, tools, technical skills,
   professional competencies and relevant job responsibilities.
4. Do not treat company marketing, culture statements or benefits
   offered to employees as candidate requirements.
5. Do not treat skills the employee will learn, gain exposure to,
   or develop after joining as existing requirements.
6. Do not turn every sentence in a responsibility section into
   a separate skill.
7. Keep distinct tools and skills separate.
8. Do not infer a required degree, certification, years of experience,
   or technology that is not stated.
9. Extract experience years only when the employer specifies them.
10. Use null for experience values if no experience requirement exists.
11. Do not invent requirements.
12. Use concise, specific requirement names rather than copying
    entire paragraphs.
13. If the description is unclear, return fewer requirements rather
    than guessing.
14. Do not use protected characteristics or demographic details
    as hiring criteria.

JOB DESCRIPTION:
{jd_text[:24000]}
"""

    try:
        data = _parse_json(_generate(prompt))

        required = _extract_names(
            data.get("required_requirements", [])
        )

        preferred = _extract_names(
            data.get("preferred_requirements", [])
        )

        # Do not silently add broad fallback items to AI results.
        # That could reintroduce learning outcomes as requirements.
        minimum = _safe_float(data.get("exp_min"))
        maximum = _safe_float(data.get("exp_max"))

        if minimum is None and maximum is None:
            minimum, maximum = fallback_exp

        if (
            minimum is not None
            and maximum is not None
            and maximum < minimum
        ):
            minimum, maximum = maximum, minimum

        role = _clean_text(
            data.get("role"),
            fallback.get("role", "Role not identified")
        )

        return {
            "role": role,
            "required_requirements": required[:40],
            "preferred_requirements": preferred[:30],
            "exp_min": minimum,
            "exp_max": maximum,
            "extraction_method": "gemini",
        }

    except Exception:
        fallback["exp_min"] = fallback_exp[0]
        fallback["exp_max"] = fallback_exp[1]
        return fallback


def extract_requirements(jd_text):
    """Backward-compatible interface used by the existing app.py.

    Returns:
        required_requirements, (experience_min, experience_max), role
    """

    details = extract_requirement_details(jd_text)

    return (
        details["required_requirements"],
        (details["exp_min"], details["exp_max"]),
        details["role"],
    )


# =========================================================
# 6. CANDIDATE PROFILE EXTRACTION
# =========================================================

def _fallback_name(text, filename="Candidate"):
    lines = [
        re.sub(r"\s+", " ", line).strip()
        for line in str(text or "").splitlines()
    ]

    for line in lines[:10]:
        if not line or len(line) > 55:
            continue

        if "@" in line or re.search(r"\d", line):
            continue

        if any(
            word in line.lower()
            for word in (
                "resume",
                "curriculum vitae",
                "professional summary",
                "profile",
                "portfolio",
            )
        ):
            continue

        if re.fullmatch(r"[A-Z][A-Z .'-]{2,45}", line):
            return line.title()

    name = os.path.splitext(os.path.basename(filename))[0]
    name = re.sub(r"[-_]+", " ", name).strip()

    return name.title() if name else "Candidate"


def _fallback_resume_items(text):
    """Extract explicitly stated skills from a resume.

    Generic fallback is intentionally conservative. It does not
    infer tools from unrelated activities or job titles.
    """

    lines = [
        re.sub(r"\s+", " ", line).strip()
        for line in str(text or "").splitlines()
    ]

    items = []
    in_skills_section = False

    section_endings = (
        "experience",
        "employment",
        "education",
        "projects",
        "certifications",
        "summary",
        "objective",
        "achievements",
        "languages",
    )

    for line in lines:
        lower = line.lower().strip(" :")

        if len(lower) < 60 and any(
            marker in lower
            for marker in ("skills", "technical skills", "core competencies")
        ):
            in_skills_section = True
            continue

        if in_skills_section and len(lower) < 60 and any(
            marker in lower for marker in section_endings
        ):
            in_skills_section = False

        if in_skills_section:
            parts = re.split(r"[,;|•]", line)

            for part in parts:
                value = _normalise(part)

                if 1 < len(value) < 65:
                    items.append(value)

    return _clean_list(items)


def extract_candidate_profile(resume_text, filename="Candidate"):
    """Extract resume facts and retain original text for evidence checks."""

    resume_text = str(resume_text or "").strip()

    fallback = {
        "candidate_id": "",
        "name": _fallback_name(resume_text, filename),
        "skills": _fallback_resume_items(resume_text),
        "competencies": [],
        "experience": _candidate_experience(resume_text),
        "location": "Not provided",
        "notice_period": "Not provided",
        "expected_ctc": "Not provided",
        "evidence": {},
        "source_text": resume_text,
    }

    if not resume_text:
        return fallback

    prompt = f"""
You are an accurate resume information extraction assistant.

Extract only facts supported by the supplied resume.

Return ONLY valid JSON:

{{
  "name": null,
  "skills": [
    {{
      "name": "skill or tool",
      "evidence": "short exact quote from the resume"
    }}
  ],
  "competencies": [
    {{
      "name": "professional competency",
      "evidence": "short exact quote from the resume"
    }}
  ],
  "experience": null,
  "location": null,
  "notice_period": null,
  "expected_ctc": null
}}

RULES:

1. Extract the candidate's actual name if available.
2. Never use the uploaded filename as the candidate's name.
3. Extract tools, technologies, skills and competencies explicitly
   supported by the resume.
4. For each skill or competency, provide a short supporting quote.
5. The evidence quote must be copied from the resume, not invented.
6. Do not infer Excel, Word, programming languages, software,
   certifications or tools from unrelated work.
7. Do not count education duration as work experience.
8. Do not add hobbies as professional skills.
9. Do not infer location, salary or notice period.
10. Use null when information is unavailable.
11. Avoid duplicate skills.
12. Do not infer protected characteristics.

RESUME:
{resume_text[:24000]}
"""

    try:
        data = _parse_json(_generate(prompt))

        skills = _extract_names(data.get("skills", []))
        competencies = _extract_names(data.get("competencies", []))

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

        evidence = {}

        for collection in (
            data.get("skills", []),
            data.get("competencies", []),
        ):
            if not isinstance(collection, list):
                continue

            for item in collection:
                if not isinstance(item, dict):
                    continue

                item_name = _normalise(
                    item.get("name") or item.get("skill")
                )
                quote = str(item.get("evidence") or "").strip()

                if item_name and quote:
                    evidence[item_name] = quote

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
            "source_text": resume_text,
        }

    except Exception:
        return fallback


# =========================================================
# 7. EVIDENCE-BASED REQUIREMENT MATCHING
# =========================================================

def _validated_quote(quote, source_text):
    """Accept AI evidence only when it appears in the original resume."""

    quote = _normalise_evidence(quote)
    source = _normalise_evidence(source_text)

    if not quote or not source:
        return False

    # Exact normalized evidence, not a semantic guess.
    return quote in source


def _fallback_requirement_status(requirement, candidate):
    """Conservative matching when no validated AI assessment exists."""

    requirement = _normalise(requirement)

    candidate_items = _clean_list(
        candidate.get("skills", [])
        + candidate.get("competencies", [])
    )

    source_text = candidate.get("source_text", "")

    # Exact extracted skill or competency.
    if requirement in candidate_items:
        return "matched", "Explicitly extracted resume skill"

    # Exact phrase in the resume.
    if source_text and _contains_phrase(source_text, requirement):
        return "matched", requirement

    # Do not award partial credit based on broad, unrelated terms.
    return "missing", ""


def _ai_match_requirements(requirements, candidate):
    """Ask Gemini to map each requirement to resume evidence.

    Every proposed match must include a quote that can be validated
    against the original resume. Unverifiable claims are rejected.
    """

    source_text = str(candidate.get("source_text") or "")

    if client is None or not source_text or not requirements:
        return {}

    prompt = f"""
You are an evidence-only recruitment matching analyst.

Compare the job requirements with the candidate resume.

Return ONLY valid JSON:

{{
  "assessments": [
    {{
      "requirement": "requirement name",
      "status": "matched",
      "evidence": "short exact quote from the resume",
      "reason": "brief explanation"
    }}
  ]
}}

For every requirement:

- matched: the resume explicitly demonstrates the requirement.
- partial: the resume contains relevant but incomplete evidence.
- missing: no relevant evidence is present.
- Do not infer skills from unrelated experience.
- Do not assume a tool was used because a candidate performed
  a task that could use that tool.
- Do not treat education as professional experience.
- Do not treat a job title alone as proof of every associated skill.
- Do not use hobbies or personal characteristics as evidence.
- Evidence must be a short exact quote copied from the resume.
- If no exact evidence quote exists, use missing.
- Assess each requirement independently.

REQUIREMENTS:
{json.dumps(requirements, ensure_ascii=False)}

RESUME:
{source_text[:24000]}
"""

    try:
        data = _parse_json(_generate(prompt))
        assessments = data.get("assessments", [])

        if not isinstance(assessments, list):
            return {}

        output = {}

        for item in assessments:
            if not isinstance(item, dict):
                continue

            requirement = _normalise(item.get("requirement"))
            status = str(item.get("status") or "").lower()
            evidence = str(item.get("evidence") or "").strip()
            reason = str(item.get("reason") or "").strip()

            if requirement not in [
                _normalise(value) for value in requirements
            ]:
                continue

            if status not in ("matched", "partial", "missing"):
                continue

            # Missing does not require evidence.
            if status == "missing":
                output[requirement] = {
                    "status": "missing",
                    "evidence": "",
                    "reason": reason or "No supporting evidence found.",
                }
                continue

            # Reject any claimed match whose quote is not in the resume.
            if not _validated_quote(evidence, source_text):
                output[requirement] = {
                    "status": "missing",
                    "evidence": "",
                    "reason": "AI evidence could not be verified in the resume.",
                }
                continue

            output[requirement] = {
                "status": status,
                "evidence": evidence,
                "reason": reason or "Evidence found in the resume.",
            }

        return output

    except Exception:
        return {}


def _assess_requirements(requirements, candidate):
    requirements = _extract_names(requirements)

    ai_results = _ai_match_requirements(
        requirements,
        candidate
    )

    details = []

    for requirement in requirements:
        result = ai_results.get(requirement)

        if result is None:
            status, evidence = _fallback_requirement_status(
                requirement,
                candidate
            )

            result = {
                "status": status,
                "evidence": evidence,
                "reason": (
                    "Explicit resume evidence found."
                    if status == "matched"
                    else "No sufficient evidence found."
                ),
            }

        details.append({
            "requirement": requirement,
            "status": result["status"],
            "evidence": result.get("evidence", ""),
            "reason": result.get("reason", ""),
        })

    return details


# =========================================================
# 8. NORMALIZED SCORING
# =========================================================

def _score(required_skills, exp_range, candidate, candidate_exp):
    details = _assess_requirements(
        required_skills,
        candidate
    )

    matched = [
        item["requirement"]
        for item in details
        if item["status"] == "matched"
    ]

    partial = [
        item["requirement"]
        for item in details
        if item["status"] == "partial"
    ]

    missing = [
        item["requirement"]
        for item in details
        if item["status"] == "missing"
    ]

    total = len(details)

    if total:
        requirement_points = (
            70.0
            * (len(matched) + 0.5 * len(partial))
            / total
        )
    else:
        requirement_points = None

    exp_points = _experience_points(
        candidate_exp,
        exp_range
    )

    has_experience_requirement = (
        exp_range is not None
        and (
            exp_range[0] is not None
            or exp_range[1] is not None
        )
    )

    if requirement_points is None:
        score = 0.0

    elif has_experience_requirement:
        # Unknown candidate experience earns zero experience points.
        score = requirement_points + (exp_points or 0.0)

    else:
        # Normalize requirements to 100 when the JD has no
        # explicit experience requirement.
        score = (requirement_points / 70.0) * 100.0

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
        "total_requirements": total,
        "experience_required": has_experience_requirement,
    }

    return score, matched, partial, missing, breakdown, details


# =========================================================
# 9. RECRUITER INSIGHT
# =========================================================

def _ai_note(
    role,
    candidate_name,
    match_score,
    matched,
    partial,
    missing,
    details=None,
):
    fallback = (
        f"{candidate_name} has a {match_score:.1f}% job match "
        f"for {role}. "
        f"Matched: {', '.join(matched) or 'None'}. "
        f"Partial evidence: {', '.join(partial) or 'None'}. "
        f"Missing or unverified: {', '.join(missing) or 'None'}."
    )

    if client is None:
        return fallback

    # Prefer deterministic notes. AI-generated prose must not
    # change the underlying score or evidence classifications.
    return fallback


# =========================================================
# 10. CANDIDATE ANALYSIS
# =========================================================

def analyze_candidate(*args):
    """Support the existing app.py calling formats."""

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

    candidate_exp = candidate.get("experience")

    (
        score,
        matched,
        partial,
        missing,
        breakdown,
        details,
    ) = _score(
        requirements or [],
        exp_range or (None, None),
        candidate,
        candidate_exp,
    )

    name = candidate.get("name") or "Candidate"

    note = _ai_note(
        role or "Role not identified",
        name,
        score,
        matched,
        partial,
        missing,
        details,
    )

    return {
        "match_score": score,
        "matched": matched,
        "partial": partial,
        "missing": missing,
        "score_breakdown": breakdown,
        "requirement_details": details,
        "recruiter_note": note,
        "role": role,
    }


def analyze(jd_text, resume_text):
    """Single-candidate analysis used by the Streamlit app."""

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


# =========================================================
# 11. CANDIDATE INTEREST ASSESSMENT
# =========================================================

def _fallback_interest_assessment(answer):
    text = _normalise_evidence(answer)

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
        r"\binterested in this opportunity\b",
        r"\bkeen to proceed\b",
        r"\bopen to exploring\b",
        r"\bopen to discussing\b",
        r"\bexcited about\b",
        r"\bwould like to know more\b",
        r"\bkeen to learn more\b",
        r"\byes,? i am open\b",
        r"\byes,? i am interested\b",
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
    """Assess interest only when the question asks about interest."""

    question_text = _normalise_evidence(question)

    interest_phrases = (
        "open to exploring new opportunities",
        "open to this opportunity",
        "what interests you most",
        "interested in this opportunity",
        "interest in this role",
        "open to the opportunity",
        "interested in the role",
    )

    is_interest_question = any(
        phrase in question_text
        for phrase in interest_phrases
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
