import pytest

from app import compare as c


def series(start: str, values):
    first = c.month_number(start)
    return {c.month_name(first + i): v for i, v in enumerate(values) if v is not None}


def test_months_cross_the_year_end():
    assert c.month_name(c.month_number("2024-12") + 1) == "2025-01"


def test_window_ends_at_the_last_shared_month():
    a, b = series("2020-01", range(1, 85)), series("2019-01", range(1, 85))  # to 2026-12 and 2025-12
    months = c.window(a, b, "1y")
    assert (months[0], months[-1], len(months)) == ("2025-01", "2025-12", 12)


def test_window_is_cut_to_the_data_there_is():
    a = series("2025-01", range(1, 7))
    assert c.window(a, a, "5y") == list(a)


def test_max_starts_at_the_first_shared_month():
    assert c.window(series("2010-01", range(1, 100)), series("2012-05", range(1, 20)), "max")[0] == "2012-05"


def test_window_keeps_missing_months_and_handles_no_overlap():
    a = series("2020-01", [1, 2, None, 4])
    assert c.window(a, a, "max") == ["2020-01", "2020-02", "2020-03", "2020-04"]
    assert c.window(series("2020-01", [1]), series("2021-01", [1]), "max") == []


def test_changes_never_jump_over_a_gap():
    a, b = series("2020-01", [100, 110, None, 200, 220]), series("2020-01", [10, 11, 12, 13, 26])
    changes = c.monthly_changes(a, b, c.window(a, b, "max"))
    assert changes == [pytest.approx((0.1, 0.1)), pytest.approx((0.1, 1.0))]


def test_known_correlations():
    up, down = series("2020-01", [1, 2, 3, 4]), series("2020-01", [8, 6, 4, 2])
    assert c.level_correlation(up, down, list(up)) == pytest.approx(-1)
    # By hand: covariance sum 3, both variance sums 5, so 3/5.
    x, y = series("2020-01", [1, 2, 3, 4]), series("2020-01", [2, 1, 4, 3])
    assert c.level_correlation(x, y, list(x)) == pytest.approx(0.6)


def test_shared_trend_scores_high_on_levels_only():
    # Same upward drift, with wiggles that don't match.
    a = series("2015-01", [100 + 2 * i + (3 if i % 2 else 0) for i in range(60)])
    b = series("2015-01", [100 + 2 * i + (3 if i % 4 < 2 else 0) for i in range(60)])
    months = c.window(a, b, "max")
    changes = c.monthly_changes(a, b, months)
    level, change = c.level_correlation(a, b, months), c.change_correlation(changes)
    assert level > 0.98 and abs(change) < 0.2
    assert c.verdict("A", "b", level, change, len(changes))["kind"] == "lookalike"


def test_flat_or_tiny_series_have_no_correlation():
    flat, up = series("2020-01", [5, 5, 5]), series("2020-01", [1, 2, 3])
    assert c.level_correlation(flat, up, list(up)) is None
    assert c.level_correlation(up, up, ["2020-01"]) is None
    assert c.verdict("A", "b", None, None, 0)["kind"] == "unknown"


@pytest.mark.parametrize("level, change, n, kind", [
    (0.9, 0.6, 59, "linked"),
    (0.1, -0.6, 59, "linked"),
    (0.96, 0.05, 140, "lookalike"),
    (-0.9, 0.0, 59, "lookalike"),
    (0.2, 0.1, 59, "unrelated"),
    (0.2, 0.5, 11, "unrelated"),  # 0.5 is within chance for 11 changes
])
def test_verdict_kinds(level, change, n, kind):
    assert c.verdict("Nifty 50", "socks", level, change, n)["kind"] == kind


def test_linked_verdict_points_out_when_the_long_drift_disagrees():
    assert "hides an opposite" in c.verdict("A", "b", 0.9, -0.6, 59)["fact"]
    assert "hides a matching" in c.verdict("A", "b", -0.9, 0.6, 59)["fact"]
    assert "twist" not in c.verdict("A", "b", 0.9, 0.6, 59)["fact"]


def test_short_ranges_carry_a_warning():
    assert "only 12 months" in c.verdict("A", "b", 0.9, 0.1, 11)["fact"]
    assert "only" not in c.verdict("A", "b", 0.1, 0.1, 59)["fact"]
