"""The five SEO metrics. Each function only reads crawl data and returns plain numbers - no LLM here.

Every metric returns the same shape:
    {"score": 0-100, "passed": bool, "summary": str, "rule": str, "details": [...]}
"""
import json

from bs4 import BeautifulSoup

from app.crawler import CrawlResult

TITLE_MIN, TITLE_MAX = 30, 60
META_MIN, META_MAX = 70, 160
ALT_PASS_PERCENT = 90
SCHEMA_PASS_PERCENT = 80


def clean_text(text: str | None) -> str:
    """Collapse whitespace/newlines, the way search engines display titles."""
    return " ".join((text or "").split())


def percent(part: int, whole: int) -> float:
    return round(100 * part / whole, 1) if whole else 100.0


def parse_pages(crawl: CrawlResult) -> list[tuple[str, BeautifulSoup]]:
    return [(p.url, BeautifulSoup(p.html, "html.parser")) for p in crawl.html_pages]


# 1. Title and meta description (mandatory)
def title_meta(pages) -> dict:
    details, checks_passed = [], 0
    for url, soup in pages:
        title = clean_text(soup.title.get_text() if soup.title else None)
        meta_tag = soup.find("meta", attrs={"name": lambda v: v and v.lower() == "description"})
        meta = clean_text(meta_tag.get("content") if meta_tag else None)
        # len() counts characters, not bytes, so Telugu/Hindi titles are measured correctly.
        title_ok = TITLE_MIN <= len(title) <= TITLE_MAX
        meta_ok = META_MIN <= len(meta) <= META_MAX
        checks_passed += title_ok + meta_ok
        details.append({
            "page": url,
            "title": title, "title_length": len(title), "title_present": bool(title), "title_ok": title_ok,
            "meta_description": meta, "meta_length": len(meta), "meta_present": bool(meta), "meta_ok": meta_ok,
        })
    failing = sum(1 for d in details if not (d["title_ok"] and d["meta_ok"]))
    # Same title on different pages confuses search engines about which page to show.
    # Found on zerodha.com: /pricing and /charges share one title. Reported, not scored.
    pages_by_title = {}
    for d in details:
        if d["title"]:
            pages_by_title.setdefault(d["title"], []).append(d["page"])
    duplicates = [{"title": t, "pages": p} for t, p in pages_by_title.items() if len(p) > 1]
    summary = f"{failing} of {len(details)} pages fail the title or meta description rule"
    if duplicates:
        summary += f"; {len(duplicates)} title(s) used on more than one page"
    return {
        "score": percent(checks_passed, 2 * len(details)),
        "passed": failing == 0,
        "summary": summary,
        "duplicate_titles": duplicates,
        "rule": f"Title {TITLE_MIN}-{TITLE_MAX} characters; meta description {META_MIN}-{META_MAX} characters",
        "details": details,
    }


# 2. Broken internal links (mandatory)
def broken_links(crawl: CrawlResult) -> dict:
    broken, unreachable = [], []
    for link, status in crawl.link_status.items():
        found_on = sorted(crawl.link_sources.get(link, [])) or ["(start URL)"]
        if status is None:
            unreachable.append({"link": link, "found_on": found_on})
        elif status >= 400:
            broken.append({"link": link, "status": status, "found_on": found_on})
    checked = len(crawl.link_status)
    summary = f"{len(broken)} broken internal links out of {checked} checked"
    if unreachable:
        summary += f"; {len(unreachable)} more could not be reached (timeout/network), not counted as broken"
    return {
        "score": percent(checked - len(broken), checked),
        "passed": not broken,
        "summary": summary,
        "rule": "Zero internal links returning HTTP 4xx or 5xx",
        "details": broken,
        "unreachable": unreachable,
    }


# 3. Exactly one H1 per page (my choice)
def h1(pages) -> dict:
    details = []
    for url, soup in pages:
        texts = [clean_text(tag.get_text()) for tag in soup.find_all("h1")]
        ok = len(texts) == 1 and texts[0] != ""
        details.append({"page": url, "h1_count": len(texts), "h1_text": texts, "ok": ok})
    good = sum(d["ok"] for d in details)
    return {
        "score": percent(good, len(details)),
        "passed": good == len(details),
        "summary": f"{len(details) - good} of {len(details)} pages do not have exactly one non-empty H1",
        "rule": "Every page has exactly one non-empty <h1>",
        "details": [d for d in details if not d["ok"]],
    }


# 4. Image alt text (my choice)
def image_alt(pages) -> dict:
    images = {}  # src -> has_alt. Same logo on every page is counted once.
    missing_on = {}
    for url, soup in pages:
        for img in soup.find_all("img"):
            src = img.get("src") or img.get("data-src") or "(no src)"
            # alt="" is allowed: it is the correct way to mark a decorative image.
            has_alt = img.has_attr("alt")
            images[src] = images.get(src, False) or has_alt
            if not has_alt:
                missing_on.setdefault(src, set()).add(url)
    with_alt = sum(images.values())
    score = percent(with_alt, len(images))
    return {
        "score": score,
        "passed": score >= ALT_PASS_PERCENT,
        "summary": f"{len(images) - with_alt} of {len(images)} unique images have no alt attribute",
        "rule": f"At least {ALT_PASS_PERCENT}% of unique images have an alt attribute",
        "details": [{"image": src, "found_on": sorted(missing_on[src])}
                    for src, ok in images.items() if not ok],
    }


def _schema_types(data) -> list[str]:
    """Collect @type values from JSON-LD, which can be a dict, a list, or a dict with @graph."""
    if isinstance(data, list):
        return [t for item in data for t in _schema_types(item)]
    if not isinstance(data, dict):
        return []
    found = data.get("@type", [])
    found = found if isinstance(found, list) else [found]
    return [str(t) for t in found] + _schema_types(data.get("@graph", []))


# 5. Structured data / JSON-LD (my choice - helps AI search engines and rich results)
def structured_data(pages) -> dict:
    details, all_types = [], set()
    for url, soup in pages:
        types, invalid_blocks = [], 0
        for script in soup.find_all("script", type="application/ld+json"):
            try:
                types += _schema_types(json.loads(script.string or ""))
            except json.JSONDecodeError:
                invalid_blocks += 1
        all_types.update(types)
        details.append({"page": url, "schema_types": types, "invalid_blocks": invalid_blocks,
                        "ok": bool(types)})
    good = sum(d["ok"] for d in details)
    score = percent(good, len(details))
    return {
        "score": score,
        "passed": score >= SCHEMA_PASS_PERCENT,
        "summary": f"{good} of {len(details)} pages have valid JSON-LD structured data",
        "rule": f"At least {SCHEMA_PASS_PERCENT}% of pages have valid JSON-LD",
        "schema_types_found": sorted(all_types),
        "details": [d for d in details if not d["ok"] or d["invalid_blocks"]],
    }


def run_all(crawl: CrawlResult) -> dict:
    pages = parse_pages(crawl)
    return {
        "title_meta": title_meta(pages),
        "broken_links": broken_links(crawl),
        "h1": h1(pages),
        "image_alt": image_alt(pages),
        "structured_data": structured_data(pages),
    }
