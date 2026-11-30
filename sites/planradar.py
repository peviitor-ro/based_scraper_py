import html
import re

import requests

from ats_common import HEADERS, finalize_jobs, infer_city, infer_remote
from getCounty import GetCounty
from utils import create_job

COMPANY = "PlanRadar"
LOGO_URL = "https://logo.clearbit.com/planradar.com"
URL = "https://boards-api.greenhouse.io/v1/boards/planradar/jobs?content=true"

COUNTRY_BY_CITY = {
    "chicago": "USA",
    "usa": "USA",
    "vienna": "Austria",
    "london": "United Kingdom",
    "milan": "Italy",
}

_counties = GetCounty()


def visible_text(value):
    text = value or ""
    for _ in range(3):
        text = html.unescape(text)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text)).strip()


def infer_job_remote(location, content):
    if infer_remote(location):
        return infer_remote(location)
    if re.search(r"Location\s+[^|]{0,80}\(Remote\)", visible_text(content), re.I):
        return ["remote"]
    return []


response = requests.get(URL, headers=HEADERS, timeout=30)
response.raise_for_status()

jobs = []
seen_links = set()

for job in response.json().get("jobs", []):
    job_link = job.get("absolute_url")
    if not job_link or job_link in seen_links:
        continue

    location_text = ((job.get("location") or {}).get("name") or "").strip()
    city = infer_city(location_text)
    location_key = location_text.lower()
    country = COUNTRY_BY_CITY.get(location_key)
    if not country:
        country = "Romania" if city or "romania" in location_key else location_text
    county = _counties.get_county(city) or [] if city else []

    seen_links.add(job_link)
    jobs.append(
        create_job(
            job_title=job.get("title") or "",
            job_link=job_link,
            company=COMPANY,
            country=country,
            city=city or location_text,
            county=county,
            remote=infer_job_remote(location_text, job.get("content") or ""),
        )
    )

finalize_jobs(COMPANY, LOGO_URL, jobs)
