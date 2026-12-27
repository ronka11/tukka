"""Download series and save them under data/series.

  python -m app.fetch nifty50
  python -m app.fetch yahoo INR=X --id usd-inr --name "US dollar in rupees" --label "the US dollar" --unit "rupees per dollar"
  python -m app.fetch items hosiery                 # find an item's code
  python -m app.fetch mospi CODE --label "short name"
  python -m app.fetch mandi Onion --label onions    # wholesale farm prices in rupees
"""

import argparse
import re
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from statistics import fmean
from urllib.parse import quote

import duckdb
import httpx

from .store import DATA_DIR, Series, save

IST = timezone(timedelta(hours=5, minutes=30))
HEADERS = {"User-Agent": "Mozilla/5.0"}  # Yahoo rejects unknown clients
YAHOO = "https://query1.finance.yahoo.com/v8/finance/chart"
MOSPI = "https://api.mospi.gov.in/api/cpi"
MOSPI_FIRST_YEAR = 2014  # item-level data on the 2012 base starts here
MANDI = "DHIVAKARNAIDUSUNKARI/mandi-india-daily-prices-2001-2026"  # a Hugging Face copy of AGMARKNET
MONTHS = {
    datetime(2000, m, 1).strftime("%B"): m for m in range(1, 13)
}


def get(url: str, **params) -> dict:
    r = httpx.get(url, params=params or None, headers=HEADERS, timeout=40)
    r.raise_for_status()
    return r.json()


def monthly_average(days: list[tuple[int, float | None]], now: datetime) -> dict[str, float]:
    """Average the daily closes in each month, leaving out the month still in progress."""
    by_month = defaultdict(list)
    for stamp, close in days:
        if close is not None:
            by_month[datetime.fromtimestamp(stamp, IST).strftime("%Y-%m")].append(close)
    by_month.pop(now.astimezone(IST).strftime("%Y-%m"), None)
    return {m: round(fmean(v), 2) for m, v in by_month.items()}


def parse_yahoo(body: dict, now: datetime) -> dict[str, float]:
    result = body["chart"]["result"][0]
    # Yahoo quietly sends monthly or quarterly values for some requests, which would ruin the averages.
    if result["meta"]["dataGranularity"] != "1d":
        raise ValueError(f"Expected daily data, got {result['meta']['dataGranularity']}")
    closes = result["indicators"]["quote"][0]["close"]
    return monthly_average(list(zip(result["timestamp"], closes)), now)


def yahoo(symbol: str, id_: str, name: str, label: str, unit: str) -> Series:
    now = datetime.now(IST)
    # Explicit dates, because range=max makes Yahoo drop to monthly values.
    body = get(f"{YAHOO}/{quote(symbol)}", period1=0, period2=int(now.timestamp()), interval="1d")
    return Series(
        id=id_,
        name=name,
        label=label,
        unit=f"{unit}, monthly average of daily closes",
        source="Yahoo Finance",
        source_url=f"https://finance.yahoo.com/quote/{quote(symbol)}/",
        points=parse_yahoo(body, now),
    )


def nifty50() -> Series:
    return yahoo("^NSEI", "nifty50", "Nifty 50 index", "Nifty 50", "points")


def mospi_items() -> dict[str, str]:
    data = get(f"{MOSPI}/getCpiFilterByLevelAndBaseYear", base_year=2012, level="Item", series_code="Current")["data"]
    groups = data if isinstance(data, list) else [data]
    return {
        x["item_code"]: x["item_name"]
        for group in groups
        for values in group.values()
        if isinstance(values, list)
        for x in values
        if "item_code" in x
    }


def parse_mospi(rows: list[dict]) -> dict[str, float]:
    points = {}
    for row in rows:
        try:
            points[f"{int(row['year']):04d}-{MONTHS[row['month']]:02d}"] = float(row["index"])
        except (TypeError, ValueError):  # the source leaves some months blank
            continue
    return points


def mospi(code: str, label: str | None) -> Series:
    items = mospi_items()
    if code not in items:
        raise SystemExit(f"No item has the code {code!r}. Try: python -m app.fetch items WORD")
    years = ",".join(str(y) for y in range(MOSPI_FIRST_YEAR, datetime.now(IST).year + 1))
    rows, page, pages = [], 1, 1
    while page <= pages:
        body = get(f"{MOSPI}/getItemIndex", base_year=2012, series="Current", item_code=code,
                   year=years, limit=200, page=page, Format="JSON")
        rows += body["data"]
        pages = (body.get("meta_data") or {}).get("totalPages", 1)
        page += 1
    points = parse_mospi(rows)
    if not points:
        raise SystemExit(f"The source returned no data for {items[code]!r}.")
    return Series(
        id="mospi-" + re.sub(r"[^a-z0-9]+", "-", code.lower()).strip("-"),
        name=items[code],
        label=label or items[code],
        unit="price index, 2012 = 100",
        source="MoSPI Consumer Price Index, all India",
        source_url="https://esankhyiki.mospi.gov.in/macroindicators?product=cpi",
        points=points,
    )


def mandi_months(files: list[str], commodity: str) -> dict[str, float]:
    """Monthly median price in rupees per kg, leaving out a last month that stops early.

    The median, because some markets report in the wrong unit and would wreck an average.
    """
    rows = duckdb.execute(
        """
        SELECT strftime(Arrival_Date, '%Y-%m') AS month,
               median(Modal_Price) / 100,  -- the source quotes rupees per quintal (100 kg)
               max(Arrival_Date) = last_day(max(Arrival_Date))
        FROM read_parquet(?) WHERE Commodity = ? AND Modal_Price > 0
        GROUP BY month ORDER BY month
        """,
        [files, commodity],
    ).fetchall()
    if rows and not rows[-1][2]:
        rows.pop()
    return {month: round(price, 2) for month, price, _ in rows}


def mandi(commodity: str, label: str | None) -> Series:
    tree = get(f"https://huggingface.co/api/datasets/{MANDI}/tree/main/data/mandi_daily_by_year")
    files = [f"https://huggingface.co/datasets/{MANDI}/resolve/main/{f['path']}" for f in tree]
    points = mandi_months(files, commodity)  # reads only this commodity's rows, not the whole 850 MB
    if not points:
        close = duckdb.execute(
            "SELECT DISTINCT Commodity FROM read_parquet(?) WHERE contains(lower(Commodity), lower(?)) ORDER BY 1",
            [files[-1], commodity],
        ).fetchall()
        raise SystemExit(f"No mandi prices for {commodity!r}. Similar names: {', '.join(c for c, in close) or 'none'}")
    return Series(
        id="mandi-" + re.sub(r"[^a-z0-9]+", "-", commodity.lower()).strip("-"),
        name=f"{commodity}, wholesale price at mandis across India",
        label=label or commodity.lower(),
        unit="rupees per kg, monthly median across mandis",
        source="AGMARKNET, Government of India, via Hugging Face",
        source_url=f"https://huggingface.co/datasets/{MANDI}",
        points=points,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, default=DATA_DIR)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("nifty50")
    search = commands.add_parser("items")
    search.add_argument("word", nargs="?", default="")
    market = commands.add_parser("yahoo")
    market.add_argument("symbol")
    for option in ("--id", "--name", "--label", "--unit"):
        market.add_argument(option, required=True)
    item = commands.add_parser("mospi")
    item.add_argument("code")
    item.add_argument("--label")
    crop = commands.add_parser("mandi")
    crop.add_argument("commodity")
    crop.add_argument("--label")
    args = parser.parse_args()

    if args.command == "items":
        for code, name in mospi_items().items():
            if args.word.lower() in name.lower():
                print(f"{code}\t{name}")
        return
    if args.command == "nifty50":
        series = nifty50()
    elif args.command == "yahoo":
        if not re.fullmatch(r"[a-z0-9-]+", args.id):
            raise SystemExit("--id can only use a-z, 0-9 and dashes, because it becomes the file name.")
        series = yahoo(args.symbol, args.id, args.name, args.label, args.unit)
    elif args.command == "mandi":
        series = mandi(args.commodity, args.label)
    else:
        series = mospi(args.code, args.label)
    path = save(series, args.out)
    print(f"{path}: {len(series.points)} months, {min(series.points)} to {max(series.points)}")


if __name__ == "__main__":
    main()
