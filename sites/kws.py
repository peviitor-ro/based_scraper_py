from scraper.Scraper import Scraper
from utils import (publish_or_update, publish_logo, create_job,
                   show_jobs, translate_city)
from getCounty import GetCounty, remove_diacritics
from requests.exceptions import ConnectTimeout, ConnectionError
import re
import sys
import time
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

_counties = GetCounty()
company = 'KWS'
SEARCH_URL = 'https://jobs.kws.com/search/?q=&sortColumn=referencedate&sortDirection=desc&startrow='
ROMANIA_PAGE_URL = 'https://www.kws.com/ro/ro/despre-noi/cariere/posturi-vacante-in-kws-romania.html'

scraper = Scraper()


def fetch_with_retry(scraper_obj, url, max_retries=2, delay=3):
    last_error = None
    for attempt in range(max_retries):
        try:
            scraper_obj.get_from_url(url, timeout=10, verify=False)
            return True
        except Exception as e:
            last_error = e
            if attempt < max_retries - 1:
                time.sleep(delay)
                delay *= 2
    if last_error:
        raise last_error


def normalize_job_link(href):
    href = (href or '').strip()
    if not href:
        return ''
    if href.startswith('/'):
        return 'https://jobs.kws.com' + href
    return href


def is_job_open(job_url):
    job_scraper = Scraper()
    try:
        job_scraper.get_from_url(job_url, timeout=10, verify=False)
    except Exception:
        return False
    text = job_scraper.get_text(' ', strip=True).lower()
    if 'position has been filled' in text or 'sorry, this position has been filled' in text:
        return False
    return bool(job_scraper.find('a', href=re.compile(r'apply|talentcommunity', re.I)))


def extract_city_from_title(title):
    match = re.search(r'([A-Za-z]+(?:\s+[A-Za-z]+)*)\s+County', title, re.I)
    if match:
        return translate_city(remove_diacritics(match.group(1).strip()))
    return ''


def is_romania_location(location):
    loc = (location or '').lower()
    return 'romania' in loc or 'bucuresti' in loc or 'bucharest' in loc


def parse_city(location):
    if not location:
        return ''
    parts = [p.strip() for p in location.split(',') if p.strip()]
    if not parts:
        return ''
    first = remove_diacritics(parts[0])
    if first.lower() in ('romania', 'ro'):
        return ''
    return translate_city(first)


def build_job(title, link, location=''):
    city = parse_city(location) or extract_city_from_title(title)
    county = _counties.get_county(city) if city else None
    job = create_job(
        job_title=title,
        job_link=link,
        city=city,
        county=county,
        remote='remote' in title.lower(),
        country='Romania',
        company=company,
    )
    if not city:
        job.pop('city', None)
        job.pop('county', None)
    return job


def dedupe_jobs(jobs_list):
    seen = set()
    unique = []
    for job in jobs_list:
        key = job.get('job_link')
        if key in seen:
            continue
        seen.add(key)
        unique.append(job)
    return unique


jobs = []

# Primary source: global search listing filtered for Romania locations.
try:
    for start in range(0, 200, 25):
        page_scraper = Scraper()
        fetch_with_retry(page_scraper, SEARCH_URL + str(start))
        searchresults_table = page_scraper.find('table', id='searchresults')
        if not searchresults_table:
            break
        tbody = searchresults_table.find('tbody')
        rows = tbody.find_all('tr') if tbody else []
        if not rows:
            break
        for row in rows:
            link_el = row.find('a', class_='jobTitle-link')
            if not link_el:
                continue
            location_el = row.find('span', class_='jobLocation')
            location = location_el.get_text(' ', strip=True) if location_el else ''
            if not is_romania_location(location):
                continue
            job_title = link_el.get_text(strip=True)
            job_link = normalize_job_link(link_el.get('href', ''))
            if job_title and job_link:
                jobs.append(build_job(job_title, job_link, location))
        if len(rows) < 25:
            break
except (ConnectTimeout, ConnectionError):
    pass
except Exception:
    pass

# Fallback: Romania careers page may list local jobs not surfaced by the search listing.
try:
    page_scraper = Scraper()
    fetch_with_retry(page_scraper, ROMANIA_PAGE_URL)
    for link in page_scraper.find_all('a', href=True):
        href = normalize_job_link(link.get('href', ''))
        if 'jobs.kws.com/job/' not in href or not is_job_open(href):
            continue
        job_page = Scraper()
        try:
            job_page.get_from_url(href, timeout=10, verify=False)
        except Exception:
            continue
        title_el = job_page.find('title')
        page_title = title_el.get_text(strip=True) if title_el else ''
        page_title = re.sub(r'\s*Job Details\s*\|\s*KWS SAAT SE\s*$', '', page_title, flags=re.I).strip()
        if page_title:
            jobs.append(build_job(page_title, href))
except (ConnectTimeout, ConnectionError):
    pass
except Exception:
    pass

jobs = dedupe_jobs(jobs)

publish_or_update(jobs)

publish_logo(company, 'https://rmkcdn.successfactors.com/26823ea3/7e38ad11-136a-4629-bfec-6.svg')
show_jobs(jobs)
