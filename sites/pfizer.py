from scraper.Scraper import Scraper
from utils import publish_or_update, publish_logo, create_job, show_jobs, translate_city
from getCounty import GetCounty
import json

_counties = GetCounty()
company = "Pfizer"

API_URL = "https://pfizer.wd1.myworkdayjobs.com/wday/cxs/pfizer/PfizerCareers/jobs"
DETAIL_URL = "https://pfizer.wd1.myworkdayjobs.com/wday/cxs/pfizer/PfizerCareers"
JOB_URL = "https://pfizer.wd1.myworkdayjobs.com/en-US/PfizerCareers"
ROMANIA_COUNTRY_ID = "f2e609fe92974a55a05fc1cdc2852122"

headers = {
    "Accept": "application/json",
    "Content-Type": "application/json",
    "User-Agent": "Mozilla/5.0",
}

scraper = Scraper()
scraper.set_headers(headers)
session = scraper.session()

jobs = []
offset = 0

while True:
    body = {
        "appliedFacets": {"Location_Country": [ROMANIA_COUNTRY_ID]},
        "limit": 20,
        "offset": offset,
        "searchText": "",
    }

    response = scraper.post(API_URL, json.dumps(body))
    data = response.json()

    results = data.get("jobPostings", [])

    if not isinstance(results, list) or not results:
        break

    for job in results:
        job_title = job.get("title", "")
        detail_page = job.get("externalPath", "")
        job_link = JOB_URL + detail_page if detail_page else ""

        locations = []
        if detail_page:
            try:
                detail = session.get(DETAIL_URL + detail_page, headers=headers).json()
                job_info = detail.get("jobPostingInfo", {})
                locations = [job_info.get("location", "")] + (
                    job_info.get("additionalLocations") or []
                )
            except Exception:
                locations = []

        if not any("Romania" in loc for loc in locations if loc):
            locations = [
                loc.strip()
                for loc in job.get("locationsText", "").split(";")
                if "Romania" in loc
            ]

        if not any("Romania" in loc for loc in locations if loc):
            continue

        city = ""
        for loc in locations:
            if loc and loc.startswith("Romania -"):
                city = loc.replace("Romania -", "", 1).strip()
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

    total_count = data.get("total", 0)
    offset += len(results)
    if offset >= total_count or total_count == 0:
        break

publish_or_update(jobs)
publish_logo(
    company,
    "https://helix-core-components.digitalpfizer.com/static/logo/pfizer-logo-color.svg",
)
show_jobs(jobs)
print(f"Total jobs: {len(jobs)}")
