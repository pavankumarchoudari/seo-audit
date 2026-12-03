# AI usage

## Tools I used

- Claude (claude.ai): generated the first version of the code and tests. I added it to the repo file by file, read each part and ran the tests before every commit. Then I ran the app on real sites myself and found the problems below; for each one I worked out the cause, and Claude helped me write the fix and a test. 
- Groq (`openai/gpt-oss-120b`): only inside the app, to write the action list from my crawler's numbers.

## Where the AI was wrong, and how I noticed

1. **Model that does not exist for my key.** The app kept showing the rule-based list. I ran the Groq call in the terminal and got `404 model_not_found` for `llama-3.3-70b-versatile`, the model Claude chose from Groq's docs. I listed the models my key can use and switched to `openai/gpt-oss-120b`. The page also did not show why it fell back, so I made it show the reason.

2. **LLM making things up.** I ran renovuscapital.com three times. The LLM said "start with high-traffic pages like the homepage and portfolio" and "keyword-rich titles". My crawler does not know anything about traffic or keywords, and the prompt already said "use only these facts". Now the prompt is stricter and actions that mention traffic, keywords, backlinks or page speed are dropped. That caused a new problem: on Zerodha the alt-text advice disappeared because it mentioned traffic. So now, if a metric is failing and the LLM gave no action for it, the app adds the rule-based action and says so on the page.

3. **A link reported broken that works.** On zerodha.com the tool said `/cdn-cgi/l/email-protection` was a 404 on every page, and the LLM told the marketer to fix it. I opened View Source: it is the footer email link, hidden by Cloudflare and decoded by a script (`email-decode.min.js`) in the browser. Zerodha's robots.txt blocks `/cdn-cgi/`, but my crawler only followed robots.txt for pages, not for link checks. Fixed. Then in my demo video on the live app the same link came back: on Streamlit Cloud the crawler could not read Zerodha's robots.txt, so that fix did not apply. Now `/cdn-cgi/` links (Cloudflare's own URLs) are always skipped.

4. **Same page counted twice.** In the alt-text details the same images were "found on" `zerodha.com/products` and `zerodha.com/products/`. The page's canonical tag says it is one page. Now the trailing `/` is ignored.

Smaller ones: `/docs` showed errors as 422 with `detail` while the API really returns 400 with `error`; the page said "19 pages crawled" and "stopped after 20 pages" at the same time.

Once the AI was right: it said to fix "product and badge images" first, and those images really are in the list.

## What I checked without AI

The overall score. I did it on a calculator for two runs. Earlier run: 81.6×25 + 100×25 + 78.9×15 + 86.9×15 + 89.5×20 = 8817, so 88.17, and the app showed 88.2. The run in my demo video: 82.5×25 + 99.5×25 + 75×15 + 87.3×15 + 90×20 = 8784.5, so 87.8, same as the app. I also counted the homepage title from View Source: 64 characters, same as the app. The score is the first number a marketer looks at, so I wanted to check it myself and not just trust the code.

## With one more day

- My traffic/keyword filter throws away the whole LLM action. I fill the gap with a rule-based action, but asking the LLM again with the reason would give better advice.
- The LLM advice changes every run (2, 3 or 5 actions for the same site), and it still says small wrong things like "add missing meta descriptions" when none are missing.
- Handle sites that block bots (403 to the crawler but fine in a browser).
