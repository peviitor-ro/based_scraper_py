import requests
from scraper.Scraper import Scraper
from utils import publish_or_update, publish_logo, create_job, show_jobs, translate_city
from getCounty import GetCounty
from math import ceil

_counties = GetCounty()
company = "Rompetrol"

BASE_URL = "https://careers.rompetrol.com"
SEARCH_URL = f"{BASE_URL}/search/?createNewAlert=false&q=&optionsFacetsDD_country=RO&optionsFacetsDD_dept=&locationsearch="

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Accept-Encoding": "gzip, deflate, br",
    "Connection": "keep-alive",
    "Upgrade-Insecure-Requests": "1",
}

session = requests.Session()
session.headers.update(HEADERS)
session.get(BASE_URL + "/", verify=False, timeout=30)

scraper = Scraper()
response = session.get(SEARCH_URL, verify=False, timeout=30)
scraper.__init__(response.text, "html.parser")

# Get total job count from first page
label = scraper.select_one("span.paginationLabel")
total_jobs = 0
if label:
    bs = label.find_all("b")
    if len(bs) >= 2:
        total_jobs = int(bs[1].text)

query_count = ceil(total_jobs / 25)

jobs = []

for query in range(query_count):
    startrow = query * 25
    url = f"{SEARCH_URL}&startrow={startrow}"
    response = session.get(url, verify=False, timeout=30)
    scraper.__init__(response.text, "html.parser")

    rows = scraper.select("tr.data-row")
    if not rows:
        break

    for row in rows:
        link = row.select_one("a.jobTitle-link")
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