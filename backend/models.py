
"""
CareerPilot AI - Database Models

This file defines all database tables and their relationships.

Main concepts:
1. Every user has their own account and private data.
2. Jobs, preferences, Gmail connections and notifications belong to users.
3. Users can upload multiple resumes.
4. Each resume can have multiple versions.
5. Resume analyses and AI conversations are saved in the database.

SQLAlchemy is used to communicate with the database.
"""

from sqlalchemy import (
    Column,
    Integer,
    String,
    Text,
    Boolean,
    DateTime,
    ForeignKey,
    JSON,
    UniqueConstraint,
    func,
)

from sqlalchemy.orm import relationship

from database import Base


# ============================================================
# 1. USER TABLE
# ============================================================

class User(Base):
    """
    Stores account information for every registered user.

    Each person who signs up gets one record in this table.
    Other tables use user_id to identify who owns the data.
    """

    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)

    name = Column(String(100), nullable=False)

    # Email must be unique for every account.
    email = Column(String(255), unique=True, index=True, nullable=False)

    # Store the hashed password, never the original password.
    hashed_password = Column(String(255), nullable=False)

    is_active = Column(Boolean, default=True, nullable=False)

    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships with other tables.
    profile = relationship(
        "UserProfile",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )

    jobs = relationship(
        "Job",
        back_populates="user",
        cascade="all, delete-orphan",
    )

    job_sources = relationship(
        "JobSource",
        back_populates="user",
        cascade="all, delete-orphan",
    )

    gmail_connection = relationship(
        "GmailConnection",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )

    discovered_jobs = relationship(
        "DiscoveredJob",
        back_populates="user",
        cascade="all, delete-orphan",
    )

    resumes = relationship(
        "Resume",
        back_populates="user",
        cascade="all, delete-orphan",
    )

    notifications = relationship(
        "Notification",
        back_populates="user",
        cascade="all, delete-orphan",
    )

    resume_analyses = relationship(
        "ResumeAnalysis",
        back_populates="user",
        cascade="all, delete-orphan",
    )

    analysis_conversations = relationship(
        "AnalysisConversation",
        back_populates="user",
        cascade="all, delete-orphan",
    )


# ============================================================
# 2. USER PREFERENCES TABLE
# ============================================================

class UserProfile(Base):
    """
    Stores each user's job-search preferences.

    For example:
    - Preferred job roles
    - Skills
    - Preferred locations
    - Experience level
    - Minimum salary

    Each user has only one profile.
    """

    __tablename__ = "user_profiles"

    id = Column(Integer, primary_key=True, index=True)

    user_id = Column(
        Integer,
        ForeignKey("users.id"),
        unique=True,
        nullable=False,
    )

    preferred_domains = Column(JSON, default=list)
    preferred_roles = Column(JSON, default=list)
    skills = Column(JSON, default=list)
    locations = Column(JSON, default=list)

    experience_level = Column(String(100), default="Fresher")

    education = Column(String(255), nullable=True)

    min_salary = Column(Integer, nullable=True)

    preferred_employment_types = Column(JSON, default=list)

    # Connects this profile to its owner.
    user = relationship("User", back_populates="profile")


# ============================================================
# 3. MANUALLY ADDED JOBS TABLE
# ============================================================

class Job(Base):
    """
    Stores jobs manually added by a user.

    This allows users to save job opportunities themselves,
    even if automatic job discovery is not available.
    """

    __tablename__ = "jobs"

    id = Column(Integer, primary_key=True, index=True)

    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)

    title = Column(String(255), nullable=False)

    company = Column(String(255), nullable=False)

    location = Column(String(255), nullable=True)

    application_url = Column(Text, nullable=True)

    description = Column(Text, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())

    user = relationship("User", back_populates="jobs")


# ============================================================
# 4. JOB SOURCES TABLE
# ============================================================

class JobSource(Base):
    """
    Stores job websites or other sources added by a user.

    Examples:
    - Company career pages
    - Supported job feeds
    - Public job listing pages

    Each source belongs to one user.
    """

    __tablename__ = "job_sources"

    id = Column(Integer, primary_key=True, index=True)

    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)

    name = Column(String(255), nullable=False)

    # Examples: website, rss, company_page, email.
    source_type = Column(String(50), nullable=False)

    url = Column(Text, nullable=False)

    is_active = Column(Boolean, default=True)

    last_checked_at = Column(DateTime(timezone=True), nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())

    user = relationship("User", back_populates="job_sources")

    discovered_jobs = relationship(
        "DiscoveredJob",
        back_populates="source",
    )


# ============================================================
# 5. GMAIL CONNECTION TABLE
# ============================================================

class GmailConnection(Base):
    """
    Stores Gmail OAuth connection information for a user.

    OAuth credentials will be encrypted before storage.

    Never store Gmail passwords in this table.
    """

    __tablename__ = "gmail_connections"

    id = Column(Integer, primary_key=True, index=True)

    user_id = Column(
        Integer,
        ForeignKey("users.id"),
        unique=True,
        nullable=False,
    )

    gmail_address = Column(String(255), nullable=False)

    # Encrypted OAuth credentials, not plain-text credentials.
    encrypted_credentials = Column(Text, nullable=True)

    last_synced_at = Column(DateTime(timezone=True), nullable=True)

    history_id = Column(String(255), nullable=True)

    is_active = Column(Boolean, default=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())

    user = relationship("User", back_populates="gmail_connection")


# ============================================================
# 6. DISCOVERED JOBS TABLE
# ============================================================

class DiscoveredJob(Base):
    """
    Stores jobs collected automatically from connected sources.

    Jobs can come from:
    - Gmail job-alert emails
    - Supported job websites
    - Company career pages
    - Other supported integrations

    dedupe_key helps prevent saving the same job multiple times.
    """

    __tablename__ = "discovered_jobs"

    id = Column(Integer, primary_key=True, index=True)

    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)

    source_id = Column(
        Integer,
        ForeignKey("job_sources.id"),
        nullable=True,
    )

    title = Column(String(255), nullable=False)

    company = Column(String(255), nullable=True)

    location = Column(String(255), nullable=True)

    description = Column(Text, nullable=True)

    application_url = Column(Text, nullable=True)

    salary = Column(String(255), nullable=True)

    experience = Column(String(255), nullable=True)

    employment_type = Column(String(100), nullable=True)

    # Extracted skills are stored as a list.
    skills = Column(JSON, default=list)

    # A unique key helps avoid duplicate jobs for one user.
    dedupe_key = Column(String(500), nullable=False)

    source_name = Column(String(255), nullable=True)

    # Matching information based on the user's preferences.
    match_score = Column(Integer, nullable=True)

    is_relevant = Column(Boolean, default=True)

    discovered_at = Column(DateTime(timezone=True), server_default=func.now())

    user = relationship("User", back_populates="discovered_jobs")

    source = relationship("JobSource", back_populates="discovered_jobs")

    notifications = relationship(
        "Notification",
        back_populates="discovered_job",
    )

    resume_analyses = relationship(
        "ResumeAnalysis",
        back_populates="discovered_job",
    )

    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "dedupe_key",
            name="unique_job_per_user",
        ),
    )


# ============================================================
# 7. RESUMES TABLE
# ============================================================

class Resume(Base):
    """
    Represents a resume in the user's resume library.

    A user can maintain multiple resumes, for example:
    - Software Engineer Resume
    - Data Analyst Resume
    - Machine Learning Resume

    ResumeVersion stores the actual uploaded files and their
    individual versions.
    """

    __tablename__ = "resumes"

    id = Column(Integer, primary_key=True, index=True)

    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)

    file_name = Column(String(255), nullable=False)

    # Kept for compatibility with the initial resume-upload structure.
    file_path = Column(Text, nullable=True)

    extracted_text = Column(Text, nullable=True)

    category = Column(String(100), nullable=True)

    is_default = Column(Boolean, default=False)

    uploaded_at = Column(DateTime(timezone=True), server_default=func.now())

    user = relationship("User", back_populates="resumes")

    versions = relationship(
        "ResumeVersion",
        back_populates="resume",
        cascade="all, delete-orphan",
        order_by="ResumeVersion.version_number",
    )

    analyses = relationship(
        "ResumeAnalysis",
        back_populates="resume",
    )


# ============================================================
# 8. RESUME VERSIONS TABLE
# ============================================================

class ResumeVersion(Base):
    """
    Stores different uploaded versions of the same resume.

    Example:
    Resume 1:
        Version 1 - Original resume
        Version 2 - Updated resume
        Version 3 - Improved resume

    Old versions are preserved instead of being overwritten.
    """

    __tablename__ = "resume_versions"

    id = Column(Integer, primary_key=True, index=True)

    resume_id = Column(Integer, ForeignKey("resumes.id"), nullable=False)

    version_number = Column(Integer, nullable=False)

    file_name = Column(String(255), nullable=False)

    file_path = Column(Text, nullable=False)

    extracted_text = Column(Text, nullable=True)

    change_notes = Column(Text, nullable=True)

    uploaded_at = Column(DateTime(timezone=True), server_default=func.now())

    resume = relationship("Resume", back_populates="versions")

    analyses = relationship(
        "ResumeAnalysis",
        back_populates="resume_version",
    )

    __table_args__ = (
        UniqueConstraint(
            "resume_id",
            "version_number",
            name="unique_resume_version",
        ),
    )


# ============================================================
# 9. RESUME ANALYSIS TABLE
# ============================================================

class ResumeAnalysis(Base):
    """
    Stores the result of comparing a selected resume with a job.

    Analysis can include:
    - Matched skills
    - Missing or unmentioned skills
    - Experience alignment
    - Education requirements
    - Relevant projects
    - Resume improvement suggestions
    - Overall readiness assessment

    The result is saved so users can revisit earlier analyses.
    """

    __tablename__ = "resume_analyses"

    id = Column(Integer, primary_key=True, index=True)

    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)

    resume_id = Column(Integer, ForeignKey("resumes.id"), nullable=False)

    resume_version_id = Column(
        Integer,
        ForeignKey("resume_versions.id"),
        nullable=True,
    )

    discovered_job_id = Column(
        Integer,
        ForeignKey("discovered_jobs.id"),
        nullable=True,
    )

    # Save job details as a snapshot.
    # This keeps the analysis understandable even if the job changes later.
    job_title = Column(String(255), nullable=True)

    company = Column(String(255), nullable=True)

    job_description = Column(Text, nullable=True)

    # Overall explanation of the analysis.
    summary = Column(Text, nullable=True)

    # Example: Strong alignment, Moderate alignment, Needs improvement.
    # This is not a guaranteed selection probability.
    readiness_label = Column(String(100), nullable=True)

    # Structured findings such as matched skills and improvement points.
    findings = Column(JSON, default=dict)

    # Record which AI provider and model generated the analysis.
    provider = Column(String(100), nullable=True)

    model_name = Column(String(255), nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())

    user = relationship("User", back_populates="resume_analyses")

    resume = relationship("Resume", back_populates="analyses")

    resume_version = relationship(
        "ResumeVersion",
        back_populates="analyses",
    )

    discovered_job = relationship(
        "DiscoveredJob",
        back_populates="resume_analyses",
    )

    conversation = relationship(
        "AnalysisConversation",
        back_populates="analysis",
        uselist=False,
        cascade="all, delete-orphan",
    )


# ============================================================
# 10. AI ANALYSIS CONVERSATIONS TABLE
# ============================================================

class AnalysisConversation(Base):
    """
    Stores the chat conversation associated with a resume analysis.

    Example questions:
    - Why is this skill missing?
    - Which project should I highlight?
    - How can I improve my experience section?

    Each analysis has one saved conversation.
    """

    __tablename__ = "analysis_conversations"

    id = Column(Integer, primary_key=True, index=True)

    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)

    analysis_id = Column(
        Integer,
        ForeignKey("resume_analyses.id"),
        unique=True,
        nullable=False,
    )

    created_at = Column(DateTime(timezone=True), server_default=func.now())

    user = relationship("User", back_populates="analysis_conversations")

    analysis = relationship(
        "ResumeAnalysis",
        back_populates="conversation",
    )

    messages = relationship(
        "AnalysisMessage",
        back_populates="conversation",
        cascade="all, delete-orphan",
        order_by="AnalysisMessage.created_at",
    )


# ============================================================
# 11. AI ANALYSIS MESSAGES TABLE
# ============================================================

class AnalysisMessage(Base):
    """
    Stores individual messages in an AI resume-analysis chat.

    role identifies who sent the message:
    - user
    - assistant

    Keeping messages in the database allows the conversation
    to continue even after the user logs out and logs back in.
    """

    __tablename__ = "analysis_messages"

    id = Column(Integer, primary_key=True, index=True)

    conversation_id = Column(
        Integer,
        ForeignKey("analysis_conversations.id"),
        nullable=False,
    )

    role = Column(String(20), nullable=False)

    content = Column(Text, nullable=False)

    created_at = Column(DateTime(timezone=True), server_default=func.now())

    conversation = relationship(
        "AnalysisConversation",
        back_populates="messages",
    )


# ============================================================
# 12. NOTIFICATIONS TABLE
# ============================================================

class Notification(Base):
    """
    Stores notifications generated for each user.

    Notifications can be delivered through:
    - Dashboard
    - Email

    A user should not receive duplicate notifications for
    the same discovered job through the same channel.
    """

    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, index=True)

    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)

    discovered_job_id = Column(
        Integer,
        ForeignKey("discovered_jobs.id"),
        nullable=False,
    )

    channel = Column(String(50), nullable=False)

    # Example statuses: pending, sent, failed, read.
    status = Column(String(50), default="pending")

    sent_at = Column(DateTime(timezone=True), nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())

    user = relationship("User", back_populates="notifications")

    discovered_job = relationship(
        "DiscoveredJob",
        back_populates="notifications",
    )

    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "discovered_job_id",
            "channel",
            name="unique_notification_per_channel",
        ),
    )
