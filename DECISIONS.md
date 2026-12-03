# Decisions

## Assumptions

- **What is "the site".** Only the host I enter. `www.` does not matter. Subdomains like `blog.site.com` count as other sites because a different team usually runs them.
- **How much to crawl.** 30 pages by default, 100 max (20 on the web page). The brief does not say. I want the marketer to get an answer in about a minute and I do not want to hit someone's server too hard.
- **robots.txt is followed**, for pages and for link checks.
- **Broken link** = 4xx or 5xx after redirects. Timeouts are shown separately as "unreachable", not as broken, because the brief only says 4xx/5xx and a timeout can be my own network.
- **HEAD then GET.** Links are checked with HEAD because it is fast. If HEAD gives an error I try GET, because some servers reject HEAD.
- **Links after the page limit are still checked**, otherwise the limit would hide broken links.
- **Cloudflare's `/cdn-cgi/` links are always skipped.** They are not the site's pages, and they 404 for bots but work in a browser. robots.txt alone was not enough, because on Streamlit Cloud it could not be read.
- **`/products` and `/products/` are one page.** Zerodha's canonical tag confirms it, and counting it twice changed every metric.
- **Length = characters** after removing extra spaces. Not bytes, not pixels. Missing title or meta = 0 = fail.
- **`alt=""` is fine**, it is the right way to mark a decorative image. The same logo on every page is counted once.
- **Duplicate titles** are reported but not scored. The brief fixes the title rule as a length rule, so I did not change the score, but a marketer should know.
- **Overall score** is a weighted average. The two mandatory metrics get 25 each. Structured data 20 because the brief mentions AI search. H1 and alt text 15 each.
- **LLM** is Groq `openai/gpt-oss-120b` because it is the chat model my free key can use. Its output must name one of my 5 metrics, and anything about traffic, keywords, backlinks or page speed is dropped.
- **Input safety.** `example.com` gets `https://` added. localhost and private IPs (also domains that point to them) are blocked, since the app is public.

## Unclear in the brief, and what I did

- **"Top 5 SEO metrics"** could mean the 5 worst problems or 5 fixed metrics. I used 5 fixed metrics so two sites can be compared.
- **"Crawls the site"** has no size. See the crawl limit above.
- **No score formula** is given. See the weights above.
- **Database** is listed under stack but nothing has to be stored. I save every audit in SQLite so old reports can be listed (`GET /audits`). No server to set up.
- **"Product website"**: I first tested an investment firm's site, then chose Zerodha because it sells real products.

## Three choices I would revisit

1. **Dropping whole LLM actions.** It removes the bad claim but also the useful advice with it. I fill the gap with the rule-based action for that metric, but asking the LLM again would be better.
2. **Broken-link score as a percentage.** 1 broken link out of 200 still scores 99.5, which hides it. A fixed penalty per broken link may suit a marketer better.
3. **The weights.** They are my judgement, not data. I would ask the marketing team what hurts them most.
