
# 🤖 TalentAI Scout
### AI-Powered Candidate Matching & Resume Evaluation

**Hire smarter. Screen consistently. Make evidence-based decisions.**

TalentAI Scout is an AI-assisted recruitment application that analyzes job descriptions, evaluates candidate resumes, identifies skill gaps and helps recruiters compare candidates using transparent, explainable matching scores.

🌐 **Live Application:** https://ai-talent-agent-muktha.streamlit.app/

🎥 **Demo Video:** https://drive.google.com/file/d/1-RqMk__cFHJIFri2RKowq_5cI1DubNVs/view?usp=sharing

---

## 1. The Problem

Recruiters often spend significant time reviewing resumes and comparing candidate qualifications against job requirements.

Common challenges include:

- Manual resume screening and repetitive evaluation.
- Difficulty identifying relevant skills across different resume formats.
- Inconsistent candidate comparisons.
- Limited visibility into missing qualifications.
- Lack of a structured way to assess candidate interest.

## 2. The Solution

TalentAI Scout brings job description analysis, candidate matching, resume evaluation and candidate engagement assessment into one application.

It helps recruiters:

- Extract job requirements from job descriptions.
- Identify candidate skills and experience.
- Compare qualifications against job requirements.
- Highlight matched and missing requirements.
- Generate explainable candidate evaluation results.
- Assess candidate interest separately using actual responses.

The application is designed to support recruiter decisions, not replace human judgment.

## 3. Core Features

### 📄 AI-Powered Job Description Analysis

- Accepts pasted or uploaded job descriptions.
- Identifies the job role and relevant requirements.
- Separates required and preferred qualifications.
- Extracts explicitly stated experience requirements.
- Uses deterministic parsing and AI-assisted interpretation.

### 🎯 Candidate Matching

Evaluates candidates against:

- Required skills and qualifications.
- Explicitly specified experience requirements.
- Available candidate evidence.

**Evaluation outputs:**

- Job Match Score.
- Matched requirements.
- Missing requirements.
- Candidate experience assessment.
- Explainable recruiter insights.

### 📑 Resume Parsing and Evaluation

Supports resume evaluation using PDF, DOCX and TXT documents.

The application extracts available candidate information and compares it with the selected job description.

**Outputs include:**

- Candidate profile information.
- Extracted skills.
- Experience information.
- Qualification gaps.
- Job Match Score.

### 💬 Candidate Interest Assessment

Candidate interest is evaluated separately from job matching.

The application can collect responses to engagement questions concerning:

- Openness to the opportunity.
- Relocation preferences.
- Expected compensation.
- Notice period and joining availability.
- Interest in the role.

An Interest Score is generated only when actual candidate responses are available and can be meaningfully evaluated.

**Important:** Interest is not assumed, simulated or blended into the Job Match Score.

### 🏆 Candidate Ranking

Candidates are ranked using their **Job Match Score only**.

Interest assessment is displayed separately as additional recruiter information.

This separation prevents an enthusiastic response from artificially increasing a candidate's qualification score.

### 📊 Single-Candidate Evaluation

Recruiters can evaluate an individual resume against a job description to understand:

- Role alignment.
- Relevant qualifications.
- Skill gaps.
- Experience alignment.
- Evidence supporting the evaluation.

### 📤 Results and Reporting

The application supports candidate comparison and results export where available in the application interface.

---

## 4. Transparent Scoring Methodology

TalentAI Scout uses a weighted qualification-based matching model.

| Component | Weight |
|---|---:|
| Required requirements | 70 points |
| Explicit experience requirement | 30 points |
| **Total** | **100 points** |

### Required Requirements — 70 Points

Evaluates how well the candidate's available qualifications and skills match the mandatory job requirements.

### Experience — 30 Points

Evaluates experience only when the employer explicitly specifies an experience requirement in the job description.

### Jobs Without an Experience Requirement

When the job description does not specify an experience requirement, the required-qualification score is normalized to 100 points.

### Preferred Requirements

Preferred qualifications are reported separately and do not increase the mandatory qualification score.

### Interest Assessment

Interest is a separate assessment and is never included in the Job Match Score or candidate ranking.

**Ranking principle:**

`Candidate Ranking = Job Match Score`

This makes candidate comparisons more transparent and consistent.

---

## 5. How It Works

1. Enter or upload a job description.
2. Extract the role, required skills and experience criteria.
3. Upload candidate resumes or use the clearly identified synthetic demonstration dataset.
4. Extract candidate information.
5. Compare available candidate evidence against job requirements.
6. Calculate Job Match Scores.
7. Rank candidates by Job Match Score.
8. Review matched requirements, missing requirements and evaluation explanations.
9. Collect actual candidate responses when conducting an interest assessment.
10. Review the separate interest assessment alongside the qualification results.

---

## 6. Technical Architecture

TalentAI Scout follows a modular application architecture.

**Input Layer**
- Job descriptions.
- Candidate resumes.
- Structured demonstration profiles.

**AI and Extraction Layer**
- Job description parsing.
- Candidate profile extraction.
- Skill and experience identification.
- AI-assisted semantic interpretation.

**Matching Engine**
- Requirement comparison.
- Experience evaluation.
- Qualification scoring.
- Evidence-based gap analysis.

**Engagement Layer**
- Candidate response collection.
- Separate interest assessment.

**Ranking Layer**
- Job Match Score calculation.
- Candidate ranking.
- Explainable comparison results.

**Output Layer**
- Candidate evaluation.
- Ranking results.
- Skill gap analysis.
- Recruiter-facing insights.
- Results export.

---

## 7. Technology Stack

| Component | Technology |
|---|---|
| Frontend and application | Streamlit |
| Programming language | Python |
| AI model | Google Gemini API |
| PDF extraction | pypdf |
| DOCX extraction | python-docx |
| Configuration | python-dotenv |
| Data handling | Python |

---

## 8. Project Structure

```text
ai-talent-scouting-agent/
│
├── app.py
├── brain.py
├── candidates.json
├── requirements.txt
├── README.md
│
├── .streamlit/
│   └── config.toml
│
├── .devcontainer/
│   └── devcontainer.json
│
└── tests/
    └── test_brain.py
```

---

## 9. Installation and Setup

### Prerequisites

- Python 3.11
- pip
- Google Gemini API key

### Step 1: Clone the repository

```bash
git clone https://github.com/mukthanjali-data/ai-talent-scouting-agent.git
cd ai-talent-scouting-agent
```

### Step 2: Install dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### Step 3: Configure the API key

Create a local `.env` file:

```env
GEMINI_API_KEY=your_api_key_here
```

Never commit API keys or secret credentials to GitHub.

For hosted deployment, configure the API key using the platform's secret-management settings.

### Step 4: Start the application

```bash
streamlit run app.py
```

The application will be available locally at:

```text
http://localhost:8501
```

---

## 10. Testing and Quality Assurance

The project includes automated tests for core matching and scoring behavior.

Testing should cover:

- Job description requirement extraction.
- Experience-range parsing.
- Candidate profile extraction.
- Requirement matching.
- Score calculation.
- Separation of interest and qualification scores.
- Missing or insufficient candidate information.
- AI and extraction failure handling.

Run automated tests using:

```bash
pytest -q
```

Automated tests are important, but they do not guarantee perfect extraction or hiring accuracy. Real resumes, different job descriptions and live API behavior must also be tested.

---

## 11. Important Limitations and Responsible Use

TalentAI Scout is a decision-support application.

- AI-generated extraction and matching results can contain errors.
- Resume formats and wording may affect extraction quality.
- Missing information must not be interpreted as proof that a candidate lacks a qualification.
- Candidate evidence should be reviewed before making decisions.
- Interest assessments require actual candidate responses.
- The application must not make final hiring decisions autonomously.
- Recruiters should independently verify qualifications and follow applicable employment, privacy and anti-discrimination requirements.

Candidate resumes and personal information should be handled securely and only for authorized recruitment purposes.

The demonstration dataset contains synthetic candidate profiles and must not be treated as real applicant information.

---

## 12. Future Development

Potential improvements include:

- Expanded resume-format compatibility.
- More comprehensive automated testing.
- Improved extraction confidence and evidence traceability.
- Better handling of ambiguous job requirements.
- Secure candidate-data management.
- Recruiter feedback and evaluation workflows.
- Deployment monitoring and performance testing.

---

## 13. Project Highlights

- AI-assisted job description analysis.
- Resume parsing and candidate evaluation.
- Explainable qualification-based matching.
- Transparent 70/30 scoring methodology.
- Separate candidate interest assessment.
- Candidate ranking based on job match only.
- Streamlit-based interactive application.

---

## 14. Author

**Mukthanjali Bonala**

Aspiring Data Analyst | AI Enthusiast | AI Project Builder

- GitHub: https://github.com/mukthanjali-data
- LinkedIn: https://www.linkedin.com/in/mukthanjalibonala

---

## Conclusion

TalentAI Scout aims to make recruitment screening more structured, transparent and efficient.

By combining AI-assisted extraction, qualification-based matching, explainable scoring and separate candidate engagement assessment, it provides recruiters with a clearer way to review candidate suitability while keeping human judgment central to hiring decisions.

⭐ If you find this project useful, consider giving the repository a star!
