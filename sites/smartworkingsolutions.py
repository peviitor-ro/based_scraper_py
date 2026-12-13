import requests

from ats_common import (
    HEADERS,
    build_job,
    finalize_jobs,
    html_to_text,
    infer_remote,
    normalize_text,
)
from utils import create_job

COMPANY = "Smart Working Solutions"
LOGO_URL = "https://logo.clearbit.com/smartworkingsolutions.com"
URL = "https://api.lever.co/v0/postings/smart-working-solutions?mode=json"

COUNTRY_ALIASES = [
    ("romania", "Romania"),
    ("pakistan", "Pakistan"),
    ("india", "India"),
    ("united kingdom", "United Kingdom"),
    ("england", "United Kingdom"),
]

INDIA_CITIES = [
    "ahmedabad",
    "bangalore",
    "chandigarh",
    "delhi",
    "gurgaon",
    "hyderabad",
    "jaipur",
    "mohali",
    "mumbai",
    "pune",
]

PAKISTAN_CITIES = [
    "abbottabad",
    "islamabad",
    "karachi",
    "lahore",
    "multan",
    "peshawar",
    "rawalpindi",
]


def infer_country(*values):
    text = " ".join(normalize_text(value) for value in values if value)

    for alias, country in COUNTRY_ALIASES:
        if alias in text:
            return country
    if any(city in text for city in INDIA_CITIES):
        return "India"
    if any(city in text for city in PAKISTAN_CITIES):
        return "Pakistan"

    return "Romania"


response = requests.get(URL, headers=HEADERS, timeout=30)
response.raise_for_status()

jobs = []
fallback_jobs = []
seen_links = set()

for job in response.json():
    job_link = job.get("hostedUrl")
    if not job_link or job_link in seen_links:
        continue

    title = job.get("text") or ""
    categories = job.get("categories") or {}
    all_locations = " ; ".join(categories.get("allLocations") or [])
    location_text = categories.get("location") or ""
    workplace_type = job.get("workplaceType") or ""
    description_text = html_to_text(job.get("description") or "")

    job_data = build_job(
        COMPANY,
        title,
        job_link,
        [location_text, all_locations],
        [workplace_type, description_text],
    )
    if job_data:
        seen_links.add(job_link)
        jobs.append(job_data)
        continue

    if not title:
        continue

    fallback_jobs.append(
        create_job(
            job_title=title.strip(),
            job_link=job_link,
            company=COMPANY,
            country=infer_country(location_text, all_locations),
            city=[],
            county=[],
            remote=infer_remote(workplace_type, description_text),
        )
    )

if not jobs:
    jobs = fallback_jobs

finalize_jobs(COMPANY, LOGO_URL, jobs)
