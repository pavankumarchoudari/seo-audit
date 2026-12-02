"""Turns the crawler's findings into a short, prioritised action list.

The LLM only WRITES advice. It is given the numbers; it never produces them.
Its output is checked, and if the LLM is missing, fails, or returns junk,
a simple rule-based list is used so the audit always works.
"""
import json
import time

import httpx

from app import config

METRIC_NAMES = set(config.WEIGHTS)
MAX_ACTIONS = 5
# Things the crawler never measures. In testing, the LLM kept adding them anyway
# ("start with high-traffic pages", "keyword-rich titles"), so actions mentioning them are dropped.
UNMEASURED_WORDS = ("traffic", "keyword", "backlink", "page speed")


def mentions_unmeasured(text: str) -> bool:
    return any(word in text.lower() for word in UNMEASURED_WORDS)


def findings_for_prompt(metrics: dict) -> dict:
    """A small summary for the LLM: score, pass/fail and up to 3 examples per metric.
    Sending every page would waste tokens and hit free-tier limits."""
    return {
        name: {"score": m["score"], "passed": m["passed"], "summary": m["summary"],
               "rule": m["rule"], "examples": m["details"][:3]}
        for name, m in metrics.items()
    }


PROMPT = """You are helping a marketing manager improve a website's SEO.
Below are audit findings measured by a crawler. Use ONLY these facts.
Do not invent numbers, pages or problems that are not in the findings.
The crawler did NOT measure traffic, keywords, backlinks or page speed, so never mention them.

Findings (JSON):
{findings}

Write at most {n} actions the marketer can do THIS WEEK, most important first.
Prioritise failing metrics with the biggest business impact. Skip metrics that passed.
Reply with JSON only, in this exact shape:
{{"actions": [{{"metric": "<one of {names}>", "action": "<what to do, one sentence>", "why": "<business reason, one sentence>"}}]}}"""


RETRY_STATUSES = {429, 500, 502, 503}   # rate limit or server busy: worth trying again


def call_groq(prompt: str, sleep=time.sleep) -> str:
    """One request to Groq, retried with a growing wait (2s, 4s) if Groq is busy or slow.
    Other errors (bad key = 401, bad request = 400) are not retried: retrying will not fix them."""
    for attempt in range(config.LLM_RETRIES + 1):
        try:
            response = httpx.post(
                config.GROQ_URL,
                headers={"Authorization": f"Bearer {config.GROQ_API_KEY}"},
                json={"model": config.GROQ_MODEL, "temperature": 0.2,
                      "response_format": {"type": "json_object"},
                      "messages": [{"role": "user", "content": prompt}]},
                timeout=30,
            )
            if response.status_code in RETRY_STATUSES and attempt < config.LLM_RETRIES:
                sleep(2 ** (attempt + 1))
                continue
            response.raise_for_status()
            return response.json()["choices"][0]["message"]["content"]
        except httpx.TimeoutException:
            if attempt == config.LLM_RETRIES:
                raise
            sleep(2 ** (attempt + 1))
    raise RuntimeError("unreachable")


def validate_actions(raw: str) -> list[dict]:
    """Keep only well-formed actions about real metrics. Raises ValueError if nothing usable."""
    data = json.loads(raw)
    actions = []
    for item in data.get("actions", []) if isinstance(data, dict) else []:
        if (isinstance(item, dict) and item.get("metric") in METRIC_NAMES
                and isinstance(item.get("action"), str) and item["action"].strip()
                and not mentions_unmeasured(f"{item['action']} {item.get('why', '')}")):
            actions.append({"metric": item["metric"], "action": item["action"].strip(),
                            "why": str(item.get("why", "")).strip()})
    if not actions:
        raise ValueError("LLM returned no usable actions")
    return [{"priority": i + 1, **a} for i, a in enumerate(actions[:MAX_ACTIONS])]


FALLBACK_TEXT = {
    "broken_links": ("Fix or redirect the broken internal links listed in the report.",
                     "Broken links waste visitors and crawl budget, and signal a poorly kept site."),
    "title_meta": ("Rewrite titles to 30-60 characters and meta descriptions to 70-160 on the failing pages.",
                   "These are the text people see in search results; good ones raise click-through."),
    "structured_data": ("Add JSON-LD (Organization on the home page, Product on product pages).",
                        "Structured data helps Google rich results and AI search engines understand the product."),
    "h1": ("Give every failing page exactly one clear H1 that says what the page is about.",
           "The H1 tells search engines and readers the main topic of the page."),
    "image_alt": ("Add short descriptive alt text to the listed images.",
                  "Alt text makes images findable in image search and usable with screen readers."),
}


def fallback_actions(metrics: dict) -> list[dict]:
    """Failing metrics, ordered by how many score points they cost (weight x missing score)."""
    failing = [n for n, m in metrics.items() if not m["passed"]]
    failing.sort(key=lambda n: config.WEIGHTS[n] * (100 - metrics[n]["score"]), reverse=True)
    return [{"priority": i + 1, "metric": n, "action": FALLBACK_TEXT[n][0], "why": FALLBACK_TEXT[n][1]}
            for i, n in enumerate(failing[:MAX_ACTIONS])]


def action_list(metrics: dict) -> dict:
    if not any(not m["passed"] for m in metrics.values()):
        return {"source": "none", "items": [], "note": "All metrics passed; nothing urgent to fix."}
    if not config.GROQ_API_KEY:
        return {"source": "fallback", "items": fallback_actions(metrics), "note": "No GROQ_API_KEY set"}
    prompt = PROMPT.format(findings=json.dumps(findings_for_prompt(metrics), indent=1),
                           n=MAX_ACTIONS, names=sorted(METRIC_NAMES))
    try:
        items = validate_actions(call_groq(prompt))
    except (httpx.HTTPError, ValueError, KeyError) as exc:   # json errors are ValueError too
        return {"source": "fallback", "items": fallback_actions(metrics),
                "note": f"LLM failed ({type(exc).__name__}); used rule-based list"}
    return add_missing_actions(items, metrics)


def add_missing_actions(items: list[dict], metrics: dict) -> dict:
    """Every failing metric must get an action. On zerodha.com image alt text was failing,
    but the LLM's alt-text action was dropped (it talked about traffic), so the marketer got no
    advice about it. Here the rule-based action is added for any failing metric the LLM skipped."""
    covered = {item["metric"] for item in items}
    extra = [a for a in fallback_actions(metrics) if a["metric"] not in covered]
    merged = (items + extra)[:MAX_ACTIONS]
    result = {"source": "llm", "items": [{**a, "priority": i + 1} for i, a in enumerate(merged)]}
    if extra:
        result["note"] = "Rule-based actions added for: " + ", ".join(a["metric"] for a in extra)
    return result
