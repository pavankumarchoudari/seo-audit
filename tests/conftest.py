"""A fake website served from memory, so tests never touch the real internet."""
import ipaddress

import httpx
import pytest

from app import config

GOOD_TITLE = "Acme Widgets - Fast, Reliable Widgets for Teams"           # 47 chars
GOOD_META = ("Acme makes fast, reliable widgets for small teams. Compare plans, "
             "read customer stories and start a free trial today.")         # 118 chars
SCHEMA = '<script type="application/ld+json">{"@context":"https://schema.org","@type":"Organization"}</script>'


def page(body: str, title: str = GOOD_TITLE, meta: str = GOOD_META, head_extra: str = SCHEMA) -> str:
    meta_tag = f'<meta name="description" content="{meta}">' if meta is not None else ""
    return f"<html><head><title>{title}</title>{meta_tag}{head_extra}</head><body>{body}</body></html>"


def fake_site(routes: dict, head_status: dict | None = None) -> httpx.Client:
    """routes: path -> HTML string, or path -> int status code.
    head_status: path -> status to return for HEAD only (to simulate odd servers)."""
    head_status = head_status or {}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host not in ("acme.com", "www.acme.com"):
            raise AssertionError(f"crawler requested an external URL: {request.url}")
        path = request.url.path
        if request.method == "HEAD" and path in head_status:
            return httpx.Response(head_status[path])
        target = routes.get(path, 404)
        if isinstance(target, int):
            return httpx.Response(target, text="error")
        return httpx.Response(200, html=target)

    return httpx.Client(transport=httpx.MockTransport(handler), base_url="https://acme.com")


@pytest.fixture(autouse=True)
def isolated(monkeypatch, tmp_path):
    """Every test: no real LLM, a fresh empty database, and no real DNS lookups."""
    from app import audit
    monkeypatch.setattr(config, "GROQ_API_KEY", "")
    monkeypatch.setattr(config, "DB_PATH", str(tmp_path / "test.db"))
    real_resolve = audit.resolve

    def fake_resolve(host):
        if host.endswith("acme.com"):
            return [ipaddress.ip_address("93.184.216.34")]   # pretend acme.com is a public site
        return real_resolve(host)
    monkeypatch.setattr(audit, "resolve", fake_resolve)
