from scraper.Scraper import Scraper
from utils import translate_city, publish_or_update, publish_logo, show_jobs
from getCounty import GetCounty, remove_diacritics

_counties = GetCounty()


def get_aditional_city(url):
    scraper = Scraper()
    scraper.set_headers({"User-Agent": "Mozilla/5.0"})
    scraper.get_from_url(url, verify=False)

    locations_el = scraper.find("span", {"class": "job-location"})
    if not locations_el:
        return [], []

    locations = locations_el.text.split("|")

    cities = []
    counties = []

    for location in locations:
        city = remove_diacritics(translate_city(location.split(",")[0].strip()))
        county = _counties.get_county(city)

        if county:
            cities.append(city)
            counties.extend(county)

    return cities, counties


def _extract_jobs(scraper, base_url):
    results = []
    section = scraper.find("section", {"id": "search-results-list"})
    if not section:
        return results

    for job in section.find_all("li"):
        h3 = job.find("h3")
        link = job.find("a")
        location_el = job.find("span", {"class": "job-location"})
        if not h3 or not link or not location_el:
            continue

        job_title = h3.text.strip()
        href = link.get("href", "")
        job_link = href if href.startswith("http") else base_url + href
        city = [
            translate_city(
                remove_diacritics(location_el.text.split(",")[0].strip())
            )
        ]
        county = []

        for c in city:
            county.extend(_counties.get_county(c) or [])

        if not county:
            city, county = get_aditional_city(job_link)

        results.append(
            {
                "job_title": job_title,
                "job_link": job_link,
                "company": company.get("company"),
                "city": city,
                "county": county,
                "country": "Romania",
            }
        )
    return results


def _extract_jobs_radancy(scraper):
    results = []
    for tile in scraper.find_all("li", {"class": "job-tile"}):
        link = tile.select_one("a.jobTitle-link[href]") or tile.select_one("a[href*='/job/']")
        location_el = tile.select_one(".job-location") or tile.select_one(".location")
        if not link or not location_el:
            continue

        location_text = location_el.get_text(" ", strip=True)
        location_text = location_text.replace("Location", "", 1).strip()
        if "Romania" not in location_text and ", RO" not in location_text:
            continue

        job_title = link.get_text(strip=True)
        href = link.get("href", "")
        job_link = href if href.startswith("http") else "https://jobs.cargill.com" + href
        city_name = location_text.split(",")[0].strip()
        city = [translate_city(remove_diacritics(city_name))]
        county = []
        for c in city:
            county.extend(_counties.get_county(c) or [])

        if not county:
            city, county = get_aditional_city(job_link)

        results.append(
            {
                "job_title": job_title,
                "job_link": job_link,
                "company": company.get("company"),
                "city": city,
                "county": county,
                "country": "Romania",
            }
        )
    return results


url = "https://careers.cargill.com/ro/search-jobs/Romania/23251/2/798549/46/25/50/2"

company = {"company": "Cargill"}
finalJobs = list()

scraper = Scraper()
scraper.set_headers(
    {
        "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept-Language": "en-GB,en;q=0.9",
    }
)

try:
    scraper.get_from_url(url, verify=False)
    finalJobs = _extract_jobs(scraper, "https://careers.cargill.com")
except Exception:
    finalJobs = []

if not finalJobs:
    try:
        fallback_scraper = Scraper()
        fallback_scraper.set_headers(
            {
                "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "Accept-Language": "en-GB,en;q=0.9",
            }
        )
        fallback_scraper.get_from_url("https://jobs.cargill.com/search-jobs", verify=False)
        finalJobs = _extract_jobs(fallback_scraper, "https://jobs.cargill.com")
        if not finalJobs:
            finalJobs = _extract_jobs_radancy(fallback_scraper)
    except Exception:
        finalJobs = []

seen = set()
deduped = []
for job in finalJobs:
    key = job.get("job_link")
    if key in seen:
        continue
    seen.add(key)
    deduped.append(job)
finalJobs = deduped

publish_or_update(finalJobs)

logoUrl = "https://tbcdn.talentbrew.com/company/23251/18994/content/logo-full.png"

publish_logo(company.get("company"), logoUrl)
show_jobs(finalJobs)
