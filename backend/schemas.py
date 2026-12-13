
"""
CareerPilot AI - Pydantic Schemas

This file defines the structure and validation rules for API data.

SQLAlchemy models define how information is stored in the database.
Pydantic schemas define what information the API accepts and returns.

This helps validate user input before it reaches the database.
"""

from pydantic import BaseModel, EmailStr, Field, ConfigDict
from typing import Optional


# ============================================================
# 1. COMMON CONFIGURATION
# ============================================================

class APIBaseModel(BaseModel):
    """
    Shared configuration for API response schemas.

    from_attributes=True allows Pydantic to read data directly
    from SQLAlchemy database objects.
    """

    model_config = ConfigDict(from_attributes=True)


# ============================================================
# 2. USER REGISTRATION
# ============================================================

class UserRegister(BaseModel):
    """Validates information submitted during account creation."""

    name: str = Field(min_length=2, max_length=100)

    email: EmailStr

    password: str = Field(min_length=8, max_length=128)


class UserLogin(BaseModel):
    """Validates login credentials."""

    email: EmailStr

    password: str


class UserResponse(APIBaseModel):
    """Returns safe user information without exposing passwords."""

    id: int
    name: str
    email: EmailStr
    is_active: bool


class TokenResponse(BaseModel):
    """Response returned after successful login."""

    access_token: str
    token_type: str = "bearer"


# ============================================================
# 3. USER PROFILE AND JOB PREFERENCES
# ============================================================

class ProfileSchema(BaseModel):
    """
    Accepts the user's job-search preferences.

    Empty lists mean that the user has not specified a preference
    for that particular field.
    """

    preferred_domains: list[str] = Field(default_factory=list)

    preferred_roles: list[str] = Field(default_factory=list)

    skills: list[str] = Field(default_factory=list)

    locations: list[str] = Field(default_factory=list)

    experience_level: str = "Fresher"

    education: Optional[str] = None

    min_salary: Optional[int] = Field(default=None, ge=0)

    preferred_employment_types: list[str] = Field(default_factory=list)


class ProfileResponse(ProfileSchema, APIBaseModel):
    """Returns the saved preferences of the logged-in user."""

    id: int
    user_id: int


# ============================================================
# 4. MANUALLY ADDED JOBS
# ============================================================

class JobCreate(BaseModel):
    """Validates a job submitted manually by a user."""

    title: str = Field(min_length=1, max_length=255)

    company: str = Field(min_length=1, max_length=255)

    location: Optional[str] = None

    application_url: Optional[str] = None

    description: Optional[str] = None


class JobUpdate(BaseModel):
    """Allows a user to update saved job information."""

    title: Optional[str] = Field(default=None, max_length=255)

    company: Optional[str] = Field(default=None, max_length=255)

    location: Optional[str] = None

    application_url: Optional[str] = None

    description: Optional[str] = None


class JobResponse(JobCreate, APIBaseModel):
    """Returns a saved job to the frontend."""

    id: int
    user_id: int


# ============================================================
# 5. JOB SOURCES
# ============================================================

class JobSourceCreate(BaseModel):
    """Validates a new job website or feed added by a user."""

    name: str = Field(min_length=1, max_length=255)

    source_type: str = Field(min_length=1, max_length=50)

    url: str = Field(min_length=1)


class JobSourceResponse(JobSourceCreate, APIBaseModel):
    """Returns information about a user's connected job source."""

    id: int
    user_id: int
    is_active: bool


# ============================================================
# 6. DISCOVERED JOBS
# ============================================================

class DiscoveredJobResponse(APIBaseModel):
    """
    Represents a job collected from an external source.

    The same job can be discovered for different users,
    but each user's record remains separate.
    """

    id: int
    user_id: int

    title: str
    company: Optional[str] = None
    location: Optional[str] = None
    description: Optional[str] = None

    application_url: Optional[str] = None
    salary: Optional[str] = None
    experience: Optional[str] = None
    employment_type: Optional[str] = None

    skills: list[str] = Field(default_factory=list)

    source_name: Optional[str] = None

    match_score: Optional[int] = None
    is_relevant: bool


# ============================================================
# 7. RESUME UPLOAD AND RESUME LIBRARY
# ============================================================

class ResumeResponse(APIBaseModel):
    """Returns information about a resume in the user's library."""

    id: int
    user_id: int
    file_name: str
    category: Optional[str] = None
    is_default: bool


class ResumeVersionResponse(APIBaseModel):
    """Returns information about one uploaded resume version."""

    id: int
    resume_id: int
    version_number: int
    file_name: str
    change_notes: Optional[str] = None


# ============================================================
# 8. RESUME ANALYSIS
# ============================================================

class ResumeAnalysisRequest(BaseModel):
    """
    Specifies which resume and job should be compared.

    The user explicitly selects the resume and job.
    We should not silently select another resume.
    """

    resume_id: int

    resume_version_id: Optional[int] = None

    discovered_job_id: Optional[int] = None

    job_title: Optional[str] = None

    company: Optional[str] = None

    job_description: Optional[str] = None


class ResumeAnalysisResponse(APIBaseModel):
    """Returns the saved results of a resume analysis."""

    id: int

    user_id: int

    resume_id: int

    resume_version_id: Optional[int] = None

    discovered_job_id: Optional[int] = None

    job_title: Optional[str] = None

    company: Optional[str] = None

    summary: Optional[str] = None

    readiness_label: Optional[str] = None

    findings: dict = Field(default_factory=dict)

    provider: Optional[str] = None

    model_name: Optional[str] = None


# ============================================================
# 9. AI RESUME CHAT
# ============================================================

class AnalysisChatRequest(BaseModel):
    """Validates a message sent to the resume-analysis assistant."""

    message: str = Field(min_length=1, max_length=5000)


class AnalysisMessageResponse(APIBaseModel):
    """Represents one message in an analysis conversation."""

    id: int

    conversation_id: int

    role: str

    content: str


class AnalysisConversationResponse(APIBaseModel):
    """Returns a saved analysis conversation."""

    id: int

    user_id: int

    analysis_id: int

    messages: list[AnalysisMessageResponse] = Field(default_factory=list)


# ============================================================
# 10. NOTIFICATIONS
# ============================================================

class NotificationResponse(APIBaseModel):
    """Returns a notification belonging to the logged-in user."""

    id: int

    user_id: int

    discovered_job_id: int

    channel: str

    status: str
