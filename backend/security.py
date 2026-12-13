
"""
CareerPilot AI - Security Module

This file handles:
1. Password hashing and verification.
2. JWT access-token generation.
3. JWT token validation.
4. Encryption and decryption of sensitive credentials.

Important:
- Never store plain-text passwords.
- Never expose secret keys in frontend code.
- Keep the same secret key across backend restarts.
"""

import os
import jwt

from datetime import datetime, timedelta, timezone
from pwdlib import PasswordHash
from cryptography.fernet import Fernet, InvalidToken


# ============================================================
# 1. SECURITY CONFIGURATION
# ============================================================

# Secret key used to sign and verify login tokens.
SECRET_KEY = os.getenv("CAREERPILOT_SECRET_KEY")

if not SECRET_KEY:
    raise RuntimeError(
        "CAREERPILOT_SECRET_KEY environment variable is missing."
    )

# Algorithm used for JWT authentication.
ALGORITHM = "HS256"

# Login token validity: 2 hours.
ACCESS_TOKEN_EXPIRE_HOURS = 2

# Encryption key used for sensitive information such as Gmail tokens.
# Generate once and keep it stable across backend restarts.
ENCRYPTION_KEY = os.getenv("CAREERPILOT_ENCRYPTION_KEY")

if not ENCRYPTION_KEY:
    raise RuntimeError(
        "CAREERPILOT_ENCRYPTION_KEY environment variable is missing."
    )

try:
    cipher = Fernet(ENCRYPTION_KEY.encode())
except (ValueError, TypeError):
    raise RuntimeError(
        "CAREERPILOT_ENCRYPTION_KEY is invalid. "
        "Generate a valid Fernet key."
    )

# Recommended secure password-hashing algorithm.
password_hash = PasswordHash.recommended()


# ============================================================
# 2. PASSWORD HASHING
# ============================================================

def hash_password(password: str) -> str:
    """
    Converts a user's password into a secure hash.

    The original password is never stored in the database.
    """

    return password_hash.hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
    """
    Checks whether the entered password matches the stored hash.

    Returns True if the password is correct, otherwise False.
    """

    return password_hash.verify(password, hashed_password)


# ============================================================
# 3. JWT ACCESS TOKEN CREATION
# ============================================================

def create_access_token(user_id: int) -> str:
    """
    Creates a JWT token after successful login.

    The token contains the user's ID and an expiration time.

    The frontend sends this token with protected API requests.
    """

    expiration = datetime.now(timezone.utc) + timedelta(
        hours=ACCESS_TOKEN_EXPIRE_HOURS
    )

    payload = {
        "sub": str(user_id),
        "exp": expiration,
        "iat": datetime.now(timezone.utc),
    }

    return jwt.encode(
        payload,
        SECRET_KEY,
        algorithm=ALGORITHM,
    )


# ============================================================
# 4. JWT ACCESS TOKEN VALIDATION
# ============================================================

def decode_access_token(token: str) -> dict:
    """
    Verifies a JWT token and returns its payload.

    Invalid, expired or incorrectly signed tokens raise an error.
    The authentication dependency in main.py handles that error.
    """

    return jwt.decode(
        token,
        SECRET_KEY,
        algorithms=[ALGORITHM],
    )


# ============================================================
# 5. ENCRYPT SENSITIVE CREDENTIALS
# ============================================================

def encrypt_data(value: str) -> str:
    """
    Encrypts sensitive information before database storage.

    Example:
    Gmail OAuth refresh tokens should be encrypted before saving.
    """

    if not value:
        raise ValueError("Cannot encrypt empty data.")

    encrypted_value = cipher.encrypt(value.encode())

    return encrypted_value.decode()


# ============================================================
# 6. DECRYPT SENSITIVE CREDENTIALS
# ============================================================

def decrypt_data(encrypted_value: str) -> str:
    """
    Decrypts previously encrypted information.

    Only the backend with the correct encryption key can decrypt it.
    """

    if not encrypted_value:
        raise ValueError("Cannot decrypt empty data.")

    try:
        decrypted_value = cipher.decrypt(encrypted_value.encode())
        return decrypted_value.decode()

    except InvalidToken:
        raise ValueError(
            "Unable to decrypt data. Check the encryption key."
        )
