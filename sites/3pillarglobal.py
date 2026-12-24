import base64
import html
import json
import os
import re
import shutil
import socket
import struct
import subprocess
import tempfile
import time
import urllib.parse
import urllib.request
from pathlib import Path

from utils import publish_or_update, publish_logo, show_jobs

url = "https://3pillar.darwinbox.com/ms/candidatev2/main/careers/allJobs"
api_url = "https://3pillar.darwinbox.com/ms/candidateapi/job/alljobs?companyId=main"
job_url = "https://3pillar.darwinbox.com/ms/candidatev2/main/careers/jobDetails/{}"
company = {"company": "3PillarGlobal"}
logo = "https://i.imgur.com/SM5d3eE.png"

payload = {
    "companyId": "main",
    "page": 1,
    "sort_option": "new",
    "limit": 100,
    "department": [],
    "location": [],
    "work_mode": [],
    "capabilities": [],
    "job_tags": [],
    "functional_area": [],
    "country": ["Romania"],
    "legal_entities": [],
    "count": 1,
}


def ws_read_exact(conn, size):
    chunks = []
    received = 0
    while received < size:
        chunk = conn.recv(size - received)
        if not chunk:
            raise ConnectionError("WebSocket closed while reading a frame")
        chunks.append(chunk)
        received += len(chunk)
    return b"".join(chunks)


def ws_connect(ws_url):
    parsed = urllib.parse.urlsplit(ws_url)
    conn = socket.create_connection((parsed.hostname, parsed.port or 80), timeout=60)
    key = base64.b64encode(os.urandom(16)).decode()
    path = parsed.path + (f"?{parsed.query}" if parsed.query else "")
    request = (
        f"GET {path} HTTP/1.1\r\n"
        f"Host: {parsed.hostname}:{parsed.port or 80}\r\n"
        "Upgrade: websocket\r\n"
        "Connection: Upgrade\r\n"
        f"Sec-WebSocket-Key: {key}\r\n"
        "Sec-WebSocket-Version: 13\r\n\r\n"
    )
    conn.sendall(request.encode())
    response = b""
    while b"\r\n\r\n" not in response:
        chunk = conn.recv(4096)
        if not chunk:
            raise ConnectionError("WebSocket handshake failed")
        response += chunk
    if b" 101 " not in response.split(b"\r\n", 1)[0]:
        raise ConnectionError(response.decode(errors="replace")[:500])
    return conn


def ws_frame(conn, opcode, data):
    mask = os.urandom(4)
    size = len(data)
    if size < 126:
        header = bytes((0x80 | opcode, 0x80 | size))
    elif size < 65536:
        header = bytes((0x80 | opcode, 0x80 | 126)) + struct.pack("!H", size)
    else:
        header = bytes((0x80 | opcode, 0x80 | 127)) + struct.pack("!Q", size)
    masked = bytes(byte ^ mask[index % 4] for index, byte in enumerate(data))
    conn.sendall(header + mask + masked)


def ws_recv(conn):
    parts = []
    while True:
        first, second = ws_read_exact(conn, 2)
        fin = bool(first & 0x80)
        opcode = first & 0x0F
        size = second & 0x7F
        if size == 126:
            size = struct.unpack("!H", ws_read_exact(conn, 2))[0]
        elif size == 127:
            size = struct.unpack("!Q", ws_read_exact(conn, 8))[0]
        mask = ws_read_exact(conn, 4) if second & 0x80 else None
        data = ws_read_exact(conn, size)
        if mask:
            data = bytes(byte ^ mask[index % 4] for index, byte in enumerate(data))
        if opcode == 0x8:
            raise ConnectionError("WebSocket closed by browser")
        if opcode == 0x9:
            ws_frame(conn, 0xA, data)
            continue
        if opcode in (0x1, 0x2, 0x0):
            parts.append(data)
            if fin:
                return b"".join(parts).decode("utf-8", errors="replace")


def cdp_call(conn, call_id, method, params=None):
    ws_frame(
        conn,
        0x1,
        json.dumps({"id": call_id, "method": method, "params": params or {}}).encode(),
    )
    deadline = time.time() + 90
    while time.time() < deadline:
        message = json.loads(ws_recv(conn))
        if message.get("id") == call_id:
            return message
    raise TimeoutError(f"Chrome DevTools call timed out: {method}")


def browser_data_once():
    browser = next(
        (
            path
            for name in ("google-chrome-stable", "google-chrome", "chromium-browser", "chromium")
            if (path := shutil.which(name))
        ),
        None,
    )
    if browser is None:
        return ""

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile_dir:
        process = subprocess.Popen(
            [
                browser,
                "--headless=new",
                "--no-sandbox",
                "--disable-gpu",
                "--disable-dev-shm-usage",
                "--no-first-run",
                "--host-resolver-rules=MAP accounts.google.com 127.0.0.1",
                "--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
                "--remote-debugging-port=0",
                f"--user-data-dir={profile_dir}",
                url,
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        conn = None
        try:
            port_file = Path(profile_dir) / "DevToolsActivePort"
            deadline = time.time() + 30
            while time.time() < deadline and (not port_file.exists() or port_file.stat().st_size == 0):
                time.sleep(0.2)
            if not port_file.exists():
                return ""
            port = int(port_file.read_text().splitlines()[0])

            targets = []
            deadline = time.time() + 30
            while time.time() < deadline:
                with urllib.request.urlopen(
                    f"http://127.0.0.1:{port}/json/list", timeout=5
                ) as response:
                    targets = json.loads(response.read().decode())
                if any(
                    target.get("type") == "page"
                    and "3pillar.darwinbox.com" in target.get("url", "")
                    for target in targets
                ):
                    break
                time.sleep(0.2)

            page = next(
                (
                    target
                    for target in targets
                    if target.get("type") == "page"
                    and "3pillar.darwinbox.com" in target.get("url", "")
                ),
                None,
            )
            if page is None:
                return ""

            conn = ws_connect(page["webSocketDebuggerUrl"])
            payloads = [payload]
            payload_no_country = dict(payload)
            payload_no_country["country"] = []
            if payload_no_country != payload:
                payloads.append(payload_no_country)

            for request_payload in payloads:
                expression = """
                (async () => {
                  const sleep = (ms) => new Promise(resolve => setTimeout(resolve, ms));
                  if (document.readyState !== 'complete') {
                    await new Promise(resolve => window.addEventListener('load', resolve, {once: true}));
                  }
                  for (let i = 0; i < 15; i++) {
                    const title = (document.title || '').toLowerCase();
                    const blocked = title.includes('just a moment') || title.includes('attention required') || title.includes('cloudflare');
                    if (!blocked && document.cookie.includes('XSRF-TOKEN=')) break;
                    await sleep(2000);
                  }
                  await sleep(1000);
                  const csrf = document.cookie.split('; ').find(cookie => cookie.startsWith('XSRF-TOKEN='));
                  const response = await fetch(%s, {
                    method: 'POST',
                    credentials: 'same-origin',
                    headers: {
                      'Content-Type': 'application/json',
                      'Accept': 'application/json',
                      'Accept-Language': 'en',
                      'X-Requested-With': 'XMLHttpRequest',
                      'X-XSRF-TOKEN': csrf ? decodeURIComponent(csrf.split('=')[1]) : ''
                    },
                    body: %s
                  });
                  const body = await response.text();
                  return JSON.stringify({status: response.status, body: body, title: document.title || ''});
                })()
                """ % (json.dumps(api_url), json.dumps(json.dumps(request_payload)))
                for attempt in range(3):
                    try:
                        result = cdp_call(
                            conn,
                            attempt + 1,
                            "Runtime.evaluate",
                            {"expression": expression, "awaitPromise": True, "returnByValue": True},
                        )
                    except (TimeoutError, ConnectionError):
                        break
                    value = result.get("result", {}).get("result", {}).get("value")
                    if value:
                        parsed = json.loads(value)
                        if parsed.get("status") == 200:
                            body = parsed.get("body", "")
                            try:
                                data = json.loads(body or "{}")
                            except ValueError:
                                data = {}
                            rows = data.get("data") or data.get("jobs") or data.get("allJobs") or []
                            if isinstance(rows, dict):
                                rows = rows.get("jobs") or rows.get("data") or []
                            if rows or request_payload is payloads[-1]:
                                return body
                    time.sleep(3)
            return ""
        except (OSError, ValueError, KeyError, TimeoutError, subprocess.SubprocessError, json.JSONDecodeError):
            return ""
        finally:
            if conn is not None:
                conn.close()
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()


def browser_data():
    for attempt in range(3):
        data = browser_data_once()
        if data:
            return data
        time.sleep(2)
    return ""


try:
    data = json.loads(browser_data() or "{}")
except ValueError:
    data = {}

jobs = data.get("data") or data.get("jobs") or data.get("allJobs") or []
if isinstance(jobs, dict):
    jobs = jobs.get("jobs") or jobs.get("data") or []

final_jobs = []
seen_links = set()
for job in jobs:
    if not isinstance(job, dict):
        continue

    location_parts = " ".join(
        str(job.get(key) or "")
        for key in ("location", "city", "locations", "officelocation_show_arr", "officelocations_without_area", "country")
    )
    country = str(job.get("country") or "")
    if location_parts or country:
        if "romania" not in (location_parts + " " + country).lower():
            continue

    job_title = job.get("title") or job.get("job_title") or job.get("jobTitle") or job.get("designation_display_name") or ""
    job_link = job.get("job_link") or job.get("jobLink") or job.get("apply_url") or job.get("url") or ""
    if not job_link:
        job_id = job.get("id") or job.get("job_id") or job.get("jobId")
        if job_id:
            job_link = job_url.format(job_id)
    if not job_title or not job_link or job_link in seen_links:
        continue
    seen_links.add(job_link)

    location_text = str(job.get("officelocation_show_arr") or job.get("locations") or job.get("location") or job.get("city") or "")
    remote = "Remote" if job.get("is_remote") or "remote" in location_text.lower() else ""
    city = "Cluj-Napoca"
    county = "Cluj"
    if re.search(r"\btimisoara\b|\btimișoara\b", location_text, re.I):
        city, county = "Timisoara", "Timis"
    elif re.search(r"\bbucharest\b|\bbucuresti\b|\bbucurești\b", location_text, re.I):
        city, county = "Bucuresti", "Bucuresti"
    elif re.search(r"\biasi\b|\biași\b", location_text, re.I):
        city, county = "Iasi", "Iasi"
    elif re.search(r"\bcluj\b", location_text, re.I):
        city, county = "Cluj-Napoca", "Cluj"

    final_jobs.append({
        "job_title": html.unescape(re.sub(r"\s+", " ", str(job_title))).strip(),
        "job_link": job_link,
        "company": company.get("company"),
        "country": "Romania",
        "city": city,
        "county": county,
        "remote": remote,
    })

publish_or_update(final_jobs)
publish_logo(company.get("company"), logo)
show_jobs(final_jobs)
