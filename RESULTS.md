# Results

## Website I chose: zerodha.com

Zerodha is India's biggest stock broker and it sells real products: Kite, Console, Coin and the Kite Connect APIs. Search is important for them. People search things like "brokerage charges", "SIP calculator" or "open demat account" and land straight on these pages.

It was also a good site to test my crawler on. The pages are normal HTML (I checked with View Source, the text is there, it is not an empty JavaScript app). It has a lot of pages, so the page limit gets used, and it has a mix of product pages, calculators and a WordPress section (Varsity, Z-Connect).

I tested on renovuscapital.com first, but that is an investment firm, not a product website, so I did not use it for the final result.

## SEO report

Run from my app with 20 pages (the live version is at https://pavankumar-seo-audit.streamlit.app/).

Audited 2026-12-02T13:42:50+00:00 - 19 pages crawled, 200 internal links checked.

**Overall score: 88.2 / 100**

| Metric | Weight | Score | Result | Summary |
|---|---|---|---|---|
| title_meta | 25 | 81.6 | FAIL | 7 of 19 pages fail the title or meta description rule |
| broken_links | 25 | 100.0 | PASS | 0 broken internal links out of 200 checked; 1 more could not be reached (timeout/network), not counted as broken |
| h1 | 15 | 78.9 | FAIL | 4 of 19 pages do not have exactly one non-empty H1 |
| image_alt | 15 | 86.9 | FAIL | 27 of 206 unique images have no alt attribute |
| structured_data | 20 | 89.5 | PASS | 17 of 19 pages have valid JSON-LD structured data |

Notes:
- Stopped at the limit of 20 URLs; the site has more. 19 of them were HTML pages that could be audited.
- 1 crawled URLs could not be audited (error status, not HTML, or did not load): https://zerodha.com/about (ReadTimeout)
- 1 URLs skipped because robots.txt disallows them.

## Action list (source: llm)

1. **Rewrite titles to be 30-60 characters and ensure meta descriptions are 70-160 characters on all pages.** Improves search snippet relevance and click‑through rates.
2. **Ensure each page has exactly one non‑empty H1 that reflects the page’s primary topic.** Helps search engines understand page hierarchy and boosts relevance.

## Pages failing title/meta

| Page | Title len | Meta len |
|---|---|---|
| https://zerodha.com/ | 64 | 140 |
| https://zerodha.com/products | 68 | 133 |
| https://zerodha.com/pricing | 64 | 145 |
| https://zerodha.com/brokerage-calculator | 20 | 145 |
| https://zerodha.com/calculators/sip-calculator | 44 | 161 |
| https://zerodha.com/markets/stocks | 67 | 148 |
| https://zerodha.com/charges | 64 | 145 |

## Broken internal links

None found.


## What I checked myself

- **Homepage title.** The app says 64 characters. In View Source the title is `Zerodha: Online brokerage platform for stock trading & investing`. I counted 64.
- **Overall score.** On a calculator: 81.6×25 + 100×25 + 78.9×15 + 86.9×15 + 89.5×20 = 8817, so 88.17. The app shows 88.2.
- **Homepage H1.** View Source has one H1, "Invest in everything". The app does not list the homepage as failing, which is right.
- **0 broken links.** My first Zerodha run showed `/cdn-cgi/l/email-protection` as a broken 404 on every page. In View Source this is the footer email link, which Cloudflare hides and a script turns back into an email in the browser. So it works for people. That was my crawler's mistake and I fixed it (AI_USAGE.md, point 3). The score went from 86.3 to 88.2 after my fixes.

## Things I noticed that the app does not show

- `/pricing` and `/charges` have exactly the same title and description. That is a real SEO problem but none of my 5 metrics checks it.
- The SIP calculator description is 161 characters, so it fails by just 1 character.
- `/about` timed out in this run, so 19 pages were audited, not 20. The notes say this.
- The LLM gave only 2 actions. Alt text is failing (86.9%, the rule is 90%) but there is no alt-text action. My traffic/keyword filter most likely removed it (DECISIONS.md, choice 1).
