from scraper.Scraper import Scraper
from utils import publish_or_update, publish_logo, create_job, show_jobs, translate_city
from getCounty import GetCounty
import json

_counties = GetCounty()
company = "Pfizer"

API_URL = "https://www.pfizer.com/v1/api/workday/search"
BASE_URL = "https://www.pfizer.com"

headers = {
    "Accept": "application/json",
    "Content-Type": "application/json",
    "User-Agent": "Mozilla/5.0",
}

scraper = Scraper()
scraper.set_headers(headers)

jobs = []
page = 1

while True:
    body = {
        "keywords": "",
        "pager": "50",
        "sort": "latest",
        "page": page,
        "langcode": "en",
        "region": ["Romania"],
    }

    response = scraper.post(API_URL, json.dumps(body))
    data = response.json()

    api_data = data.get("data", {})
    results = api_data.get("data", [])

    # If results is not a list (e.g. "No jobs found" string), stop
    if not isinstance(results, list) or not results:
        break

    for job in results:
        job_title = job.get("title", "")
        detail_page = job.get("detailPageUrl", "")
        job_link = BASE_URL + detail_page if detail_page else ""

        # Filter for Romania jobs only
        locations = job.get("locations", "")
        if not locations or "Romania" not in locations:
            continue

        # Extract city from locations string: "Romania - Bucharest; ..."
        city = ""
        for loc in locations.split(";"):
            loc = loc.strip()
            if loc.startswith("Romania -"):
                city = loc.replace("Romania -", "").strip()
                break

        city = translate_city(city) if city else ""
        county = _counties.get_county(city) if city else ""

        jobs.append(
            create_job(
                job_title=job_title,
                job_link=job_link,
                company=company,
                country="Romania",
                city=city,
                county=county,
            )
        )

    total_count = api_data.get("total_count", 0)
    if page >= total_count or total_count == 0:
        break

    page += 1

publish_or_update(jobs)
publish_logo(
    company,
    "https://helix-core-components.digitalpfizer.com/static/logo/pfizer-logo-color.svg",
)
show_jobs(jobs)
print(f"Total jobs: {len(jobs)}")