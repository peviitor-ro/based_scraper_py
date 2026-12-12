import sys
from pathlib import Path
from urllib.parse import urljoin

import requests
import urllib3
from bs4 import BeautifulSoup

sys.path.append(str(Path(__file__).resolve().parent.parent))

from getCounty import GetCounty
from utils import create_job, publish_or_update, publish_logo, show_jobs, translate_city

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

BASE_URL = "https://careers.novonordisk.com"
SEARCH_URL = f"{BASE_URL}/search"
LOGO_URL = "https://www.novonordisk.ro/content/dam/nncorp/global/en/ogp/nn-logo.png"
COMPANY = "Novo Nordisk"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

_counties = GetCounty()

jobs = []
seen_jobs = set()
startrow = 0

while True:
    response = requests.get(
        SEARCH_URL,
        params={"q": "", "locale": "en_GB", "startrow": startrow},
        headers=HEADERS,
        timeout=30,
        verify=False,
    )
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")
    rows = soup.select("tr.data-row")
    if not rows:
        break

    for row in rows:
        link = row.select_one("a.jobTitle-link")
        location_el = row.select_one("td.colLocation span.jobLocation")
        if not link or not location_el:
            continue

        location = " ".join(location_el.get_text(" ", strip=True).split())
        location_parts = [part.strip().upper() for part in location.split(",")]
        if "ROMANIA" not in location_parts and "RO" not in location_parts:
            continue

        job_title = link.get_text(" ", strip=True)
        job_link = urljoin(BASE_URL, link.get("href", ""))
        if not job_title or not job_link or job_link in seen_jobs:
            continue

        city = translate_city(location.split(",")[0].strip())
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

    startrow += len(rows)

publish_or_update(jobs)
publish_logo(COMPANY, LOGO_URL)
show_jobs(jobs)
