# TODO: De verificat cand sunt joburi noi

import re
from urllib.parse import urljoin

from scraper.Scraper import Scraper
from utils import (
    translate_city,
    acurate_city_and_county,
    publish_or_update,
    publish_logo,
    show_jobs,
)
from getCounty import GetCounty, remove_diacritics

_counties = GetCounty()
url = "https://cariere.romstal.ro/search/?createNewAlert=false&q=&locationsearch=&optionsFacetsDD_location=&optionsFacetsDD_department="
scraper = Scraper()
scraper.get_from_url(url, verify=False)

jobs = scraper.find_all("li", {"class": "job-tile"})

company = {"company": "Romstal"}
finalJobs = list()

acurate_city = acurate_city_and_county(Iasi={"city": "Iasi", "county": "Iasi"})

for job in jobs:
    job_title = job.find("a", {"class": "jobTitle-link"}).text.strip()
    job_link = (
        "https://cariere.romstal.ro" + job.find("a", {"class": "jobTitle-link"})["href"]
    )
    city = job.find("div", {"class": "location"}).find("div").text.split(",")[0].strip()

    if "SECTOR" in city:
        city = "Bucuresti"

    city = translate_city(city.title().replace(" - ", "-"))

    if acurate_city.get(city):
        county = acurate_city.get(city).get("county")
    else:
        county = _counties.get_county(city)

    finalJobs.append(
        {
            "job_title": job_title,
            "job_link": job_link,
            "company": company.get("company"),
            "country": "Romania",
            "city": city,
            "county": county,
        }
    )

if not finalJobs:
    ejobs_url = "https://www.ejobs.ro/company/romstal/53168"
    ejobs_headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,"
        "image/webp,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Referer": "https://www.google.com/",
    }

    ejobs_scraper = Scraper()
    ejobs_scraper.set_headers(ejobs_headers)
    ejobs_scraper.get_from_url(ejobs_url)

    seen_jobs = set()

    for card in ejobs_scraper.select(".job-card-wrapper"):
        title_element = card.select_one(".job-card-content-middle__title")
        link_element = card.select_one(".job-card-content-middle__title a")

        if not title_element or not link_element:
            continue

        job_title = title_element.get_text(" ", strip=True)
        job_link = urljoin("https://www.ejobs.ro", link_element.get("href", ""))

        if job_link in seen_jobs:
            continue

        seen_jobs.add(job_link)

        job_scraper = Scraper()
        job_scraper.set_headers(ejobs_headers)
        job_scraper.get_from_url(job_link)

        location = job_scraper.select_one(
            ".jobs-show-main-summaries__summary-location"
        )

        if not location:
            continue

        location_text = re.sub(
            r"\s*\+\s*încă\s+\d+\s*", ", ", location.get_text(" ", strip=True)
        )

        for raw_city in location_text.split(","):
            raw_city = raw_city.strip()
            if not raw_city:
                continue

            county_hint = re.search(r"\(([^)]*)\)", raw_city)
            city = re.sub(r"\s*\([^)]*\)", "", raw_city).strip()
            city = translate_city(remove_diacritics(city))

            if city == "Bucuresti":
                county = "Bucuresti"
            elif county_hint:
                county = remove_diacritics(county_hint.group(1)).strip()
            else:
                county = _counties.get_county(city)
                if isinstance(county, list):
                    county = county[0] if county else None

            finalJobs.append(
                {
                    "job_title": job_title,
                    "job_link": job_link,
                    "company": company.get("company"),
                    "country": "Romania",
                    "city": city,
                    "county": county,
                }
            )

publish_or_update(finalJobs)

logo_url = "https://rmkcdn.successfactors.com/129e1186/1bb86fb4-a088-4fcc-b390-5.png"
publish_logo(company.get("company"), logo_url)

show_jobs(finalJobs)
