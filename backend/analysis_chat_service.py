
"""
analysis_chat_service.py

Purpose:
1. Create conversations linked to saved resume analyses.
2. Save user questions and AI responses.
3. Use the selected resume and job-analysis snapshot as AI context.
4. Preserve conversation history.
5. Enforce user ownership for every operation.

Database relationship:

User
  |
ResumeAnalysis
  |
AnalysisConversation
  |
AnalysisMessage

Each ResumeAnalysis can have one conversation.
"""

from models import (
    ResumeAnalysis,
    AnalysisConversation,
    AnalysisMessage,
)

from llm_service import answer_resume_question


def get_owned_analysis(db, user_id: int, analysis_id: int):
    """
    Retrieve a resume analysis only if it belongs to this user.
    """

    return (
        db.query(ResumeAnalysis)
        .filter(
            ResumeAnalysis.id == analysis_id,
            ResumeAnalysis.user_id == user_id,
        )
        .first()
    )


def get_owned_conversation(
    db,
    user_id: int,
    conversation_id: int,
):
    """
    Retrieve a conversation only if it belongs to this user.
    """

    return (
        db.query(AnalysisConversation)
        .filter(
            AnalysisConversation.id == conversation_id,
            AnalysisConversation.user_id == user_id,
        )
        .first()
    )


def create_analysis_conversation(
    db,
    user_id: int,
    analysis_id: int,
):
    """
    Create a conversation for an existing resume analysis.

    Each analysis can have only one conversation.
    If a conversation already exists, return that conversation.
    """

    # Step 1: Check that the analysis belongs to this user.
    analysis = get_owned_analysis(
        db,
        user_id=user_id,
        analysis_id=analysis_id,
    )

    if not analysis:
        raise LookupError("Resume analysis was not found.")

    # Step 2: Check whether a conversation already exists.
    existing_conversation = (
        db.query(AnalysisConversation)
        .filter(
            AnalysisConversation.analysis_id == analysis.id,
            AnalysisConversation.user_id == user_id,
        )
        .first()
    )

    if existing_conversation:
        return existing_conversation

    # Step 3: Create a conversation linked to the analysis.
    conversation = AnalysisConversation(
        user_id=user_id,
        analysis_id=analysis.id,
    )

    try:
        db.add(conversation)
        db.commit()
        db.refresh(conversation)

        return conversation

    except Exception:
        db.rollback()

        # Another request may have created the conversation
        # at the same time. Check before reporting an error.
        existing_conversation = (
            db.query(AnalysisConversation)
            .filter(
                AnalysisConversation.analysis_id == analysis.id,
                AnalysisConversation.user_id == user_id,
            )
            .first()
        )

        if existing_conversation:
            return existing_conversation

        raise


def save_analysis_message(
    db,
    conversation_id: int,
    role: str,
    content: str,
):
    """
    Save an individual user or assistant message.
    """

    if role not in ("user", "assistant"):
        raise ValueError("Invalid conversation message role.")

    if not content or not content.strip():
        raise ValueError("Message content cannot be empty.")

    message = AnalysisMessage(
        conversation_id=conversation_id,
        role=role,
        content=content.strip(),
    )

    db.add(message)
    db.commit()
    db.refresh(message)

    return message


def send_analysis_chat_message(
    db,
    user_id: int,
    conversation_id: int,
    question: str,
):
    """
    Process a question using the resume analysis as context.

    The resume and job information come from the saved analysis.
    Users cannot substitute another user's analysis.
    """

    # Step 1: Validate the question.
    if not question or not question.strip():
        raise ValueError("Please enter a question.")

    question = question.strip()

    # Step 2: Verify conversation ownership.
    conversation = get_owned_conversation(
        db,
        user_id=user_id,
        conversation_id=conversation_id,
    )

    if not conversation:
        raise LookupError("Conversation not found.")

    # Step 3: Retrieve the associated analysis.
    analysis = get_owned_analysis(
        db,
        user_id=user_id,
        analysis_id=conversation.analysis_id,
    )

    if not analysis:
        raise LookupError("Associated resume analysis was not found.")

    # Step 4: Retrieve the selected resume.
    resume = analysis.resume

    if not resume or resume.user_id != user_id:
        raise LookupError("Associated resume was not found.")

    # Use the exact resume version selected for the analysis.
    if analysis.resume_version:
        resume_text = analysis.resume_version.extracted_text
    else:
        resume_text = resume.extracted_text

    if not resume_text:
        raise ValueError("The selected resume has no readable text.")

    # Step 5: Use the job description snapshot saved during analysis.
    job_description = analysis.job_description

    if not job_description:
        raise ValueError(
            "The saved analysis does not contain a job description."
        )

    # Step 6: Save the user's question.
    user_message = save_analysis_message(
        db=db,
        conversation_id=conversation.id,
        role="user",
        content=question,
    )

    # Step 7: Ask the configured AI provider.
    try:
        answer = answer_resume_question(
            resume_text=resume_text,
            job_description=job_description,
            question=question,
        )

        if not answer or not answer.strip():
            raise RuntimeError("The AI provider returned an empty response.")

    except Exception:
        # The user's question remains in the history.
        # No fabricated assistant response is saved.
        raise

    # Step 8: Save the assistant's response.
    assistant_message = save_analysis_message(
        db=db,
        conversation_id=conversation.id,
        role="assistant",
        content=answer,
    )

    return {
        "conversation_id": conversation.id,
        "analysis_id": analysis.id,
        "user_message": user_message,
        "assistant_message": assistant_message,
    }


def get_conversation_history(
    db,
    user_id: int,
    conversation_id: int,
):
    """
    Return messages from a conversation owned by this user.
    """

    conversation = get_owned_conversation(
        db,
        user_id=user_id,
        conversation_id=conversation_id,
    )

    if not conversation:
        raise LookupError("Conversation not found.")

    return (
        db.query(AnalysisMessage)
        .filter(
            AnalysisMessage.conversation_id == conversation.id
        )
        .order_by(AnalysisMessage.created_at.asc())
        .all()
    )


def get_user_conversations(db, user_id: int):
    """
    List only the authenticated user's conversations.
    """

    return (
        db.query(AnalysisConversation)
        .filter(
            AnalysisConversation.user_id == user_id
        )
        .order_by(AnalysisConversation.created_at.desc())
        .all()
    )
