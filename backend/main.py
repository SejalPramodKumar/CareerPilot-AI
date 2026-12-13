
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
