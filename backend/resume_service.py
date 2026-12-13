
"""
resume_service.py

Purpose:
1. Upload and securely store a user's resume.
2. Extract readable text from PDF and DOCX files.
3. Save resume information in the database.
4. Maintain resume version history.
5. Analyze a selected resume against a selected manual job.
6. Ensure users can only access their own resumes and jobs.

The API layer calls these functions.
"""

from pathlib import Path

from models import Resume, ResumeVersion, Job
from resume_storage import save_resume_file
from resume_parser import extract_resume_text
from resume_analyzer import analyze_resume_against_job


def upload_resume(db, user, filename: str, file_content: bytes):
    """
    Upload a resume and create its database records.

    A new resume starts with version 1.
    Every resume belongs to the authenticated user.
    """

    # Step 1: Save the original file in the user's private folder.
    stored_file = save_resume_file(
        user_id=user.id,
        filename=filename,
        file_content=file_content,
    )

    try:
        # Step 2: Extract readable text from the uploaded document.
        extracted_text = extract_resume_text(
            filename=filename,
            file_content=file_content,
        )

        # Step 3: Create the main resume record.
        resume = Resume(
            user_id=user.id,
            file_name=stored_file["original_filename"],
            file_path=stored_file["file_path"],
            extracted_text=extracted_text,
            is_default=False,
        )

        db.add(resume)

        # Generate the resume ID before creating its version.
        db.flush()

        # Step 4: Save the first version.
        version = ResumeVersion(
            resume_id=resume.id,
            version_number=1,
            file_name=stored_file["original_filename"],
            file_path=stored_file["file_path"],
            extracted_text=extracted_text,
            change_notes="Initial resume upload",
        )

        db.add(version)

        # Step 5: Commit both records together.
        db.commit()
        db.refresh(resume)

        return resume

    except Exception:
        # Roll back database changes if anything fails.
        db.rollback()

        # Remove the uploaded file if its database record failed.
        try:
            Path(stored_file["file_path"]).unlink(missing_ok=True)
        except OSError:
            pass

        raise


def get_user_resume(db, user_id: int, resume_id: int):
    """
    Retrieve a resume only if it belongs to the authenticated user.
    """

    return (
        db.query(Resume)
        .filter(
            Resume.id == resume_id,
            Resume.user_id == user_id,
        )
        .first()
    )


def get_user_resumes(db, user_id: int):
    """
    Return all resumes belonging to one user.
    """

    return (
        db.query(Resume)
        .filter(Resume.user_id == user_id)
        .order_by(Resume.id.desc())
        .all()
    )


def get_user_job(db, user_id: int, job_id: int):
    """
    Retrieve a manually saved job only if it belongs to this user.
    """

    return (
        db.query(Job)
        .filter(
            Job.id == job_id,
            Job.user_id == user_id,
        )
        .first()
    )


def analyze_selected_resume(
    db,
    user_id: int,
    resume_id: int,
    job_id: int,
):
    """
    Analyze the exact resume and manual job selected by the user.

    Important:
    - Never automatically substitute the default resume.
    - Never access another user's resume or job.
    - Do not claim that missing resume keywords mean
      the user does not possess those skills.
    """

    # Step 1: Verify resume ownership.
    resume = get_user_resume(
        db,
        user_id=user_id,
        resume_id=resume_id,
    )

    if not resume:
        raise LookupError("Resume not found.")

    # Step 2: Verify job ownership.
    job = get_user_job(
        db,
        user_id=user_id,
        job_id=job_id,
    )

    if not job:
        raise LookupError("Job not found.")

    # Step 3: Validate the content required for analysis.
    if not resume.extracted_text:
        raise ValueError(
            "The selected resume has no extracted text."
        )

    if not job.description:
        raise ValueError(
            "The selected job has no description."
        )

    # Step 4: Compare the selected resume with the selected job.
    analysis_result = analyze_resume_against_job(
        resume_text=resume.extracted_text,
        job_description=job.description,
        job_title=job.title,
        company_name=job.company or "",
    )

    return analysis_result
