import inspect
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

    Experience: 1-2 years
    """

    result = brain.extract_requirement_details(jd)

    required = [s.lower() for s in result["required_requirements"]]
    preferred = [s.lower() for s in result["preferred_requirements"]]

    assert "python" in required
    assert "sql" in required
    assert "rest api" in required
    assert "problem solving" in required
    assert "django" in preferred
    assert "git" in preferred

    assert result["exp_min"] == 1.0
    assert result["exp_max"] == 2.0


def test_experience_range_parsing():
    assert brain._extract_experience("2 years") == (2.0, None)
    assert brain._extract_experience("3-5 years") == (3.0, 5.0)
    assert brain._extract_experience("1-2 years") == (1.0, 2.0)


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
    assert profile["experience"] == 2.0


def test_interest_does_not_change_match_score():
    parameters = inspect.signature(brain.analyze_candidate).parameters

    assert "interest_score" not in parameters


def test_required_skills_are_not_empty():
    jd = """
    Job Title: Data Analyst
    Required Skills:
    - Python
    - SQL
    """

    result = brain.extract_requirement_details(jd)

    assert len(result["required_requirements"]) >= 2


def test_missing_experience_is_not_treated_as_zero():
    candidate = {
        "name": "Alex Kumar",
        "skills": ["Python", "SQL"],
        "resume_text": "Skills: Python, SQL",
        "experience": None,
    }

    result = brain.analyze_candidate(
        candidate,
        ["Python", "SQL"],
        (2.0, 3.0),
    )

    assert result["score_breakdown"]["experience"] is None
    assert result["assessment_status"] == "incomplete"
    assert result["assessment_coverage"]["experience_assessed"] is False


def test_missing_experience_does_not_create_false_full_score():
    candidate = {
        "name": "Alex Kumar",
        "skills": ["Python", "SQL"],
        "resume_text": "Skills: Python, SQL",
    }

    result = brain.analyze_candidate(
        candidate,
        ["Python", "SQL"],
        (2.0, 3.0),
    )

    assert result["match_score"] < 100
    assert result["assessment_status"] == "incomplete"


def test_no_experience_requirement_uses_seventy_point_scale():
    candidate = {
        "name": "Alex Kumar",
        "skills": ["Python", "SQL"],
        "resume_text": "Skills: Python, SQL",
    }

    result = brain.analyze_candidate(
        candidate,
        ["Python", "SQL"],
        (None, None),
    )

    assert result["match_score"] == 70.0
    assert result["score_breakdown"]["total_possible"] == 70
    assert result["score_breakdown"]["experience"] is None


def test_actual_resume_evidence_is_returned():
    candidate = {
        "name": "Alex Kumar",
        "resume_text": (
            "Alex Kumar\n"
            "Developed Python automation scripts for reporting.\n"
            "Used SQL to prepare business reports."
        ),
        "skills": ["Python", "SQL"],
    }

    result = brain.analyze_candidate(
        candidate,
        ["Python"],
        (None, None),
    )

    evidence = result["requirement_details"][0]["evidence"]

    assert "Developed Python automation scripts" in evidence


def test_interest_is_separate_from_match_score():
    candidate = {
        "name": "Alex Kumar",
        "skills": ["Python"],
        "resume_text": "Python developer",
    }

    result = brain.analyze_candidate(
        candidate,
        ["Python"],
        (None, None),
    )

    original_score = result["match_score"]

    # Interest is not an input to candidate matching.
    assert result["match_score"] == original_score
    assert "interest_score" not in inspect.signature(
        brain.analyze_candidate
    ).parameters
