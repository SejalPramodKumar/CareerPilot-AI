
"""
CareerPilot AI - Main Backend Application

Main FastAPI entry point.

Features:
1. User registration and login.
2. JWT authentication and user-specific access.
3. User preferences.
4. Manual job management.
5. Job-source management and synchronization.
6. Discovered jobs and dashboard notifications.
7. Resume upload and version history.
8. Resume analysis and analysis conversations.
9. Gmail OAuth, job-alert extraction, and discovered-job synchronization.

Security:
Every private endpoint identifies its owner through JWT authentication.
Users cannot access another user's private records.
"""

import os
import jwt

from datetime import datetime, timedelta, timezone

from fastapi import (
    FastAPI,
    Depends,
    HTTPException,
    status,
    UploadFile,
    File,
    Query,
)

from fastapi.security import (
    HTTPBearer,
    HTTPAuthorizationCredentials,
)

from sqlalchemy.orm import Session

from sqlalchemy.exc import IntegrityError

from database import engine, Base, get_db

from models import (
    User,
    UserProfile,
    Job,
    JobSource,
    DiscoveredJob,
    GmailConnection,
    Resume,
    ResumeVersion,
    ResumeAnalysis,
    AnalysisConversation,
    AnalysisMessage,
    Notification,
)

from schemas import (
    UserRegister,
    UserLogin,
    UserResponse,
    TokenResponse,
    ProfileSchema,
    ProfileResponse,
    JobCreate,
    JobUpdate,
    JobResponse,
    JobSourceCreate,
    JobSourceResponse,
    DiscoveredJobResponse,
    ResumeResponse,
    ResumeVersionResponse,
    ResumeAnalysisRequest,
    ResumeAnalysisResponse,
    AnalysisChatRequest,
    AnalysisMessageResponse,
    AnalysisConversationResponse,
    NotificationResponse,
)

from security import (
    hash_password,
    verify_password,
    create_access_token,
    decode_access_token,
)

from job_sync_service import (
    sync_all_user_sources,
    sync_gmail_connection,
)

from notification_service import notify_user

from resume_service import (
    upload_resume,
    get_user_resume,
    get_user_resumes,
    analyze_selected_resume,
)

from resume_storage import delete_resume_file

from analysis_chat_service import (
    create_analysis_conversation,
    send_analysis_chat_message,
    get_conversation_history,
    get_user_conversations,
)

from gmail_service import (
    generate_gmail_authorization_url,
    exchange_authorization_code,
    serialize_and_encrypt_credentials,
)


# ============================================================
# 1. APPLICATION INITIALIZATION
# ============================================================
# Create missing database tables.
# IMPORTANT: create_all does not migrate existing tables.
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="CareerPilot AI",
    description="Personal AI-powered job discovery and resume assistant.",
    version="2.0.0",
)

security = HTTPBearer()

SECRET_KEY = os.getenv("CAREERPILOT_SECRET_KEY")
ALGORITHM = "HS256"


# ============================================================
# 2. COMMON HELPERS
# ============================================================
def get_owned_discovered_job(
    db: Session,
    user_id: int,
    discovered_job_id: int,
):
    """Retrieve a discovered job only if it belongs to this user."""

    return (
        db.query(DiscoveredJob)
        .filter(
            DiscoveredJob.id == discovered_job_id,
            DiscoveredJob.user_id == user_id,
        )
        .first()
    )


def get_owned_job_source(
    db: Session,
    user_id: int,
    source_id: int,
):
    """Retrieve a job source belonging to the current user."""

    return (
        db.query(JobSource)
        .filter(
            JobSource.id == source_id,
            JobSource.user_id == user_id,
        )
        .first()
    )

def create_gmail_state(user_id: int) -> str:
    """
    Create a signed, short-lived OAuth state token.

    The token identifies the account that initiated Gmail
    authorization and protects the callback from CSRF attacks.
    """

    if not SECRET_KEY:
        raise RuntimeError("Backend secret key is not configured.")

    payload = {
        "sub": str(user_id),
        "purpose": "gmail_oauth",
        "exp": datetime.now(timezone.utc) + timedelta(minutes=10),
    }

    return jwt.encode(
        payload,
        SECRET_KEY,
        algorithm=ALGORITHM,
    )


def verify_gmail_state(state: str) -> int:
    """Verify Gmail OAuth state and return its initiating user ID."""

    if not SECRET_KEY:
        raise RuntimeError("Backend secret key is not configured.")

    try:
        payload = jwt.decode(
            state,
            SECRET_KEY,
            algorithms=[ALGORITHM],
        )

        if payload.get("purpose") != "gmail_oauth":
            raise ValueError("Invalid OAuth purpose.")

        return int(payload["sub"])

    except (
        jwt.InvalidTokenError,
        KeyError,
        TypeError,
        ValueError,
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired Gmail authorization state.",
        )


# ============================================================
# 3. HOME AND HEALTH
# ============================================================

@app.get("/")
def home():
    return {
        "message": "Welcome to CareerPilot AI!",
        "status": "Backend is running successfully",
    }


@app.get("/health")
def health_check():
    return {"status": "healthy"}
    # ============================================================
# 4. USER REGISTRATION
# ============================================================

@app.post(
    "/auth/register",
    status_code=status.HTTP_201_CREATED,
)
def register(
    user_data: UserRegister,
    db: Session = Depends(get_db),
):
    """Register a user and create an independent preferences profile."""

    existing_user = (
        db.query(User)
        .filter(User.email == user_data.email)
        .first()
    )

    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered. Please log in.",
        )

    new_user = User(
        name=user_data.name,
        email=user_data.email,
        hashed_password=hash_password(user_data.password),
    )

    try:
        db.add(new_user)
        db.flush()

        db.add(UserProfile(user_id=new_user.id))

        db.commit()
        db.refresh(new_user)

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This email is already registered.",
        )

    except Exception:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to create account.",
        )

    return {
        "message": "Registration successful!",
        "user_id": new_user.id,
    }


# ============================================================
# 5. USER LOGIN
# ============================================================

@app.post("/auth/login", response_model=TokenResponse)
def login(
    user_data: UserLogin,
    db: Session = Depends(get_db),
):
    """Authenticate a user and return a JWT."""

    user = (
        db.query(User)
        .filter(User.email == user_data.email)
        .first()
    )

    if (
        not user
        or not verify_password(
            user_data.password,
            user.hashed_password,
        )
        or not user.is_active
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    return {
        "access_token": create_access_token(user.id),
        "token_type": "bearer",
    }


# ============================================================
# 6. AUTHENTICATION
# ============================================================

def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db),
):
    """
    Validate the JWT and retrieve the authenticated user.

    All private endpoints must use this dependency.
    """

    try:
        payload = decode_access_token(credentials.credentials)
        user_id = int(payload["sub"])

    except (
        jwt.InvalidTokenError,
        KeyError,
        TypeError,
        ValueError,
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token. Please log in again.",
        )

    user = (
        db.query(User)
        .filter(User.id == user_id)
        .first()
    )

    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found or inactive.",
        )

    return user


@app.get("/auth/me", response_model=UserResponse)
def get_current_user_details(
    current_user: User = Depends(get_current_user),
):
    """Return the currently authenticated user's information."""

    return current_user


# ============================================================
# 7. USER PREFERENCES
# ============================================================
@app.get("/profile", response_model=ProfileResponse)
def get_profile(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Return the current user's preferences."""

    profile = (
        db.query(UserProfile)
        .filter(UserProfile.user_id == current_user.id)
        .first()
    )

    if not profile:
        profile = UserProfile(user_id=current_user.id)
        db.add(profile)
        db.commit()
        db.refresh(profile)

    return profile


@app.put("/profile", response_model=ProfileResponse)
def update_profile(
    profile_data: ProfileSchema,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update only the authenticated user's preferences."""

    profile = (
        db.query(UserProfile)
        .filter(UserProfile.user_id == current_user.id)
        .first()
    )

    if not profile:
        profile = UserProfile(user_id=current_user.id)
        db.add(profile)
    profile.preferred_domains = profile_data.preferred_domains
    profile.preferred_roles = profile_data.preferred_roles
    profile.skills = profile_data.skills
    profile.locations = profile_data.locations
    profile.experience_level = profile_data.experience_level
    profile.education = profile_data.education
    profile.min_salary = profile_data.min_salary
    profile.preferred_employment_types = (
        profile_data.preferred_employment_types
    )

    db.commit()
    db.refresh(profile)

    return profile


# ============================================================
# 8. MANUAL JOB MANAGEMENT
# ============================================================

@app.post("/jobs", response_model=JobResponse)
def create_job(
    job_data: JobCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Save a manually added job."""
    new_job = Job(
        user_id=current_user.id,
        title=job_data.title,
        company=job_data.company,
        location=job_data.location,
        application_url=job_data.application_url,
        description=job_data.description,
    )

    db.add(new_job)
    db.commit()
    db.refresh(new_job)

    return new_job


@app.get("/jobs", response_model=list[JobResponse])
def get_jobs(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Return only the current user's manually saved jobs."""

    return (
        db.query(Job)
        .filter(Job.user_id == current_user.id)
        .order_by(Job.id.desc())
        .all()
    )


@app.put("/jobs/{job_id}", response_model=JobResponse)
def update_job(
    job_id: int,
    job_data: JobUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update a manually saved job owned by the current user."""

    job = (
        db.query(Job)
        .filter(
            Job.id == job_id,
            Job.user_id == current_user.id,
        )
        .first()
    )

    if not job:
        raise HTTPException(
            status_code=404,
            detail="Job not found.",
        )

    for field, value in job_data.model_dump(
        exclude_unset=True
    ).items():
        setattr(job, field, value)

    db.commit()
    db.refresh(job)

    return job


@app.delete("/jobs/{job_id}")
def delete_job(
    job_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Delete a manually saved job owned by the current user."""

    job = (
        db.query(Job)
        .filter(
            Job.id == job_id,
            Job.user_id == current_user.id,
        )
        .first()
    )

    if not job:
        raise HTTPException(
            status_code=404,
            detail="Job not found.",
        )

    db.delete(job)
    db.commit()

    return {"message": "Job deleted successfully."}


# ============================================================
# 9. JOB SOURCE MANAGEMENT
# ============================================================
@app.post("/job-sources", response_model=JobSourceResponse)
def create_job_source(
    source_data: JobSourceCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Add a job website or feed."""

    new_source = JobSource(
        user_id=current_user.id,
        name=source_data.name,
        source_type=source_data.source_type,
        url=source_data.url,
    )

    db.add(new_source)
    db.commit()
    db.refresh(new_source)

    return new_source


@app.get("/job-sources", response_model=list[JobSourceResponse])
def get_job_sources(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Return the current user's job sources."""
    return (
        db.query(JobSource)
        .filter(JobSource.user_id == current_user.id)
        .order_by(JobSource.id.desc())
        .all()
    )


@app.delete("/job-sources/{source_id}")
def delete_job_source(
    source_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Delete a job source owned by the current user."""

    source = (
        db.query(JobSource)
        .filter(
            JobSource.id == source_id,
            JobSource.user_id == current_user.id,
        )
        .first()
    )

    if not source:
        raise HTTPException(
            status_code=404,
            detail="Job source not found.",
        )

    db.delete(source)
    db.commit()

    return {"message": "Job source deleted successfully."}


@app.post("/job-sources/sync")
def sync_job_sources(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Synchronize all active job sources belonging to this user.

    New discovered jobs receive dashboard notifications.
    Email delivery is attempted only when SMTP is configured.
    """

    try:
        sync_result = sync_all_user_sources(
            db=db,
            user=current_user,
        )

        # Notify only for the exact records inserted in this sync.
        # This avoids accidentally notifying users about older jobs.
        notification_results = []

        new_job_ids = sync_result.get("new_job_ids", [])

        for job_id in new_job_ids:
            discovered_job = (
                db.query(DiscoveredJob)
                .filter(
                    DiscoveredJob.id == job_id,
                    DiscoveredJob.user_id == current_user.id,
                )
                .first()
            )

            if discovered_job:
                notification_results.append(
                    notify_user(
                        db=db,
                        user=current_user,
                        discovered_job=discovered_job,
                        send_email=True,
                    )
                )

        return {
            **sync_result,
            "notification_results": notification_results,
        }

    except Exception:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Job synchronization failed.",
        )


# ============================================================
# 10. DISCOVERED JOBS
# ============================================================
@app.get(
    "/discovered-jobs",
    response_model=list[DiscoveredJobResponse],
)
def get_discovered_jobs(
    relevant_only: bool = Query(False),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Return discovered jobs belonging to the current user.

    By default, all collected jobs are returned.
    Optional filtering can show relevant matches only.
    """

    query = db.query(DiscoveredJob).filter(
        DiscoveredJob.user_id == current_user.id
    )

    if relevant_only:
        query = query.filter(
            DiscoveredJob.is_relevant == True
        )

    return query.order_by(
        DiscoveredJob.discovered_at.desc()
    ).all()


@app.get(
    "/discovered-jobs/{job_id}",
    response_model=DiscoveredJobResponse,
)
def get_discovered_job_details(
    job_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Return one discovered job after checking ownership."""

    job = get_owned_discovered_job(
        db,
        current_user.id,
        job_id,
    )

    if not job:
        raise HTTPException(
            status_code=404,
            detail="Discovered job not found.",
        )

    return job


# ============================================================
# 11. NOTIFICATIONS
# ============================================================
@app.get(
    "/notifications",
    response_model=list[NotificationResponse],
)
def get_notifications(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Return notifications belonging to the logged-in user."""

    return (
        db.query(Notification)
        .filter(Notification.user_id == current_user.id)
        .order_by(Notification.id.desc())
        .all()
    )


@app.patch("/notifications/{notification_id}/read")
def mark_notification_read(
    notification_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Mark one of the user's dashboard notifications as read."""

    notification = (
        db.query(Notification)
        .filter(
            Notification.id == notification_id,
            Notification.user_id == current_user.id,
            Notification.channel == "dashboard",
        )
        .first()
    )

    if not notification:
        raise HTTPException(
            status_code=404,
            detail="Notification not found.",
        )

    notification.status = "read"

    db.commit()

    return {"message": "Notification marked as read."}


# ============================================================
# 12. RESUME UPLOAD AND MANAGEMENT
# ============================================================
@app.post(
    "/resumes",
    response_model=ResumeResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_user_resume(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Upload a PDF or DOCX resume.

    The resume is stored in a user-specific directory.
    """

    filename = file.filename or ""

    file_content = await file.read()

    try:
        resume = upload_resume(
            db=db,
            user=current_user,
            filename=filename,
            file_content=file_content,
        )

        return resume

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )

    except Exception:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Resume upload failed.",
        )

    finally:
        await file.close()


@app.get("/resumes", response_model=list[ResumeResponse])
def get_resumes(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List resumes belonging to the current user."""

    return get_user_resumes(
        db,
        current_user.id,
    )

@app.get(
    "/resumes/{resume_id}/versions",
    response_model=list[ResumeVersionResponse],
)
def get_resume_versions(
    resume_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Return version history for an owned resume."""

    resume = get_user_resume(
        db,
        current_user.id,
        resume_id,
    )

    if not resume:
        raise HTTPException(
            status_code=404,
            detail="Resume not found.",
        )

    return (
        db.query(ResumeVersion)
        .filter(ResumeVersion.resume_id == resume.id)
        .order_by(ResumeVersion.version_number.desc())
        .all()
    )


@app.delete("/resumes/{resume_id}")
def delete_resume(
    resume_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Delete an owned resume and its stored files.

    Resume versions and related analyses may have database
    relationships that must be handled by the model's cascade rules.
    """

    resume = get_user_resume(
        db,
        current_user.id,
        resume_id,
    )

    if not resume:
        raise HTTPException(
            status_code=404,
            detail="Resume not found.",
        )

    # Collect file paths before deleting the database records.
    file_paths = [resume.file_path]

    versions = (
        db.query(ResumeVersion)
        .filter(ResumeVersion.resume_id == resume.id)
        .all()
    )

    file_paths.extend(
        version.file_path for version in versions
    )

    try:
        db.delete(resume)
        db.commit()

    except Exception:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Could not delete resume. Check related database records.",
        )
# Delete files only after the database transaction succeeds.
    for file_path in file_paths:
        try:
            delete_resume_file(
                file_path=file_path,
                user_id=current_user.id,
            )
        except Exception:
            pass

    return {"message": "Resume deleted successfully."}


# ============================================================
# 13. RESUME ANALYSIS
# ============================================================

@app.post(
    "/resume-analysis",
    response_model=ResumeAnalysisResponse,
)
def analyze_resume(
    request: ResumeAnalysisRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Analyze the exact resume and manual job selected by the user.

    The result is saved as a historical analysis record.
    """

    try:
        result = analyze_selected_resume(
            db=db,
            user_id=current_user.id,
            resume_id=request.resume_id,
            job_id=request.job_id,
        )

        resume = get_user_resume(
            db,
            current_user.id,
            request.resume_id,
        )

        job = (
            db.query(Job)
            .filter(
                Job.id == request.job_id,
                Job.user_id == current_user.id,
            )
            .first()
        )

        latest_version = (
            db.query(ResumeVersion)
            .filter(ResumeVersion.resume_id == resume.id)
            .order_by(ResumeVersion.version_number.desc())
            .first()
        )

        analysis = ResumeAnalysis(
            user_id=current_user.id,
            resume_id=resume.id,
            resume_version_id=(
                latest_version.id if latest_version else None
            ),
            discovered_job_id=None,
            job_title=job.title,
            company=job.company or "",
            job_description=job.description or "",
            summary=result.get("summary", ""),
            readiness_label=result.get(
                "readiness_label",
                result.get("readiness", "Needs review"),
            ),
            findings=result,
            provider=result.get("provider", "rule_based"),
            model_name=result.get("model_name", "initial-analyzer"),
        )

        db.add(analysis)
        db.commit()
        db.refresh(analysis)

        return analysis

    except LookupError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error),
        )

    except ValueError as error:
        raise HTTPException(
            status_code=400,
             detail=str(error),
        )

    except Exception:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Resume analysis failed.",
        )


@app.get(
    "/resume-analysis",
    response_model=list[ResumeAnalysisResponse],
)
def get_resume_analyses(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Return the user's saved resume analyses."""

    return (
        db.query(ResumeAnalysis)
        .filter(ResumeAnalysis.user_id == current_user.id)
        .order_by(ResumeAnalysis.created_at.desc())
        .all()
    )


@app.get(
    "/resume-analysis/{analysis_id}",
    response_model=ResumeAnalysisResponse,
)
def get_resume_analysis(
    analysis_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Return one analysis after checking ownership."""

    analysis = (
        db.query(ResumeAnalysis)
        .filter(
            ResumeAnalysis.id == analysis_id,
            ResumeAnalysis.user_id == current_user.id,
        )
        .first()
    )

    if not analysis:
        raise HTTPException(
            status_code=404,
            detail="Resume analysis not found.",
        )

    return analysis


# ============================================================
# 14. RESUME ANALYSIS CHAT
# ============================================================
@app.post("/resume-analysis/{analysis_id}/chat")
def chat_about_resume_analysis(
    analysis_id: int,
    request: AnalysisChatRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Ask a question about a saved resume analysis.

    The chat service verifies analysis ownership before
    retrieving resume and job information.
    """

    analysis = (
        db.query(ResumeAnalysis)
        .filter(
            ResumeAnalysis.id == analysis_id,
            ResumeAnalysis.user_id == current_user.id,
        )
        .first()
    )

    if not analysis:
        raise HTTPException(
            status_code=404,
            detail="Resume analysis not found.",
        )

    try:
        conversation = create_analysis_conversation(
            db=db,
            user_id=current_user.id,
            analysis_id=analysis_id,
        )

        answer = send_analysis_chat_message(
            db=db,
            user_id=current_user.id,
            analysis_id=analysis_id,
            question=request.message,
        )

        return {
            "conversation_id": conversation.id,
            "analysis_id": analysis_id,
            "answer": answer,
        }

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )
@app.get("/resume-analysis/{analysis_id}/chat")
def get_analysis_chat_history(
    analysis_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retrieve chat history for an owned analysis."""

    analysis = (
        db.query(ResumeAnalysis)
        .filter(
            ResumeAnalysis.id == analysis_id,
            ResumeAnalysis.user_id == current_user.id,
        )
        .first()
    )

    if not analysis:
        raise HTTPException(
            status_code=404,
            detail="Resume analysis not found.",
        )

    return get_conversation_history(
        db=db,
        user_id=current_user.id,
        analysis_id=analysis_id,
    )


@app.get("/resume-conversations")
def get_resume_conversation_list(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List the current user's resume-analysis conversations."""

    return get_user_conversations(
        db=db,
        user_id=current_user.id,
    )


# ============================================================
# 15. GMAIL OAUTH
# ============================================================

@app.get("/gmail/connect")
def connect_gmail(
    current_user: User = Depends(get_current_user),
):
    """
    Start Gmail OAuth for the authenticated user.

    The returned URL should be opened by the frontend.
    """

    try:
        state = create_gmail_state(current_user.id)

        result = generate_gmail_authorization_url(
            state=state,
        )

        return result

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Could not start Gmail authorization.",
        )


@app.get("/gmail/callback")
def gmail_oauth_callback(
    code: str,
    state: str,
    db: Session = Depends(get_db),
):
    """
    Google redirects here after user consent.

    The signed state identifies the user who started OAuth.
    The Gmail credentials are encrypted before database storage.
    """

    user_id = verify_gmail_state(state)

    user = (
        db.query(User)
        .filter(
            User.id == user_id,
            User.is_active == True,
        )
        .first()
    )

    if not user:
        raise HTTPException(
            status_code=401,
            detail="The account that initiated Gmail authorization is unavailable.",
        )

    try:
        credentials = exchange_authorization_code(
            code=code,
            state=state,
        )

        encrypted_credentials = serialize_and_encrypt_credentials(
            credentials
        )

        connection = (
            db.query(GmailConnection)
            .filter(GmailConnection.user_id == user.id)
            .first()
        )

        if connection:
            connection.encrypted_credentials = encrypted_credentials
            connection.is_active = True

        else:
            connection = GmailConnection(
                user_id=user.id,
                encrypted_credentials=encrypted_credentials,
                is_active=True,
            )

            db.add(connection)

        db.commit()

        return {
            "message": "Gmail connected successfully.",
            "connected": True,
        }
    except ValueError as error:
        db.rollback()

        raise HTTPException(
            status_code=400,
            detail=str(error),
        )

    except Exception:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Gmail authorization failed.",
        )


@app.get("/gmail/status")
def gmail_connection_status(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Return Gmail connection status without exposing credentials."""

    connection = (
        db.query(GmailConnection)
        .filter(GmailConnection.user_id == current_user.id)
        .first()
    )

    return {
        "connected": bool(
            connection and connection.is_active
        ),
        "last_synced_at": (
            connection.last_synced_at
            if connection else None
        ),
    }

@app.post("/gmail/sync")
def sync_gmail_job_alerts(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Fetch Gmail job-alert emails, extract job opportunities,
    save them as discovered jobs, and create notifications.

    Gmail credentials and discovered records are always scoped
    to the authenticated user.
    """

    connection = (
        db.query(GmailConnection)
        .filter(
            GmailConnection.user_id == current_user.id,
            GmailConnection.is_active.is_(True),
        )
        .first()
    )

    if not connection:
        raise HTTPException(
            status_code=400,
            detail="Connect your Gmail account first.",
        )

    try:
        # Fetch, extract, match, deduplicate and save Gmail jobs.
        sync_result = sync_gmail_connection(
            db=db,
            user=current_user,
            gmail_connection=connection,
        )

        # Notify only about newly inserted jobs.
        notification_results = []

        for job_id in sync_result.get("new_job_ids", []):
            discovered_job = (
                db.query(DiscoveredJob)
                .filter(
                    DiscoveredJob.id == job_id,
                    DiscoveredJob.user_id == current_user.id,
                )
                .first()
            )

            if discovered_job:
                notification_results.append(
                    notify_user(
                        db=db,
                        user=current_user,
                        discovered_job=discovered_job,
                        send_email=True,
                    )
                )

        return {
            "message": "Gmail job synchronization completed.",
            **sync_result,
            "notification_results": notification_results,
        }
    except ValueError as error:
        db.rollback()
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )

    except PermissionError as error:
        db.rollback()
        raise HTTPException(
            status_code=403,
            detail=str(error),
        )

    except RuntimeError as error:
        db.rollback()
        raise HTTPException(
            status_code=502,
            detail=str(error),
        )

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Gmail job synchronization failed.",
        )
@app.delete("/gmail/disconnect")
def disconnect_gmail(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Disconnect Gmail for the current user.

    The encrypted credentials are removed from the database.
    """

    connection = (
        db.query(GmailConnection)
        .filter(GmailConnection.user_id == current_user.id)
        .first()
    )

    if not connection:
        return {"message": "No Gmail connection exists."}

    connection.encrypted_credentials = None
    connection.is_active = False

    db.commit()

    return {"message": "Gmail disconnected successfully."}
