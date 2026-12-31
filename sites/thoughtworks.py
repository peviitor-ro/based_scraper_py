from utils import (
    translate_city,
    acurate_city_and_county,
    create_job,
    publish_or_update,
    publish_logo,
    show_jobs,
)
from getCounty import GetCounty
import requests

_counties = GetCounty()
url = "https://www.thoughtworks.com/rest/careersv2/jobs"

company = {"company": "ThoughtWorks"}
finalJobs = []

response = requests.get(
    url,
    timeout=20,
    headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"},
)
response.raise_for_status()
jobs = response.json().get("jobs") or []

acurate_city = acurate_city_and_county(
    **{
        "Cluj-Napoca": {"city": "Cluj-Napoca", "county": "Cluj"},
        "Iasi": {"city": "Iasi", "county": "Iasi"},
        "Bucuresti": {"city": "Bucuresti", "county": "Bucuresti"},
    }
)

for job in jobs:
    country = job.get("country")

    if country == "Romania":
        job_title = job.get("name")
        job_link = "https://www.thoughtworks.com/careers/jobs/" + str(
            job.get("sourceSystemId")
        )

        cities = []
        counties = []
        locations = job.get("location", "").split(";")

        for location in locations:
            city = translate_city(location.split("-")[0].strip())
            if not city or city in cities:
                continue

            if city in acurate_city.keys():
                city_data = acurate_city[city]
                city = city_data["city"]
                county = city_data["county"]
            else:
                county = _counties.get_county(city)

            cities.append(city)
            for item in county if isinstance(county, list) else [county]:
                if item and item not in counties:
                    counties.append(item)

        job = create_job(
            job_title=job_title,
            job_link=job_link,
            company=company.get("company"),
            country=country,
            city=cities,
            county=counties,
        )

        finalJobs.append(job)

publish_or_update(finalJobs)

logoUrl = "https://www.thoughtworks.com/etc.clientlibs/thoughtworks/clientlibs/clientlib-site/resources/images/thoughtworks-logo.svg"
publish_logo(company.get("company"), logoUrl)

show_jobs(finalJobs)
