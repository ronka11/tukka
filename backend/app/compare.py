"""Line up two monthly series and measure how related they are."""

from math import sqrt
from statistics import StatisticsError, correlation

RANGE_MONTHS = {"1y": 12, "3y": 36, "5y": 60, "max": None}
SHORT_SAMPLE = 24  # below this many months, any correlation is shaky


def month_number(month: str) -> int:
    year, m = month.split("-")
    return int(year) * 12 + int(m) - 1


def month_name(number: int) -> str:
    return f"{number // 12:04d}-{number % 12 + 1:02d}"


def window(a: dict[str, float], b: dict[str, float], range_: str) -> list[str]:
    """Every calendar month in the range, ending at the last month both series have.

    Months that one series lacks stay in the list, so the chart can show a gap.
    """
    common = sorted(a.keys() & b.keys())
    if not common:
        return []
    first, last = month_number(common[0]), month_number(common[-1])
    length = RANGE_MONTHS[range_]
    if length is not None:
        first = max(first, last - length + 1)
    return [month_name(n) for n in range(first, last + 1)]


def _correlation(xs: list[float], ys: list[float]) -> float | None:
    try:
        return correlation(xs, ys)
    except StatisticsError:  # fewer than two points, or a series that never moves
        return None


def level_correlation(a: dict[str, float], b: dict[str, float], months: list[str]) -> float | None:
    common = [m for m in months if m in a and m in b]
    return _correlation([a[m] for m in common], [b[m] for m in common])


def monthly_changes(
    a: dict[str, float], b: dict[str, float], months: list[str]
) -> list[tuple[float, float]]:
    """Percentage changes for both series, only between months that are next to each other."""
    return [
        (a[now] / a[before] - 1, b[now] / b[before] - 1)
        for before, now in zip(months, months[1:])
        if all(m in s for m in (before, now) for s in (a, b))
    ]


def change_correlation(changes: list[tuple[float, float]]) -> float | None:
    return _correlation([x for x, _ in changes], [y for _, y in changes])


def signed(value: float) -> str:
    return f"{value:+.2f}".replace("-", "−")


def verdict(a_label: str, b_label: str, level: float | None, change: float | None, n: int) -> dict:
    """A joke, then what the numbers really say. `n` is the number of monthly changes."""
    if level is None or change is None:
        return {
            "kind": "unknown",
            "joke": f"One of these hasn't moved at all. Very zen, {b_label}.",
            "fact": "There isn't enough movement or data in this range to measure a link.",
        }

    # Roughly the 95% cut-off for a correlation that is really zero.
    noise = 2 / sqrt(n)
    if abs(change) >= max(0.3, noise):
        together = change > 0
        kind = "linked"
        joke = (
            f"Someone should tell the traders about {b_label}."
            if together
            else f"{a_label} and {b_label}: when one is happy, the other sulks."
        )
        fact = (
            f"Their monthly changes tend to go {'the same way' if together else 'opposite ways'} "
            f"({signed(change)}), which is more than chance usually gives. That still doesn't show that one causes the other."
        )
        if abs(level) >= 0.7 and (level > 0) != together:
            fact += (
                f" The twist: over the whole range the lines score {signed(level)}, "
                f"so the long-term drift hides {'an opposite' if level > 0 else 'a matching'} monthly pattern."
            )
    elif abs(level) >= 0.7:
        kind = "lookalike"
        joke = (
            f"{a_label} and {b_label} look like best friends. They have never met."
            if level > 0
            else f"{a_label} and {b_label} look like sworn enemies. They have never met."
        )
        fact = (
            f"The lines score {signed(level)}, but their monthly changes score only {signed(change)}. "
            f"Both {'drifted the same way' if level > 0 else 'drifted in opposite directions'} over time, "
            "so this looks linked but probably isn't."
        )
    else:
        kind = "unrelated"
        joke = f"{b_label[:1].upper()}{b_label[1:]} could not care less about {a_label}."
        fact = f"The lines score {signed(level)} and their monthly changes {signed(change)}, so there is no clear link."

    if n + 1 < SHORT_SAMPLE:
        fact += f" With only {n + 1} months of data, take it lightly."
    return {"kind": kind, "joke": joke, "fact": fact}
