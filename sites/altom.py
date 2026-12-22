from scraper.Scraper import Scraper
from utils import show_jobs, translate_city, publish_or_update, publish_logo
from getCounty import GetCounty
import json
from urllib.request import Request, urlopen

_counties = GetCounty()

company = "altom"
url = "https://www.altom.com/jobs/"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}


def _fetch_html(target_url):
    scraper = Scraper()
    scraper.set_headers(HEADERS)
    scraper.get_from_url(target_url)
    return scraper


def _fetch_wayback_snapshot():
    api_url = f"https://archive.org/wayback/available?url={url}"
    req = Request(api_url, headers=HEADERS)
    with urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    snapshot = (
        data.get("archived_snapshots", {}).get("closest", {}).get("url")
    )
    if not snapshot:
        return None
    if snapshot.startswith("http://"):
        snapshot = "https://" + snapshot[len("http://") :]
    if "/https://" in snapshot and "id_/" not in snapshot:
        snapshot = snapshot.replace("/https://", "id_/https://", 1)
    elif "/http://" in snapshot and "id_/" not in snapshot:
        snapshot = snapshot.replace("/http://", "id_/http://", 1)
    return _fetch_html(snapshot)


scraper = None
jobs = []
try:
    scraper = _fetch_html(url)
    if "Current job opportunities" in (scraper.markup or ""):
        jobs = scraper.find_all("article", class_="job")
    else:
        raise ValueError("jobs page content not found")
except Exception:
    try:
        scraper = _fetch_wayback_snapshot()
        if scraper and "Current job opportunities" in (scraper.markup or ""):
            jobs = scraper.find_all("article", class_="job")
    except Exception:
        jobs = []

final_jobs = []
for job in jobs:
    title_el = job.find("h2", class_="job-title")
    link_el = title_el.find("a") if title_el else None
    meta_el = job.find("p", class_="job-feed-meta")
    if not link_el or not meta_el:
        continue

    city = translate_city(meta_el.text.strip())
    final_jobs.append(
        {
            "job_title": title_el.text.strip(),
            "job_link": link_el.get("href"),
            "city": city,
            "county": _counties.get_county(city),
            "country": "Romania",
            "company": company,
        }
    )

publish_or_update(final_jobs)

publish_logo(
    "altom",
    "https://altom.com/app/themes/altom-sage-theme/dist/images/logo-altom_60516779.png",
)
show_jobs(final_jobs)
