#!/usr/bin/env python3
"""Read-only technical SEO audit for Alpha Nation's public website.

The auditor fetches public HTML and sitemap resources only. It never submits
forms, signs into admin, changes website content, or reads customer records.
"""
from __future__ import annotations

import json
import re
import time
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlparse, urlunparse
from urllib.request import Request, urlopen
from xml.etree import ElementTree

BASE = Path(__file__).resolve().parent
DATA = BASE / "data" / "reports"
DEFAULT_SITE = "https://alpha-ins.aalphanation.workers.dev"
MAX_PAGES = 40
TIMEOUT_SECONDS = 10
USER_AGENT = "AlphaNationTechnicalAudit/1.0 (+https://alpha-ins.aalphanation.workers.dev)"

class PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title = []
        self.in_title = False
        self.description = ""
        self.robots = ""
        self.canonical = ""
        self.h1_count = 0
        self.h1_text = []
        self.in_h1 = False
        self.images = 0
        self.images_without_alt = 0
        self.internal_links = set()
        self.external_links = 0
        self.noindex = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "title":
            self.in_title = True
        elif tag == "h1":
            self.h1_count += 1
            self.in_h1 = True
        elif tag == "img":
            self.images += 1
            if not str(a.get("alt") or "").strip():
                self.images_without_alt += 1
        elif tag == "meta" and str(a.get("name", "")).lower() == "description":
            self.description = str(a.get("content") or "").strip()
        elif tag == "meta" and str(a.get("name", "")).lower() == "robots":
            self.robots = str(a.get("content") or "").strip().lower()
            self.noindex = "noindex" in self.robots
        elif tag == "link" and "canonical" in str(a.get("rel", "")).lower().split():
            self.canonical = str(a.get("href") or "").strip()
        elif tag == "a" and a.get("href"):
            self._add_link(str(a["href"]))

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False
        elif tag == "h1":
            self.in_h1 = False

    def handle_data(self, data):
        value = data.strip()
        if not value:
            return
        if self.in_title:
            self.title.append(value)
        if self.in_h1:
            self.h1_text.append(value)

    def _add_link(self, href):
        parsed = urlparse(href)
        if parsed.scheme in ("mailto", "tel", "javascript"):
            return
        if not parsed.scheme and not parsed.netloc:
            if not href.startswith(("#", "?")):
                self.internal_links.add(href.split("#", 1)[0])
        elif parsed.scheme in ("http", "https"):
            self.external_links += 1

def _fetch(url: str):
    request = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "text/html,application/xml,text/plain;q=0.9,*/*;q=0.5"})
    started = time.monotonic()
    try:
        with urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            body = response.read(2_000_001)
            elapsed = round((time.monotonic() - started) * 1000)
            return {
                "status": response.status,
                "content_type": response.headers.get("Content-Type", ""),
                "elapsed_ms": elapsed,
                "body": body[:2_000_000].decode("utf-8", "replace"),
                "truncated": len(body) > 2_000_000,
            }
    except HTTPError as exc:
        return {"status": exc.code, "content_type": exc.headers.get("Content-Type", ""), "elapsed_ms": round((time.monotonic()-started)*1000), "body": "", "error": "http_error"}
    except (URLError, TimeoutError, OSError):
        return {"status": None, "content_type": "", "elapsed_ms": round((time.monotonic()-started)*1000), "body": "", "error": "network_error"}

def _clean_url(site_url: str, path: str = "") -> str:
    base = site_url.rstrip("/") + "/"
    return urljoin(base, path.lstrip("/"))

def _sitemap_urls(xml_text: str, origin: str):
    try:
        root = ElementTree.fromstring(xml_text)
    except ElementTree.ParseError:
        return []
    found = []
    for node in root.iter():
        if node.tag.rsplit("}", 1)[-1] == "loc" and node.text:
            url = node.text.strip()
            parsed = urlparse(url)
            if parsed.scheme == "https" and parsed.netloc == origin:
                found.append(url)
    return list(dict.fromkeys(found))

def _page_audit(url: str, fetched: dict):
    if fetched.get("status") != 200:
        return {
            "url": url, "http_status": fetched.get("status"),
            "elapsed_ms": fetched.get("elapsed_ms"), "score": 0,
            "findings": [f"Page did not return HTTP 200 ({fetched.get('status') or fetched.get('error', 'unknown error')})."],
        }
    parser = PageParser()
    parser.feed(fetched.get("body", ""))
    title = " ".join(parser.title).strip()
    description = parser.description
    checks = {
        "title_present": bool(title),
        "title_length": 30 <= len(title) <= 65,
        "description_present": bool(description),
        "description_length": 70 <= len(description) <= 170,
        "single_h1": parser.h1_count == 1,
        "canonical_present": bool(parser.canonical),
        "indexable": not parser.noindex,
        "images_have_alt": parser.images_without_alt == 0,
    }
    findings = []
    if not checks["title_present"]:
        findings.append("Missing HTML title.")
    elif not checks["title_length"]:
        findings.append(f"Title is {len(title)} characters; review length and clarity.")
    if not checks["description_present"]:
        findings.append("Missing meta description.")
    elif not checks["description_length"]:
        findings.append(f"Meta description is {len(description)} characters; review length and clarity.")
    if not checks["single_h1"]:
        findings.append(f"Expected one H1 heading; found {parser.h1_count}.")
    if not checks["canonical_present"]:
        findings.append("Missing canonical URL.")
    if not checks["indexable"]:
        findings.append("Page declares noindex; verify that this is intentional.")
    if parser.images_without_alt:
        findings.append(f"{parser.images_without_alt} of {parser.images} images have no alt text.")
    score = round(100 * sum(bool(v) for v in checks.values()) / len(checks))
    return {
        "url": url, "http_status": 200, "elapsed_ms": fetched.get("elapsed_ms"),
        "title": title[:180], "description": description[:240],
        "h1_count": parser.h1_count, "internal_links_found": len(parser.internal_links),
        "images": parser.images, "images_without_alt": parser.images_without_alt,
        "checks": checks, "score": score, "findings": findings,
        "internal_links": sorted(parser.internal_links)[:80],
    }

def run_audit(site_url: str = DEFAULT_SITE, max_pages: int = MAX_PAGES):
    site_url = site_url.rstrip("/")
    parsed_site = urlparse(site_url)
    if parsed_site.scheme != "https" or not parsed_site.netloc:
        raise ValueError("The audit URL must be an HTTPS website.")
    if max_pages < 1 or max_pages > 100:
        raise ValueError("max_pages must be between 1 and 100.")

    generated_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    robots_url = _clean_url(site_url, "robots.txt")
    sitemap_url = _clean_url(site_url, "sitemap.xml")
    robots = _fetch(robots_url)
    sitemap = _fetch(sitemap_url)

    urls = _sitemap_urls(sitemap.get("body", ""), parsed_site.netloc) if sitemap.get("status") == 200 else []
    urls = [site_url + "/"] + [u for u in urls if u.rstrip("/") != site_url]
    urls = list(dict.fromkeys(urls))[:max_pages]

    pages = []
    for url in urls:
        fetched = _fetch(url)
        pages.append(_page_audit(url, fetched))

    page_scores = [p["score"] for p in pages if p.get("http_status") == 200]
    findings = []
    if robots.get("status") != 200:
        findings.append({"severity": "warning", "issue": "robots.txt unavailable or not HTTP 200", "url": robots_url})
    if sitemap.get("status") != 200:
        findings.append({"severity": "warning", "issue": "sitemap.xml unavailable or not HTTP 200", "url": sitemap_url})
    elif not urls:
        findings.append({"severity": "warning", "issue": "Sitemap returned no same-host HTTPS URLs", "url": sitemap_url})
    for page in pages:
        for issue in page.get("findings", []):
            findings.append({"severity": "warning" if page.get("http_status") == 200 else "critical", "issue": issue, "url": page["url"]})

    report = {
        "report_type": "technical_seo_audit",
        "generated_at": generated_at,
        "site": site_url,
        "scope": {"max_pages": max_pages, "pages_checked": len(pages), "source": "public_html_and_sitemap_only"},
        "robots": {"url": robots_url, "http_status": robots.get("status"), "elapsed_ms": robots.get("elapsed_ms")},
        "sitemap": {"url": sitemap_url, "http_status": sitemap.get("status"), "urls_discovered": len(urls)},
        "summary": {
            "pages_returning_200": sum(1 for p in pages if p.get("http_status") == 200),
            "pages_with_errors": sum(1 for p in pages if p.get("http_status") != 200),
            "average_on_page_check_score": round(sum(page_scores) / len(page_scores)) if page_scores else None,
            "finding_count": len(findings),
            "scores_are_rule_based_not_google_rankings": True,
        },
        "findings": findings,
        "pages": pages,
        "privacy": {"customer_records_accessed": False, "forms_submitted": False, "admin_accessed": False},
    }

    DATA.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    output = DATA / f"seo-audit-{stamp}.json"
    output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    latest = DATA / "seo-audit-latest.json"
    latest.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return report

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Read-only Alpha Nation technical SEO audit")
    parser.add_argument("--url", default=DEFAULT_SITE)
    parser.add_argument("--max-pages", type=int, default=MAX_PAGES)
    args = parser.parse_args()
    result = run_audit(args.url, args.max_pages)
    print(json.dumps(result["summary"] | {"report_file": str(DATA / "seo-audit-latest.json")}, indent=2))