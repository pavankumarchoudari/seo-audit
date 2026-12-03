"""Crawls one website breadth-first and records the HTTP status of every internal link.

Rules (see DECISIONS.md for why):
- "Internal" = same host as the start URL; "www." is ignored. Subdomains count as external.
- robots.txt is respected.
- At most `max_pages` HTML pages are downloaded and parsed.
- Internal links we did not crawl (page limit reached, or files like PDFs) are still
  status-checked so the broken-link metric covers them, up to `max_link_checks`.
"""
from collections import deque
from dataclasses import dataclass, field
from urllib import robotparser
from urllib.parse import urldefrag, urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

from app import config

# Links to these files are status-checked but never downloaded as pages.
FILE_EXTENSIONS = (".pdf", ".jpg", ".jpeg", ".png", ".gif", ".svg", ".webp", ".zip",
                   ".mp4", ".mp3", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx")


@dataclass
class Page:
    url: str
    status: int | None          # None = the request failed (timeout, DNS error, ...)
    html: str | None = None     # only set for successful HTML pages
    error: str | None = None
    final_url: str | None = None  # where we ended up after redirects


@dataclass
class CrawlResult:
    start_url: str
    pages: list[Page]                                   # every URL we tried to crawl as a page
    link_status: dict[str, int | None]                  # internal link -> status code
    link_sources: dict[str, set[str]]                   # internal link -> pages it was found on
    blocked_by_robots: list[str] = field(default_factory=list)
    page_limit_hit: bool = False
    unchecked_links: int = 0                            # links skipped because of MAX_LINK_CHECKS

    @property
    def html_pages(self) -> list[Page]:
        return [p for p in self.pages if p.html is not None]


def strip_www(host: str) -> str:
    return host[4:] if host.startswith("www.") else host


def normalize(url: str) -> str | None:
    """Remove #fragments, lowercase scheme/host, give an empty path "/", and drop a trailing "/"
    (so /products and /products/ count as one page). None if not http(s)."""
    url, _fragment = urldefrag(url.strip())
    parts = urlparse(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        return None
    path = parts.path.rstrip("/") or "/"
    return parts._replace(scheme=parts.scheme.lower(), netloc=parts.netloc.lower(), path=path).geturl()


def is_internal(url: str, root_host: str) -> bool:
    host = urlparse(url).hostname or ""
    return strip_www(host) == strip_www(root_host)


def is_cloudflare_internal(url: str) -> bool:
    """/cdn-cgi/ paths belong to Cloudflare, not the site. Its email-protection links 404 for bots
    but work in a browser. robots.txt usually blocks them, but on Streamlit Cloud my crawler could not
    read zerodha.com's robots.txt, so they were reported as broken again. Skip them always."""
    return urlparse(url).path.startswith("/cdn-cgi/")


def is_file(url: str) -> bool:
    return urlparse(url).path.lower().endswith(FILE_EXTENSIONS)


def extract_links(html: str, base_url: str) -> list[str]:
    """All http(s) links in <a href>, made absolute. mailto:, tel:, javascript: are dropped by normalize()."""
    soup = BeautifulSoup(html, "html.parser")
    links = []
    for a in soup.find_all("a", href=True):
        url = normalize(urljoin(base_url, a["href"]))
        if url and url not in links:
            links.append(url)
    return links


def load_robots(start_url: str, client: httpx.Client) -> robotparser.RobotFileParser | None:
    """Returns a parser, or None if robots.txt is missing/unreadable (then everything is allowed)."""
    robots_url = urljoin(start_url, "/robots.txt")
    try:
        response = client.get(robots_url, follow_redirects=True)
    except httpx.HTTPError:
        return None
    if response.status_code != 200:
        return None
    parser = robotparser.RobotFileParser()
    parser.parse(response.text.splitlines())
    return parser


def fetch_page(url: str, client: httpx.Client) -> Page:
    try:
        response = client.get(url, follow_redirects=True)
    except httpx.HTTPError as exc:
        return Page(url=url, status=None, error=type(exc).__name__)
    is_html = "text/html" in response.headers.get("content-type", "")
    html = response.text if (response.status_code == 200 and is_html) else None
    return Page(url=url, status=response.status_code, html=html, final_url=str(response.url))


def check_link(url: str, client: httpx.Client) -> int | None:
    """Status code of a link. HEAD first (cheap); if HEAD says error, confirm with GET,
    because some servers answer HEAD with 404/405 even when the page works."""
    try:
        status = client.head(url, follow_redirects=True).status_code
        if status >= 400:
            status = client.get(url, follow_redirects=True).status_code
        return status
    except httpx.HTTPError:
        return None


def crawl(start_url: str, client: httpx.Client,
          max_pages: int = config.DEFAULT_MAX_PAGES,
          max_link_checks: int = config.MAX_LINK_CHECKS) -> CrawlResult:
    start_url = normalize(start_url)
    root_host = urlparse(start_url).hostname
    robots = load_robots(start_url, client)

    result = CrawlResult(start_url=start_url, pages=[], link_status={}, link_sources={})
    queue = deque([start_url])
    queued = {start_url}

    while queue:
        if len(result.pages) >= max_pages:
            result.page_limit_hit = True
            break
        url = queue.popleft()
        if robots and not robots.can_fetch(config.USER_AGENT, url):
            result.blocked_by_robots.append(url)
            continue

        page = fetch_page(url, client)
        result.pages.append(page)
        result.link_status[url] = page.status
        if len(result.pages) == 1 and page.final_url:
            # The home page may redirect (http -> https, or to another domain).
            # Treat the domain we land on as "the site".
            root_host = urlparse(page.final_url).hostname
        if page.html is None:
            continue

        # Relative links are resolved against the URL after redirects.
        for link in extract_links(page.html, page.final_url or url):
            if not is_internal(link, root_host) or is_cloudflare_internal(link):
                continue  # external links and Cloudflare's own URLs are out of scope
            result.link_sources.setdefault(link, set()).add(url)
            if link not in queued and not is_file(link):
                queued.add(link)
                queue.append(link)

    # Status-check internal links that were found but not crawled as pages.
    # robots.txt applies here too: on zerodha.com, /cdn-cgi/ is disallowed and returns 404 to bots,
    # so checking it reported a "broken" link that works fine for visitors.
    to_check = []
    for link in result.link_sources:
        if link in result.link_status or link in result.blocked_by_robots:
            continue
        if robots and not robots.can_fetch(config.USER_AGENT, link):
            result.blocked_by_robots.append(link)
            continue
        to_check.append(link)
    for link in to_check[:max_link_checks]:
        result.link_status[link] = check_link(link, client)
    result.unchecked_links = max(0, len(to_check) - max_link_checks)
    return result
