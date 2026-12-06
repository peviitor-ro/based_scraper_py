from scraper.Scraper import Scraper
from utils import publish_or_update, publish_logo, create_job, show_jobs, translate_city
from getCounty import GetCounty
from math import ceil

_counties = GetCounty()
company = "Rompetrol"

BASE_URL = "https://careers.rompetrol.com"
SEARCH_URL = f"{BASE_URL}/search/?q=&sortColumn=referencedate&sortDirection=desc&optionsFacetsDD_country=RO"

scraper = Scraper()

jobs = []

# Get total job count from first page
scraper.get_from_url(SEARCH_URL, verify=False, timeout=30)

label = scraper.select_one("span.paginationLabel")
total_jobs = 0
if label:
    bs = label.find_all("b")
    if len(bs) >= 2:
        total_jobs = int(bs[1].text)

query_count = ceil(total_jobs / 25)

for query in range(query_count):
    startrow = query * 25
    url = f"{SEARCH_URL}&startrow={startrow}"
    scraper.get_from_url(url, verify=False, timeout=30)

    rows = scraper.select("tr.data-row")
    if not rows:
        break

    for row in rows:
        link = row.select_one("a")
        if not link:
            continue

        job_title = link.get_text(strip=True)
        job_link = link.get("href", "")
        if job_link and not job_link.startswith("http"):
            job_link = BASE_URL + job_link

        location_el = row.select_one(".jobLocation")
        location_text = location_el.get_text(strip=True) if location_el else ""
        city = translate_city(location_text.split(",")[0].strip()) if location_text else ""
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

publish_or_update(jobs)
publish_logo(
    company,
    "https://www.rompetrol.com/upload/photos/rompetrol_2961.png",
)
show_jobs(jobs)
print(f"Total jobs: {len(jobs)}")