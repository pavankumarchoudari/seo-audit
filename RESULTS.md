# Results

## Website I chose: zerodha.com

Zerodha is India's biggest stock broker and it sells real products: Kite, Console, Coin and the Kite Connect APIs. Search is important for them. People search things like "brokerage charges", "SIP calculator" or "open demat account" and land straight on these pages.

It was also a good site to test my crawler on. The pages are normal HTML (I checked with View Source, the text is there, it is not an empty JavaScript app). It has a lot of pages, so the page limit gets used, and it has a mix of product pages, calculators and a WordPress section (Varsity, Z-Connect).

I tested on renovuscapital.com first, but that is an investment firm, not a product website, so I did not use it for the final result.

## SEO report

Final run from my app with 20 pages, after all my fixes (the live version is at https://pavankumar-seo-audit.streamlit.app/).

Audited 2026-12-02T19:22:45+00:00 - 20 pages crawled, 200 internal links checked.

**Overall score: 88.0 / 100**

| Metric | Weight | Score | Result | Summary |
|---|---|---|---|---|
| title_meta | 25 | 82.5 | FAIL | 7 of 20 pages fail the title or meta description rule; 1 title(s) used on more than one page |
| broken_links | 25 | 100.0 | PASS | 0 broken internal links out of 200 checked |
| h1 | 15 | 75.0 | FAIL | 5 of 20 pages do not have exactly one non-empty H1 |
| image_alt | 15 | 87.3 | FAIL | 27 of 213 unique images have no alt attribute |
| structured_data | 20 | 90.0 | PASS | 18 of 20 pages have valid JSON-LD structured data |

Notes:
- Stopped at the limit of 20 URLs; the site has more. 20 of them were HTML pages that could be audited.
- 1 URLs skipped because robots.txt disallows them.

## Action list (source: llm)

1. **Rewrite the 7 failing titles to be 30‑60 characters and ensure each page has a unique title; shorten the long title on the homepage and add missing or improve meta descriptions where needed** Proper length and uniqueness boost search relevance and click‑through rates
2. **Ensure every page has exactly one non‑empty H1 by adding a missing H1 on pages like /about and reducing multiple H1s on pages like /products/api and /varsity** A single clear H1 signals page topic to search engines and improves rankings
3. **Add short descriptive alt text to the listed images.** Alt text makes images findable in image search and usable with screen readers.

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

Action 3 was added by the app, not the LLM: the LLM gave no alt-text action, so the rule-based one was added (the page shows "Rule-based actions added for: image_alt").

## What I checked myself

- **Homepage title.** The app says 64 characters. In View Source the title is `Zerodha: Online brokerage platform for stock trading & investing`. I counted 64.
- **Overall score.** I checked it on a calculator for an earlier run: 81.6×25 + 100×25 + 78.9×15 + 86.9×15 + 89.5×20 = 8817, so 88.17, and the app showed 88.2. For this final run: 82.5×25 + 100×25 + 75×15 + 87.3×15 + 90×20 = 8797, so 87.97, and the app shows 88.0.
- **Homepage H1.** View Source has one H1, "Invest in everything". The app does not list the homepage as failing, which is right.
- **0 broken links.** My first Zerodha run showed `/cdn-cgi/l/email-protection` as a broken 404 on every page. In View Source this is the footer email link, which Cloudflare hides and a script turns back into an email in the browser. So it works for people. That was my crawler's mistake and I fixed it (AI_USAGE.md, point 3).
- **Duplicate title.** `/pricing` and `/charges` have exactly the same title and description. I noticed it in an earlier report, then added a check for it, and now the app reports it.

## Things I noticed that the app does not handle well

- The SIP calculator description is 161 characters, so it fails by just 1 character. The rule is strict; a marketer would probably accept it.
- The LLM says "add missing or improve meta descriptions", but no meta description is missing. Only the SIP calculator one is 1 character too long.
- The score changes a little between runs (86.3, 88.2, 88.0) because some pages load or time out differently. In one run `/about` timed out; in this run it loaded and has no H1.
