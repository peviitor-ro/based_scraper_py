from scraper.Scraper import Scraper
from utils import translate_city, publish_or_update, publish_logo, show_jobs
from getCounty import GetCounty
import json
from math import ceil

_counties = GetCounty()
apiUrl = "https://msd.wd5.myworkdayjobs.com/wday/cxs/msd/SearchJobs/jobs"
scraper = Scraper()

headers = {
    "Accept": "application/json",
    "Content-Type": "application/json",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
}

scraper.set_headers(headers)

company = {"company": "MSD"}
finalJobs = []


def is_romania_location(text):
    text = text or ""
    lowered = text.lower()
    return (
        text.startswith("ROU")
        or "romania" in lowered
        or "bucharest" in lowered
        or "bucuresti" in lowered
        or "cluj" in lowered
        or "brasov" in lowered
        or "timisoara" in lowered
        or "targu mures" in lowered
    )


def extract_city(locations_text):
    if not locations_text:
        return ""
    parts = [part.strip() for part in locations_text.split("-") if part.strip()]
    if len(parts) >= 2 and parts[0].upper() == "ROU":
        return translate_city(parts[1])
    if "," in locations_text:
        return translate_city(locations_text.split(",")[0].strip())
    return translate_city(parts[-1]) if parts else ""


def build_job(job):
    job_title = job.get("title")
    job_link = "https://msd.wd5.myworkdayjobs.com/en-US/SearchJobs" + job.get("externalPath", "")
    locations_text = job.get("locationsText", "")
    city = extract_city(locations_text)
    county = _counties.get_county(city) if city else None

    job_element = {
        "job_title": job_title,
        "job_link": job_link,
        "company": company.get("company"),
        "country": "Romania",
    }

    if not county:
        job_element["remote"] = "remote"
    else:
        job_element["city"] = city
        job_element["county"] = county

    return job_element


try:
    data = {"appliedFacets": {}, "limit": 20, "offset": 0, "searchText": ""}
    response = scraper.post(apiUrl, json.dumps(data))
    if response.status_code == 200:
        job_data = response.json()
        romania_locations = [
            value.get("id")
            for facet in job_data.get("facets", [])
            if facet.get("facetParameter") == "locationMainGroup"
            for group in facet.get("values", [])
            for value in group.get("values", [])
            if is_romania_location(value.get("descriptor", ""))
        ]

        if romania_locations:
            data["appliedFacets"] = {"locations": romania_locations}
            response = scraper.post(apiUrl, json.dumps(data))
            job_data = response.json() if response.status_code == 200 else {"total": 0}
            numberOfJobs = job_data.get("total", 0)
            iteration = ceil(numberOfJobs / 20) if numberOfJobs > 0 else 0

            for num in range(iteration):
                data["offset"] = num * 20
                response = scraper.post(apiUrl, json.dumps(data))
                if response.status_code != 200:
                    break
                jobs = response.json().get("jobPostings", [])
                for job in jobs:
                    finalJobs.append(build_job(job))
        else:
            numberOfJobs = job_data.get("total", 0)
            iteration = ceil(numberOfJobs / 20) if numberOfJobs > 0 else 0
            for num in range(iteration):
                data["appliedFacets"] = {}
                data["offset"] = num * 20
                response = scraper.post(apiUrl, json.dumps(data))
                if response.status_code != 200:
                    break
                jobs = response.json().get("jobPostings", [])
                for job in jobs:
                    locations_text = job.get("locationsText", "")
                    if is_romania_location(locations_text):
                        finalJobs.append(build_job(job))
    else:
        print(f"API returned status: {response.status_code}")
        print(f"Response: {response.text[:500]}")
except Exception as e:
    print(f"Error: {e}")

publish_or_update(finalJobs)

logoUrl = "https://www.msdmanuals.com/Content/Images/msd_foot_logo.png"
publish_logo(company.get("company"), logoUrl)

show_jobs(finalJobs)
