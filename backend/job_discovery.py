
"""
CareerPilot AI - Job Discovery Service

This file collects job information from supported public sources.

Supported initial sources:
1. Public job pages containing JobPosting JSON-LD data.
2. Public RSS or Atom feeds.
3. Public HTML pages with basic job information.

Important limitations:
- This is not unrestricted scraping of LinkedIn, Naukri or other platforms.
- Login-protected pages and private APIs are not accessed.
- Some websites block automated requests.
- Use official feeds, authorized APIs or email alerts where available.

The service extracts job details and returns normalized dictionaries.
The API layer will save these records to the database.
"""

import json
import re
import hashlib
import ipaddress
import socket
import xml.etree.ElementTree as ET

from urllib.parse import urlparse, urljoin

import httpx

from bs4 import BeautifulSoup


# ============================================================
# 1. CONFIGURATION
# ============================================================

REQUEST_TIMEOUT = 20

USER_AGENT = (
    "CareerPilotAI/1.0 "
    "(Job discovery; public pages and feeds)"
)

MAX_RESPONSE_SIZE = 5 * 1024 * 1024  # 5 MB


# ============================================================
# 2. URL VALIDATION
# ============================================================

def validate_public_url(url: str) -> str:
    """
    Validates a source URL before making an HTTP request.

    Only HTTP and HTTPS URLs are accepted.
    Localhost, private IP addresses and internal network
    destinations are blocked to reduce SSRF risks.
    """

    if not url or len(url) > 2048:
        raise ValueError("Invalid URL.")

    parsed = urlparse(url)

    if parsed.scheme not in ("http", "https"):
        raise ValueError("Only HTTP and HTTPS URLs are supported.")

    if not parsed.hostname:
        raise ValueError("URL must contain a hostname.")

    if parsed.username or parsed.password:
        raise ValueError("URLs containing credentials are not allowed.")

    hostname = parsed.hostname.lower()

    if hostname == "localhost" or hostname.endswith(".localhost"):
        raise ValueError("Localhost URLs are not allowed.")

    try:
        # If the hostname is already an IP address, validate it.
        addresses = [ipaddress.ip_address(hostname)]
    except ValueError:
        try:
            # Resolve the hostname to check whether it points
            # to a private or reserved network address.
            resolved = socket.getaddrinfo(
                hostname,
                parsed.port or (443 if parsed.scheme == "https" else 80),
                type=socket.SOCK_STREAM,
            )

            addresses = [
                ipaddress.ip_address(item[4][0])
                for item in resolved
            ]

        except socket.gaierror:
            raise ValueError("Unable to resolve the source website.")

    for address in addresses:
        if (
            address.is_private
            or address.is_loopback
            or address.is_link_local
            or address.is_reserved
            or address.is_multicast
            or address.is_unspecified
        ):
            raise ValueError(
                "Private or internal network addresses are not allowed."
            )

    return url


# ============================================================
# 3. FETCH PUBLIC WEBSITE CONTENT
# ============================================================

def fetch_page(url: str) -> str:
    """
    Downloads the HTML or XML content of a public website.

    Returns the response text.

    A size limit prevents unexpectedly large downloads.
    """

    validate_public_url(url)

    headers = {
        "User-Agent": USER_AGENT,
        "Accept": (
            "text/html,application/xhtml+xml,"
            "application/rss+xml,application/atom+xml,"
            "application/xml;q=0.9,*/*;q=0.8"
        ),
    }

    with httpx.Client(
        timeout=REQUEST_TIMEOUT,
        follow_redirects=False,
        headers=headers,
    ) as client:

        current_url = url

        # Revalidate every redirect destination.
        for _ in range(4):
            validate_public_url(current_url)

            with client.stream("GET", current_url) as response:

                if response.status_code in (301, 302, 303, 307, 308):
                    location = response.headers.get("location")

                    if not location:
                        raise ValueError("Invalid redirect response.")

                    current_url = urljoin(current_url, location)
                    continue

                response.raise_for_status()

                content_length = response.headers.get("content-length")

                if content_length:
                    if int(content_length) > MAX_RESPONSE_SIZE:
                        raise ValueError("Source page is too large.")

                content = bytearray()

                for chunk in response.iter_bytes():
                    content.extend(chunk)

                    if len(content) > MAX_RESPONSE_SIZE:
                        raise ValueError("Source page is too large.")

                return bytes(content).decode(
                    response.encoding or "utf-8",
                    errors="replace",
                )

        raise ValueError("Too many redirects.")


# ============================================================
# 4. CLEAN TEXT
# ============================================================

def clean_text(value) -> str:
    """
    Removes HTML tags, extra spaces and unwanted formatting
    from extracted job information.
    """

    if value is None:
        return ""

    if isinstance(value, list):
        value = " ".join(str(item) for item in value)

    if isinstance(value, dict):
        value = value.get("name", "")

    text = BeautifulSoup(str(value), "html.parser").get_text(" ")

    return re.sub(r"\s+", " ", text).strip()


# ============================================================
# 5. NORMALIZE JOB INFORMATION
# ============================================================


def normalize_job(job: dict, source_url: str) -> dict:
    """
    Converts JSON-LD and job-board API data into one standard format.
    """

    title = clean_text(job.get("title") or job.get("name"))

    # Company: JSON-LD or Arbeitnow
    company_data = (
        job.get("hiringOrganization")
        or job.get("company_name")
        or job.get("company")
        or ""
    )

    if isinstance(company_data, dict):
        company = clean_text(company_data.get("name"))
    else:
        company = clean_text(company_data)

    # Location: JSON-LD or Arbeitnow
    location_data = job.get("jobLocation") or job.get("location") or ""

    if isinstance(location_data, list):
        location_data = location_data[0] if location_data else ""

    if isinstance(location_data, dict):
        address = location_data.get("address", location_data)

        if isinstance(address, dict):
            location = ", ".join(filter(None, [
                clean_text(address.get("addressLocality")),
                clean_text(address.get("addressRegion")),
                clean_text(address.get("addressCountry")),
            ]))
        else:
            location = clean_text(address)
    else:
        location = clean_text(location_data)

    # Description
    description = clean_text(job.get("description"))

    # Application URL
    application_url = (
        job.get("url")
        or job.get("applicationUrl")
        or job.get("application_url")
        or source_url
    )
    application_url = urljoin(source_url, str(application_url))

    # Employment type
    employment_type = (
        job.get("employmentType")
        or job.get("job_types")
        or ""
    )

    if isinstance(employment_type, list):
        employment_type = ", ".join(
            clean_text(item) for item in employment_type
        )

    # Salary
    salary_data = job.get("baseSalary", {})
    salary = clean_text(job.get("salary"))

    if isinstance(salary_data, dict):
        salary_value = salary_data.get("value", {})

        if isinstance(salary_value, dict):
            minimum = salary_value.get("minValue")
            maximum = salary_value.get("maxValue")
            currency = salary_data.get("currency", "")

            if minimum is not None or maximum is not None:
                salary = f"{minimum or '?'} - {maximum or '?'} {currency}"
        elif salary_value:
            salary = clean_text(salary_value)

    elif salary_data:
        salary = clean_text(salary_data)

    # Experience
    experience = clean_text(
        job.get("experienceRequirements")
        or job.get("experience")
    )

    # Skills/tags
    skills = job.get("tags") or job.get("skills") or []
    if not isinstance(skills, list):
        skills = [skills]
    skills = [clean_text(skill) for skill in skills if clean_text(skill)]

    return {
        "title": title,
        "company": company,
        "location": location,
        "description": description,
        "application_url": application_url,
        "salary": salary,
        "experience": experience,
        "employment_type": clean_text(employment_type),
        "skills": skills,
        "source_name": urlparse(source_url).hostname,
        "dedupe_key": generate_dedupe_key(
            title,
            company,
            application_url,
        ),
    }

# ============================================================
# 6. GENERATE DUPLICATE-PREVENTION KEY
# ============================================================

def generate_dedupe_key(
    title: str,
    company: str,
    application_url: str,
) -> str:
    """
    Generates a stable hash for a job.

    The database uses this key to prevent duplicate records
    for the same user.
    """

    raw_value = "|".join(
        [
            clean_text(title).lower(),
            clean_text(company).lower(),
            clean_text(application_url).lower(),
        ]
    )

    return hashlib.sha256(
        raw_value.encode("utf-8")
    ).hexdigest()


# ============================================================
# 7. EXTRACT JSON-LD JOB POSTINGS
# ============================================================

def extract_jsonld_jobs(soup: BeautifulSoup, source_url: str) -> list:
    """
    Extracts jobs from structured JobPosting JSON-LD data.

    Many career websites publish structured job information
    that search engines can understand.

    This is generally more reliable than extracting random HTML.
    """

    jobs = []

    for script in soup.find_all(
        "script",
        type="application/ld+json",
    ):

        try:
            data = json.loads(script.string or script.get_text())

        except (json.JSONDecodeError, TypeError):
            continue

        objects = []

        if isinstance(data, list):
            objects.extend(data)

        elif isinstance(data, dict):
            objects.append(data)

            graph = data.get("@graph", [])

            if isinstance(graph, list):
                objects.extend(graph)

        for item in objects:

            if not isinstance(item, dict):
                continue

            item_type = item.get("@type", [])

            if isinstance(item_type, str):
                item_type = [item_type]

            if "JobPosting" not in item_type:
                continue

            normalized = normalize_job(item, source_url)

            if normalized["title"]:
                jobs.append(normalized)

    return jobs


# ============================================================
# 8. EXTRACT BASIC HTML JOB INFORMATION
# ============================================================

def extract_basic_job(soup: BeautifulSoup, source_url: str) -> list:
    """
    Provides a fallback for public job pages without JSON-LD.

    This only extracts a basic page-level opportunity.
    It does not claim to discover every job listed on a website.
    """

    title = ""

    if soup.title:
        title = clean_text(soup.title.get_text())

    if not title:
        heading = soup.find("h1")

        if heading:
            title = clean_text(heading.get_text())

    if not title:
        return []

    description = ""

    meta_description = soup.find(
        "meta",
        attrs={"name": "description"},
    )

    if meta_description:
        description = clean_text(
            meta_description.get("content")
        )

    if not description:
        main_content = soup.find("main") or soup.body

        if main_content:
            description = clean_text(
                main_content.get_text(" ", strip=True)
            )[:5000]

    job = {
        "title": title,
        "company": "",
        "location": "",
        "description": description,
        "application_url": source_url,
        "employment_type": "",
        "experience": "",
        "salary": "",
    }

    return [normalize_job(job, source_url)]


# ============================================================
# 9. EXTRACT JOBS FROM PUBLIC HTML
# ============================================================

def extract_jobs_from_html(html: str, source_url: str) -> list:
    """
    Extracts job information from HTML.

    First tries structured JobPosting data.
    If unavailable, tries basic page information.
    """

    soup = BeautifulSoup(html, "html.parser")

    jobs = extract_jsonld_jobs(soup, source_url)

    if jobs:
        return jobs

    return extract_basic_job(soup, source_url)


# ============================================================
# 10. EXTRACT JOBS FROM RSS OR ATOM FEEDS
# ============================================================


def extract_jobs_from_feed(xml_content: str, source_url: str) -> list:
    """
    Reads RSS and Atom feed entries safely.
    """

    jobs = []

    try:
        root = ET.fromstring(xml_content)
    except ET.ParseError:
        raise ValueError("The source is not a valid XML feed.")

    entries = root.findall(".//item")

    if not entries:
        entries = root.findall(".//{*}entry")

    for entry in entries:
        title_element = entry.find("title")

        description_element = entry.find("description")
        if description_element is None:
            description_element = entry.find("{*}summary")
        if description_element is None:
            description_element = entry.find("{*}content")

        link_element = entry.find("link")

        title = (
            title_element.text.strip()
            if title_element is not None and title_element.text
            else ""
        )

        description = (
            "".join(description_element.itertext()).strip()
            if description_element is not None
            else ""
        )

        link = source_url

        if link_element is not None:
            link = (
                link_element.attrib.get("href")
                or link_element.text
                or source_url
            )

        link = urljoin(source_url, link)

        if not title:
            continue

        job = {
            "title": title,
            "company": "",
            "location": "",
            "description": description,
            "application_url": link,
            "salary": "",
            "experience": "",
            "employment_type": "",
        }

        jobs.append(normalize_job(job, source_url))

    return jobs

def extract_jobs_from_json(json_content: str, source_url: str) -> list:
    """
    Extracts jobs from JSON APIs such as Arbeitnow.
    """

    try:
        payload = json.loads(json_content)
    except json.JSONDecodeError:
        raise ValueError("The source is not valid JSON.")

    # Support APIs returning either a list or a dictionary.
    if isinstance(payload, list):
        job_records = payload
    elif isinstance(payload, dict):
        job_records = payload.get("data")

        if job_records is None:
            job_records = payload.get("jobs")

        if job_records is None:
            job_records = payload.get("results")
    else:
        raise ValueError("Unsupported JSON response structure.")

    if not isinstance(job_records, list):
        raise ValueError("No job list found in the JSON response.")

    jobs = []

    for record in job_records:
        if not isinstance(record, dict):
            continue

        normalized = normalize_job(record, source_url)

        if normalized["title"]:
            jobs.append(normalized)

    return jobs

# ============================================================
# 11. DISCOVER JOBS FROM A SOURCE
# ============================================================


def discover_jobs(source_url: str, source_type: str = "website") -> list:
    """
    Main function used by the backend to collect jobs.

    Supports:
    - Public HTML websites
    - RSS/Atom feeds
    - JSON job APIs
    """

    content = fetch_page(source_url)
    content_start = content.lstrip()

    source_type = source_type.lower()

    # Explicit RSS/Atom sources
    if source_type in ("rss", "atom", "feed"):
        return extract_jobs_from_feed(content, source_url)

    # Explicit JSON API sources
    if source_type in ("json", "api", "json_api"):
        return extract_jobs_from_json(content, source_url)

    # Automatically detect JSON responses
    if content_start.startswith("{") or content_start.startswith("["):
        try:
            return extract_jobs_from_json(content, source_url)
        except ValueError:
            pass

    # Detect XML responses
    if content_start.startswith("<?xml") or content_start.startswith("<rss"):
        try:
            return extract_jobs_from_feed(content, source_url)
        except ValueError:
            pass

    # Default to HTML extraction
    return extract_jobs_from_html(content, source_url)
