from scraper.Scraper import Scraper
from utils import publish_or_update, publish_logo, show_jobs

company = "evozone"
url = "https://www.evozon.com/careers/"


def _fetch_recruitee_jobs():
    scraper = Scraper()
    scraper.set_headers({"Accept": "application/json", "User-Agent": "Mozilla/5.0"})
    try:
        scraper.get_from_url("https://evozon.recruitee.com/api/offers/", "JSON")
    except Exception:
        return []

    offers = scraper.markup.get("offers") if isinstance(scraper.markup, dict) else []
    jobs = []
    for offer in offers or []:
        title = (offer.get("title") or "").strip()
        link = (offer.get("careers_url") or offer.get("url") or "").strip()
        if not title or not link:
            continue

        city = (offer.get("city") or "Cluj-Napoca").strip() or "Cluj-Napoca"
        remote = bool(offer.get("remote"))
        job = {
            "job_link": link,
            "job_title": title,
            "city": city,
            "county": "Cluj",
            "country": "Romania",
            "company": company,
            "remote": "remote" if remote else [],
        }
        jobs.append(job)
    return jobs


def _fetch_page_jobs():
    scraper = Scraper()
    scraper.get_from_url(url, verify=False)

    jobs = []
    for container in scraper.find_all("div", class_="job-name"):
        anchor = container.find("a")
        if not anchor:
            continue
        link = (anchor.get("href") or "").strip()
        title = anchor.get_text(strip=True)
        if not link or not title:
            continue
        jobs.append(
            {
                "job_link": link,
                "job_title": title,
                "city": "Cluj-Napoca",
                "county": "Cluj",
                "country": "Romania",
                "company": company,
            }
        )
    return jobs


jobs = _fetch_recruitee_jobs()
if not jobs:
    jobs = _fetch_page_jobs()

publish_or_update(jobs)

publish_logo(company, "https://www.evozon.com/wp-content/uploads/2021/03/Group-813.svg")
show_jobs(jobs)
