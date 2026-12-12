
from sqlalchemy import Column, Integer, String, ForeignKey, JSON
from sqlalchemy.orm import relationship

from database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    email = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)

    profile = relationship(
        "UserProfile",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan"
    )


class UserProfile(Base):
    __tablename__ = "user_profiles"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True)

    preferred_domains = Column(JSON, default=list)
    preferred_roles = Column(JSON, default=list)
    skills = Column(JSON, default=list)
    locations = Column(JSON, default=list)

    experience_level = Column(String, default="Fresher")
    education = Column(String, nullable=True)

    user = relationship("User", back_populates="profile")
