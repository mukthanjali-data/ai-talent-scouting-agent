import pytest

import brain


def test_job_description_extracts_required_skills():
    jd = """
    Job Title: Python Developer

    Required Skills:
    - Python
    - SQL
    - REST API development
    - Problem solving

    Preferred Skills:
    - Django
    - Git

    Experience: 1–2 years
    """

    result = brain._fallback_requirement_details(jd)

    assert "python" in result["required_requirements"]
    assert "sql" in result["required_requirements"]
    assert "rest api development" in result["required_requirements"]
    assert "problem solving" in result["required_requirements"]

    assert "django" in result["preferred_requirements"]
    assert "git" in result["preferred_requirements"]

    assert result["exp_min"] == 1.0
    assert result["exp_max"] == 2.0


def test_experience_range_parsing():
    assert brain._fallback_exp("2 years") == 2.0
    assert brain._fallback_exp("3–5 years") == 3.0
    assert brain._fallback_exp("1-2 years") == 1.0


def test_resume_extracts_name_and_skills():
    resume = """
    Name: Alex Kumar
    Skills: Python, SQL, Django
    Experience: 2 years
    """

    profile = brain.extract_candidate_profile(resume)

    assert profile["name"] == "Alex Kumar"
    assert "python" in [s.lower() for s in profile["skills"]]
    assert "sql" in [s.lower() for s in profile["skills"]]
    assert profile["experience_years"] == 2.0


def test_interest_does_not_change_match_score():
    assert "interest_score" not in brain.analyze_candidate.__code__.co_varnames


def test_required_skills_are_not_empty():
    jd = """
    Job Title: Data Analyst
    Required Skills:
    - Python
    - SQL
    """

    result = brain._fallback_requirement_details(jd)

    assert len(result["required_requirements"]) >= 2
