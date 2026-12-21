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
SEARCH_URL = 'https://jobs.kws.com/search/?createNewAlert=false&q=&optionsFacetsDD_country=RO&optionsFacetsDD_city=&optionsFacetsDD_department=&optionsFacetsDD_customfield2=&optionsFacetsDD_customfield4='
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


def build_job(title, link):
    city = extract_city_from_title(title)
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

try:
    fetch_with_retry(scraper, SEARCH_URL)
except (ConnectTimeout, ConnectionError):
    print("Could not connect to the website. Exiting successfully.")
    publish_or_update(jobs)
    publish_logo(company, 'https://rmkcdn.successfactors.com/26823ea3/7e38ad11-136a-4629-bfec-6.svg')
    show_jobs(jobs)
    sys.exit(0)

searchresults_table = scraper.find('table', id='searchresults')
if searchresults_table:
    tbody = searchresults_table.find('tbody')
    jobs_elements = tbody.find_all('tr') if tbody else []
    for job in jobs_elements:
        link_el = job.find('a', class_='jobTitle-link')
        if not link_el:
            continue
        job_title = link_el.get_text(strip=True)
        job_link = 'https://jobs.kws.com' + link_el.get('href', '')
        location_el = job.find('span', class_='jobLocation')
        city = ''
        if location_el:
            city = translate_city(remove_diacritics(location_el.get_text(strip=True).split(',')[0]))
        county = _counties.get_county(city) if city else None
        jobs.append(create_job(
            job_title=job_title,
            job_link=job_link,
            city=city,
            county=county,
            country='Romania',
            company=company,
        ))

# Fallback: Romania careers page may list local jobs not surfaced by the search filter
try:
    page_scraper = Scraper()
    fetch_with_retry(page_scraper, ROMANIA_PAGE_URL)
    for link in page_scraper.find_all('a', href=True):
        href = link.get('href', '').strip()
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
except Exception:
    pass

jobs = dedupe_jobs(jobs)

publish_or_update(jobs)

publish_logo(company, 'https://rmkcdn.successfactors.com/26823ea3/7e38ad11-136a-4629-bfec-6.svg')
show_jobs(jobs)
