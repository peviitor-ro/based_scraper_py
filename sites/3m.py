from scraper.Scraper import Scraper
from utils import publish_or_update, publish_logo, create_job, show_jobs, translate_city
from math import ceil
import json
from getCounty import GetCounty

_counties = GetCounty()


def get_aditional_city(url):
    scraper = Scraper()
    scraper.set_headers({"Accept": "application/json", "User-Agent": "Mozilla/5.0"})
    try:
        scraper.get_from_url(url, "JSON")
    except Exception:
        return [], []

    job_info = scraper.markup.get("jobPostingInfo") if isinstance(scraper.markup, dict) else {}
    job = job_info.get("additionalLocations") or []

    cities = []
    counties = []

    for city in job:
        if "," in city:
            location = translate_city(city.split(",")[0])
        else:
            location = translate_city(city.split(" ")[0])

        county = _counties.get_county(location)
        if not county:
            location_city = job_info.get("location") or ""
            if "," in location_city:
                location = translate_city(location_city.split(",")[0])
            else:
                location = translate_city(location_city.split(" ")[0].strip())
            county = _counties.get_county(location)

        if county:
            cities.append(location)
            counties.append(county)

    return cities, counties


company = "3M"
url = "https://3m.wd1.myworkdayjobs.com/wday/cxs/3m/Search/jobs"

post_data = {
    "appliedFacets": {},
    "limit": 20,
    "offset": 0,
    "searchText": "",
}

headers = {
    "Content-Type": "application/json",
    "Accept": "application/json",
    "User-Agent": "Mozilla/5.0",
}

jobs = []

scraper = Scraper()
scraper.set_headers(headers)
obj = scraper.post(url, json.dumps(post_data))

data = {}
if obj.status_code == 200:
    try:
        data = obj.json()
    except ValueError:
        print("Failed to decode jobs response")
else:
    print(f"Failed to fetch jobs: {obj.status_code}")

step = 20
total_jobs = data.get("total", 0)
pages = ceil(total_jobs / step) if total_jobs else 0

for page in range(0, pages):
    if page > 0:
        post_data["offset"] = page * step
        obj = scraper.post(url, json.dumps(post_data))
        if obj.status_code != 200:
            continue
        try:
            data = obj.json()
        except ValueError:
            continue

    for job in data.get("jobPostings") or []:
        job_title = job.get("title")
        if not job_title:
            continue
        job_link = "https://3m.wd1.myworkdayjobs.com/en-US/Search" + job.get(
            "externalPath", ""
        )
        country = "Romania"
        remote = [job.get("remoteType") if job.get("remoteType") else []]

        cities, counties = None, None

        locations_text = job.get("locationsText") or ""

        if "," in locations_text:
            cities = translate_city(locations_text.split(",")[0])
        else:
            cities = translate_city(locations_text.split(" ")[0])

        counties = _counties.get_county(cities)

        if not counties and "Locations" in locations_text:
            aditional_url = (
                "https://3m.wd1.myworkdayjobs.com/wday/cxs/3m/Search"
                + job.get("externalPath")
            )
            cities, counties = get_aditional_city(aditional_url)

        jobs.append(
            create_job(
                job_title=job_title,
                job_link=job_link,
                country="Romania",
                city=cities,
                county=counties,
                company=company,
                remote=remote,
            )
        )

publish_or_update(jobs)

publish_logo(
    company,
    "https://www.3m.com.ro/3m_theme_assets/themes/3MTheme/assets/images/unicorn/Logo.svg",
)
show_jobs(jobs)
