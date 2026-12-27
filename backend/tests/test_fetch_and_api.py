from datetime import datetime

import duckdb
import pytest
from fastapi.testclient import TestClient

from app import main
from app.fetch import IST, mandi_months, monthly_average, parse_mospi, parse_yahoo
from app.store import Series, load_all, save


def stamp(*day):
    return int(datetime(*day, tzinfo=IST).timestamp())


def test_monthly_average_skips_blanks_and_the_current_month():
    days = [(stamp(2025, 1, 1, 9), 10), (stamp(2025, 1, 2, 9), 20), (stamp(2025, 1, 3, 9), None),
            (stamp(2025, 2, 1, 0, 30), 50), (stamp(2025, 3, 3, 9), 99)]
    # 00:30 on 1 Feb in India is still January in UTC, so this checks the time zone too.
    assert monthly_average(days, datetime(2025, 3, 10, tzinfo=IST)) == {"2025-01": 15, "2025-02": 50}


@pytest.mark.parametrize("granularity", ["1mo", "3mo"])
def test_yahoo_data_that_is_not_daily_is_refused(granularity):
    result = {"meta": {"dataGranularity": granularity}, "timestamp": [stamp(2025, 1, 1)],
              "indicators": {"quote": [{"close": [10]}]}}
    now = datetime(2025, 3, 10, tzinfo=IST)
    with pytest.raises(ValueError, match="daily"):
        parse_yahoo({"chart": {"result": [result]}}, now)
    result["meta"]["dataGranularity"] = "1d"
    assert parse_yahoo({"chart": {"result": [result]}}, now) == {"2025-01": 10}


def test_parse_mospi_skips_blank_values():
    rows = [{"year": 2025, "month": "December", "index": "188.6"},
            {"year": 2025, "month": "January", "index": None},
            {"year": 2025, "month": "March", "index": "NA"}]
    assert parse_mospi(rows) == {"2025-12": 188.6}


def test_mandi_months_uses_the_median_per_kg_and_drops_an_unfinished_month(tmp_path):
    file = str(tmp_path / "mandi.parquet")
    duckdb.execute(f"""
        COPY (SELECT * FROM (VALUES
            ('Onion', DATE '2025-01-05', 1000.0), ('Onion', DATE '2025-01-31', 2000.0),
            ('Onion', DATE '2025-01-09', 900000.0),  -- a market using the wrong unit
            ('Onion', DATE '2025-01-10', 0.0), ('Onion Green', DATE '2025-01-10', 7000.0),
            ('Onion', DATE '2025-02-28', 1500.0), ('Onion', DATE '2025-03-20', 9900.0)
        ) t(Commodity, Arrival_Date, Modal_Price)) TO '{file}' (FORMAT parquet)""")
    assert mandi_months([file], "Onion") == {"2025-01": 20, "2025-02": 15}
    assert mandi_months([file], "Gold") == {}


def make(id_, start_year):
    points = {f"{y}-{m:02d}": float(y * 12 + m + (m % 3)) for y in range(start_year, 2026) for m in range(1, 13)}
    return Series(id_, id_, id_, "u", "s", "https://example.com", points)


def test_save_and_load_round_trip(tmp_path):
    s = make("x", 2024)
    save(s, tmp_path)
    assert load_all(tmp_path) == {"x": s}


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(main, "CATALOGUE", {"nifty50": make("nifty50", 2010), "socks": make("socks", 2014),
                                            "old": Series("old", "old", "old", "u", "s", "", {"1999-01": 1.0})})
    return TestClient(main.app)


@pytest.mark.parametrize("range_, count", [("1y", 12), ("3y", 36), ("5y", 60), ("max", 144)])
def test_compare_ranges(client, range_, count):
    body = client.get("/api/compare", params={"b": "socks", "range": range_}).json()
    assert len(body["points"]) == count
    assert body["points"][-1]["month"] == "2025-12"
    assert body["level_correlation"] == pytest.approx(1)


def test_defaults_to_nifty_and_five_years(client):
    body = client.get("/api/compare?b=socks").json()
    assert (body["a"]["id"], body["range"]) == ("nifty50", "5y")


@pytest.mark.parametrize("query, status", [
    ("b=nope", 404), ("b=../../etc/passwd", 404), ("b=socks&range=9y", 422), ("", 422), ("b=old", 422),
])
def test_bad_requests(client, query, status):
    assert client.get(f"/api/compare?{query}").status_code == status
