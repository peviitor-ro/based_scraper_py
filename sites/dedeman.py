import json
import re
import unicodedata

import requests
from utils import (
    create_job,
    publish_or_update,
    publish_logo,
    acurate_city_and_county,
    show_jobs,
    translate_city,
)
from getCounty import GetCounty

_counties = GetCounty()

url = "https://recrutare.dedeman.ro/api/sinapsi/jobs"
dedetech_url = "https://dedetech.dedeman.ro/"
company = "DEDEMAN"

headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Referer": "https://recrutare.dedeman.ro/",
    "Origin": "https://recrutare.dedeman.ro",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-US,en;q=0.9",
}

data = {"request": {"FilterByCity": ""}}

jobs = []
try:
    response = requests.post(url, json=data, headers=headers, timeout=20)
    if response.ok:
        payload = response.json()
        jobs = payload.get("d", {}).get("JobAnnounces", [])
    else:
        print(f"Dedeman jobs request failed with status {response.status_code}")
except Exception as e:
    print(f"Failed to fetch Dedeman jobs: {e}")

if not jobs:
    try:
        response = requests.get(dedetech_url, headers=headers, timeout=20)
        response.raise_for_status()
        chunks = []
        for chunk in re.findall(
            r'self\.__next_f\.push\(\[1,("(?:\\.|[^"\\])*")\]\)', response.text
        ):
            try:
                chunks.append(json.loads(chunk))
            except json.JSONDecodeError:
                continue

        refs = {}
        for line in "".join(chunks).split("\n"):
            if ":" not in line:
                continue
            ref, raw = line.split(":", 1)
            try:
                refs[ref] = json.loads(raw)
            except (json.JSONDecodeError, TypeError):
                continue

        for value in refs.values():
            if not isinstance(value, dict) or value.get("active") is not True:
                continue
            job_link = value.get("link", "")
            if "recrutare.dedeman.ro/detalii-post" not in job_link:
                continue
            work_point = refs.get(str(value.get("workPoint", "")).lstrip("$"), {})
            city_name = work_point.get("name", "") if isinstance(work_point, dict) else ""
            city_name = "".join(
                char
                for char in unicodedata.normalize("NFKD", str(city_name))
                if not unicodedata.combining(char)
            ).upper().replace("-", " ").strip()
            city_name = {
                "BUCURESTI": "Bucuresti",
                "BACAU": "Bacau",
                "CLUJ NAPOCA": "Cluj-Napoca",
                "CLUJ": "Cluj-Napoca",
            }.get(city_name, city_name.title())
            jobs.append(
                {
                    "Function": value.get("name", ""),
                    "City": city_name,
                    "job_link": job_link,
                }
            )
    except Exception as e:
        print(f"Failed to fetch Dedeman fallback jobs: {e}")


final_jobs = []

acurate_city = acurate_city_and_county()


def add_job(job_title, city, job_link):
    city = translate_city(city)
    if acurate_city.get(city.replace("-", "_")):
        county = acurate_city.get(city.replace("-", "_")).get("county")
        city = acurate_city.get(city.replace("-", "_")).get("city")
    else:
        county = _counties.get_county(city)

    final_jobs.append(
        create_job(
            job_title=job_title,
            company=company,
            city=city,
            county=county,
            country="Romania",
            job_link=job_link,
        )
    )


for job in jobs:
    if job.get("job_link"):
        add_job(job["Function"], job["City"], job["job_link"])
        continue

    input_job_id = job["Id"]
    format_job_title = "+".join(job["Function"].lower().split())
    output_job_link = f"https://recrutare.dedeman.ro/detalii-post?job={format_job_title}&id={input_job_id}"
    add_job(job["Function"], job["City"], output_job_link)


try:
    publish_or_update(final_jobs)
except Exception as e:
    print(f"Failed to publish jobs: {e}")

publish_logo(company, "https://i.dedeman.ro/dedereact/design/images/logo.svg")

show_jobs(final_jobs)
