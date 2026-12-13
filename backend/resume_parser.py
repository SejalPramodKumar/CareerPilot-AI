
"""
resume_parser.py

Purpose:
1. Validate uploaded resume files.
2. Extract text from PDF and DOCX files.
3. Clean extracted text before storing or analyzing it.

This module does not modify the original resume file.
"""

from pathlib import Path
from io import BytesIO
import re

from pypdf import PdfReader
from docx import Document


# Supported resume formats
ALLOWED_EXTENSIONS = {".pdf", ".docx"}

# Prevent excessively large uploads
MAX_FILE_SIZE = 5 * 1024 * 1024  # 5 MB


def validate_resume_file(filename: str, file_content: bytes):
    """
    Check whether the uploaded resume has a supported format
    and is within the allowed file-size limit.
    """

    extension = Path(filename).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise ValueError("Only PDF and DOCX resume files are supported.")

    if not file_content:
        raise ValueError("The uploaded file is empty.")

    if len(file_content) > MAX_FILE_SIZE:
        raise ValueError("Resume size cannot exceed 5 MB.")

    return extension


def clean_extracted_text(text: str) -> str:
    """
    Remove unnecessary whitespace and normalize extracted text.
    """

    if not text:
        return ""

    # Replace unusual whitespace characters
    text = text.replace("\xa0", " ")

    # Remove repeated spaces
    text = re.sub(r"[ \t]+", " ", text)

    # Remove excessive blank lines
    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()


def extract_text_from_pdf(file_content: bytes) -> str:
    """
    Extract text from all pages of a PDF resume.
    """

    try:
        pdf_file = BytesIO(file_content)
        reader = PdfReader(pdf_file)

        if reader.is_encrypted:
            raise ValueError("Password-protected PDFs are not supported.")

        extracted_pages = []

        for page in reader.pages:
            page_text = page.extract_text() or ""
            extracted_pages.append(page_text)

        return clean_extracted_text("\n".join(extracted_pages))

    except ValueError:
        raise

    except Exception as error:
        raise ValueError("Could not read the PDF resume.") from error


def extract_text_from_docx(file_content: bytes) -> str:
    """
    Extract text from paragraphs and tables in a DOCX resume.
    """

    try:
        document = Document(BytesIO(file_content))

        extracted_parts = []

        # Extract normal paragraphs
        for paragraph in document.paragraphs:
            if paragraph.text.strip():
                extracted_parts.append(paragraph.text)

        # Extract text from tables
        for table in document.tables:
            for row in table.rows:
                row_text = [
                    cell.text.strip()
                    for cell in row.cells
                    if cell.text.strip()
                ]

                if row_text:
                    extracted_parts.append(" | ".join(row_text))

        return clean_extracted_text("\n".join(extracted_parts))

    except Exception as error:
        raise ValueError("Could not read the DOCX resume.") from error


def extract_resume_text(filename: str, file_content: bytes) -> str:
    """
    Main function used by the backend when a user uploads a resume.

    It validates the file, identifies its format, and extracts text.
    """

    extension = validate_resume_file(filename, file_content)

    if extension == ".pdf":
        extracted_text = extract_text_from_pdf(file_content)

    elif extension == ".docx":
        extracted_text = extract_text_from_docx(file_content)

    else:
        raise ValueError("Unsupported resume format.")

    if not extracted_text:
        raise ValueError(
            "No readable text was found. The resume may be scanned "
            "or image-based. Please upload a text-based PDF or DOCX."
        )

    return extracted_text
