import requests

from getCounty import GetCounty
from utils import publish_or_update, publish_logo, create_job, show_jobs
from utils import translate_city, acurate_city_and_county

company = "Bayern"
logo_url = "https://static.vscdn.net/images/careers/demo/bayer/1677751915::logo-bayer.svg"
api_url = "https://www.bestjobs.eu/api/proxy/v2/jobs"
headers = {
    "Accept": "application/json",
    "User-Agent": "Mozilla/5.0",
    "Referer": "https://www.bestjobs.eu/company-profile/bayer",
}

_counties = GetCounty()
acurate_city = acurate_city_and_county(
    Sinesti={"city": "Sinesti", "county": "Ialomita"}
)

session = requests.Session()
session.get(
    "https://www.bestjobs.eu/company-profile/bayer", headers=headers, timeout=30
)

jobs = []
seen_links = set()

for keyword in ("bayer", "monsanto"):
    response = session.get(
        api_url,
        params={"keyword": keyword, "limit": 100},
        headers=headers,
        timeout=30,
    )
    response.raise_for_status()
    data = response.json()

    for job in data.get("items") or []:
        company_name = (job.get("companyName") or "").strip().lower()
        if not (
            company_name == "bayer"
            or company_name.startswith("bayer ")
            or company_name.startswith("bayer-")
            or company_name.startswith("monsanto")
        ):
            continue

        slug = job.get("slug")
        job_link = f"https://www.bestjobs.eu/loc-de-munca/{slug}" if slug else None
        if not job_link or job_link in seen_links:
            continue

        cities = []
        counties = []
        for location in job.get("locations") or []:
            name = (location.get("name") or "").split(",")[0].strip()
            if not name:
                continue

            accurate = acurate_city.get(name)
            if accurate:
                cities.append(accurate["city"])
                counties.append(accurate["county"])
            else:
                city = translate_city(name)
                cities.append(city)
                counties.append(_counties.get_county(city))

        jobs.append(
            create_job(
                job_title=job.get("title") or "",
                job_link=job_link,
                city=cities,
                county=counties,
                country="Romania",
                company=company,
            )
        )
        seen_links.add(job_link)

publish_or_update(jobs)
publish_logo(company, logo_url)
show_jobs(jobs)
