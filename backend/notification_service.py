
"""
notification_service.py

Purpose:
1. Create dashboard notifications.
2. Send job-alert emails.
3. Track dashboard and email delivery separately.
4. Prevent duplicate notification records.
5. Allow failed email notifications to be retried.
6. Verify user ownership before sending notifications.

Uses the Notification model:
- user_id
- discovered_job_id
- channel
- status
- sent_at
"""

import os
import smtplib

from datetime import datetime, timezone
from email.message import EmailMessage

from sqlalchemy.exc import IntegrityError

from models import Notification, DiscoveredJob


def get_existing_notification(
    db,
    user_id: int,
    discovered_job_id: int,
    channel: str,
):
    """
    Find an existing notification for the same user,
    discovered job and delivery channel.
    """

    return (
        db.query(Notification)
        .filter(
            Notification.user_id == user_id,
            Notification.discovered_job_id == discovered_job_id,
            Notification.channel == channel,
        )
        .first()
    )


def create_or_update_notification(
    db,
    user_id: int,
    discovered_job_id: int,
    channel: str,
    status: str,
):
    """
    Create a notification if one does not exist.

    Update the existing record if it already exists.
    This respects the database unique constraint.
    """

    notification = get_existing_notification(
        db,
        user_id,
        discovered_job_id,
        channel,
    )

    current_time = datetime.now(timezone.utc)

    if notification:
        notification.status = status

        if status == "sent":
            notification.sent_at = current_time

        db.commit()
        db.refresh(notification)

        return notification

    notification = Notification(
        user_id=user_id,
        discovered_job_id=discovered_job_id,
        channel=channel,
        status=status,
        sent_at=current_time if status == "sent" else None,
    )

    try:
        db.add(notification)
        db.commit()
        db.refresh(notification)

        return notification

    except IntegrityError:
        # Another request may have created the same notification.
        db.rollback()

        notification = get_existing_notification(
            db,
            user_id,
            discovered_job_id,
            channel,
        )

        if not notification:
            raise

        notification.status = status

        if status == "sent":
            notification.sent_at = current_time

        db.commit()
        db.refresh(notification)

        return notification


def create_notification(
    db,
    user_id: int,
    discovered_job_id: int,
    channel: str,
    status: str,
):
    """
    Create or update a notification record.

    Supported channels:
    - dashboard
    - email

    Supported statuses:
    - pending
    - sent
    - failed
    - read
    """

    if channel not in ("dashboard", "email"):
        raise ValueError("Invalid notification channel.")

    if status not in ("pending", "sent", "failed", "read"):
        raise ValueError("Invalid notification status.")

    return create_or_update_notification(
        db=db,
        user_id=user_id,
        discovered_job_id=discovered_job_id,
        channel=channel,
        status=status,
    )


def send_email_notification(
    recipient_email: str,
    subject: str,
    message: str,
):
    """
    Send an email using the configured SMTP server.

    SMTP credentials must be stored in environment variables.
    Never hardcode email passwords in this file.
    """

    smtp_host = os.getenv("SMTP_HOST")
    smtp_port = int(os.getenv("SMTP_PORT", "587"))
    smtp_username = os.getenv("SMTP_USERNAME")
    smtp_password = os.getenv("SMTP_PASSWORD")
    sender_email = os.getenv("SMTP_FROM_EMAIL", smtp_username)

    if not all([
        smtp_host,
        smtp_username,
        smtp_password,
        sender_email,
        recipient_email,
    ]):
        raise ValueError(
            "Email notification settings are incomplete."
        )

    email = EmailMessage()

    email["Subject"] = subject
    email["From"] = sender_email
    email["To"] = recipient_email

    email.set_content(message)

    try:
        with smtplib.SMTP(
            smtp_host,
            smtp_port,
            timeout=20,
        ) as server:

            server.starttls()
            server.login(
                smtp_username,
                smtp_password,
            )

            server.send_message(email)

        return True

    except Exception as error:
        raise RuntimeError(
            "Email delivery failed."
        ) from error


def notify_user(
    db,
    user,
    discovered_job,
    send_email: bool = True,
):
    """
    Notify a user about a newly discovered job.

    Dashboard and email notifications are independent.

    Existing successful notifications are not sent again.
    Failed email notifications can be retried.
    """

    # Step 1: Verify that the discovered job belongs to the user.
    if discovered_job.user_id != user.id:
        raise PermissionError(
            "You cannot send notifications for another user's job."
        )

    results = {
        "dashboard": False,
        "email": False,
        "email_error": None,
    }

    # Step 2: Handle dashboard notification.
    dashboard_notification = get_existing_notification(
        db=db,
        user_id=user.id,
        discovered_job_id=discovered_job.id,
        channel="dashboard",
    )

    if dashboard_notification:
        results["dashboard"] = (
            dashboard_notification.status in ("sent", "read")
        )

    else:
        create_notification(
            db=db,
            user_id=user.id,
            discovered_job_id=discovered_job.id,
            channel="dashboard",
            status="sent",
        )

        results["dashboard"] = True

    # Step 3: Send email only when requested.
    if not send_email:
        return results

    # Step 4: Check whether an email was already delivered.
    email_notification = get_existing_notification(
        db=db,
        user_id=user.id,
        discovered_job_id=discovered_job.id,
        channel="email",
    )

    if email_notification and email_notification.status == "sent":
        results["email"] = True
        return results

    # Step 5: Prepare the email content.
    subject = (
        f"New CareerPilot job: {discovered_job.title}"
    )

    message = (
        "A new job opportunity has been discovered for you.\n\n"
        f"Role: {discovered_job.title}\n"
        f"Company: {discovered_job.company or 'Not specified'}\n"
        f"Location: {discovered_job.location or 'Not specified'}\n"
        f"Salary: {discovered_job.salary or 'Not specified'}\n\n"
        f"Apply here: "
        f"{discovered_job.application_url or 'Open CareerPilot AI'}\n"
    )

    # Step 6: Attempt email delivery.
    try:
        send_email_notification(
            recipient_email=user.email,
            subject=subject,
            message=message,
        )

        # Save successful delivery.
        create_notification(
            db=db,
            user_id=user.id,
            discovered_job_id=discovered_job.id,
            channel="email",
            status="sent",
        )

        results["email"] = True

    except Exception as error:

        # Save failure so it can be retried later.
        try:
            create_notification(
                db=db,
                user_id=user.id,
                discovered_job_id=discovered_job.id,
                channel="email",
                status="failed",
            )
        except Exception:
            db.rollback()

        results["email"] = False
        results["email_error"] = str(error)

    return results
