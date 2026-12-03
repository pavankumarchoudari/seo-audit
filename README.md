# SEO Audit

Enter a product website URL. The app crawls the site, measures 5 SEO metrics, gives an overall score out of 100, and uses an LLM to write a short action list a marketer can act on this week.

All numbers come from the crawler. The LLM only writes the advice text, and its reply is checked before it is shown.

**Live demo:** https://pavankumar-seo-audit.streamlit.app/

**Demo video:** https://drive.google.com/file/d/1gpNpRk0xTFiSMckM8apED0jzLF4iuZ72/view?usp=sharing

**Quick start:** `pip install -r requirements.txt`, put `GROQ_API_KEY=...` in `.env`, then `streamlit run streamlit_app.py`. Tests: `pytest` (46 tests).

## How the brief maps to the code

| Brief asks for | Where |
|---|---|
| Crawl the site | `app/crawler.py` |
| Title and meta description length per page | `app/metrics.py` → `title_meta()` |
| Broken internal links (4xx/5xx) with the page they were found on | `app/metrics.py` → `broken_links()` |
| Three more metrics of my choice | `h1()`, `image_alt()`, `structured_data()` in `app/metrics.py`; reasons in DECISIONS.md |
| Overall SEO score | `app/scoring.py`, weights in `app/config.py` |
| LLM action list, numbers not from the LLM | `app/llm.py` |
| API returning JSON with clear errors | `app/main.py` |
| Simple web page | `streamlit_app.py` |
| Database | `app/storage.py` (SQLite, every audit saved) |
| 5+ tests incl. invalid input and an edge case | `tests/` (46 tests) |

## Setup

Needs Python 3.10 or newer.

```bash
git clone https://github.com/pavankumarchoudari/seo-audit.git
cd seo-audit
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # Mac/Linux
pip install -r requirements.txt
copy .env.example .env          # Mac/Linux: cp .env.example .env
```

Put your Groq key in `.env` (free at console.groq.com). Without a key the app still works, but the action list is rule-based instead of written by the LLM.

## Run

Web page:

```bash
streamlit run streamlit_app.py
```

API (Swagger UI at http://127.0.0.1:8000/docs):

```bash
uvicorn app.main:app --reload
```

Command line (also saves a Markdown report):

```bash
python -m app.cli https://example.com --max-pages 30 --out reports/example
```

## API

| Method | Path | What it does |
|---|---|---|
| POST | `/audit` | Body `{"url": "https://example.com", "max_pages": 30}`. Runs an audit, saves it, returns the report |
| GET | `/audits` | Last 20 audits (id, url, score, time) |
| GET | `/audits/{id}` | One saved report |
| GET | `/health` | Server is up; whether an LLM key is set |

The report has `overall_score`, the five `metrics` (each with `score`, `passed`, `summary`, `rule`, `details`), `action_list` (with `source`: `llm` or `fallback`) and `notes`.

Errors always look like `{"error": "<one sentence>"}`:

| Status | When |
|---|---|
| 400 | Missing or invalid URL, non-http scheme, localhost or private IP, max_pages outside 1-100 |
| 404 | Unknown audit id |
| 422 | Site has no HTML page to audit, or robots.txt blocks the start page |
| 502 | Site could not be reached |

## Tests

```bash
pytest
```

The tests use a fake website held in memory (`tests/conftest.py`), so they never use the internet and always give the same result. They cover: a full valid audit; invalid URLs, schemes, localhost, private IPs and a domain that points to a private IP; title/meta boundaries (29/30/60/61 and 69/70/160/161); non-English titles; robots.txt; the page limit; a server that rejects HEAD; PDFs; invalid JSON-LD; saving and reading audits; Groq being busy (retried) or the key being wrong (not retried); and the LLM returning junk or an invented metric. Some tests come from problems I found while running the app on real sites: `/products` and `/products/` counted as two pages, a robots.txt-blocked link reported as broken, Cloudflare's `/cdn-cgi/` email link reported as broken on Streamlit Cloud, LLM actions about traffic or keywords, a failing metric the LLM skipped, duplicate titles, notes explaining pages that could not be audited, and `/docs` showing the wrong error format.

## Architecture

```
streamlit_app.py / CLI / FastAPI (app/main.py)
              |
        app/audit.py      checks the URL is safe, then runs the steps below
              |
        app/crawler.py    breadth-first crawl of one domain, respects robots.txt,
              |           status-checks every internal link it finds
        app/metrics.py    the 5 metrics, computed from the HTML (no LLM)
              |
        app/scoring.py    weighted average -> overall score
              |
        app/llm.py        sends a short summary of the results to Groq, retries if busy,
              |           checks the reply, falls back to a rule-based list
        app/storage.py    saves the report in SQLite
```

The web page, the API and the CLI all call the same `run_audit()`, so they always give the same numbers. Settings (limits, weights, model) are in `app/config.py` and can be changed from `.env`.

## Deploy on Streamlit Cloud

1. Push this repo to GitHub (public).
2. On share.streamlit.io: **Create app** → pick the repo, branch `main`, main file `streamlit_app.py`. Under **Advanced settings** choose Python 3.12.
3. In **Secrets**, add: `GROQ_API_KEY = "your key"`.
4. Deploy.

## Metrics

| Metric | Weight | Pass rule |
|---|---|---|
| Title and meta description | 25 | Title 30-60 chars, meta 70-160 chars, on every page |
| Broken internal links | 25 | Zero internal links returning 4xx/5xx |
| One H1 per page | 15 | Every page has exactly one non-empty H1 |
| Image alt text | 15 | At least 90% of unique images have an alt attribute |
| Structured data (JSON-LD) | 20 | At least 80% of pages have valid JSON-LD |

### My three metrics

I picked these three because each one can be measured exactly from the HTML, so the numbers are facts and not guesses, and each one is something a marketer can fix this week without a developer rebuilding the site. Structured data is also the signal the brief mentions for AI search (ChatGPT, Perplexity, Google AI Overviews). I did not pick page speed because it changes with network and location, so the same site would get a different score on every run, and I did not pick backlinks or traffic because my crawler cannot see them.

**One H1 per page**
- Why it matters: the H1 is the main heading. It tells Google, AI search tools and the visitor what the page is about. Many H1s or none makes the topic unclear.
- How I measure it: count the `<h1>` tags on each page and check the text is not empty.
- Good / bad: good = exactly one H1 with text. Bad = zero, more than one, or an empty one. The score is the % of good pages.

**Image alt text**
- Why it matters: images without alt text cannot be found in image search and cannot be read by screen readers. Product sites have a lot of product images.
- How I measure it: every `<img>` on the crawled pages, counted once per image (the same logo on 20 pages is one image). It passes if it has an `alt` attribute. `alt=""` is allowed because that is how you mark a decorative image.
- Good / bad: good = 90% or more of images have alt. Below 90% fails.

**Structured data (JSON-LD)**
- Why it matters: JSON-LD tells search engines and AI tools like ChatGPT, Perplexity and Google AI Overviews what the page is (an Organization, a Product, an FAQ). It is also what gives rich results in Google.
- How I measure it: read every `<script type="application/ld+json">`, parse the JSON, and collect the `@type` values (also inside `@graph`). Broken JSON does not count.
- Good / bad: good = 80% or more of pages have valid JSON-LD. The report also lists which types were found.

## Known limitations

- Pages built only with JavaScript look empty to this crawler (it does not run JS).
- Some sites block bots and return 403 to the crawler even though the page works in a browser.
- One audit runs inside one request, so large crawls can take a minute or two.
- On Streamlit Cloud the SQLite file is reset when the app restarts, so past audits there are not permanent.
- The crawl is sequential with no delay between requests; fine for 100 pages, not for large crawls.
- The LLM advice changes between runs (2 to 5 actions for the same site). Actions that mention traffic or keywords are dropped; if that leaves a failing metric without advice, a rule-based action is added instead.
