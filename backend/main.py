
from fastapi import FastAPI, Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
import jwt

from database import engine, Base, get_db
from models import User, UserProfile, Job
from schemas import (
    UserRegister,
    UserLogin,
    TokenResponse,
    ProfileSchema,
    ProfileResponse,
    JobCreate,
    JobResponse,
)
from security import (
    hash_password,
    verify_password,
    create_access_token,
    decode_access_token,
)

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="CareerPilot AI",
    description="Your personal AI-powered career assistant",
    version="1.0.0",
)

security = HTTPBearer()


# -------------------------
# Skill Extraction
# -------------------------

SKILL_KEYWORDS = [
    "python", "java", "c++", "javascript", "react",
    "node.js", "fastapi", "django", "sql", "mysql",
    "mongodb", "aws", "azure", "docker", "kubernetes",
    "machine learning", "deep learning", "data science",
    "pandas", "numpy", "scikit-learn", "tensorflow",
    "pytorch", "html", "css", "git", "rest api",
    "communication", "problem solving",
]


def extract_skills(description: str) -> list[str]:
    text = description.lower()

    return [
        skill for skill in SKILL_KEYWORDS
        if skill in text
    ]


# -------------------------
# Home
# -------------------------

@app.get("/")
def home():
    return {
        "message": "Welcome to CareerPilot AI!",
        "status": "Backend is running successfully",
    }


@app.get("/health")
def health_check():
    return {"status": "healthy"}


# -------------------------
# Authentication
# -------------------------

@app.post("/auth/register")
def register(
    user_data: UserRegister,
    db: Session = Depends(get_db),
):
    existing_user = db.query(User).filter(
        User.email == user_data.email
    ).first()

    if existing_user:
        raise HTTPException(
            status_code=400,
            detail="Email already registered",
        )

    new_user = User(
        name=user_data.name,
        email=user_data.email,
        hashed_password=hash_password(user_data.password),
    )

    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    return {
        "message": "Registration successful!",
        "user_id": new_user.id,
    }


@app.post("/auth/login", response_model=TokenResponse)
def login(
    user_data: UserLogin,
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(
        User.email == user_data.email
    ).first()

    if not user or not verify_password(
        user_data.password,
        user.hashed_password,
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password",
        )

    return {
        "access_token": create_access_token(user.id),
        "token_type": "bearer",
    }


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db),
):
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
            status_code=401,
            detail="Invalid or expired token",
        )

    user = db.query(User).filter(
        User.id == user_id
    ).first()

    if not user:
        raise HTTPException(
            status_code=401,
            detail="User not found",
        )

    return user


# -------------------------
# User Preferences
# -------------------------

@app.get("/profile", response_model=ProfileResponse)
def get_profile(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    profile = db.query(UserProfile).filter(
        UserProfile.user_id == current_user.id
    ).first()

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
    profile = db.query(UserProfile).filter(
        UserProfile.user_id == current_user.id
    ).first()

    if not profile:
        profile = UserProfile(user_id=current_user.id)
        db.add(profile)

    profile.preferred_domains = profile_data.preferred_domains
    profile.preferred_roles = profile_data.preferred_roles
    profile.skills = profile_data.skills
    profile.locations = profile_data.locations
    profile.experience_level = profile_data.experience_level
    profile.education = profile_data.education

    db.commit()
    db.refresh(profile)

    return profile


# -------------------------
# Job Management
# -------------------------

@app.post("/jobs", response_model=JobResponse)
def create_job(
    job_data: JobCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    job = Job(
        user_id=current_user.id,
        title=job_data.title,
        company=job_data.company,
        location=job_data.location,
        description=job_data.description,
        application_url=job_data.application_url,
        source=job_data.source,
        skills=extract_skills(job_data.description),
    )

    db.add(job)
    db.commit()
    db.refresh(job)

    return job


@app.get("/jobs", response_model=list[JobResponse])
def get_jobs(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return (
        db.query(Job)
        .filter(Job.user_id == current_user.id)
        .order_by(Job.created_at.desc())
        .all()
    )


@app.get("/jobs/{job_id}", response_model=JobResponse)
def get_job(
    job_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    job = db.query(Job).filter(
        Job.id == job_id,
        Job.user_id == current_user.id,
    ).first()

    if not job:
        raise HTTPException(
            status_code=404,
            detail="Job not found",
        )

    return job


@app.delete("/jobs/{job_id}")
def delete_job(
    job_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    job = db.query(Job).filter(
        Job.id == job_id,
        Job.user_id == current_user.id,
    ).first()

    if not job:
        raise HTTPException(
            status_code=404,
            detail="Job not found",
        )

    db.delete(job)
    db.commit()

    return {"message": "Job deleted successfully"}
