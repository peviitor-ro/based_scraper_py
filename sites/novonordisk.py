import sys
from pathlib import Path

import requests

sys.path.append(str(Path(__file__).resolve().parent.parent))

from getCounty import GetCounty
from utils import create_job, publish_logo, publish_or_update, show_jobs, translate_city

API_URL = "https://www.novonordisk.com/bin/nncorp/careersearch"
JOB_URL = "https://careers.novonordisk.com/job/{job_id}"
LOGO_URL = "https://www.novonordisk.ro/content/dam/nncorp/global/en/ogp/nn-logo.png"
COMPANY = "Novo Nordisk"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json",
}

_counties = GetCounty()

response = requests.get(
    API_URL,
    params={"keyword": "", "category": "", "country": "Romania", "locale": "en"},
    headers=HEADERS,
    timeout=30,
)
response.raise_for_status()
payload = response.json()
items = payload.get("data", {}).get("jobs", [])

jobs = []
seen_jobs = set()

for item in items:
    job_title = (item.get("jobTitle") or "").strip()
    job_id = (item.get("jobId") or "").strip()
    if not job_title or not job_id:
        continue

    job_link = JOB_URL.format(job_id=job_id)
    if job_link in seen_jobs:
        continue

    city = ((item.get("jobCity") or {}).get("value") or "").strip()
    if not city:
        location = (item.get("jobLocationLabel") or "").strip()
        parts = [part.strip() for part in location.split(",") if part.strip()]
        if parts and parts[-1].lower() != "romania":
            city = parts[-1]
        elif len(parts) > 1:
            city = parts[1]

    city = translate_city(city) if city else ""
    counties = _counties.get_county(city) if city else []

    seen_jobs.add(job_link)
    jobs.append(create_job(
        job_title=job_title,
        job_link=job_link,
        company=COMPANY,
        country="Romania",
        city=[city] if city else [],
        county=counties,
    ))

publish_or_update(jobs)
publish_logo(COMPANY, LOGO_URL)
show_jobs(jobs)
