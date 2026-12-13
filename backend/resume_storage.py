
"""
resume_storage.py

Purpose:
1. Store uploaded resumes securely.
2. Create a separate directory for every user.
3. Generate unique filenames to prevent overwriting.
4. Delete resume files when required.

Database records and ownership checks will be handled
by the API layer.
"""

import os
import uuid

from pathlib import Path

from resume_parser import validate_resume_file


# Store uploads inside the backend directory.
BASE_DIR = Path(__file__).resolve().parent
UPLOAD_DIR = BASE_DIR / "uploads" / "resumes"

# Resolve the storage directory once.
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


def get_user_resume_directory(user_id: int) -> Path:
    """
    Return the resume directory belonging to one user.

    User IDs are used instead of user-provided folder names.
    """

    if not user_id:
        raise ValueError("A valid user ID is required.")

    user_directory = UPLOAD_DIR / str(user_id)
    user_directory.mkdir(parents=True, exist_ok=True)

    return user_directory


def save_resume_file(
    user_id: int,
    filename: str,
    file_content: bytes,
) -> dict:
    """
    Save a resume using a randomly generated filename.

    The original filename is never used as the storage path.
    """

    extension = validate_resume_file(
        filename,
        file_content,
    )

    user_directory = get_user_resume_directory(user_id)

    unique_filename = f"{uuid.uuid4().hex}{extension}"

    file_path = user_directory / unique_filename

    # Confirm the resolved path remains inside the user's directory.
    resolved_path = file_path.resolve()

    if resolved_path.parent != user_directory.resolve():
        raise ValueError("Invalid resume storage path.")

    try:
        with open(resolved_path, "xb") as resume_file:
            resume_file.write(file_content)

    except OSError as error:
        raise RuntimeError("Could not save the resume file.") from error

    return {
        "original_filename": os.path.basename(filename),
        "stored_filename": unique_filename,
        "file_path": str(resolved_path),
        "file_size": len(file_content),
        "extension": extension,
    }


def delete_resume_file(user_id: int, file_path: str) -> bool:
    """
    Delete a resume only if its path belongs to the given user.

    This prevents one user from deleting another user's files.
    """

    user_directory = get_user_resume_directory(user_id).resolve()
    target_path = Path(file_path).resolve()

    try:
        target_path.relative_to(user_directory)
    except ValueError:
        raise PermissionError(
            "You cannot delete a file belonging to another user."
        )

    if not target_path.is_file():
        return False

    target_path.unlink()

    return True
