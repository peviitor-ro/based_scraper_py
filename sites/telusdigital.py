import json
import re
import time

import requests

from getCounty import GetCounty
from utils import publish_or_update, publish_logo, show_jobs, create_job

_counties = GetCounty()
company = "TelusDigital"
LOGO_URL = "https://jobs.telusdigital.com/system/production/assets/227417/original/TELUS_Digital_logo.svg"
SEARCH_URL = "https://jobs.telusdigital.com/search/jobs/in/country/romania?format=json&page={page}"

HEADERS = {
    "User-Agent": "Mozilla/5.0",
    "Accept": "application/json, text/plain, */*",
}


def _parse_page_payload(text):
    match = re.search(r"(\{.*\})", text, re.S)
    if not match:
        return {}
    try:
        data = json.loads(match.group(1))
    except Exception:
        return {}
    return data if isinstance(data, dict) else {}


def fetch_jobs_page(page):
    url = SEARCH_URL.format(page=page)

    try:
        response = requests.get(url, headers=HEADERS, timeout=30)
        if response.ok:
            data = response.json()
            if isinstance(data, dict) and data.get("entries") is not None:
                return data
    except Exception:
        pass

    # Fallback for Cloudflare-protected careers site.
    for reader_url in (
        f"https://r.jina.ai/http://jobs.telusdigital.com/search/jobs/in/country/romania?format=json&page={page}",
        f"https://r.jina.ai/https://jobs.telusdigital.com/search/jobs/in/country/romania?format=json&page={page}",
    ):
        for _ in range(2):
            try:
                response = requests.get(
                    reader_url,
                    headers={"User-Agent": "Mozilla/5.0", "Accept": "text/plain"},
                    timeout=30,
                )
                if response.ok:
                    data = _parse_page_payload(response.text)
                    if data.get("entries") is not None:
                        return data
            except Exception:
                pass
            time.sleep(1)

    return {}


jobs = []
seen = set()
page = 1

while True:
    data = fetch_jobs_page(page)
    entries = data.get("entries") or []
    if not entries:
        break

    for entry in entries:
        job_id = str(entry.get("id") or "").strip()
        permalink = (entry.get("permalink") or "").strip()
        title = (entry.get("title") or "").strip()
        location = entry.get("location") or {}
        city = (location.get("locality") or "Bucuresti").strip()

        if not job_id or not permalink or not title:
            continue

        job_link = f"https://jobs.telusdigital.com/jobs/{job_id}-{permalink}"
        if job_link in seen:
            continue
        seen.add(job_link)

        jobs.append(
            create_job(
                job_title=title,
                job_link=job_link,
                company=company,
                country="Romania",
                city=city,
                county=_counties.get_county(city) or [],
            )
        )

    current_page = int(data.get("current_page") or page)
    per_page = int(data.get("per_page") or 25)
    total_entries = int(data.get("total_entries") or 0)

    if total_entries and current_page * per_page >= total_entries:
        break
    if len(entries) < per_page:
        break
    page += 1

publish_or_update(jobs)
publish_logo(company, LOGO_URL)
show_jobs(jobs)
