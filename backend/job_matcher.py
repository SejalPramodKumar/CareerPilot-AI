
"""
CareerPilot AI - Job Matching Engine

This file compares job opportunities with a user's preferences.

It considers:
1. Preferred job roles.
2. Preferred domains.
3. Required or preferred skills.
4. Preferred locations.
5. Experience level.
6. Employment type.

Important matching rules:
- Empty preferences do not restrict job discovery.
- Unspecified fields remain unrestricted.
- Matching produces a relevance score, not a hiring probability.
- Jobs are ranked based on the preferences actually provided.
"""

import re


# ============================================================
# 1. TEXT NORMALIZATION
# ============================================================

def normalize_text(value: str) -> str:
    """
    Converts text into a consistent format for comparison.

    Example:
        "Software Engineer" -> "software engineer"

    This makes matching independent of capitalization.
    """

    if not value:
        return ""

    return re.sub(r"\s+", " ", str(value).lower()).strip()


# ============================================================
# 2. KEYWORD MATCHING
# ============================================================

def contains_keyword(text: str, keyword: str) -> bool:
    """
    Checks whether a keyword exists in a larger text.

    Word boundaries help prevent accidental partial matches.
    """

    text = normalize_text(text)
    keyword = normalize_text(keyword)

    if not text or not keyword:
        return False

    # Match complete phrases or words rather than arbitrary substrings.
    pattern = r"(?<!\w)" + re.escape(keyword) + r"(?!\w)"

    return re.search(pattern, text) is not None


def find_matches(text: str, keywords: list[str]) -> list[str]:
    """
    Returns all keywords found inside the supplied text.
    """

    return [
        keyword
        for keyword in keywords
        if contains_keyword(text, keyword)
    ]


# ============================================================
# 3. BUILD JOB SEARCH TEXT
# ============================================================

def build_job_text(job) -> str:
    """
    Combines job information into one searchable text string.

    Supports both dictionaries and SQLAlchemy job objects.
    """

    if isinstance(job, dict):
        values = [
            job.get("title"),
            job.get("company"),
            job.get("location"),
            job.get("description"),
            job.get("salary"),
            job.get("experience"),
            job.get("employment_type"),
            " ".join(job.get("skills") or []),
        ]
    else:
        values = [
            getattr(job, "title", ""),
            getattr(job, "company", ""),
            getattr(job, "location", ""),
            getattr(job, "description", ""),
            getattr(job, "salary", ""),
            getattr(job, "experience", ""),
            getattr(job, "employment_type", ""),
            " ".join(getattr(job, "skills", None) or []),
        ]

    return normalize_text(" ".join(str(value or "") for value in values))


# ============================================================
# 4. JOB MATCHING
# ============================================================

def match_job_to_profile(job, profile) -> dict:
    """
    Compares one job against one user's profile.

    Returns:
        score:
            A relevance score from 0 to 100.

        is_relevant:
            True when the job matches at least one specified
            preference, or when the user has no preferences.

        matched_preferences:
            The preferences found in the job.

        unmatched_preferences:
            The specified preferences not found in the job.

        reasons:
            Human-readable explanations of the matching result.

    The score is an internal relevance indicator.
    It is not a probability of getting selected.
    """

    # --------------------------------------------------------
    # Step 1: Read job information.
    # --------------------------------------------------------

    job_text = build_job_text(job)

    job_title = normalize_text(
        job.get("title", "") if isinstance(job, dict)
        else getattr(job, "title", "")
    )

    job_location = normalize_text(
        job.get("location", "") if isinstance(job, dict)
        else getattr(job, "location", "")
    )

    job_description = normalize_text(
        job.get("description", "") if isinstance(job, dict)
        else getattr(job, "description", "")
    )

    job_experience = normalize_text(
        job.get("experience", "") if isinstance(job, dict)
        else getattr(job, "experience", "")
    )

    job_employment_type = normalize_text(
        job.get("employment_type", "") if isinstance(job, dict)
        else getattr(job, "employment_type", "")
    )

    # --------------------------------------------------------
    # Step 2: Read the user's saved preferences.
    # --------------------------------------------------------

    def get_preference(field):
        if isinstance(profile, dict):
            return profile.get(field) or []

        return getattr(profile, field, None) or []

    preferred_roles = get_preference("preferred_roles")
    preferred_domains = get_preference("preferred_domains")
    preferred_skills = get_preference("skills")
    preferred_locations = get_preference("locations")
    preferred_employment_types = get_preference(
        "preferred_employment_types"
    )

    preferred_experience = normalize_text(
        get_preference("experience_level")
    )

    # --------------------------------------------------------
    # Step 3: Initialize matching information.
    # --------------------------------------------------------

    matched = {
        "roles": [],
        "domains": [],
        "skills": [],
        "locations": [],
        "employment_types": [],
        "experience": [],
    }

    unmatched = {
        "roles": [],
        "domains": [],
        "skills": [],
        "locations": [],
        "employment_types": [],
        "experience": [],
    }

    reasons = []

    # Weights determine how much each preference contributes.
    # Only categories actually specified by the user are scored.

    weights = {
        "roles": 25,
        "domains": 15,
        "skills": 30,
        "locations": 15,
        "employment_types": 10,
        "experience": 5,
    }

    score = 0
    available_weight = 0

    # --------------------------------------------------------
    # Step 4: Match preferred job roles.
    # --------------------------------------------------------

    if preferred_roles:
        available_weight += weights["roles"]

        role_matches = find_matches(job_title, preferred_roles)

        matched["roles"] = role_matches

        unmatched["roles"] = [
            role for role in preferred_roles
            if role not in role_matches
        ]

        if role_matches:
            score += weights["roles"]
            reasons.append(
                "Job title matches your preferred role."
            )

    # --------------------------------------------------------
    # Step 5: Match preferred domains.
    # --------------------------------------------------------

    if preferred_domains:
        available_weight += weights["domains"]

        domain_matches = find_matches(
            job_text,
            preferred_domains,
        )

        matched["domains"] = domain_matches

        unmatched["domains"] = [
            domain for domain in preferred_domains
            if domain not in domain_matches
        ]

        if domain_matches:
            score += weights["domains"]
            reasons.append(
                "Job information matches your preferred domain."
            )

    # --------------------------------------------------------
    # Step 6: Match skills.
    # --------------------------------------------------------

    if preferred_skills:
        available_weight += weights["skills"]

        skill_matches = find_matches(
            job_description + " " + job_title,
            preferred_skills,
        )

        matched["skills"] = skill_matches

        unmatched["skills"] = [
            skill for skill in preferred_skills
            if skill not in skill_matches
        ]

        # Partial matching is useful when users have several skills.
        skill_ratio = len(skill_matches) / len(preferred_skills)

        score += weights["skills"] * skill_ratio

        if skill_matches:
            reasons.append(
                f"{len(skill_matches)} of your preferred skills "
                "appear in the job information."
            )

    # --------------------------------------------------------
    # Step 7: Match locations.
    # --------------------------------------------------------

    if preferred_locations:
        available_weight += weights["locations"]

        location_matches = find_matches(
            job_location,
            preferred_locations,
        )

        matched["locations"] = location_matches

        unmatched["locations"] = [
            location for location in preferred_locations
            if location not in location_matches
        ]

        if location_matches:
            score += weights["locations"]
            reasons.append(
                "Job location matches your preferences."
            )

    # --------------------------------------------------------
    # Step 8: Match employment type.
    # --------------------------------------------------------

    if preferred_employment_types:
        available_weight += weights["employment_types"]

        employment_matches = find_matches(
            job_employment_type,
            preferred_employment_types,
        )

        matched["employment_types"] = employment_matches

        unmatched["employment_types"] = [
            employment_type
            for employment_type in preferred_employment_types
            if employment_type not in employment_matches
        ]

        if employment_matches:
            score += weights["employment_types"]
            reasons.append(
                "Employment type matches your preferences."
            )

    # --------------------------------------------------------
    # Step 9: Match experience level.
    # --------------------------------------------------------

    if preferred_experience and preferred_experience != "fresher":
        available_weight += weights["experience"]

        experience_match = (
            contains_keyword(job_experience, preferred_experience)
            or contains_keyword(
                job_description,
                preferred_experience,
            )
        )

        if experience_match:
            score += weights["experience"]
            matched["experience"].append(preferred_experience)

            reasons.append(
                "Experience information matches your preference."
            )
        else:
            unmatched["experience"].append(preferred_experience)

    # --------------------------------------------------------
    # Step 10: Calculate normalized score.
    # --------------------------------------------------------

    if available_weight == 0:
        # No preferences means all jobs should remain visible.
        final_score = 0
        is_relevant = True

        reasons.append(
            "No job preferences configured. Showing all jobs."
        )

    else:
        # Normalize to 0-100 using only specified preferences.
        final_score = round(
            (score / available_weight) * 100
        )

        is_relevant = final_score > 0

        if not is_relevant:
            reasons.append(
                "No specified preferences matched this job."
            )

    # --------------------------------------------------------
    # Step 11: Return matching results.
    # --------------------------------------------------------

    return {
        "score": final_score,
        "is_relevant": is_relevant,
        "matched_preferences": matched,
        "unmatched_preferences": unmatched,
        "reasons": reasons,
    }


# ============================================================
# 5. MATCH MULTIPLE JOBS
# ============================================================

def rank_jobs(jobs: list, profile) -> list:
    """
    Matches and ranks multiple jobs for one user's profile.

    Jobs with higher relevance scores appear first.

    If no preferences exist, all jobs remain visible.
    """

    results = []

    for job in jobs:
        match_result = match_job_to_profile(job, profile)

        results.append({
            "job": job,
            "match": match_result,
        })

    # Sort by score, highest first.
    results.sort(
        key=lambda item: item["match"]["score"],
        reverse=True,
    )

    return results


# ============================================================
# 6. FILTER RELEVANT JOBS
# ============================================================

def filter_relevant_jobs(jobs: list, profile) -> list:
    """
    Returns jobs matching at least one specified preference.

    If the user has not configured any preferences,
    all collected jobs are returned.
    """

    results = []

    for job in jobs:
        match_result = match_job_to_profile(job, profile)

        if match_result["is_relevant"]:
            results.append(job)

    return results
