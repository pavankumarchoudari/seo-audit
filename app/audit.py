"""Glues the pieces together: validate URL -> crawl -> metrics -> score -> action list."""
import ipaddress
import socket
from datetime import datetime, timezone
from urllib.parse import urlparse

import httpx

from app import config, crawler, llm, metrics, scoring


class AuditError(Exception):
    """An error we can explain to the user. `status` is the HTTP code the API returns."""

    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.message, self.status = message, status


def validate_url(raw: str) -> str:
    raw = (raw or "").strip()
    if not raw:
        raise AuditError("url is required")
    if "://" not in raw:
        raw = "https://" + raw          # people type "example.com", not "https://example.com"
    parts = urlparse(raw)
    if parts.scheme not in ("http", "https"):
        raise AuditError(f"Only http and https URLs are supported, got '{parts.scheme}'")
    host = parts.hostname or ""
    if "." not in host and host != "localhost":
        raise AuditError(f"'{raw}' does not look like a website address")
    # Do not let the server be used to reach its own network (important once it is deployed).
    if host == "localhost":
        raise AuditError("Local addresses are not allowed")
    for ip in resolve(host):
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
            raise AuditError("Private or local IP addresses are not allowed")
    return crawler.normalize(raw)


def resolve(host: str) -> list:
    """IP addresses for a host. A literal IP is returned as is. If DNS fails we return []
    and let the crawl report the site as unreachable, which gives a clearer error."""
    try:
        return [ipaddress.ip_address(host)]
    except ValueError:
        pass
    try:
        infos = socket.getaddrinfo(host, None)
    except (socket.gaierror, UnicodeError):
        return []
    return [ipaddress.ip_address(info[4][0].split("%")[0]) for info in infos]


def run_audit(url: str, client: httpx.Client, max_pages: int = config.DEFAULT_MAX_PAGES) -> dict:
    if not 1 <= max_pages <= config.MAX_PAGES_LIMIT:
        raise AuditError(f"max_pages must be between 1 and {config.MAX_PAGES_LIMIT}")
    start_url = validate_url(url)

    crawl = crawler.crawl(start_url, client, max_pages=max_pages)
    first = crawl.pages[0] if crawl.pages else None
    if first is None:
        raise AuditError("robots.txt does not allow crawling this site", status=422)
    if first.status is None:
        raise AuditError(f"Could not reach {start_url} ({first.error})", status=502)
    if not crawl.html_pages:
        raise AuditError(f"{start_url} returned HTTP {first.status} with no HTML page to audit", status=422)

    results = metrics.run_all(crawl)
    notes = []

    if crawl.page_limit_hit:
        notes.append(f"Stopped at the limit of {max_pages} URLs; the site has more. "
                     f"{len(crawl.html_pages)} of them were HTML pages that could be audited.")
    not_audited = [p for p in crawl.pages if p.html is None]
    if not_audited:
        examples = ", ".join(f"{p.url} ({p.status or p.error})" for p in not_audited[:5])
        notes.append(f"{len(not_audited)} crawled URLs could not be audited "
                     f"(error status, not HTML, or did not load): {examples}")
    




    if crawl.blocked_by_robots:
        notes.append(f"{len(crawl.blocked_by_robots)} URLs skipped because robots.txt disallows them.")
    if crawl.unchecked_links:
        notes.append(f"{crawl.unchecked_links} internal links were not status-checked (link-check limit).")
    if len(crawl.html_pages) == 1:
        notes.append("Only one HTML page was found. If the site builds pages with JavaScript, "
                     "this crawler cannot see its links.")

    return {
        "url": start_url,
        "audited_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "pages_crawled": len(crawl.html_pages),
        "links_checked": len(crawl.link_status),
        "overall_score": scoring.overall_score(results),
        "weights": config.WEIGHTS,
        "metrics": results,
        "action_list": llm.action_list(results),
        "notes": notes,
    }


def make_client() -> httpx.Client:
    return httpx.Client(timeout=config.REQUEST_TIMEOUT, headers={"User-Agent": config.USER_AGENT})
