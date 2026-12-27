# tukka

*Tukka* (तुक्का) is Hindi for a fluke.

Puts the Nifty 50 next to everyday Indian prices, then says whether they are really related or only look it.
The full plan is in [plan.md](plan.md). This is Phase 1: four real examples, no database and no AI yet.

## Run it

Needs Python 3.12+ and Node 22+. First time only:

```sh
python3 -m venv backend/.venv
backend/.venv/bin/pip install -r backend/requirements.txt
npm --prefix frontend install
```

Then use two terminals, and open http://localhost:5173

```sh
cd backend && .venv/bin/uvicorn app.main:app --port 8000
```

```sh
cd frontend && npm run dev
```

Tests: `cd backend && .venv/bin/python -m pytest`

## Add or refresh data

From `backend/`, then restart the backend:

```sh
.venv/bin/python -m app.fetch nifty50
.venv/bin/python -m app.fetch yahoo INR=X --id usd-inr --name "US dollar in rupees" --label "the US dollar" --unit "rupees per dollar"
.venv/bin/python -m app.fetch yahoo UNITDSPR.NS --id united-spirits --name "United Spirits share price (makes McDowell's whisky)" --label "whisky shares" --unit "rupees per share"
.venv/bin/python -m app.fetch items onion                          # find an item's code
.venv/bin/python -m app.fetch mospi 1.1.07.1.1.02.0 --label onions
.venv/bin/python -m app.fetch mandi Onion --label onions            # farm prices in rupees; takes a minute
```

Each command prints the file it saved. Every saved series shows up in the search box on the page.

## How the numbers work

- Everything is monthly. The Nifty value is the average of that month's daily closes, and the month in progress is left out.
- A range ends at the last month both series have, so "1y" means the latest shared 12 months.
- "Do the lines look alike?" compares the values. Any two things that rise over time score high.
- "Do they move together each month?" compares monthly % changes, which removes that shared drift.

## Sources

- Nifty 50, the US dollar and whisky shares (United Spirits, which is not in the Nifty 50): Yahoo Finance's unofficial chart feed. It has no guarantees and could change.
- Onions: wholesale prices the government collects from mandis (AGMARKNET), read from a [Hugging Face copy](https://huggingface.co/datasets/DHIVAKARNAIDUSUNKARI/mandi-india-daily-prices-2001-2026). Each month is the median across mandis, in rupees per kg, to March 2026.
- Other prices: MoSPI's Consumer Price Index by item (2012 = 100), January 2014 to December 2025. March to May 2020 are missing.
