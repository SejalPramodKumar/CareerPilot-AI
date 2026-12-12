
# from fastapi import FastAPI

# app = FastAPI(
#     title="CareerPilot AI",
#     description="AI-powered Job Discovery and Resume Assistant",
#     version="1.0.0"
# )

# @app.get("/")
# def home():
#     return {
#         "message": "Welcome to CareerPilot AI!",
#         "status": "Backend is running successfully"
#     }

# @app.get("/health")
# def health_check():
#     return {"status": "healthy"}
#---------------------------------------------------------
# from fastapi import FastAPI

# from database import engine, Base
# import models

# # Create database tables
# Base.metadata.create_all(bind=engine)

# app = FastAPI(
#     title="CareerPilot AI",
#     description="AI-powered Job Discovery and Resume Assistant",
#     version="1.0.0"
# )

# @app.get("/")
# def home():
#     return {
#         "message": "Welcome to CareerPilot AI!",
#         "status": "Backend is running successfully"
#     }

# @app.get("/health")
# def health_check():
#     return {"status": "healthy"}
#-----------------------------------------------------------

# from fastapi import FastAPI, Depends, HTTPException
# from sqlalchemy.orm import Session

# from database import engine, Base, get_db
# from models import User
# from schemas import UserRegister, UserLogin, TokenResponse
# from security import hash_password, verify_password, create_access_token

# Base.metadata.create_all(bind=engine)

# app = FastAPI(
#     title="CareerPilot AI",
#     description="AI-powered Job Discovery and Resume Assistant",
#     version="1.0.0"
# )


# @app.get("/")
# def home():
#     return {
#         "message": "Welcome to CareerPilot AI!",
#         "status": "Backend is running successfully"
#     }


# @app.post("/auth/register")
# def register(user_data: UserRegister, db: Session = Depends(get_db)):

#     existing_user = db.query(User).filter(
#         User.email == user_data.email
#     ).first()

#     if existing_user:
#         raise HTTPException(
#             status_code=400,
#             detail="Email already registered"
#         )

#     new_user = User(
#         name=user_data.name,
#         email=user_data.email,
#         hashed_password=hash_password(user_data.password)
#     )

#     db.add(new_user)
#     db.commit()
#     db.refresh(new_user)

#     return {
#         "message": "Registration successful!",
#         "user_id": new_user.id
#     }


# @app.post("/auth/login", response_model=TokenResponse)
# def login(user_data: UserLogin, db: Session = Depends(get_db)):

#     user = db.query(User).filter(
#         User.email == user_data.email
#     ).first()

#     if not user or not verify_password(
#         user_data.password,
#         user.hashed_password
#     ):
#         raise HTTPException(
#             status_code=401,
#             detail="Invalid email or password"
#         )

#     token = create_access_token(user.id)

#     return {
#         "access_token": token,
#         "token_type": "bearer"
#     }


# @app.get("/health")
# def health_check():
#     return {"status": "healthy"}

# -------------------------------------

# from fastapi import FastAPI, Depends, HTTPException
# from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
# from sqlalchemy.orm import Session
# import jwt

# from database import engine, Base, get_db
# from models import User, UserProfile
# from schemas import (
#     UserRegister,
#     UserLogin,
#     TokenResponse,
#     ProfileSchema,
#     ProfileResponse
# )
# from security import (
#     hash_password,
#     verify_password,
#     create_access_token,
#     decode_access_token
# )

# Base.metadata.create_all(bind=engine)

# app = FastAPI(
#     title="CareerPilot AI",
#     description="AI-powered Job Discovery and Resume Assistant",
#     version="1.0.0"
# )

# security = HTTPBearer()


# @app.get("/")
# def home():
#     return {
#         "message": "Welcome to CareerPilot AI!",
#         "status": "Backend is running successfully"
#     }


# @app.post("/auth/register")
# def register(user_data: UserRegister, db: Session = Depends(get_db)):

#     existing_user = db.query(User).filter(
#         User.email == user_data.email
#     ).first()

#     if existing_user:
#         raise HTTPException(
#             status_code=400,
#             detail="Email already registered"
#         )

#     new_user = User(
#         name=user_data.name,
#         email=user_data.email,
#         hashed_password=hash_password(user_data.password)
#     )

#     db.add(new_user)
#     db.commit()
#     db.refresh(new_user)

#     return {
#         "message": "Registration successful!",
#         "user_id": new_user.id
#     }


# @app.post("/auth/login", response_model=TokenResponse)
# def login(user_data: UserLogin, db: Session = Depends(get_db)):

#     user = db.query(User).filter(
#         User.email == user_data.email
#     ).first()

#     if not user or not verify_password(
#         user_data.password,
#         user.hashed_password
#     ):
#         raise HTTPException(
#             status_code=401,
#             detail="Invalid email or password"
#         )

#     token = create_access_token(user.id)

#     return {
#         "access_token": token,
#         "token_type": "bearer"
#     }


# def get_current_user(
#     credentials: HTTPAuthorizationCredentials = Depends(security),
#     db: Session = Depends(get_db)
# ):
#     token = credentials.credentials

#     try:
#         payload = decode_access_token(token)
#         user_id = int(payload["sub"])
#     except (jwt.InvalidTokenError, KeyError, TypeError, ValueError):
#         raise HTTPException(
#             status_code=401,
#             detail="Invalid or expired token"
#         )

#     user = db.query(User).filter(User.id == user_id).first()

#     if not user:
#         raise HTTPException(
#             status_code=401,
#             detail="User not found"
#         )

#     return user


# @app.get("/profile", response_model=ProfileResponse)
# def get_profile(
#     db: Session = Depends(get_db),
#     current_user: User = Depends(get_current_user)
# ):
#     profile = db.query(UserProfile).filter(
#         UserProfile.user_id == current_user.id
#     ).first()

#     if not profile:
#         profile = UserProfile(user_id=current_user.id)
#         db.add(profile)
#         db.commit()
#         db.refresh(profile)

#     return profile


# @app.put("/profile", response_model=ProfileResponse)
# def update_profile(
#     profile_data: ProfileSchema,
#     db: Session = Depends(get_db),
#     current_user: User = Depends(get_current_user)
# ):
#     profile = db.query(UserProfile).filter(
#         UserProfile.user_id == current_user.id
#     ).first()

#     if not profile:
#         profile = UserProfile(user_id=current_user.id)
#         db.add(profile)

#     profile.preferred_domains = profile_data.preferred_domains
#     profile.preferred_roles = profile_data.preferred_roles
#     profile.skills = profile_data.skills
#     profile.locations = profile_data.locations
#     profile.experience_level = profile_data.experience_level
#     profile.education = profile_data.education

#     db.commit()
#     db.refresh(profile)

#     return profile


# @app.get("/health")
# def health_check():
#     return {"status": "healthy"}
# --------------------------------------------

from fastapi import FastAPI, Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
import jwt

from database import engine, Base, get_db
from models import User, UserProfile
from schemas import (
    UserRegister, UserLogin, TokenResponse,
    ProfileSchema, ProfileResponse
)
from security import (
    hash_password, verify_password,
    create_access_token, decode_access_token
)

Base.metadata.create_all(bind=engine)

app = FastAPI(title="CareerPilot AI")

security = HTTPBearer()


@app.get("/")
def home():
    return {"message": "Welcome to CareerPilot AI!"}


@app.post("/auth/register")
def register(user_data: UserRegister, db: Session = Depends(get_db)):
    existing_user = db.query(User).filter(
        User.email == user_data.email
    ).first()

    if existing_user:
        raise HTTPException(status_code=400, detail="Email already registered")

    new_user = User(
        name=user_data.name,
        email=user_data.email,
        hashed_password=hash_password(user_data.password)
    )

    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    return {"message": "Registration successful!", "user_id": new_user.id}


@app.post("/auth/login", response_model=TokenResponse)
def login(user_data: UserLogin, db: Session = Depends(get_db)):
    user = db.query(User).filter(
        User.email == user_data.email
    ).first()

    if not user or not verify_password(
        user_data.password, user.hashed_password
    ):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    return {
        "access_token": create_access_token(user.id),
        "token_type": "bearer"
    }


# Verify the JWT token and identify the logged-in user
def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    try:
        payload = decode_access_token(credentials.credentials)
        user_id = int(payload["sub"])
    except (jwt.InvalidTokenError, KeyError, TypeError, ValueError):
        raise HTTPException(status_code=401, detail="Invalid or expired token")

    user = db.query(User).filter(User.id == user_id).first()

    if not user:
        raise HTTPException(status_code=401, detail="User not found")

    return user


# Get the logged-in user's job preferences
@app.get("/profile", response_model=ProfileResponse)
def get_profile(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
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


# Save or update the logged-in user's job preferences
@app.put("/profile", response_model=ProfileResponse)
def update_profile(
    profile_data: ProfileSchema,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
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


@app.get("/health")
def health_check():
    return {"status": "healthy"}

