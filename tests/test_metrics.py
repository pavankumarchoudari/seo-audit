"""Metric rules, including the exact boundaries from the brief."""
import pytest
from bs4 import BeautifulSoup

from app import config, llm, metrics, scoring
from tests.conftest import page


def soup_pages(*htmls):
    return [(f"https://acme.com/{i}", BeautifulSoup(h, "html.parser")) for i, h in enumerate(htmls)]


@pytest.mark.parametrize("length, ok", [(29, False), (30, True), (60, True), (61, False)])
def test_title_length_boundaries(length, ok):
    result = metrics.title_meta(soup_pages(page("", title="x" * length)))
    assert result["details"][0]["title_ok"] is ok


@pytest.mark.parametrize("length, ok", [(69, False), (70, True), (160, True), (161, False)])
def test_meta_length_boundaries(length, ok):
    result = metrics.title_meta(soup_pages(page("", meta="m" * length)))
    assert result["details"][0]["meta_ok"] is ok


def test_missing_meta_and_whitespace_in_title():
    result = metrics.title_meta(soup_pages(page("", title="  Acme \n\n  Widgets  ", meta=None)))
    d = result["details"][0]
    assert d["title"] == "Acme Widgets" and d["title_length"] == 12
    assert d["meta_present"] is False and d["meta_length"] == 0
    assert result["passed"] is False


def test_title_length_counts_characters_not_bytes():
    telugu = "తెలుగు" * 6   # 36 characters but many more bytes in UTF-8
    result = metrics.title_meta(soup_pages(page("", title=telugu)))
    assert result["details"][0]["title_length"] == len(telugu)


def test_h1_must_be_exactly_one_and_not_empty():
    result = metrics.h1(soup_pages(page("<h1>One</h1>"), page("<h1>A</h1><h1>B</h1>"),
                                   page("<p>none</p>"), page("<h1>  </h1>")))
    assert result["score"] == 25.0
    assert [d["h1_count"] for d in result["details"]] == [2, 0, 1]


def test_alt_text_empty_alt_counts_and_repeated_logo_counted_once():
    logo = '<img src="/logo.png">'
    result = metrics.image_alt(soup_pages(page(logo + '<img src="/a.png" alt="">'), page(logo)))
    assert result["score"] == 50.0            # 2 unique images, only /a.png has alt
    assert result["details"][0]["image"] == "/logo.png"
    assert len(result["details"][0]["found_on"]) == 2


def test_structured_data_handles_graph_and_invalid_json():
    graph = '<script type="application/ld+json">{"@graph":[{"@type":"Product"},{"@type":["WebPage"]}]}</script>'
    broken = '<script type="application/ld+json">{not json</script>'
    result = metrics.structured_data(soup_pages(page("", head_extra=graph), page("", head_extra=broken)))
    assert result["score"] == 50.0
    assert result["schema_types_found"] == ["Product", "WebPage"]


def test_overall_score_is_weighted_average():
    perfect = {name: {"score": 100.0} for name in config.WEIGHTS}
    assert scoring.overall_score(perfect) == 100.0
    perfect["broken_links"]["score"] = 0.0          # weight 25 -> lose 25 points
    assert scoring.overall_score(perfect) == 75.0
    assert sum(config.WEIGHTS.values()) == 100


def test_llm_output_is_validated(monkeypatch):
    monkeypatch.setattr(config, "GROQ_API_KEY", "test-key")
    failing = {name: {"score": 50.0, "passed": False, "summary": "", "rule": "", "details": []}
               for name in config.WEIGHTS}
    # LLM invents a metric that does not exist -> dropped; valid one kept.
    monkeypatch.setattr(llm, "call_groq", lambda prompt:
                        '{"actions":[{"metric":"page_speed","action":"x"},'
                        '{"metric":"h1","action":"Add one H1","why":"clarity"}]}')
    out = llm.action_list(failing)
    assert out["source"] == "llm"
    assert out["items"][0] == {"priority": 1, "metric": "h1", "action": "Add one H1", "why": "clarity"}
    assert "page_speed" not in [a["metric"] for a in out["items"]]

    # LLM returns garbage -> rule-based fallback, audit still works.
    monkeypatch.setattr(llm, "call_groq", lambda prompt: "Sure! Here are some tips...")
    out = llm.action_list(failing)
    assert out["source"] == "fallback" and len(out["items"]) == 5


def test_llm_is_retried_when_groq_is_busy(monkeypatch):
    import httpx
    monkeypatch.setattr(config, "GROQ_API_KEY", "test-key")
    replies = [httpx.Response(429), httpx.Response(503),
               httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]})]
    calls = []

    def fake_post(*args, **kwargs):
        calls.append(1)
        response = replies[len(calls) - 1]
        response.request = httpx.Request("POST", config.GROQ_URL)
        return response

    monkeypatch.setattr(llm.httpx, "post", fake_post)
    waits = []
    assert llm.call_groq("prompt", sleep=waits.append) == "ok"
    assert len(calls) == 3 and waits == [2, 4]


def test_bad_api_key_is_not_retried(monkeypatch):
    import httpx
    monkeypatch.setattr(config, "GROQ_API_KEY", "wrong")
    calls = []

    def fake_post(*args, **kwargs):
        calls.append(1)
        response = httpx.Response(401)
        response.request = httpx.Request("POST", config.GROQ_URL)
        return response

    monkeypatch.setattr(llm.httpx, "post", fake_post)
    with pytest.raises(httpx.HTTPStatusError):
        llm.call_groq("prompt", sleep=lambda s: None)
    assert len(calls) == 1


def test_llm_actions_about_unmeasured_things_are_dropped():
    # Real output seen in testing: the LLM talked about traffic and keywords the crawler never measured.
    raw = ('{"actions":['
           '{"metric":"image_alt","action":"Add alt text, starting with high-traffic pages","why":"x"},'
           '{"metric":"title_meta","action":"Rewrite titles to 30-60 characters","why":"keyword-rich titles rank better"},'
           '{"metric":"h1","action":"Give each page one H1","why":"clearer topic"}]}')
    assert [a["metric"] for a in llm.validate_actions(raw)] == ["h1"]


def test_failing_metric_skipped_by_llm_gets_a_rule_based_action(monkeypatch):
    # Seen on zerodha.com: alt text failed but the LLM's only alt-text action was dropped.
    monkeypatch.setattr(config, "GROQ_API_KEY", "test-key")
    results = {name: {"score": 100.0, "passed": True, "summary": "", "rule": "", "details": []}
               for name in config.WEIGHTS}
    results["h1"].update(score=80.0, passed=False)
    results["image_alt"].update(score=85.0, passed=False)
    monkeypatch.setattr(llm, "call_groq", lambda prompt:
                        '{"actions":[{"metric":"h1","action":"Give each page one H1","why":"clear topic"}]}')
    out = llm.action_list(results)
    assert [a["metric"] for a in out["items"]] == ["h1", "image_alt"]
    assert [a["priority"] for a in out["items"]] == [1, 2]
    assert out["note"] == "Rule-based actions added for: image_alt"


def test_duplicate_titles_are_reported():
    # Seen on zerodha.com: /pricing and /charges have the same title.
    same = "Zerodha brokerage charges, fees & taxes on trading and investing"
    result = metrics.title_meta(soup_pages(page("", title=same), page("", title=same), page("")))
    assert result["duplicate_titles"] == [{"title": same, "pages": ["https://acme.com/0", "https://acme.com/1"]}]
    assert "1 title(s) used on more than one page" in result["summary"]
