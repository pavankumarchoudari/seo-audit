"""Crawler behaviour: what counts as internal, robots.txt, limits and odd servers."""
from app.crawler import crawl, normalize
from tests.conftest import fake_site, page


def test_fragments_and_case_do_not_create_duplicate_pages():
    assert normalize("HTTPS://Acme.com/About#team") == "https://acme.com/About"
    assert normalize("https://acme.com") == "https://acme.com/"
    assert normalize("mailto:hi@acme.com") is None


def test_trailing_slash_does_not_create_duplicate_pages():
    # Seen on zerodha.com: /products and /products/ were audited as two separate pages.
    assert normalize("https://acme.com/products/") == normalize("https://acme.com/products")
    site = {"/": page('<a href="/products">a</a><a href="/products/">b</a>'),
            "/products": page("<h1>Products</h1>")}
    result = crawl("https://acme.com/", fake_site(site))
    assert [p.url for p in result.pages] == ["https://acme.com/", "https://acme.com/products"]


def test_external_links_and_subdomains_are_not_crawled():
    site = {"/": page('<a href="https://blog.acme-other.com/x">x</a><a href="https://www.acme.com/about">about</a>'),
            "/about": page("<h1>About</h1>")}
    # fake_site raises if anything outside acme.com is requested
    result = crawl("https://acme.com/", fake_site(site))
    assert [p.url for p in result.pages] == ["https://acme.com/", "https://www.acme.com/about"]


def test_robots_txt_disallow_is_respected():
    site = {"/robots.txt": "User-agent: *\nDisallow: /private",
            "/": page('<a href="/private/x">secret</a><a href="/public">public</a>'),
            "/public": page("<h1>Public</h1>")}
    result = crawl("https://acme.com/", fake_site(site))
    assert "https://acme.com/private/x" in result.blocked_by_robots
    assert "https://acme.com/private/x" not in result.link_status


def test_robots_txt_is_respected_for_leftover_link_checks_too():
    # Seen on zerodha.com: a robots.txt-blocked link was still status-checked after the
    # page limit and reported as broken.
    site = {"/robots.txt": "User-agent: *\nDisallow: /private/",
            "/": page('<a href="/about">about</a><a href="/private/report">report</a>'),
            "/about": page("<h1>About</h1>")}
    result = crawl("https://acme.com/", fake_site(site), max_pages=1)
    assert "https://acme.com/private/report" not in result.link_status
    assert "https://acme.com/private/report" in result.blocked_by_robots
    assert result.link_status["https://acme.com/about"] == 200


def test_cloudflare_cdn_cgi_links_are_skipped_even_without_robots_txt():
    # Seen in my demo on Streamlit Cloud: robots.txt could not be read there,
    # so the cdn-cgi email link was reported as a broken 404 again.
    site = {"/": page('<a href="/cdn-cgi/l/email-protection#abc">email</a><a href="/about">about</a>'),
            "/about": page("<h1>About</h1>")}   # no robots.txt: it returns 404
    result = crawl("https://acme.com/", fake_site(site))
    assert not any("cdn-cgi" in link for link in result.link_status)
    assert result.link_status["https://acme.com/about"] == 200


def test_page_limit_still_status_checks_uncrawled_links():
    links = "".join(f'<a href="/p{i}">p{i}</a>' for i in range(5))
    site = {"/": page(links), **{f"/p{i}": page("<h1>p</h1>") for i in range(4)}}  # /p4 is a 404
    result = crawl("https://acme.com/", fake_site(site), max_pages=2)
    assert result.page_limit_hit
    assert len(result.pages) == 2
    assert result.link_status["https://acme.com/p4"] == 404   # checked even though not crawled


def test_head_not_allowed_falls_back_to_get():
    # Edge case: server answers HEAD with 405 but the page is fine with GET.
    site = {"/": page('<a href="/report.pdf">pdf</a>'), "/report.pdf": page("pdf")}
    result = crawl("https://acme.com/", fake_site(site, head_status={"/report.pdf": 405}))
    assert result.link_status["https://acme.com/report.pdf"] == 200


def test_pdf_links_are_checked_but_not_crawled_as_pages():
    site = {"/": page('<a href="/brochure.pdf">pdf</a>'), "/brochure.pdf": page("pdf")}
    result = crawl("https://acme.com/", fake_site(site))
    assert [p.url for p in result.pages] == ["https://acme.com/"]
    assert "https://acme.com/brochure.pdf" in result.link_status
