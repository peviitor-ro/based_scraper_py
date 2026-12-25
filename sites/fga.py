import html
import re
import shutil
import subprocess
import tempfile
import time

import requests

from utils import publish_or_update, publish_logo, create_job, show_jobs

url = "https://www.fgaromania.ro/categorie/cariera/"
feed_url = "https://www.fgaromania.ro/feed/?paged={page}"

company = "fga"

feed_item_pattern = re.compile(r"<item>(.*?)</item>", re.S | re.I)
feed_link_pattern = re.compile(r"<link>(.*?)</link>", re.S | re.I)
feed_title_pattern = re.compile(r"<title>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</title>", re.S | re.I)
page_job_pattern = re.compile(
    r'<h5\b[^>]*>\s*<a\b[^>]*href="(https://www\.fgaromania\.ro/anunt-[^"]+)"[^>]*>'
    r"(.*?)</a>\s*</h5>",
    re.S | re.I,
)


def load_feed_jobs():
    pairs = []
    seen = set()
    for page in range(1, 4):
        try:
            response = requests.get(
                feed_url.format(page=page),
                headers={"User-Agent": "Mozilla/5.0"},
                timeout=30,
            )
        except requests.RequestException:
            return None
        if response.status_code != 200 or "<item>" not in response.text:
            return None
        for item in feed_item_pattern.findall(response.text):
            link_match = feed_link_pattern.search(item)
            title_match = feed_title_pattern.search(item)
            if link_match is None:
                continue
            link = html.unescape(link_match.group(1)).strip()
            if not link.startswith("https://www.fgaromania.ro/anunt-") or link in seen:
                continue
            seen.add(link)
            title = (
                html.unescape(re.sub(r"<[^>]+>", "", title_match.group(1))).strip()
                if title_match
                else ""
            )
            pairs.append((link, title))
            if len(pairs) >= 10:
                return pairs
    return pairs


def load_browser_jobs():
    browser = next(
        (
            path
            for name in ("google-chrome", "chromium", "chromium-browser", "google-chrome-stable")
            if (path := shutil.which(name))
        ),
        None,
    )
    if browser is None:
        raise RuntimeError("A Chrome/Chromium browser is required to load the FGA careers page")

    content = ""
    for attempt in range(15):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile_dir:
            result = subprocess.run(
                [
                    browser,
                    "--headless=new",
                    "--no-sandbox",
                    "--disable-gpu",
                    "--disable-dev-shm-usage",
                    "--disable-blink-features=AutomationControlled",
                    "--window-size=1920,1080",
                    "--lang=ro-RO,ro",
                    "--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
                    "--virtual-time-budget=30000",
                    f"--user-data-dir={profile_dir}",
                    "--dump-dom",
                    url,
                ],
                capture_output=True,
                text=True,
                timeout=120,
            )
        if result.returncode == 0:
            content = result.stdout
            if 'href="https://www.fgaromania.ro/anunt-' in content:
                break
            if "Just a moment" not in content and content.strip():
                break
        time.sleep(2)
    else:
        raise RuntimeError("Failed to load the FGA careers page")

    return page_job_pattern.findall(content)


pairs = load_feed_jobs()
if pairs is None:
    pairs = load_browser_jobs()

jobs = []
seen_links = set()
for link, title in pairs:
    if link in seen_links:
        continue
    seen_links.add(link)
    job_title = html.unescape(re.sub(r"<[^>]+>", "", title)).strip()
    if not job_title or job_title == "Nu sunt poziții deschise în acest moment":
        continue
    jobs.append(
        create_job(
            job_title=job_title,
            job_link=link,
            company=company,
            country="Romania",
            city="Bucuresti",
            county="Bucuresti",
        )
    )

publish_or_update(jobs)

publish_logo(
    company, "https://www.fgaromania.ro/wp-content/uploads/2020/06/logo-FGA.png"
)
show_jobs(jobs)
