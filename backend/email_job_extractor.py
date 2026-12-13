
"""
email_job_extractor.py

Purpose:
1. Extract potential job opportunities from Gmail alerts.
2. Preserve application links from HTML and plain-text emails.
3. Extract basic job details.
4. Prepare structured data for CareerPilot's matching engine.

This is a rule-based first version. Extracted information
may require user review before being treated as verified.
"""

import re
from html import unescape
from urllib.parse import urlparse


JOB_KEYWORDS = [
    "software engineer",
    "software developer",
    "developer",
    "data scientist",
    "data analyst",
    "machine learning engineer",
    "ai engineer",
    "intern",
    "internship",
    "backend engineer",
    "frontend developer",
    "full stack developer",
    "graduate engineer",
    "trainee",
    "technical associate",
]


def extract_urls(text: str) -> list:
    """Extract URLs from both plain text and HTML href attributes."""

    if not text:
        return []

    text = unescape(text)

    # Extract URLs from HTML links before removing HTML tags.
    href_urls = re.findall(
        r"""href\s*=\s*["'](https?://[^"']+)["']""",
        text,
        re.IGNORECASE,
    )

    # Extract ordinary URLs from the text.
    text_urls = re.findall(
        r"""https?://[^\s<>"']+""",
        text,
        re.IGNORECASE,
    )

    cleaned_urls = []

    for url in href_urls + text_urls:
        url = url.rstrip(".,;:!?)\]}")

        parsed = urlparse(url)

        if parsed.scheme in ("http", "https") and parsed.netloc:
            cleaned_urls.append(url)

    return list(dict.fromkeys(cleaned_urls))


def clean_email_text(text: str) -> str:
    """Remove HTML tags and normalize email text."""

    if not text:
        return ""

    text = unescape(text)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text)

    return text.strip()


def find_job_keywords(text: str) -> list:
    """Identify job-related keywords."""

    normalized = text.lower()

    return [
        keyword
        for keyword in JOB_KEYWORDS
        if keyword in normalized
    ]


def extract_company_name(text: str) -> str | None:
    """Try to identify a company name from common phrases."""

    patterns = [
        r"careers?\s+at\s+([A-Z][A-Za-z0-9& .-]{1,50})",
        r"([A-Z][A-Za-z0-9& .-]{1,50})\s+is\s+hiring",
        r"job\s+opportunit(?:y|ies)\s+at\s+([A-Z][A-Za-z0-9& .-]{1,50})",
    ]

    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)

        if match:
            company = match.group(1).strip(" .,-")

            if company:
                return company[:100]

    return None


def extract_job_title(subject: str, body: str) -> str | None:
    """Identify a possible job title, preferring known keywords."""

    combined_text = f"{subject} {body}".lower()

    for keyword in JOB_KEYWORDS:
        if keyword in combined_text:
            return keyword.title()

    return None


def extract_location(text: str) -> str | None:
    """Extract a location from common labels."""

    patterns = [
        r"location\s*[:\-]\s*([^|;\n]{2,70})",
        r"based\s+in\s+([^|;\n]{2,70})",
        r"job\s+location\s*[:\-]\s*([^|;\n]{2,70})",
    ]

    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)

        if match:
            return match.group(1).strip()[:100]

    return None


def extract_job_from_email(email: dict) -> list:
    """
    Convert one Gmail email into potential job records.

    One email may contain multiple application links.
    """

    subject = email.get("subject", "")

    # Keep the original body for URL extraction.
    raw_body = email.get("body", "") or email.get("snippet", "")

    urls = extract_urls(raw_body)
    body = clean_email_text(raw_body)

    combined_text = f"{subject} {body}"
    keywords = find_job_keywords(combined_text)

    if not keywords:
        return []

    job_title = extract_job_title(subject, body)
    company = extract_company_name(combined_text)
    location = extract_location(body)

    application_urls = [
        url for url in urls
        if any(
            word in url.lower()
            for word in ["apply", "job", "career", "vacancy", "opening"]
        )
    ]

    if not application_urls and urls:
        application_urls = urls[:1]

    if not application_urls:
        application_urls = [None]

    extracted_jobs = []

    for application_url in application_urls:
        extracted_jobs.append({
            "title": job_title or "Job opportunity - review required",
            "company": company,
            "location": location,
            "description": body,
            "application_url": application_url,
            "source_type": "gmail",
            "source_email_id": email.get("gmail_message_id"),
            "source_sender": email.get("sender"),
            "skills": [],
            "extraction_keywords": keywords,
            "requires_review": (
                job_title is None or application_url is None
            ),
        })

    return extracted_jobs


def extract_jobs_from_emails(emails: list) -> list:
    """Process multiple Gmail alert emails safely."""

    all_jobs = []

    for email in emails:
        try:
            all_jobs.extend(extract_job_from_email(email))
        except Exception:
            # A malformed email must not stop the entire sync.
            continue

    return all_jobs
