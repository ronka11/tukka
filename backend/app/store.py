"""Series saved as JSON files, one per series. Phase 2 replaces this with Postgres."""

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parents[2] / "data" / "series"


@dataclass(frozen=True)
class Series:
    id: str
    name: str  # full name, as the source gives it
    label: str  # short name for the chart and the verdict
    unit: str
    source: str
    source_url: str
    points: dict[str, float]  # "YYYY-MM" -> value


def save(series: Series, folder: Path = DATA_DIR) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{series.id}.json"
    body = asdict(series) | {"points": dict(sorted(series.points.items()))}
    # Write then rename, so a failed run never leaves half a file behind.
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(body, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)
    return path


def load_all(folder: Path = DATA_DIR) -> dict[str, Series]:
    found = (Series(**json.loads(p.read_text(encoding="utf-8"))) for p in sorted(folder.glob("*.json")))
    return {s.id: s for s in found}
