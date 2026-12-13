
"""
resume_analyzer.py

Purpose:
1. Compare a resume with a job description.
2. Identify skills mentioned in both.
3. Identify job skills not evidenced in the resume.
4. Generate practical improvement suggestions.

Important:
This is an initial rule-based analyzer, not an LLM.
It does not assume that a missing resume skill means
the candidate does not actually possess that skill.
"""

import re


# Initial skill dictionary.
# We can expand this as CareerPilot AI develops.
SKILL_KEYWORDS = {
    "python": ["python"],
    "java": ["java"],
    "c++": ["c++", "cpp"],
    "javascript": ["javascript", "js"],
    "typescript": ["typescript"],
    "react": ["react", "reactjs"],
    "node.js": ["node.js", "nodejs"],
    "fastapi": ["fastapi"],
    "django": ["django"],
    "flask": ["flask"],
    "sql": ["sql", "structured query language"],
    "mysql": ["mysql"],
    "postgresql": ["postgresql", "postgres"],
    "mongodb": ["mongodb"],
    "oracle": ["oracle"],
    "machine learning": ["machine learning", "ml"],
    "deep learning": ["deep learning"],
    "natural language processing": [
        "natural language processing",
        "nlp"
    ],
    "computer vision": ["computer vision"],
    "tensorflow": ["tensorflow"],
    "pytorch": ["pytorch"],
    "scikit-learn": ["scikit-learn", "sklearn"],
    "pandas": ["pandas"],
    "numpy": ["numpy"],
    "data structures": [
        "data structures",
        "data structure"
    ],
    "algorithms": ["algorithms", "algorithm"],
    "object-oriented programming": [
        "object-oriented programming",
        "oop"
    ],
    "rest api": ["rest api", "restful api", "rest apis"],
    "git": ["git", "github"],
    "docker": ["docker"],
    "kubernetes": ["kubernetes"],
    "aws": ["aws", "amazon web services"],
    "azure": ["azure", "microsoft azure"],
    "gcp": ["gcp", "google cloud platform"],
    "linux": ["linux"],
    "html": ["html"],
    "css": ["css"],
    "communication": ["communication skills"],
    "problem solving": ["problem solving", "problem-solving"],
}


def normalize_text(text: str) -> str:
    """
    Convert text into a consistent searchable format.
    """

    text = (text or "").lower()
    text = text.replace("\u2013", "-")
    text = text.replace("\u2014", "-")
    return re.sub(r"\s+", " ", text).strip()


def find_skills(text: str) -> list:
    """
    Find recognized skills in a text document.

    Returns canonical skill names rather than duplicate keywords.
    """

    normalized = normalize_text(text)
    found_skills = []

    for skill, keywords in SKILL_KEYWORDS.items():
        for keyword in keywords:
            # Match complete terms to reduce accidental matches.
            pattern = r"(?<![a-z0-9+#])" + re.escape(keyword) + r"(?![a-z0-9+#])"

            if re.search(pattern, normalized):
                found_skills.append(skill)
                break

    return sorted(set(found_skills))


def calculate_skill_match(resume_skills: list, job_skills: list) -> dict:
    """
    Compare the skills found in the resume and job description.

    Missing skills mean they were not found in the resume text.
    They do not prove that the candidate lacks those skills.
    """

    resume_set = set(resume_skills)
    job_set = set(job_skills)

    matched = sorted(resume_set.intersection(job_set))
    missing = sorted(job_set.difference(resume_set))

    if job_set:
        match_percentage = round(
            (len(matched) / len(job_set)) * 100,
            2
        )
    else:
        match_percentage = 0

    return {
        "matched_skills": matched,
        "missing_skills": missing,
        "total_job_skills": len(job_set),
        "total_matched_skills": len(matched),
        "skill_match_percentage": match_percentage,
    }


def find_experience_mentions(text: str) -> list:
    """
    Find explicit experience-duration mentions.

    This is only a text-based indication, not a verified
    calculation of total professional experience.
    """

    normalized = normalize_text(text)

    pattern = (
        r"\b(\d+(?:\.\d+)?)\s*\+?\s*"
        r"(years?|yrs?|months?|mos?)\b"
    )

    return re.findall(pattern, normalized)


def analyze_resume_against_job(
    resume_text: str,
    job_description: str,
    job_title: str = "",
    company_name: str = ""
) -> dict:
    """
    Main resume analysis function.

    Inputs:
    - resume_text: Text extracted from the selected resume.
    - job_description: Description of the selected job.
    - job_title: Optional job title.
    - company_name: Optional company name.

    Output:
    A structured analysis that can be stored in the database
    and displayed on the Resume Analysis dashboard.
    """

    if not resume_text or not resume_text.strip():
        raise ValueError("Resume text cannot be empty.")

    if not job_description or not job_description.strip():
        raise ValueError("Job description cannot be empty.")

    resume_skills = find_skills(resume_text)
    job_skills = find_skills(job_description)

    skill_results = calculate_skill_match(
        resume_skills,
        job_skills
    )

    experience_mentions = find_experience_mentions(resume_text)

    suggestions = []

    if skill_results["missing_skills"]:
        suggestions.append(
            "Review the skills not evidenced in your resume. "
            "If you genuinely have these skills, consider adding "
            "relevant experience or project evidence."
        )

    if not re.search(
        r"\b(projects?|internships?|experience)\b",
        normalize_text(resume_text)
    ):
        suggestions.append(
            "Consider adding relevant projects, internships, "
            "or practical experience if applicable."
        )

    if not re.search(
        r"\b(education|degree|bachelor|master|b\.tech|m\.tech)\b",
        normalize_text(resume_text)
    ):
        suggestions.append(
            "Check whether your educational qualifications "
            "are clearly included in your resume."
        )

    if not suggestions:
        suggestions.append(
            "Review the job requirements and make sure your "
            "relevant skills and achievements are easy to find."
        )

    return {
        "job_title": job_title,
        "company_name": company_name,

        "resume_skills": resume_skills,
        "job_required_skills": job_skills,

        "matched_skills": skill_results["matched_skills"],
        "missing_skills": skill_results["missing_skills"],

        "total_job_skills": skill_results["total_job_skills"],
        "total_matched_skills": skill_results["total_matched_skills"],

        "skill_match_percentage": skill_results[
            "skill_match_percentage"
        ],

        "experience_mentions": [
            f"{value} {unit}"
            for value, unit in experience_mentions
        ],

        "improvement_suggestions": suggestions,

        "analysis_type": "rule_based",
        "disclaimer": (
            "This analysis identifies evidence in the resume text. "
            "A missing skill does not mean the candidate lacks that skill. "
            "This score is not a probability of getting shortlisted."
        ),
    }
