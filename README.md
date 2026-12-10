# 🤖 TalentAI Scout
### AI-Powered Recruitment & Candidate Management Platform

**From job opening to successful joining — one structured recruitment workflow.**

TalentAI Scout is an AI-assisted recruitment platform designed to help recruiters manage job requirements, evaluate resumes, compare candidates and organize the hiring process through a simple, transparent workflow.

🌐 **Live Application:** https://ai-talent-agent-muktha.streamlit.app/


---

## 1. The Problem

Recruitment involves more than reviewing resumes. Recruiters must manage job requirements, applications, screening, candidate communication, interviews, selection and joining.

Common challenges include:

- Time-consuming manual resume screening.
- Difficulty comparing candidates consistently.
- Candidate information scattered across files and spreadsheets.
- Limited visibility into recruitment progress.
- Repetitive communication and follow-ups.
- Difficulty tracking candidates from application to joining.

## 2. Our Vision

TalentAI Scout aims to bring the complete recruitment process into one easy-to-use workspace.

Each job opening will have its own recruitment workspace where recruiters can manage candidates and monitor their progress.

The goal is to make recruitment:

- Faster through AI-assisted screening.
- More organized through structured candidate tracking.
- More transparent through evidence-based evaluation.
- Easier through a simple recruiter-friendly interface.
- More productive through a connected hiring workflow.

## 3. Recruitment Workflow

The planned end-to-end workflow is:

1. **Create Job Opening** — Add the job description, role, department, location, salary and hiring requirements.
2. **Import Candidates** — Upload candidate resumes and record their application sources.
3. **Parse Resumes** — Extract available candidate information and identify duplicate profiles.
4. **Screen Candidates** — Compare candidate qualifications against job requirements.
5. **Evaluate and Compare** — Review matching scores, supporting evidence and qualification gaps.
6. **Engage Candidates** — Manage approved candidate communication and record actual responses.
7. **Shortlist Candidates** — Record recruiter decisions and move candidates through the hiring pipeline.
8. **Manage Interviews** — Organize interview rounds, schedules and feedback.
9. **Manage Offers** — Track selection decisions, offer status and acceptance.
10. **Track Pre-Joining** — Monitor required documents and joining preparation.
11. **Confirm Joining** — Record the actual joining date and mark the candidate as Joined.

The recruitment process should remain visible from one job workspace.

## 4. Core AI Screening Capabilities

The current application provides the foundation for the recruitment workflow.

### Job Description Analysis
- Accepts pasted or uploaded job descriptions.
- Extracts job requirements.
- Separates required and preferred qualifications.
- Identifies explicitly stated experience requirements.

### Resume Parsing
- Supports PDF, DOCX and TXT resumes.
- Extracts available candidate information.
- Identifies skills and experience information.
- Supports individual and multiple-resume evaluation.

### Candidate Matching
- Compares candidate information against job requirements.
- Identifies matched and not-evidenced requirements.
- Evaluates experience when an explicit requirement is available.
- Provides recruiter-facing evaluation results.

### Candidate Ranking
- Ranks candidates using qualification-based matching.
- Keeps candidate interest separate from job suitability.
- Helps recruiters compare applicants consistently.

### Candidate Interest Assessment
- Evaluates actual candidate responses separately.
- Can capture information about relocation, compensation expectations and availability.
- Does not use interest to increase the qualification score.

### Results and Reporting
- Displays candidate evaluation results.
- Supports result export where available.
- Provides a foundation for job-wise recruitment reporting.

## 5. Transparent Scoring Methodology

The matching engine uses a qualification-based scoring approach.

| Component | Weight |
|---|---:|
| Required requirements | 70 points |
| Explicit experience requirement | 30 points |
| Total | 100 points |

Preferred requirements are reported separately and do not increase the mandatory qualification score.

When a job does not specify an experience requirement, the required-qualification score is normalized to 100 points.

Candidate interest is assessed separately and is never included in the Job Match Score.

**Ranking principle:**

`Candidate Ranking = Job Match Score`

Scores are decision-support indicators, not automatic hiring decisions. Recruiters must review the supporting evidence.

## 6. Recruiter Workspace — Planned Capabilities

The next development stage will expand TalentAI Scout into a complete recruitment management application.

### Job Management
- Create and manage multiple job openings.
- Maintain job descriptions and hiring requirements.
- View job-wise candidate pipelines.
- Track recruitment progress.

### Candidate Management
- Maintain candidate profiles.
- Store resume and application information.
- Identify duplicate candidates.
- Track application sources.
- Maintain candidate status and recruiter notes.

### Hiring Pipeline
- Applied
- Screening
- Shortlisted
- Interview
- Selected
- Offer
- Pre-Joining
- Joined
- Rejected or Withdrawn

### Interview Management
- Create interview rounds.
- Record schedules and feedback.
- Maintain interviewer assessments.
- Track interview outcomes.

### Offer and Joining Management
- Record selection decisions.
- Track offer preparation and acceptance.
- Monitor pre-joining requirements.
- Record actual joining dates.

### Recruitment Analytics
- Candidates per job.
- Screening and shortlist progress.
- Interview and offer outcomes.
- Joining progress.
- Recruitment pipeline reports.

These are planned capabilities and should only be described as available once implemented and tested.

## 7. Technology Stack

| Component | Technology |
|---|---|
| Application | Streamlit |
| Programming language | Python |
| AI model | Google Gemini API |
| PDF extraction | pypdf |
| DOCX extraction | python-docx |
| Configuration | python-dotenv |
| Planned persistence | SQLAlchemy and SQLite |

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

The project structure will evolve as recruitment management, database persistence and reporting modules are added.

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

For hosted deployment, configure the API key through the hosting platform's secret-management settings.

### Step 4: Run the application

```bash
streamlit run app.py
```

Open:

```text
http://localhost:8501
```

## 10. Testing and Quality Assurance

Run automated tests using:

```bash
pytest -q
```

Testing should cover:

- Job requirement extraction.
- Experience-range parsing.
- Candidate profile extraction.
- Requirement matching.
- Score calculation.
- Separation of interest and qualification scores.
- Missing or insufficient candidate information.
- AI and extraction failure handling.

Testing with real-world resumes and different job descriptions is also necessary.

## 11. Responsible AI and Data Protection

TalentAI Scout is designed as a recruiter decision-support platform.

- AI-generated results can contain errors.
- Missing resume information must not be treated as proof that a candidate lacks a qualification.
- Recruiters must review supporting evidence.
- Candidate interest must be based on actual responses.
- Final hiring decisions remain with authorized human recruiters.
- Candidate information must be handled securely and only for authorized recruitment purposes.
- Synthetic demonstration profiles must be clearly distinguished from real applicants.

## 12. Future Development Roadmap

The development roadmap is focused on building a complete, practical recruitment platform.

1. Improve the existing resume parsing and matching engine.
2. Introduce persistent database storage.
3. Build job-wise recruitment workspaces.
4. Add candidate profiles and pipeline management.
5. Implement structured candidate engagement.
6. Add interview and feedback management.
7. Introduce offer and pre-joining tracking.
8. Add actual joining confirmation.
9. Build recruitment analytics and reporting.
10. Improve security, usability and deployment reliability.

## 13. Project Highlights

- AI-assisted job description analysis.
- Resume parsing and candidate evaluation.
- Evidence-based qualification matching.
- Transparent candidate comparison.
- Separate candidate interest assessment.
- Recruiter-focused workflow.
- Roadmap toward complete recruitment lifecycle management.

## 14. Author

**Mukthanjali Bonala**

Aspiring Data Analyst | AI Enthusiast | AI Project Builder

- GitHub: https://github.com/mukthanjali-data
- LinkedIn: https://www.linkedin.com/in/mukthanjalibonala

---

## Conclusion

TalentAI Scout aims to simplify recruitment by connecting AI-assisted screening with structured candidate and hiring management.

Its long-term goal is to help recruiters manage the entire hiring journey—from creating a job opening to successfully onboarding and confirming a candidate's joining—through one intuitive platform.

**Hire smarter. Work faster. Manage recruitment better.**
