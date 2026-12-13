
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field, ConfigDict


# -------------------------
# Authentication
# -------------------------

class UserRegister(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


# -------------------------
# User Preferences
# -------------------------

class ProfileSchema(BaseModel):
    preferred_domains: list[str] = Field(default_factory=list)
    preferred_roles: list[str] = Field(default_factory=list)
    skills: list[str] = Field(default_factory=list)
    locations: list[str] = Field(default_factory=list)
    experience_level: str = "Fresher"
    education: str | None = None


class ProfileResponse(ProfileSchema):
    model_config = ConfigDict(from_attributes=True)


# -------------------------
# Job Management
# -------------------------

class JobCreate(BaseModel):
    title: str = Field(min_length=2, max_length=250)
    company: str = Field(default="Not specified", max_length=250)
    location: str = Field(default="Not specified", max_length=250)
    description: str = Field(min_length=10)
    application_url: str | None = None
    source: str = "Manual"


class JobResponse(BaseModel):
    id: int
    user_id: int
    title: str
    company: str
    location: str
    description: str
    application_url: str | None
    source: str
    skills: list[str] = Field(default_factory=list)
    created_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)
