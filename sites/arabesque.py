import re
from urllib.parse import urljoin

from scraper.Scraper import Scraper
from getCounty import GetCounty, remove_diacritics
from utils import (
    translate_city,
    acurate_city_and_county,
    publish_or_update,
    publish_logo,
    show_jobs,
)

_counties = GetCounty()

url = "https://cariere.arabesque.ro"

scraper = Scraper()
scraper.get_from_url(url, verify=False)

categories = scraper.find_all("div", {"class": "arabesque_homepage_template_categorie"})

company = {"company": "Arabesque"}
finalJobs = list()

acurate_city = acurate_city_and_county(
    Iasi={"city": "Iasi", "county": "Iasi"},
)

for category in categories:
    jobs = category.find_all("article")

    categoryUrl = (
        category.find("a", {"class", "arabesque_home_go_to"})
        .get("href")
        .replace("https://cariere.arabesque.ro/jobs/", "")
    )

    jobUrl = (
        "https://cariere.arabesque.ro/jobs/" + "job/" + categoryUrl.replace(" ", "%20")
    )

    if len(jobs) >= 4:
        urlPage = (
            category.find("a", {"class", "arabesque_home_go_to"})
            .get("href")
            .replace(" ", "%20")
        )

        scraper.get_from_url(urlPage, verify=False)

        jobsContainer = scraper.find("div", {"class": "arabesque_homepage_template"})

        jobs = jobsContainer.find_all("article")

    for job in jobs:
        job_title = job.find("h4").text.strip()
        job_link = job.get("id").replace("post-", jobUrl + "&job_id=")
        city = translate_city(job_title.split(" ")[-1].strip().title())

        county = _counties.get_county(city)

        if acurate_city.get(city):
            city = acurate_city.get(city).get("city")
            county = acurate_city.get(city).get("county")

        elif not county:
            first_name = job_title.split(" ")[-2].strip().title()
            city = translate_city(first_name + "-" + city)
            county = _counties.get_county(city)

            if not county:
                city = "Bucuresti"
                county = "Bucuresti"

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
    ejobs_url = "https://www.ejobs.ro/company/arabesque/33885"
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

        cities = [
            re.sub(r"\s*\([^)]*\)", "", city).strip()
            for city in location.get_text(" ", strip=True).split(",")
            if city.strip()
        ]

        for city in cities:
            city = translate_city(remove_diacritics(city))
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

publish_or_update(finalJobs)
logoUrl = (
    "https://cariere.arabesque.ro/wp-content/uploads/2016/09/cropped-logo-blog.png"
)
publish_logo(company.get("company"), logoUrl)

show_jobs(finalJobs)
