from typing import Literal

from fastapi import FastAPI, HTTPException, Query

from . import compare as c
from .store import Series, load_all

app = FastAPI(title="tukka")
CATALOGUE = load_all()


def find(series_id: str) -> Series:
    # Looked up in memory, so a request can never name a file on disk.
    if series_id not in CATALOGUE:
        raise HTTPException(404, "We don't have that series.")
    return CATALOGUE[series_id]


def describe(s: Series) -> dict:
    return {
        "id": s.id,
        "name": s.name,
        "label": s.label,
        "unit": s.unit,
        "source": s.source,
        "source_url": s.source_url,
        "last_month": max(s.points),
    }


@app.get("/api/series")
def list_series() -> list[dict]:
    return [describe(s) for s in CATALOGUE.values()]


@app.get("/api/compare")
def compare(
    b: str = Query(max_length=80),
    a: str = Query("nifty50", max_length=80),
    range_: Literal["1y", "3y", "5y", "max"] = Query("5y", alias="range"),
) -> dict:
    first, second = find(a), find(b)
    months = c.window(first.points, second.points, range_)
    if not months:
        raise HTTPException(422, "These two series have no months in common.")
    changes = c.monthly_changes(first.points, second.points, months)
    level, change = c.level_correlation(first.points, second.points, months), c.change_correlation(changes)
    return {
        "a": describe(first),
        "b": describe(second),
        "range": range_,
        "points": [
            {"month": m, "a": first.points.get(m), "b": second.points.get(m)} for m in months
        ],
        "level_correlation": level,
        "change_correlation": change,
        "verdict": c.verdict(first.label, second.label, level, change, len(changes)),
    }
