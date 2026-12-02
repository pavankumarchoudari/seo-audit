"""API tests: valid audits and clear errors for invalid input."""
import pytest
from fastapi.testclient import TestClient

from app.main import app, get_client
from tests.conftest import fake_site, page

SITE = {
    "/": page('<h1>Acme</h1><a href="/pricing">Pricing</a><a href="/old">Old</a>'
              '<a href="https://twitter.com/acme">Twitter</a><img src="/logo.png" alt="Acme logo">'),
    "/pricing": page("<h1>Pricing</h1><a href='/'>Home</a>"),
    "/old": 404,
    "/robots.txt": 404,
}


@pytest.fixture
def api():
    app.dependency_overrides[get_client] = lambda: fake_site(SITE)
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_valid_audit_returns_all_five_metrics_and_score(api):
    r = api.post("/audit", json={"url": "https://acme.com"})
    assert r.status_code == 200
    body = r.json()
    assert set(body["metrics"]) == {"title_meta", "broken_links", "h1", "image_alt", "structured_data"}
    assert 0 <= body["overall_score"] <= 100
    assert body["pages_crawled"] == 2
    assert body["metrics"]["broken_links"]["details"] == [
        {"link": "https://acme.com/old", "status": 404, "found_on": ["https://acme.com/"]}]
    # The one failing metric must show up in the action list.
    assert [a["metric"] for a in body["action_list"]["items"]] == ["broken_links"]


def test_url_without_scheme_is_accepted(api):
    r = api.post("/audit", json={"url": "acme.com"})
    assert r.status_code == 200
    assert r.json()["url"] == "https://acme.com/"


@pytest.mark.parametrize("bad_url, expected", [
    ("", "url is required"),
    ("ftp://acme.com", "Only http and https"),
    ("not a website", "does not look like a website"),
    ("http://localhost:8000", "Local addresses"),
    ("http://192.168.1.10", "Private or local IP"),
])
def test_invalid_urls_get_clear_400_errors(api, bad_url, expected):
    r = api.post("/audit", json={"url": bad_url})
    assert r.status_code == 400
    assert expected in r.json()["error"]


def test_missing_url_field_gives_readable_error(api):
    r = api.post("/audit", json={})
    assert r.status_code == 400
    assert r.json()["error"].startswith("url:")


@pytest.mark.parametrize("pages", [0, 101])
def test_max_pages_out_of_range_is_rejected(api, pages):
    r = api.post("/audit", json={"url": "acme.com", "max_pages": pages})
    assert r.status_code == 400
    assert "max_pages" in r.json()["error"]


def test_site_that_is_down_returns_502():
    import httpx

    def down(_request):
        raise httpx.ConnectError("connection refused")

    app.dependency_overrides[get_client] = lambda: httpx.Client(transport=httpx.MockTransport(down))
    try:
        r = TestClient(app).post("/audit", json={"url": "https://acme.com"})
    finally:
        app.dependency_overrides.clear()
    assert r.status_code == 502
    assert "Could not reach" in r.json()["error"]


def test_health(api):
    assert api.get("/health").json()["status"] == "ok"


def test_audits_are_saved_and_can_be_read_back(api):
    first = api.post("/audit", json={"url": "https://acme.com"}).json()
    listed = api.get("/audits").json()
    assert [row["id"] for row in listed] == [first["id"]]
    assert listed[0]["overall_score"] == first["overall_score"]
    again = api.get(f"/audits/{first['id']}").json()
    assert again["metrics"] == first["metrics"]


def test_unknown_audit_id_is_404(api):
    r = api.get("/audits/999")
    assert r.status_code == 404
    assert r.json() == {"error": "No audit with id 999"}


def test_hostname_pointing_to_private_ip_is_rejected(api, monkeypatch):
    # Edge case: a normal-looking domain whose DNS points inside the server's network.
    import ipaddress
    from app import audit
    monkeypatch.setattr(audit, "resolve", lambda host: [ipaddress.ip_address("10.0.0.5")])
    r = api.post("/audit", json={"url": "https://internal.example.com"})
    assert r.status_code == 400
    assert "Private" in r.json()["error"]


def test_api_docs_show_the_real_error_format(api):
    responses = api.get("/openapi.json").json()["paths"]["/audit"]["post"]["responses"]
    assert {"400", "422", "502"} <= set(responses)
    assert "detail" not in str(responses["422"])



def test_notes_explain_pages_that_could_not_be_audited(api):
    # /old is a 404, so 3 URLs are crawled but only 2 are audited. The notes must say why.
    body = api.post("/audit", json={"url": "https://acme.com"}).json()
    assert body["pages_crawled"] == 2
    assert any("1 crawled URLs could not be audited" in n and "https://acme.com/old (404)" in n
               for n in body["notes"])