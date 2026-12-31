"""The check behind the README's numbers on the range. The full check takes minutes, so here it runs for one moment only."""

from datetime import datetime, timedelta
from pathlib import Path
from statistics import median

import pytest

import range_check
from noise import CASES, PANELS
from range_check import TRUTHS, check, last_hours, moments, read_table, shares, summary


def test_the_saved_numbers_are_two_weeks_of_every_published_number_and_nothing_else():
    table = read_table("tuna-9.csv")
    time, *columns = table[0]
    assert (table[0][time], table[-1][time]) == ("2026-12-17T06:30", "2026-12-31T06:30")
    assert {column.split()[0] for column in columns} == set(PANELS)
    assert len(columns) == 6 * 9 + 12  # six numbers for each of 9 qubits, and one for each of 12 pairs
    assert all(float(line[column]) >= 0 for line in table for column in columns if line[column])


def test_a_moment_sees_only_the_6_hours_before_it():
    start = datetime(2026, 12, 20)
    table = [{"time": f"{start + timedelta(hours=h):%Y-%m-%dT%H:%M}", "t1 4": str(h), "bell 2-4": ""} for h in range(10)]
    history = last_hours(table, start + timedelta(hours=8))
    assert history["t1"] == {"4": [2, 3, 4, 5, 6, 7, 8]} and history["bell"] == {"2-4": []}


def test_the_moments_are_6_hours_apart_and_the_last_still_has_numbers_later():
    table = read_table("tuna-9.csv")
    picked = moments(table)
    assert len(picked) == 53
    assert (picked[0], picked[-1]) == (datetime(2026, 12, 18, 6, 30), datetime(2026, 12, 31, 5))
    assert all(b - a >= timedelta(hours=6) for a, b in zip(picked[:-1], picked[1:-1]))


def test_the_best_guess_uses_the_typical_share_on_tuna_17():
    assert len(shares()) == 24 * 4  # pairs and periods
    assert median(shares()) == pytest.approx(CASES["best_guess"][0], abs=0.01)
    typical, least, most = (f"{100 * x:.0f}%" for x in (median(shares()), min(shares()), max(shares())))
    readme = Path("README.md").read_text(encoding="utf-8")
    assert f"the gate causes {typical} of it" in readme and f"the share ran from {least} to {most}" in readme


def test_one_moment_gives_the_range_and_what_every_possible_truth_would_have_given(monkeypatch):
    monkeypatch.setattr(range_check, "SEEDS", [1])
    result = check(datetime(2026, 12, 18, 6, 30))  # the moment with the fewest rows of qubits to try
    assert set(result) == {*CASES, *TRUTHS}
    low, guess, high = (result[case]["grover-3"]["average"] for case in ("low", "best_guess", "high"))
    assert low < guess < high
    assert result[(1.0, "t2_ramsey")]["grover-3"]["average"] < result[(0.35, "t2_echo")]["grover-3"]["average"]


def test_the_summary_counts_the_moments_as_the_readme_gives_them():
    def scored(average, passed):
        return {test: {"average": average, "passed": passed} for test in ("bell", "grover-2", "grover-3")}

    def moment(typical):
        ends = {"low": scored(0.4, False), "best_guess": scored(0.6, True), "high": scored(0.7, True)}
        return ends | {truth: scored(0.1, False) for truth in TRUTHS} | {(0.35, "t2_echo"): typical}

    text = summary([moment(scored(0.5, True)), moment(scored(0.4, True)), moment(scored(0.71, True)), None])
    assert "3 of 4 moments had fresh numbers. The best guess passed every rule at 3 of them, and the low end at 0." in text
    assert "typically ran from 40.0% to 70.0%, 30.0 points wide, with a best guess of 60.0%" in text
    assert "| typical (35% of the Bell-state error) | 0 to 2 of 3 | 0 to 3 of 3 |" in text
    assert "| twice as high | 0 of 3 | 0 of 3 |" in text
