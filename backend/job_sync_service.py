
"""
job_sync_service.py

Purpose:
1. Synchronize jobs from a user's saved website sources.
2. Synchronize job alerts from the user's connected Gmail account.
3. Extract and match discovered jobs against user preferences.
4. Save jobs with user ownership and duplicate protection.
5. Return IDs of newly created jobs for notifications.
6. Track when website sources were last checked.

All database operations are scoped to the authenticated user.
"""

from datetime import datetime, timezone
from types import SimpleNamespace

from sqlalchemy.exc import IntegrityError

from models import (
    JobSource,
    UserProfile,
    DiscoveredJob,
)

from job_discovery import (
    discover_jobs,
    generate_dedupe_key,
)

from job_matcher import match_job_to_profile

from gmail_service import fetch_job_alert_emails
from email_job_extractor import extract_jobs_from_emails


# ---------------------------------------------------------
# USER PROFILE AND SOURCE HELPERS
# ---------------------------------------------------------

def get_user_profile(db, user_id: int):
    """Load the preferences belonging to one user."""

    return (
        db.query(UserProfile)
        .filter(UserProfile.user_id == user_id)
        .first()
    )


def get_user_job_sources(db, user_id: int):
    """Return active job sources belonging to one user."""

    return (
        db.query(JobSource)
        .filter(
            JobSource.user_id == user_id,
            JobSource.is_active.is_(True),
        )
        .order_by(JobSource.id.desc())
        .all()
    )


def get_existing_job(db, user_id: int, dedupe_key: str):
    """Find an existing discovered job for this user."""

    return (
        db.query(DiscoveredJob)
        .filter(
            DiscoveredJob.user_id == user_id,
            DiscoveredJob.dedupe_key == dedupe_key,
        )
        .first()
    )


# ---------------------------------------------------------
# JOB PREPARATION
# ---------------------------------------------------------

def build_discovered_job_data(
    user_id: int,
    source,
    job_data: dict,
    profile,
):
    """
    Convert extracted job information into database fields.

    The source can be a website JobSource or a Gmail adapter.
    Gmail jobs have source_id=None because they do not belong
    to a website JobSource database record.
    """

    title = job_data.get("title") or "Untitled job"

    dedupe_key = (
    job_data.get("dedupe_key")
    or generate_dedupe_key(
        job_data.get("title", ""),
        job_data.get("company", ""),
        job_data.get("application_url", ""),
    )
)

    match_result = match_job_to_profile(
        job_data,
        profile,
    )

    raw_score = match_result.get("score", 0) or 0
    match_score = round(float(raw_score))

    return {
        "user_id": user_id,
        "source_id": getattr(source, "id", None),
        "title": title,
        "company": job_data.get("company"),
        "location": job_data.get("location"),
        "description": job_data.get("description") or "",
        "application_url": job_data.get("application_url"),
        "salary": job_data.get("salary"),
        "experience": job_data.get("experience"),
        "employment_type": job_data.get("employment_type"),
        "skills": job_data.get("skills") or [],
        "dedupe_key": dedupe_key,
        "source_name": getattr(source, "name", "Unknown source"),
        "match_score": match_score,
        "is_relevant": match_result.get("is_relevant", True),
    }


# ---------------------------------------------------------
# COMMON JOB SAVING FUNCTION
# ---------------------------------------------------------

def save_discovered_jobs(
    db,
    user,
    source,
    job_list: list,
    profile=None,
):
    """
    Save a list of extracted jobs.

    This function is shared by website and Gmail discovery.

    Returns the IDs of newly inserted jobs so the API can
    create notifications for exactly those jobs.
    """

    if profile is None:
        profile = get_user_profile(db, user.id)

    added_count = 0
    duplicate_count = 0
    failed_count = 0
    new_job_ids = []

    for job_data in job_list:
        try:
            job_values = build_discovered_job_data(
                user_id=user.id,
                source=source,
                job_data=job_data,
                profile=profile,
            )

            existing = get_existing_job(
                db,
                user.id,
                job_values["dedupe_key"],
            )

            if existing:
                duplicate_count += 1
                continue

            new_job = DiscoveredJob(**job_values)

            db.add(new_job)

            # Flush assigns the database ID before commit.
            db.flush()

            new_job_id = new_job.id

            db.commit()

            added_count += 1
            new_job_ids.append(new_job_id)

        except IntegrityError:
            db.rollback()

            # Another simultaneous request may have inserted
            # the same job because of the unique DB constraint.
            duplicate_count += 1

        except Exception:
            db.rollback()
            failed_count += 1

    return {
        "jobs_added": added_count,
        "duplicates_skipped": duplicate_count,
        "failed_jobs": failed_count,
        "new_job_ids": new_job_ids,
    }


# ---------------------------------------------------------
# WEBSITE JOB SOURCE SYNCHRONIZATION
# ---------------------------------------------------------

def sync_single_source(db, user, source):
    """Synchronize one website source owned by the user."""

    if source.user_id != user.id:
        raise PermissionError(
            "You cannot access this job source."
        )

    if not source.is_active:
        raise ValueError("This job source is inactive.")

    source_url = source.url

    if not source_url:
        raise ValueError(
            "The job source does not have a URL."
        )

    source_type = source.source_type or "website"

    discovered_jobs = discover_jobs(
        source_url=source_url,
        source_type=source_type,
    ) or []

    profile = get_user_profile(db, user.id)

    save_result = save_discovered_jobs(
        db=db,
        user=user,
        source=source,
        job_list=discovered_jobs,
        profile=profile,
    )

    try:
        source.last_checked_at = datetime.now(timezone.utc)

        db.add(source)
        db.commit()

    except Exception:
        db.rollback()

    return {
        "source_id": source.id,
        "source_name": source.name,
        "source_url": source_url,
        "jobs_found": len(discovered_jobs),
        **save_result,
    }


def sync_all_user_sources(db, user):
    """Synchronize all active website sources for one user."""

    sources = get_user_job_sources(
        db,
        user.id,
    )

    results = []

    for source in sources:
        try:
            result = sync_single_source(
                db=db,
                user=user,
                source=source,
            )

            results.append({
                "success": True,
                **result,
            })

        except Exception as error:
            db.rollback()

            results.append({
                "success": False,
                "source_id": source.id,
                "source_name": source.name,
                "error": str(error),
                "jobs_added": 0,
                "new_job_ids": [],
            })

    total_added = sum(
        item.get("jobs_added", 0)
        for item in results
    )

    all_new_job_ids = [
        job_id
        for item in results
        for job_id in item.get("new_job_ids", [])
    ]

    return {
        "total_sources": len(sources),
        "successful_sources": sum(
            1 for item in results if item["success"]
        ),
        "failed_sources": sum(
            1 for item in results if not item["success"]
        ),
        "results": results,
        "total_jobs_added": total_added,
        "new_job_ids": all_new_job_ids,
    }


# ---------------------------------------------------------
# GMAIL JOB ALERT SYNCHRONIZATION
# ---------------------------------------------------------

def sync_gmail_connection(db, user, gmail_connection):
    """
    Fetch job-alert emails and save extracted jobs.

    The GmailConnection must belong to the authenticated user.

    Workflow:
    1. Verify Gmail connection ownership and status.
    2. Fetch emails using encrypted credentials.
    3. Extract potential jobs from those emails.
    4. Match jobs against this user's preferences.
    5. Save new jobs with duplicate protection.
    6. Return new database job IDs for notifications.

    Gmail emails are not automatically trusted as complete
    job listings. Some extracted records require user review.
    """

    if gmail_connection.user_id != user.id:
        raise PermissionError(
            "You cannot access another user's Gmail connection."
        )

    if not gmail_connection.is_active:
        raise ValueError(
            "The Gmail connection is inactive. Reconnect Gmail."
        )

    if not gmail_connection.encrypted_credentials:
        raise ValueError(
            "No encrypted Gmail credentials are available."
        )

    # Step 1: Fetch emails using this user's credentials.
    emails = fetch_job_alert_emails(
        encrypted_credentials=gmail_connection.encrypted_credentials,
        max_results=50,
    )

    # Step 2: Extract potential jobs from the emails.
    extracted_jobs = extract_jobs_from_emails(emails)

    # Step 3: Create a lightweight source adapter.
    # Gmail is not stored as a JobSource row, so source_id is None.
    gmail_source = SimpleNamespace(
        id=None,
        name="Gmail",
    )

    # Step 4: Match and save the extracted jobs.
    profile = get_user_profile(db, user.id)

    save_result = save_discovered_jobs(
        db=db,
        user=user,
        source=gmail_source,
        job_list=extracted_jobs,
        profile=profile,
    )

    # Step 5: Record the successful sync time.
    try:
        gmail_connection.last_synced_at = datetime.now(timezone.utc)

        db.add(gmail_connection)
        db.commit()

    except Exception:
        db.rollback()

    return {
        "emails_fetched": len(emails),
        "potential_jobs_extracted": len(extracted_jobs),
        **save_result,
    }
