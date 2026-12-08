
"""
TalentAI Scout — evidence-based candidate matching engine.
Compatible with the existing Streamlit app.py.
"""

import json
import os
import re

from dotenv import load_dotenv

load_dotenv()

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
        raise RuntimeError("Gemini is not configured.")

    response = client.models.generate_content(
        model=MODEL_NAME,
        contents=prompt,
    )

    if not response or not response.text:
        raise RuntimeError("Gemini returned an empty response.")

    return response.text.strip()


def _parse_json(text):
    text = re.sub(r"```(?:json)?", "", text, flags=re.I).strip()
    text = text.replace("```", "")

    start = text.find("{")
    end = text.rfind("}")

    if start == -1 or end == -1:
        raise ValueError("No valid JSON object found.")

    return json.loads(text[start:end + 1])


def _clean_text(value):
    return re.sub(r"\s+", " ", str(value or "")).strip()


def _clean_list(items):
    if not isinstance(items, list):
        return []

    output = []
    seen = set()

    for item in items:
        if isinstance(item, dict):
            item = item.get("requirement") or item.get("skill") or ""

        item = _clean_text(item)

        if item and item.lower() not in seen:
            output.append(item)
            seen.add(item.lower())

    return output


def _fallback_exp(text):
    patterns = [
        r"(\d+(?:\.\d+)?)\s*(?:\+|plus)?\s*years?\s+of\s+experience",
        r"minimum\s+(?:of\s+)?(\d+(?:\.\d+)?)\s+years?",
        r"at\s+least\s+(\d+(?:\.\d+)?)\s+years?",
        r"(\d+(?:\.\d+)?)\s*\+\s*years?",
        r"(\d+(?:\.\d+)?)\s+years?\s+(?:professional|relevant|work)\s+experience",
    ]

    for pattern in patterns:
        match = re.search(pattern, text, re.I)
        if match:
            return float(match.group(1)), None

    match = re.search(
        r"(\d+(?:\.\d+)?)\s*(?:-|to)\s*(\d+(?:\.\d+)?)\s+years?",
        text,
        re.I,
    )

    if match:
        return float(match.group(1)), float(match.group(2))

    return None, None


def _candidate_experience(text):
    patterns = [
        r"(\d+(?:\.\d+)?)\s*\+?\s*years?\s+of\s+(?:total\s+)?(?:professional\s+|work\s+)?experience",
        r"(\d+(?:\.\d+)?)\s*\+?\s*years?\s+experience",
        r"experience\s*[:\-]\s*(\d+(?:\.\d+)?)\s*\+?\s*years?",
    ]

    for pattern in patterns:
        match = re.search(pattern, text, re.I)
        if match:
            return float(match.group(1))

    return None


def _fallback_role(text):
    match = re.search(
        r"(?:job title|position|role|designation)\s*[:\-]\s*([^\n.;]+)",
        text,
        re.I,
    )
    return _clean_text(match.group(1)) if match else ""


def _fallback_requirement_details(jd_text):
    """
    Conservative fallback: extract qualification-style lines.
    Excludes learning outcomes and exposure sections.
    """

    excluded = (
        "learning outcome",
        "what you will learn",
        "you will learn",
        "exposure to",
        "benefits",
        "about us",
        "company culture",
        "what we offer",
        "training will",
        "opportunity to learn",
    )

    preferred_words = (
        "preferred",
        "desirable",
        "bonus",
        "nice to have",
        "advantage",
        "added advantage",
    )

    required = []
    preferred = []

    for raw_line in jd_text.splitlines():
        line = _clean_text(raw_line).strip("•-* \t")

        if len(line) < 5 or len(line) > 220:
            continue

        lower = line.lower()

        if any(word in lower for word in excluded):
            continue

        if lower.endswith(":"):
            continue

        if any(word in lower for word in preferred_words):
            preferred.append(line)
        elif re.match(
            r"^(?:must|required|minimum|proficient|knowledge|"
            r"experience|ability|strong|excellent|familiarity|"
            r"skills|bachelor|master|degree|certification)\b",
            lower,
        ):
            required.append(line)

    return {
        "role": _fallback_role(jd_text),
        "required_requirements": _clean_list(required),
        "preferred_requirements": _clean_list(preferred),
        "exp_min": _fallback_exp(jd_text)[0],
        "exp_max": _fallback_exp(jd_text)[1],
        "extraction_method": "deterministic_fallback",
    }


def extract_requirement_details(jd_text):
    jd_text = _clean_text(jd_text)

    if not jd_text:
        return {
            "role": "",
            "required_requirements": [],
            "preferred_requirements": [],
            "exp_min": None,
            "exp_max": None,
            "extraction_method": "unavailable",
        }

    prompt = f"""
You are an expert recruitment analyst.

Analyze this job description and return ONLY valid JSON.

Rules:
- Extract specific, assessable job requirements.
- Separate mandatory requirements from preferred requirements.
- Include skills, qualifications, tools, certifications and relevant experience.
- Use short, atomic requirement statements.
- Do not treat learning outcomes, internship exposure, benefits,
  company marketing or training opportunities as candidate qualifications.
- Do not invent requirements.
- Do not assume a requirement is mandatory unless the wording supports it.
- Extract minimum and maximum years of experience only when explicitly stated.
- If the job title is unclear, return an empty role.

JSON structure:
{{
  "role": "job title",
  "required_requirements": ["requirement 1"],
  "preferred_requirements": ["requirement 1"],
  "exp_min": null,
  "exp_max": null
}}

JOB DESCRIPTION:
{jd_text}
"""

    try:
        data = _parse_json(_generate(prompt))

        required = _clean_list(data.get("required_requirements"))
        preferred = _clean_list(data.get("preferred_requirements"))

        exp_min = data.get("exp_min")
        exp_max = data.get("exp_max")

        try:
            exp_min = float(exp_min) if exp_min is not None else None
            exp_max = float(exp_max) if exp_max is not None else None
        except (TypeError, ValueError):
            exp_min, exp_max = _fallback_exp(jd_text)

        return {
            "role": _clean_text(data.get("role")),
            "required_requirements": required,
            "preferred_requirements": preferred,
            "exp_min": exp_min,
            "exp_max": exp_max,
            "extraction_method": "gemini",
        }

    except Exception as error:
        fallback = _fallback_requirement_details(jd_text)
        fallback["extraction_warning"] = str(error)
        return fallback


def extract_requirements(jd_text):
    details = extract_requirement_details(jd_text)

    return (
        details["required_requirements"],
        (details["exp_min"], details["exp_max"]),
        details["role"],
    )


def _fallback_name(text, filename=""):
    patterns = [
        r"(?:name)\s*[:\-]\s*([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,3})",
    ]

    for pattern in patterns:
        match = re.search(pattern, text, re.I)
        if match:
            return _clean_text(match.group(1))

    if filename:
        name = os.path.splitext(os.path.basename(filename))[0]
        name = re.sub(r"[_\-]+", " ", name)
        return _clean_text(name)

    return "Candidate"


def _fallback_resume_items(text):
    """
    Collect possible skills from the whole resume.
    These are evidence candidates, not automatically verified skills.
    """

    items = []

    for line in text.splitlines():
        line = _clean_text(line).strip("•-* \t")

        if not line or len(line) > 250:
            continue

        if re.search(
            r"\b(skills?|technologies|tools|competencies|"
            r"certifications?|technical knowledge)\b",
            line,
            re.I,
        ):
            continue

        items.append(line)

    return items[:100]


def extract_candidate_profile(resume_text, filename=""):
    resume_text = _clean_text(resume_text)

    profile = {
        "name": _fallback_name(resume_text, filename),
        "skills": [],
        "experience": _candidate_experience(resume_text),
        "location": "",
        "notice_period": "",
        "expected_ctc": "",
        "source_text": resume_text,
        "extraction_method": "deterministic_fallback",
    }

    if not resume_text:
        return profile

    prompt = f"""
Extract candidate information from this resume.

Return ONLY valid JSON:
{{
  "name": "",
  "skills": [],
  "experience": null,
  "location": "",
  "notice_period": "",
  "expected_ctc": ""
}}

Rules:
- Extract only information actually supported by the resume.
- Include skills evidenced in summary, skills, work history, projects,
  certifications and education.
- Do not invent skills or experience.
- Experience must be a number of years only when explicitly stated
  or reliably calculated from dates.
- If unknown, use null.
- Do not estimate notice period or salary.

RESUME:
{resume_text}
"""

    try:
        data = _parse_json(_generate(prompt))

        profile["name"] = (
            _clean_text(data.get("name")) or profile["name"]
        )
        profile["skills"] = _clean_list(data.get("skills"))

        experience = data.get("experience")
        if experience is not None:
            try:
                profile["experience"] = float(experience)
            except (TypeError, ValueError):
                pass

        for field in ("location", "notice_period", "expected_ctc"):
            profile[field] = _clean_text(data.get(field))

        profile["extraction_method"] = "gemini"

    except Exception as error:
        profile["extraction_warning"] = str(error)

    return profile


def _normalize_for_evidence(text):
    text = str(text or "").lower()
    text = re.sub(r"[^a-z0-9+#.]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _validated_quote(quote, source_text):
    if not quote or not source_text:
        return ""

    normalized_quote = _normalize_for_evidence(quote)
    normalized_source = _normalize_for_evidence(source_text)

    if normalized_quote and normalized_quote in normalized_source:
        return _clean_text(quote)

    return ""


def _fallback_requirement_status(requirement, candidate):
    source = candidate.get("source_text", "")
    skills = candidate.get("skills", [])

    req = _normalize_for_evidence(requirement)
    resume = _normalize_for_evidence(source)

    if not req:
        return "missing", ""

    # Exact phrase evidence is the safest fallback.
    if req in resume:
        return "matched", requirement

    normalized_skills = [
        _normalize_for_evidence(skill) for skill in skills
    ]

    if req in normalized_skills:
        return "matched", requirement

    # Do not award a match based only on one generic word.
    req_words = set(req.split())
    resume_words = set(resume.split())

    meaningful = {
        word for word in req_words
        if len(word) > 3 and word not in {
            "with", "from", "have", "years", "year",
            "knowledge", "ability", "experience",
        }
    }

    overlap = meaningful.intersection(resume_words)

    if meaningful and len(overlap) >= max(2, len(meaningful) * 0.6):
        return "partial", ""

    return "missing", ""


def _ai_match_requirements(requirements, candidate):
    if not requirements or not candidate.get("source_text"):
        return {}

    prompt = f"""
Evaluate each job requirement against the candidate resume.

Return ONLY valid JSON in this structure:
{{
  "results": [
    {{
      "requirement": "exact requirement",
      "status": "matched, partial, or missing",
      "evidence": "short exact quote from resume"
    }}
  ]
}}

Rules:
- Use only the supplied resume.
- Matched means clear evidence of the requirement.
- Partial means related but incomplete evidence.
- Missing means no relevant evidence.
- Never invent evidence.
- Evidence must be copied exactly from the resume.
- Return one result for every requirement.

REQUIREMENTS:
{json.dumps(requirements)}

RESUME:
{candidate["source_text"]}
"""

    try:
        data = _parse_json(_generate(prompt))
        results = {}

        for item in data.get("results", []):
            requirement = _clean_text(item.get("requirement"))
            status = _clean_text(item.get("status")).lower()
            evidence = _validated_quote(
                item.get("evidence"),
                candidate["source_text"],
            )

            if status not in ("matched", "partial", "missing"):
                continue

            if status == "matched" and not evidence:
                continue

            results[requirement.lower()] = {
                "status": status,
                "evidence": evidence,
            }

        return results

    except Exception:
        return {}


def _assess_requirements(requirements, candidate):
    ai_results = _ai_match_requirements(requirements, candidate)

    matched = []
    partial = []
    missing = []
    details = []

    for requirement in requirements:
        result = ai_results.get(requirement.lower())

        if result:
            status = result["status"]
            evidence = result["evidence"]
        else:
            status, evidence = _fallback_requirement_status(
                requirement,
                candidate,
            )

        details.append({
            "requirement": requirement,
            "status": status,
            "evidence": evidence,
        })

        if status == "matched":
            matched.append(requirement)
        elif status == "partial":
            partial.append(requirement)
        else:
            missing.append(requirement)

    return matched, partial, missing, details


def _experience_points(candidate_exp, exp_range):
    minimum, maximum = exp_range

    if minimum is None and maximum is None:
        return None

    if candidate_exp is None:
        return 0

    if minimum is not None and candidate_exp < minimum:
        if minimum <= 0:
            return 30
        return round(max(0, candidate_exp / minimum * 30), 2)

    if maximum is not None and candidate_exp > maximum:
        return 30

    return 30


def _score(requirements, matched, partial, missing, candidate, exp_range):
    total = len(requirements)

    if total:
        requirement_ratio = (
            len(matched) + 0.5 * len(partial)
        ) / total
        requirement_points = round(requirement_ratio * 70, 2)
    else:
        requirement_points = 0

    exp_points = _experience_points(
        candidate.get("experience"),
        exp_range,
    )

    if exp_points is None:
        score = round(requirement_ratio * 100, 2) if total else 0
        breakdown = {
            "skills": round(score, 2),
            "experience": None,
        }
    else:
        score = round(requirement_points + exp_points, 2)
        breakdown = {
            "skills": requirement_points,
            "experience": exp_points,
        }

    return min(100, max(0, score)), breakdown


def _ai_note(matched, partial, missing, score):
    if score >= 80:
        summary = "Strong alignment with the stated job requirements."
    elif score >= 60:
        summary = "Moderate alignment. Review partial and missing requirements."
    elif score >= 40:
        summary = "Some relevant evidence was found, but several requirements need review."
    else:
        summary = "Limited evidence was identified for the stated requirements."

    return (
        f"{summary} "
        f"{len(matched)} matched, {len(partial)} partial, "
        f"and {len(missing)} missing requirements. "
        "A recruiter should verify the original resume and evidence."
    )


def analyze_candidate(*args):
    """
    Supports the existing app.py call:
    analyze_candidate(candidate, requirements, experience_range, role)
    """

    if len(args) == 5:
        candidate, requirements, exp_range, role, _unused = args
    elif len(args) == 4:
        candidate, requirements, exp_range, role = args
    elif len(args) == 2:
        jd_text, resume_text = args
        requirements, exp_range, role = extract_requirements(jd_text)
        candidate = extract_candidate_profile(resume_text)
    else:
        raise TypeError("Unsupported analyze_candidate arguments.")

    candidate = dict(candidate or {})
    candidate.setdefault("source_text", "")

    requirements = _clean_list(requirements)

    matched, partial, missing, details = _assess_requirements(
        requirements,
        candidate,
    )

    score, breakdown = _score(
        requirements,
        matched,
        partial,
        missing,
        candidate,
        exp_range,
    )

    note = _ai_note(matched, partial, missing, score)

    if not gemini_available():
        note += " Gemini is unavailable; deterministic fallback analysis was used."

    return {
        "match_score": score,
        "matched": matched,
        "partial": partial,
        "missing": missing,
        "score_breakdown": breakdown,
        "requirement_details": details,
        "recruiter_note": note,
        "role": role or "",
    }


def analyze(jd_text, resume_text):
    requirements, exp_range, role = extract_requirements(jd_text)
    profile = extract_candidate_profile(resume_text)

    result = analyze_candidate(
        profile,
        requirements,
        exp_range,
        role,
    )

    result["candidate_profile"] = profile
    return result


def _fallback_interest(answer):
    text = _clean_text(answer).lower()

    positive = (
        "interested", "yes", "open to", "looking forward",
        "excited", "willing", "happy to",
    )

    negative = (
        "not interested", "not looking", "no", "unavailable",
        "cannot relocate", "can't relocate",
    )

    if any(word in text for word in negative):
        return "negative"

    if any(word in text for word in positive):
        return "positive"

    return "neutral"


def ai_assess_interest(candidate_name, question, answer, history=None):
    fallback = _fallback_interest(answer)

    prompt = f"""
Assess the candidate's response to a recruitment question.

Return ONLY valid JSON:
{{
  "sentiment": "positive, neutral, or negative",
  "interest_delta": 0,
  "ai_followup": "brief professional follow-up"
}}

Rules:
- Assess only the actual response.
- Do not infer protected or sensitive personal characteristics.
- Do not penalize a candidate for declining relocation or salary conditions.
- Keep the assessment separate from job-match scoring.
- interest_delta must be an integer from -10 to 10.
- Use 0 when the response does not clearly indicate interest.

Candidate: {candidate_name}
Question: {question}
Response: {answer}
Previous conversation: {json.dumps(history or [])}
"""

    try:
        data = _parse_json(_generate(prompt))

        sentiment = _clean_text(
            data.get("sentiment", "neutral")
        ).lower()

        if sentiment not in ("positive", "neutral", "negative"):
            sentiment = fallback

        delta = int(data.get("interest_delta", 0))
        delta = max(-10, min(10, delta))

        return {
            "sentiment": sentiment,
            "interest_delta": delta,
            "ai_followup": _clean_text(
                data.get("ai_followup")
            ) or "Thank you for sharing your response.",
        }

    except Exception:
        return {
            "sentiment": fallback,
            "interest_delta": 0,
            "ai_followup": (
                "Thank you for sharing. A recruiter can follow up "
                "to clarify your preferences."
            ),
        }


def interest_score(answer):
    sentiment = _fallback_interest(answer)

    if sentiment == "positive":
        return 75

    if sentiment == "negative":
        return 20

    return None
