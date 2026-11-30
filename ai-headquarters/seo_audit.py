#!/usr/bin/env python3
"""Deterministic technical SEO audit for Alpha Nation's public website.

Uses only Python's standard library. It reads public pages and produces a local
JSON report; it never changes the website or publishes content.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
import sys
import tempfile
from typing import Callable
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlparse, urlunparse
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET
import urllib.robotparser

USER_AGENT = "AlphaNationSEOAudit/1.0 (+https://alpha-ins.aalphanation.workers.dev)"
DEFAULT_SITE = "https://alpha-ins.aalphanation.workers.dev"
WORD_RE = re.compile(r"\b[\w'-]{2,}\b", re.UNICODE)


class AuditFetchError(RuntimeError):
    pass


def fetch_text(url: str, timeout: int = 15) -> tuple[int, str]:
    request = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "text/html,application/xml,text/plain,*/*"})
    try:
        with urlopen(request, timeout=timeout) as response:
            raw = response.read(2_000_001)
            if len(raw) > 2_000_000:
                raise AuditFetchError("Response exceeded 2 MB safety limit.")
            charset = response.headers.get_content_charset() or "utf-8"
            return int(response.status), raw.decode(charset, errors="replace")
    except HTTPError as exc:
        return int(exc.code), ""
    except (URLError, TimeoutError, OSError) as exc:
        raise AuditFetchError("Network request failed.") from exc


def canonicalize_url(url: str, base_url: str) -> str | None:
    parsed = urlparse(urljoin(base_url, url))
    base = urlparse(base_url)
    if parsed.scheme not in ("http", "https") or parsed.netloc.lower() != base.netloc.lower():
        return None
    if parsed.username or parsed.password:
        return None
    path = parsed.path or "/"
    if path.startswith("/api") or path.startswith("/admin") or path.startswith("/customer"):
        return None
    return urlunparse((parsed.scheme, parsed.netloc, path, "", "", ""))


class PageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title_parts: list[str] = []
        self.description: str | None = None
        self.robots: str | None = None
        self.canonical: str | None = None
        self.h1_parts: list[list[str]] = []
        self.image_missing_alt = 0
        self.structured_data = 0
        self.body_parts: list[str] = []
        self.internal_links: list[str] = []
        self._in_title = False
        self._in_h1 = False
        self._in_script = False
        self._in_style = False
        self._in_noscript = False
        self._current_h1: list[str] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {key.lower(): value for key, value in attrs}
        tag = tag.lower()
        if tag == "title":
            self._in_title = True
        elif tag == "h1":
            self._in_h1 = True
            self._current_h1 = []
            self.h1_parts.append(self._current_h1)
        elif tag == "script":
            self._in_script = True
            if (values.get("type") or "").lower() == "application/ld+json":
                self.structured_data += 1
        elif tag == "style":
            self._in_style = True
        elif tag == "noscript":
            self._in_noscript = True
        elif tag == "meta":
            name = (values.get("name") or "").lower()
            if name == "description":
                self.description = (values.get("content") or "").strip() or None
            elif name == "robots":
                self.robots = (values.get("content") or "").strip().lower() or None
        elif tag == "link" and "canonical" in (values.get("rel") or "").lower().split():
            self.canonical = (values.get("href") or "").strip() or None
        elif tag == "img" and not (values.get("alt") or "").strip():
            self.image_missing_alt += 1
        elif tag == "a":
            href = (values.get("href") or "").strip()
            if href:
                self.internal_links.append(href)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag == "title":
            self._in_title = False
        elif tag == "h1":
            self._in_h1 = False
            self._current_h1 = None
        elif tag == "script":
            self._in_script = False
        elif tag == "style":
            self._in_style = False
        elif tag == "noscript":
            self._in_noscript = False

    def handle_data(self, data: str) -> None:
        text = data.strip()
        if not text:
            return
        if self._in_title:
            self.title_parts.append(text)
        if self._in_h1 and self._current_h1 is not None:
            self._current_h1.append(text)
        if not (self._in_script or self._in_style or self._in_noscript):
            self.body_parts.append(text)

    def result(self, page_url: str, status: int) -> dict:
        title = " ".join(self.title_parts).strip() or None
        h1s = [" ".join(parts).strip() for parts in self.h1_parts if " ".join(parts).strip()]
        body_text = " ".join(self.body_parts)
        return {
            "url": page_url,
            "http_status": status,
            "title": title,
            "title_length": len(title or ""),
            "meta_description": self.description,
            "description_length": len(self.description or ""),
            "canonical": self.canonical,
            "robots": self.robots,
            "h1_count": len(h1s),
            "h1": h1s,
            "word_count": len(WORD_RE.findall(body_text)),
            "images_missing_alt": self.image_missing_alt,
            "json_ld_blocks": self.structured_data,
            "internal_links": self.internal_links,
        }


def extract_sitemap_urls(xml_text: str, base_url: str, max_pages: int = 80) -> list[str]:
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        raise AuditFetchError("Sitemap XML is invalid.") from exc
    namespace = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    urls: list[str] = []
    root_tag = root.tag.rsplit("}", 1)[-1].lower()
    if root_tag == "sitemapindex":
        child_locations = [node.text or "" for node in root.findall(".//sm:sitemap/sm:loc", namespace)]
        for child in child_locations[:10]:
            try:
                status, child_xml = fetch_text(child)
                if status == 200:
                    urls.extend(extract_sitemap_urls(child_xml, base_url, max_pages - len(urls)))
            except AuditFetchError:
                continue
            if len(urls) >= max_pages:
                break
    else:
        urls = [node.text or "" for node in root.findall(".//sm:url/sm:loc", namespace)]
    normalized = []
    seen = set()
    for item in urls:
        value = canonicalize_url(item, base_url)
        if value and value not in seen:
            seen.add(value)
            normalized.append(value)
        if len(normalized) >= max_pages:
            break
    return normalized


def page_issues(page: dict) -> list[dict]:
    issues: list[dict] = []
    url = page["url"]

    def add(code: str, severity: str, detail: str, action: str) -> None:
        issues.append({"url": url, "code": code, "severity": severity, "detail": detail, "recommended_action": action})

    if page["http_status"] != 200:
        add("http_status", "high", f"Page returned HTTP {page['http_status']}.", "Check routing, deployment and origin errors.")
        return issues
    if not page["title"]:
        add("missing_title", "high", "The page has no HTML title.", "Add a unique, descriptive title for the page's actual topic.")
    elif page["title_length"] < 30 or page["title_length"] > 65:
        add("title_length_review", "low", f"Title length is {page['title_length']} characters.", "Review whether the title clearly describes the page without unnecessary wording.")
    if not page["meta_description"]:
        add("missing_meta_description", "medium", "The page has no meta description.", "Add a unique summary that accurately describes the page.")
    elif page["description_length"] > 170 or page["description_length"] < 70:
        add("description_length_review", "low", f"Meta description length is {page['description_length']} characters.", "Review the summary for clarity and accurate page coverage.")
    if not page["canonical"]:
        add("missing_canonical", "medium", "No canonical URL was found.", "Add a canonical URL that points to the intended page URL.")
    else:
        canonical = canonicalize_url(page["canonical"], url)
        if canonical is None:
            add("external_or_invalid_canonical", "high", "Canonical points outside the verified site origin or is invalid.", "Review the canonical target before allowing indexing.")
        elif canonical.rstrip("/") != url.rstrip("/"):
            add("canonical_mismatch", "medium", "Canonical URL differs from the crawled URL.", "Confirm the canonical target is intentional.")
    robots = page["robots"] or ""
    if "noindex" in robots:
        add("noindex", "high", "The page includes a noindex directive.", "Confirm whether this page is intended to appear in search.")
    if page["h1_count"] == 0:
        add("missing_h1", "medium", "No H1 heading was found.", "Add one clear main heading describing the page.")
    elif page["h1_count"] > 1:
        add("multiple_h1", "low", f"The page has {page['h1_count']} H1 headings.", "Review heading hierarchy and keep one primary page heading where appropriate.")
    if page["images_missing_alt"]:
        add("images_missing_alt", "low", f"{page['images_missing_alt']} images have no alt attribute.", "Add useful alternative text to informative images; use empty alt for decorative images.")
    if page["word_count"] < 100:
        add("content_depth_review", "medium", f"Only {page['word_count']} visible words were detected.", "Review whether the page answers the visitor's likely questions; do not add filler text.")
    if page["json_ld_blocks"] == 0:
        add("structured_data_review", "low", "No JSON-LD block was detected.", "Review whether a valid structured-data type is appropriate for this page; do not add unsupported claims.")
    return issues


def run_audit(
    base_url: str = DEFAULT_SITE,
    max_pages: int = 80,
    timeout: int = 15,
    fetcher: Callable[[str, int], tuple[int, str]] = fetch_text,
) -> dict:
    base = base_url.rstrip("/")
    parsed = urlparse(base)
    if parsed.scheme != "https" or not parsed.hostname:
        raise ValueError("The audit requires a public HTTPS base URL.")
    sitemap_url = base + "/sitemap.xml"
    sitemap_status, sitemap_xml = fetcher(sitemap_url, timeout)
    if sitemap_status != 200:
        raise AuditFetchError(f"Sitemap returned HTTP {sitemap_status}.")
    urls = extract_sitemap_urls(sitemap_xml, base, max_pages)

    robots_url = base + "/robots.txt"
    try:
        robots_status, robots_text = fetcher(robots_url, timeout)
        robots_parser = urllib.robotparser.RobotFileParser()
        robots_parser.set_url(robots_url)
        robots_parser.parse(robots_text.splitlines() if robots_status == 200 else [])
    except AuditFetchError:
        robots_status = 0
        robots_parser = urllib.robotparser.RobotFileParser()
        robots_parser.set_url(robots_url)
        robots_parser.parse([])

    pages = []
    all_issues = []
    for url in urls:
        if not robots_parser.can_fetch(USER_AGENT, url):
            all_issues.append({
                "url": url, "code": "robots_disallowed", "severity": "high",
                "detail": "The audit crawler is disallowed by robots.txt.",
                "recommended_action": "Review robots.txt only if this public page is intended to be crawled.",
            })
            continue
        try:
            status, html = fetcher(url, timeout)
        except AuditFetchError:
            status, html = 0, ""
        parser = PageParser()
        if html:
            parser.feed(html)
        page = parser.result(url, status)
        pages.append(page)
        all_issues.extend(page_issues(page))

    title_counts: dict[str, int] = {}
    description_counts: dict[str, int] = {}
    for page in pages:
        title = (page["title"] or "").lower()
        description = (page["meta_description"] or "").lower()
        if title:
            title_counts[title] = title_counts.get(title, 0) + 1
        if description:
            description_counts[description] = description_counts.get(description, 0) + 1
    for page in pages:
        if page["title"] and title_counts.get(page["title"].lower(), 0) > 1:
            all_issues.append({
                "url": page["url"], "code": "duplicate_title", "severity": "medium",
                "detail": "This title is shared by multiple pages.",
                "recommended_action": "Write a distinct title for each campaign or information page.",
            })
        if page["meta_description"] and description_counts.get(page["meta_description"].lower(), 0) > 1:
            all_issues.append({
                "url": page["url"], "code": "duplicate_description", "severity": "low",
                "detail": "This meta description is shared by multiple pages.",
                "recommended_action": "Write a specific description that accurately reflects this page.",
            })

    counts: dict[str, int] = {}
    for issue in all_issues:
        counts[issue["severity"]] = counts.get(issue["severity"], 0) + 1
    return {
        "report_version": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "website": base,
        "sitemap_url": sitemap_url,
        "robots_url": robots_url,
        "robots_http_status": robots_status,
        "pages_discovered": len(urls),
        "pages_crawled": len(pages),
        "issue_count": len(all_issues),
        "issues_by_severity": counts,
        "pages": pages,
        "issues": all_issues,
        "limitations": [
            "This is a deterministic technical crawl, not a Google ranking report.",
            "Search impressions, clicks, queries and position require authorized Google Search Console data.",
            "A reported issue is a review signal, not proof of a ranking penalty.",
            "The crawler does not edit, publish or change the live website.",
        ],
    }


def default_report_dir() -> Path:
    local = os.environ.get("LOCALAPPDATA")
    root = Path(local) if local else Path.home() / ".local" / "share"
    return root / "AlphaNationAI" / "reports" / "seo"


def write_report(report: dict, output_dir: Path | None = None) -> Path:
    directory = output_dir or default_report_dir()
    directory.mkdir(parents=True, exist_ok=True)
    day = datetime.now(timezone.utc).strftime("%Y%m%d")
    path = directory / f"seo-audit-{day}.json"
    fd, temporary_name = tempfile.mkstemp(prefix="seo-audit-", suffix=".tmp", dir=directory)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(report, handle, indent=2, ensure_ascii=False)
        Path(temporary_name).replace(path)
    finally:
        Path(temporary_name).unlink(missing_ok=True)
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit Alpha Nation public website technical SEO.")
    parser.add_argument("--base-url", default=DEFAULT_SITE)
    parser.add_argument("--max-pages", type=int, default=80)
    parser.add_argument("--timeout", type=int, default=15)
    parser.add_argument("--output-dir", type=Path, default=None)
    args = parser.parse_args(argv)
    try:
        report = run_audit(args.base_url, max_pages=args.max_pages, timeout=args.timeout)
        path = write_report(report, args.output_dir)
    except (ValueError, AuditFetchError, OSError) as exc:
        print("SEO audit failed: " + str(exc), file=sys.stderr)
        return 2
    print(json.dumps({
        "report_path": str(path),
        "pages_discovered": report["pages_discovered"],
        "pages_crawled": report["pages_crawled"],
        "issue_count": report["issue_count"],
        "issues_by_severity": report["issues_by_severity"],
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
