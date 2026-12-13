
"""
gmail_service.py

Purpose:
1. Generate Google OAuth authorization URLs.
2. Exchange authorization codes for credentials.
3. Encrypt Gmail credentials before database storage.
4. Fetch job-alert emails from each user's Gmail account.
5. Support both plain-text and HTML email content.

Each user's Gmail credentials must remain private.
"""

import os
import json
import base64

from email.utils import parsedate_to_datetime

from google_auth_oauthlib.flow import Flow
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from security import encrypt_data, decrypt_data


# Read-only Gmail permission.
GMAIL_SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly"
]


def get_google_client_config():
    """Load Google OAuth settings from environment variables."""

    client_id = os.getenv("GOOGLE_CLIENT_ID")
    client_secret = os.getenv("GOOGLE_CLIENT_SECRET")
    redirect_uri = os.getenv("GOOGLE_REDIRECT_URI")

    if not all([client_id, client_secret, redirect_uri]):
        raise ValueError(
            "Google OAuth is not configured. Set "
            "GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, "
            "and GOOGLE_REDIRECT_URI."
        )

    return {
        "web": {
            "client_id": client_id,
            "client_secret": client_secret,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "redirect_uris": [redirect_uri],
        }
    }


def create_oauth_flow(state=None):
    """Create a Google OAuth flow for the configured application."""

    flow = Flow.from_client_config(
        get_google_client_config(),
        scopes=GMAIL_SCOPES,
        state=state,
    )

    flow.redirect_uri = os.getenv("GOOGLE_REDIRECT_URI")

    return flow


def generate_gmail_authorization_url(state: str):
    """Generate the Google consent-screen URL."""

    if not state:
        raise ValueError("OAuth state is required.")

    flow = create_oauth_flow(state=state)

    authorization_url, returned_state = flow.authorization_url(
        access_type="offline",
        include_granted_scopes="true",
        prompt="consent",
    )

    return {
        "authorization_url": authorization_url,
        "state": returned_state,
    }


def exchange_authorization_code(code: str, state: str):
    """Exchange Google's authorization code for credentials."""

    if not code or not state:
        raise ValueError(
            "Authorization code and state are required."
        )

    flow = create_oauth_flow(state=state)
    flow.fetch_token(code=code)

    credentials = flow.credentials

    if not credentials.refresh_token:
        raise ValueError(
            "Google did not provide a refresh token. "
            "Please reconnect Gmail and grant access."
        )

    return credentials


def serialize_and_encrypt_credentials(credentials) -> str:
    """Encrypt OAuth credentials before database storage."""

    credentials_json = credentials.to_json()

    return encrypt_data(credentials_json)


def decrypt_stored_credentials(encrypted_credentials: str):
    """Decrypt stored Gmail credentials."""

    if not encrypted_credentials:
        raise ValueError("No Gmail credentials are stored.")

    credentials_json = decrypt_data(encrypted_credentials)
    credential_data = json.loads(credentials_json)

    return Credentials.from_authorized_user_info(
        credential_data,
        GMAIL_SCOPES,
    )


def build_gmail_service(encrypted_credentials: str):
    """Create Gmail API access using one user's credentials."""

    credentials = decrypt_stored_credentials(
        encrypted_credentials
    )

    return build(
        "gmail",
        "v1",
        credentials=credentials,
        cache_discovery=False,
    )


def decode_base64_data(data: str) -> str:
    """Decode Gmail's URL-safe Base64 email content."""

    try:
        decoded = base64.urlsafe_b64decode(
            data + "=" * (-len(data) % 4)
        )

        return decoded.decode(
            "utf-8",
            errors="replace",
        )

    except Exception:
        return ""


def decode_email_body(payload: dict) -> str:
    """
    Extract email content from nested MIME structures.

    Prefer plain text when available.
    Otherwise preserve HTML so the email extractor
    can identify links and job information.
    """

    plain_parts = []
    html_parts = []

    def walk_parts(part):
        mime_type = part.get("mimeType", "")
        body = part.get("body", {})
        data = body.get("data")

        if data:
            decoded = decode_base64_data(data)

            if mime_type == "text/plain":
                plain_parts.append(decoded)

            elif mime_type == "text/html":
                html_parts.append(decoded)

        for child in part.get("parts", []):
            walk_parts(child)

    walk_parts(payload)

    if plain_parts:
        return "\n".join(plain_parts).strip()

    if html_parts:
        return "\n".join(html_parts).strip()

    return ""


def get_header(headers: list, header_name: str) -> str:
    """Find an email header such as Subject, From, or Date."""

    for header in headers:
        if header.get("name", "").lower() == header_name.lower():
            return header.get("value", "")

    return ""


def fetch_job_alert_emails(
    encrypted_credentials: str,
    max_results: int = 20,
):
    """
    Fetch recent emails that may contain job alerts.

    Returns structured email dictionaries for the
    email_job_extractor module.

    This function fetches emails; it does not itself
    create database job records.
    """

    if not 1 <= max_results <= 100:
        raise ValueError(
            "max_results must be between 1 and 100."
        )

    gmail = build_gmail_service(encrypted_credentials)

    query = (
        "newer_than:90d "
        "{job jobs hiring vacancy vacancies "
        "recruitment opportunity careers}"
    )

    try:
        response = (
            gmail.users()
            .messages()
            .list(
                userId="me",
                q=query,
                maxResults=max_results,
            )
            .execute()
        )

        messages = response.get("messages", [])
        job_alerts = []

        for message in messages:
            message_id = message.get("id")

            if not message_id:
                continue

            try:
                details = (
                    gmail.users()
                    .messages()
                    .get(
                        userId="me",
                        id=message_id,
                        format="full",
                    )
                    .execute()
                )

                payload = details.get("payload", {})
                headers = payload.get("headers", [])

                subject = get_header(headers, "Subject")
                sender = get_header(headers, "From")
                date_header = get_header(headers, "Date")

                try:
                    received_at = (
                        parsedate_to_datetime(
                            date_header
                        ).isoformat()
                        if date_header
                        else None
                    )
                except (TypeError, ValueError, OverflowError):
                    received_at = None

                body = decode_email_body(payload)

                job_alerts.append({
                    "gmail_message_id": message_id,
                    "subject": subject,
                    "sender": sender,
                    "received_at": received_at,
                    "body": body,
                    "snippet": details.get("snippet", ""),
                })

            except HttpError:
                # One inaccessible message should not stop
                # the processing of other emails.
                continue

        return job_alerts

    except HttpError as error:
        raise RuntimeError(
            "Could not retrieve Gmail messages. "
            "Check the user's Gmail authorization."
        ) from error
