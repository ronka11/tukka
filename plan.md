# tukka: plan

## What I found
- **Your example has real data.** India's statistics ministry (MoSPI) has a free API that needed no key. It includes "Baniyan, Socks, Other Hosiery and Undergarments", monthly, 2014 to 2025.
- That API has 299 items: gold, onions, beer, haircuts, cinema tickets. All of it is a few MB, not GBs. These are price *indexes*, not rupee prices (agreed: that's fine, and the chart will say so), and the underwear one covers men and women together.
- **The catch:** against Nifty, underwear correlates 0.96 on levels but only 0.12 on month-to-month changes. Both simply rise over time, so we show both numbers and a verdict such as "looks linked, probably isn't".
- **1 year is too short:** that is 12 points, and underwear moved only 187.1 to 188.6 in 2025. Agreed: 5y is the default, with 1y, 3y and max buttons, and we store each series' full history.
- **Gap:** my 2026 queries (new base year) came back empty, so this series currently stops at Dec 2025.
- **Main inspiration:** Tyler Vigen's Spurious Correlations. I found no Nifty version in a quick search. Ours differs by being Indian, searchable and honest about coincidence.
- **How Tyler does it, and our model too:** he keeps 25,237 variables in a database, each with a named source (such as US baby names), and plain maths (Pearson correlation) compares every pair. AI doesn't find the matches; it writes the joke explanations and papers, and scores a few odd variables such as video titles.

## Phase 1: one real chart
- Python script fetches Nifty 50 (Yahoo's unofficial feed, tested) and any MoSPI item by its code, then saves them as small JSON files. Underwear is only the first example; nothing is hardcoded to it.
- FastAPI serves one endpoint, `/api/compare`, which takes any two series, so Nifty is just the default first one. The page is Vite + TypeScript, with no React needed.
- Chart uses OpenAlgo Charts: Apache-2.0, about 142 kB, with left and right axes. So yes, we can use it.
- Two views: "Overlap" (each line on its own axis) and "Start at 100" (fair comparison). Overlap can make anything look related, so it gets a label.
- Below the chart: both correlations, a verdict (a joke, then the real statistic; agreed for now), the source and the last data date.
- Done when the page runs locally, range buttons work, and tests cover the date matching and correlation maths.

## Later phases
- **2, Database:** Postgres in Podman, with tables for series, data points and cached queries. Load all 299 items and compare each with Nifty using plain maths, as Tyler does.
- **Ready-made jokes:** save the funniest matches from that run, with a joke line for each. Show about 6 on the main screen in two groups, "Looks linked, isn't" (mostly everyday prices) and "Actually linked" (mostly market data, such as the US dollar), and suggest others in the search bar as people type. They load from the database, so they use no AI requests.
- **3, Free-text search:** a free OpenRouter model rejects nonsense ("value of a thought") or picks a series from our catalogue. It never invents numbers. If India has no match, offer a US series against the S&P 500.
- **4, Launch:** deploy, refresh monthly, add share links and a "surprise me" button.
- **5, Anything vs. anything:** let users pick both lines, then compare every pair in our catalogue, as Tyler does, to suggest the strangest matches.
- **AI model:** use the most capable free one. In Phase 3, test the free models on about 30 sample searches (real, vague and nonsense) and pick the most accurate. Free models come and go, so keep the name in settings, with a backup model.
- **AI limits:** OpenRouter's free tier allows 20 requests a minute and 50 a day (agreed: that's enough). Aim for one AI request per search. Cache answers, try plain text matching first, then show "too many requests".
- **Security:** no logins, so the database stays private. The web app gets a read-only role and the loader a separate write role. Add per-IP limits, a query length cap, and keys kept on the server.

## Shopping sites: last resort
- PriceHistory blocks bots from `/api/` and sells a business API, so I would not scrape it. Discount Bandit is self-hosted, so its history would likely start only when we do.
- **Future idea, shop averages:** take the top 5 to 10 best-selling similar products (say, men's underwear on Amazon India) and average their prices. Label it clearly, for example "average of 10 Amazon best sellers".
- Keep the same products from month to month, and note any swap. Otherwise a change in the best-seller list looks like a price change.
- Before building it, check that the shop's terms or an official API allow collecting prices.

## Open questions
None. Ready to start Phase 1 when you say so.
