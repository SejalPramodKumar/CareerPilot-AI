
"""
llm_service.py

Purpose:
1. Connect CareerPilot AI to an optional LLM provider.
2. Support OpenAI-compatible chat completion APIs.
3. Keep provider credentials in environment variables.
4. Provide resume and job-related AI responses.

An API-compatible endpoint may be hosted locally or remotely.
The availability and cost depend on the selected provider.
"""

import os
import httpx


def get_llm_configuration():
    """
    Read the LLM configuration from environment variables.

    Required:
    LLM_API_KEY
    LLM_BASE_URL
    LLM_MODEL

    Example providers may offer OpenAI-compatible APIs.
    """

    api_key = os.getenv("LLM_API_KEY")
    base_url = os.getenv("LLM_BASE_URL")
    model = os.getenv("LLM_MODEL")

    if not all([api_key, base_url, model]):
        raise ValueError(
            "LLM is not configured. Set LLM_API_KEY, "
            "LLM_BASE_URL, and LLM_MODEL."
        )

    return {
        "api_key": api_key,
        "base_url": base_url.rstrip("/"),
        "model": model,
    }


def generate_chat_response(
    system_prompt: str,
    user_message: str,
    temperature: float = 0.3,
) -> str:
    """
    Send a chat request to an OpenAI-compatible LLM API.

    The system prompt defines the assistant's behavior.
    The user message contains the current request.
    """

    if not system_prompt or not user_message:
        raise ValueError("Both system prompt and user message are required.")

    if not 0 <= temperature <= 1:
        raise ValueError("Temperature must be between 0 and 1.")

    config = get_llm_configuration()

    endpoint = f"{config['base_url']}/chat/completions"

    headers = {
        "Authorization": f"Bearer {config['api_key']}",
        "Content-Type": "application/json",
    }

    payload = {
        "model": config["model"],
        "messages": [
            {
                "role": "system",
                "content": system_prompt,
            },
            {
                "role": "user",
                "content": user_message,
            },
        ],
        "temperature": temperature,
    }

    try:
        with httpx.Client(timeout=60) as client:
            response = client.post(
                endpoint,
                headers=headers,
                json=payload,
            )

            response.raise_for_status()
            result = response.json()

        choices = result.get("choices", [])

        if not choices:
            raise ValueError("The AI provider returned no response.")

        content = (
            choices[0]
            .get("message", {})
            .get("content", "")
        )

        if not isinstance(content, str) or not content.strip():
            raise ValueError("The AI provider returned an empty response.")

        return content.strip()

    except httpx.TimeoutException as error:
        raise RuntimeError("The AI provider request timed out.") from error

    except httpx.HTTPStatusError as error:
        raise RuntimeError(
            "The AI provider rejected the request. "
            "Check the API configuration and usage limits."
        ) from error

    except httpx.RequestError as error:
        raise RuntimeError(
            "Could not connect to the configured AI provider."
        ) from error


def analyze_resume_with_ai(
    resume_text: str,
    job_description: str,
) -> str:
    """
    Ask the LLM to compare a resume with a job description.

    The prompt explicitly prevents the model from inventing
    qualifications or treating missing evidence as missing ability.
    """

    if not resume_text.strip():
        raise ValueError("Resume text cannot be empty.")

    if not job_description.strip():
        raise ValueError("Job description cannot be empty.")

    system_prompt = """
You are CareerPilot AI, a careful resume and job application assistant.

Compare the supplied resume with the supplied job description.

Return these sections:
1. Overall alignment summary
2. Skills clearly supported by the resume
3. Job requirements not evidenced in the resume
4. Relevant projects or experience
5. Education and eligibility observations
6. Practical resume improvement suggestions

Important rules:
- Never invent skills, qualifications, projects, or work experience.
- A skill missing from the resume is not proof that the candidate lacks it.
- Clearly distinguish evidence from assumptions.
- Ask the candidate to confirm facts before suggesting they be added.
- Do not claim to know the probability of getting shortlisted.
- Do not fabricate numerical selection probabilities.
- Be constructive, specific, and concise.
"""

    user_message = f"""
RESUME:

{resume_text[:18000]}

JOB DESCRIPTION:

{job_description[:12000]}

Please compare the resume with this job description.
"""

    return generate_chat_response(
        system_prompt=system_prompt,
        user_message=user_message,
    )


def answer_resume_question(
    resume_text: str,
    job_description: str,
    question: str,
) -> str:
    """
    Answer a user's question using their selected resume
    and selected job description as context.
    """

    if not question.strip():
        raise ValueError("Question cannot be empty.")

    system_prompt = """
You are CareerPilot AI, a resume and career assistant.

Answer using only the supplied resume and job description
when discussing the candidate's qualifications.

Rules:
- Do not invent candidate information.
- If information is unavailable, say so.
- Explain how existing projects or experience relate to the role.
- Suggest truthful improvements.
- Never add skills or achievements without confirmation.
- Be beginner-friendly and practical.
"""

    user_message = f"""
SELECTED RESUME:

{resume_text[:14000]}

SELECTED JOB DESCRIPTION:

{job_description[:10000]}

USER QUESTION:

{question}
"""

    return generate_chat_response(
        system_prompt=system_prompt,
        user_message=user_message,
    )
