import requests
from scraper.Scraper import Scraper
from utils import translate_city, acurate_city_and_county, publish_or_update, publish_logo, show_jobs
from getCounty import GetCounty

_counties = GetCounty()
url = "https://www.capgemini.com/wp-json/llm/v1/jobs?country_code=ro-en&size=50"
fallback_url = "https://careers.capgemini.com/search/?q=&locationsearch=Romania"

company = {"company": "Capgemini"}
finalJobs = list()

scraper = Scraper()

jobs = []
try:
    while url:
        scraper.get_from_url(url, "JSON")
        payload = scraper.markup
        jobs.extend(payload.get("items", []))
        url = payload.get("links", {}).get("next")
except (ValueError, requests.RequestException, AttributeError):
    jobs = []

acurate_city = acurate_city_and_county(Iasi={"city": "Iasi", "county": "Iasi"})


def add_job(job_title, job_link, location):
    locations = location.split(",")
    cities = []
    counties = []

    for location_item in locations:
        city = translate_city(location_item.strip())
        if not city:
            continue

        if acurate_city.get(city):
            cities.append(acurate_city.get(city).get("city"))
            counties.append(acurate_city.get(city).get("county"))
        else:
            county = _counties.get_county(city)
            if county:
                cities.append(city)
                counties.extend(county if isinstance(county, list) else [county])

    if not cities:
        cities = [
            "Bucuresti",
            "Cluj-Napoca",
            "Iasi",
            "Suceava",
            "Brasov",
        ]
        counties = [
            "Bucuresti",
            "Cluj",
            "Iasi",
            "Suceava",
            "Brasov",
        ]

    cities = list(dict.fromkeys(cities))
    counties = list(dict.fromkeys(counties))

    job_element = {
        "job_title": job_title,
        "job_link": job_link,
        "company": company.get("company"),
        "country": "Romania",
        "city": cities,
        "county": counties,
    }

    finalJobs.append(job_element)


for job in jobs:
    job_title = job.get("title")
    job_link = job.get("html_url") or (
        "https://www.capgemini.com/jobs/" + job.get("id", "") + "/"
    )

    add_job(job_title, job_link, job.get("location", ""))


def load_fallback_jobs():
    startrow = 0
    while True:
        page_url = fallback_url if startrow == 0 else f"{fallback_url}&startrow={startrow}"
        try:
            scraper.get_from_url(page_url)
        except requests.RequestException:
            break

        rows = scraper.select("tr.data-row")
        if not rows:
            break

        for row in rows:
            link = row.select_one("td.colTitle a.jobTitle-link")
            if not link:
                continue

            job_title = link.get_text(" ", strip=True)
            job_link = "https://careers.capgemini.com" + link.get("href", "")
            location_element = row.select_one("td.colLocation .jobLocation")
            location_text = location_element.get_text(" ", strip=True) if location_element else ""

            if "more" in location_text:
                try:
                    detail_scraper = Scraper()
                    detail_scraper.get_from_url(job_link)
                    geo_locations = detail_scraper.select(".jobGeoLocation")
                    if geo_locations:
                        location_text = ", ".join(
                            dict.fromkeys(
                                el.get_text(" ", strip=True) for el in geo_locations
                            )
                        )
                except requests.RequestException:
                    pass

            add_job(job_title, job_link, location_text)

        startrow += len(rows)
        if len(rows) < 10:
            break


if not finalJobs:
    load_fallback_jobs()

try:
    publish_or_update(finalJobs)
except Exception as e:
    pass

logoUrl = "https://prod.ucwe.capgemini.com/ro-en/wp-content/themes/capgemini2020/assets/images/logo.svg"
publish_logo(company.get("company"), logoUrl)

show_jobs(finalJobs)
