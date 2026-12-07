#!/usr/bin/env python3
"""Read-only check of each catalog opt-out URL and homepage.

GET only. Redirects are followed one hop at a time so the chain is recorded.
No form is submitted, no account is created, and no email is sent. A 403,
429, or challenge page is blocked, not dead.
"""

from __future__ import annotations

import sys
from pathlib import Path

_here = Path(__file__).resolve().parent
_scripts = _here if (_here / "bootstrap_path.py").exists() else _here.parent
if str(_scripts) not in sys.path:
    sys.path.insert(0, str(_scripts))
import bootstrap_path

bootstrap_path.install()

import json
import re
import socket
import ssl
import threading
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener

from catalog import ROOT, load_catalog

OUT_LOG = ROOT / "research" / "evidence" / "link-check.jsonl"
USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
TIMEOUT = 15
MAX_BYTES = 60_000
WORKERS = 6
HOST_DELAY = 0.5
MAX_HOPS = 8

TITLE_RE = re.compile(r"<title[^>]*>(.*?)</title>", re.I | re.S)
CHALLENGE_MARKERS = (
    "just a moment",
    "attention required",
    "cf-browser-verification",
    "verify you are human",
    "checking your browser",
    "enable javascript and cookies",
    "sorry, you have been blocked",
    "access denied",
    "cloudflare",
)
PARKED_MARKERS = (
    "domain is for sale",
    "buy this domain",
    "this domain may be for sale",
    "this domain is for sale",
    "forsale.godaddy.com",
    "hugedomains",
    "sedoparking",
    "afternic",
    "dan.com",
    "parked domain",
    "domain parking",
    "website is for sale",
)
DEFUNCT_MARKERS = (
    "this service has been discontinued",
    "site indisponible",
    "account suspended",
    "this site is no longer",
    "no longer available",
    "domain has expired",
)


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class HostGate:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._next: dict[str, float] = {}

    def wait(self, url: str) -> None:
        host = (urlparse(url).hostname or "").lower()
        with self._lock:
            now = time.monotonic()
            ready = self._next.get(host, now)
            delay = max(0.0, ready - now)
            self._next[host] = max(now, ready) + HOST_DELAY
        if delay:
            time.sleep(delay)


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _opener():
    return build_opener(_NoRedirect)


def dns_status(host: str) -> str:
    if not host:
        return "no_host"
    try:
        socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
        return "ok"
    except socket.gaierror as exc:
        text = str(exc).lower()
        if "name or service not known" in text or "nodename nor servname" in text or "nxdomain" in text:
            return "nxdomain"
        return "dns_error: " + type(exc).__name__ + ": " + str(exc)[:160]
    except Exception as exc:
        return "dns_error: " + type(exc).__name__ + ": " + str(exc)[:160]


def fetch_once(url: str, gate: HostGate) -> dict:
    gate.wait(url)
    request = Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8",
        },
        method="GET",
    )
    context = ssl.create_default_context()
    started = time.monotonic()
    try:
        response = _opener().open(request, timeout=TIMEOUT)
        # A redirect handler that returns None raises HTTPError instead.
        status = getattr(response, "status", None) or response.getcode()
        final_url = response.geturl()
        headers = response.headers
        raw = response.read(MAX_BYTES)
        content_type = (headers.get("Content-Type") or "").lower()
        location = headers.get("Location")
        error = None
    except HTTPError as exc:
        status = exc.code
        final_url = exc.geturl() or url
        headers = exc.headers
        location = headers.get("Location") if headers else None
        try:
            raw = exc.read(MAX_BYTES)
        except Exception:
            raw = b""
        content_type = (headers.get("Content-Type") or "").lower() if headers else ""
        error = None
    except Exception as exc:
        return {
            "url": url,
            "http_status": None,
            "location": None,
            "content_type": None,
            "title": "",
            "text_sample": "",
            "error": type(exc).__name__ + ": " + str(exc)[:240],
            "elapsed_ms": int((time.monotonic() - started) * 1000),
        }
    text = raw.decode("utf-8", errors="replace")
    title_match = TITLE_RE.search(text)
    title = " ".join(title_match.group(1).split())[:180] if title_match else ""
    return {
        "url": url,
        "http_status": status,
        "location": urljoin(url, location) if location else None,
        "content_type": content_type[:120],
        "title": title,
        "text_sample": " ".join(text.split())[:360],
        "error": error,
        "elapsed_ms": int((time.monotonic() - started) * 1000),
    }


def follow(url: str, gate: HostGate) -> dict:
    chain = []
    current = url
    seen = set()
    last = None
    for _ in range(MAX_HOPS + 1):
        if current in seen:
            return _pack(url, chain, last, "redirect_loop")
        seen.add(current)
        last = fetch_once(current, gate)
        status = last.get("http_status")
        chain.append(
            {
                "url": current,
                "http_status": status,
                "location": last.get("location"),
                "error": last.get("error"),
            }
        )
        if status in {301, 302, 303, 307, 308} and last.get("location"):
            current = last["location"]
            continue
        break
    else:
        return _pack(url, chain, last, "too_many_redirects")
    return _pack(url, chain, last, None)


def _pack(url: str, chain: list, last: dict | None, loop_error: str | None) -> dict:
    last = last or {}
    text = (last.get("text_sample") or "").lower()
    title = last.get("title") or ""
    final_url = chain[-1]["url"] if chain else url
    if loop_error:
        quality = "error"
    else:
        quality = _quality(last.get("http_status"), last.get("content_type") or "", text, title)
    flags = []
    blob = (final_url + " " + title + " " + text).lower()
    if any(marker in blob for marker in PARKED_MARKERS):
        flags.append("parked")
    if any(marker in blob for marker in DEFUNCT_MARKERS):
        flags.append("defunct_text")
    if any(marker in blob for marker in CHALLENGE_MARKERS) or last.get("http_status") in {401, 403, 429, 503}:
        flags.append("blocked")
    return {
        "url": url,
        "checked_at": utc_now(),
        "http_status": last.get("http_status"),
        "final_url": final_url,
        "redirects": max(0, len(chain) - 1),
        "chain": chain,
        "title": title,
        "content_type": last.get("content_type"),
        "text_sample": last.get("text_sample") or "",
        "content_quality": quality,
        "flags": flags,
        "error": loop_error or last.get("error"),
    }


def _quality(status, content_type: str, text: str, title: str) -> str:
    if status is None:
        return "error"
    lowered = text.lower()
    titled = title.lower()
    if status in {404, 410}:
        return "missing"
    if status in {401, 403, 429, 503} or any(marker in lowered or marker in titled for marker in CHALLENGE_MARKERS):
        return "challenge"
    if "html" not in content_type and not lowered.lstrip().startswith("<!") and "<html" not in lowered[:200]:
        if status and status >= 400:
            return "error"
        return "non_html"
    if len(text) < 80 and status and status < 400:
        return "empty_shell"
    if status >= 400:
        return "error"
    return "readable"


def homepage_for(domain: str) -> str:
    host = domain.strip().lower()
    if host.startswith("http://") or host.startswith("https://"):
        return host
    return f"https://{host}/"


def main() -> None:
    rows = load_catalog()
    jobs: dict[str, str] = {}
    for row in rows:
        jobs[row["url"]] = "opt_out"
        jobs.setdefault(homepage_for(row["domain"]), "homepage")
    gate = HostGate()
    results = []
    started = time.monotonic()
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        futures = {pool.submit(follow, url, gate): (url, kind) for url, kind in jobs.items()}
        done = 0
        total = len(futures)
        for future in as_completed(futures):
            url, kind = futures[future]
            try:
                item = future.result()
            except Exception as exc:
                item = {
                    "url": url,
                    "checked_at": utc_now(),
                    "http_status": None,
                    "final_url": None,
                    "redirects": 0,
                    "chain": [],
                    "title": "",
                    "content_type": None,
                    "text_sample": "",
                    "content_quality": "error",
                    "flags": [],
                    "error": type(exc).__name__ + ": " + str(exc)[:240],
                }
            item["kind"] = kind
            host = urlparse(url).hostname or ""
            if item.get("http_status") is None:
                item["dns"] = dns_status(host)
            else:
                item["dns"] = "ok"
            results.append(item)
            done += 1
            if done % 40 == 0 or done == total:
                print(f"checked {done}/{total} in {int(time.monotonic() - started)}s", flush=True)
    results.sort(key=lambda item: (item.get("kind") or "", item.get("url") or ""))
    OUT_LOG.parent.mkdir(parents=True, exist_ok=True)
    with OUT_LOG.open("w", encoding="utf-8") as handle:
        for item in results:
            handle.write(json.dumps(item, ensure_ascii=False) + "\n")
    print(f"wrote {OUT_LOG} ({len(results)} urls)", flush=True)


if __name__ == "__main__":
    main()
