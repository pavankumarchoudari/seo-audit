# Results

## Website I chose: zerodha.com

Zerodha is India's biggest stock broker and it sells real products: Kite, Console, Coin and the Kite Connect APIs. Search is important for them. People search things like "brokerage charges", "SIP calculator" or "open demat account" and land straight on these pages.

It was also a good site to test my crawler on. The pages are normal HTML (I checked with View Source, the text is there, it is not an empty JavaScript app). It has a lot of pages, so the page limit gets used, and it has a mix of product pages, calculators and a WordPress section (Varsity, Z-Connect).

I tested on renovuscapital.com first, but that is an investment firm, not a product website, so I did not use it for the final result.

## SEO report (from my demo video)

Run on the live app (https://pavankumar-seo-audit.streamlit.app/) with 20 pages, 2026-12-02 19:44 UTC. This is the run in my demo video.

**Overall score: 87.8 / 100** (20 pages crawled, 201 internal links checked)

| Metric | Weight | Score | Result | Summary |
|---|---|---|---|---|
| Title & meta description | 25 | 82.5 | FAIL | 7 of 20 pages fail the title or meta description rule; 1 title used on more than one page |
| Broken internal links | 25 | 99.5 | FAIL | 1 broken internal link out of 201 checked |
| One H1 per page | 15 | 75 | FAIL | 5 of 20 pages do not have exactly one non-empty H1 |
| Image alt text | 15 | 87.3 | FAIL | 27 of 213 unique images have no alt attribute |
| Structured data (JSON-LD) | 20 | 90 | PASS | 18 of 20 pages have valid JSON-LD |

Note shown: "Stopped at the limit of 20 URLs; the site has more. 20 of them were HTML pages that could be audited."

Details:
- Broken link: `https://zerodha.com/cdn-cgi/l/email-protection` → 404, found on the homepage, /about, /about/philosophy and others. **This is a false positive, see below.**
- H1: `/about` has 0, `/products/api` 2 (one empty), `/varsity` 4, `/z-connect` 5, `/about/philosophy` 3.
- Duplicate title: `/pricing` and `/charges` share "Zerodha brokerage charges, fees & taxes on trading and investing".
- Structured data missing on `/calculators` and `/markets/stocks`.

Action list (written by Groq):
1. Revise the homepage title to be 30-60 characters and ensure each page has a unique, appropriately sized title and meta description.
2. Remove or fix the broken internal link to https://zerodha.com/cdn-cgi/l/email-protection on all pages where it appears.
3. Add a single, descriptive H1 to pages missing it and reduce multiple H1s to one per page.
4. Add meaningful alt attributes to the 27 images lacking them, especially on product pages.

## What I found while recording the video

On my laptop the same audit showed **0 broken links** and the note "1 URLs skipped because robots.txt disallows them". On the live app in the video the cdn-cgi link came back as broken, and that robots.txt note was missing. So on Streamlit Cloud my crawler most likely could not read Zerodha's robots.txt (Cloudflare often blocks requests from cloud servers), and my robots.txt fix did not apply there. The LLM then told the marketer to fix a link that works (action 2).

After the video I fixed it properly: links under `/cdn-cgi/` belong to Cloudflare, not to the site, so the crawler now always skips them, with or without robots.txt. I added a test for it. The video shows the run before this fix.

## What I checked myself

- **Score from the video.** On a calculator: 82.5×25 + 99.5×25 + 75×15 + 87.3×15 + 90×20 = 8784.5, so 87.8. Same as the app. I also did this for an earlier run (8817 → 88.17, app showed 88.2).
- **Homepage title.** The app says 64 characters. In View Source the title is `Zerodha: Online brokerage platform for stock trading & investing`. I counted 64.
- **Homepage H1.** View Source has one H1, "Invest in everything". The app does not list the homepage as failing, which is right.
- **The cdn-cgi link.** In View Source it is the footer email link (`[email protected]`), and at the bottom of the page Cloudflare's `email-decode.min.js` turns it into a real email in the browser. So it works for people.
- **Duplicate title.** I first noticed `/pricing` and `/charges` had the same title in an earlier report, then added a check for it. The video run reports it.

## Things the app does not handle well

- The SIP calculator description is 161 characters, so it fails by just 1 character. The rule is strict; a marketer would probably accept it.
- The score changes a little between runs and between laptop and cloud (86.3, 88.2, 88.0, 87.8), because pages load or time out differently and robots.txt was not readable from the cloud.
- The LLM advice changes between runs (2 to 5 actions for the same site).
