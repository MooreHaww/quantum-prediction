import pytest

from circuits import ITEMS, SHOTS
from rules import TOLERANCE, hits, score


def counts_for(bell_match=(4000, 4000), two=3900, three=3300, **overrides):
    """Counts for all 14 circuits. The numbers are shots that gave the wanted result."""

    def split(name, good, n):
        other = "0" * n if name != "0" * n else "1" * n
        return {name: good, other: SHOTS - good}

    counts = {}
    for name, match in zip(("bell-zz", "bell-xx"), bell_match):
        counts[name] = {"00": match // 2, "11": match - match // 2, "01": SHOTS - match}
    for n, good in ((2, two), (3, three)):
        for item in ITEMS[n]:
            counts[f"grover-{item}"] = split(item, overrides.get(f"item_{item}", good), n)
    return counts


def test_perfect_counts_score_the_ideal_values():
    result = score(counts_for(bell_match=(SHOTS, SHOTS), two=SHOTS, three=SHOTS))
    assert result["bell"]["value"] == 2
    assert result["grover-2"]["average"] == 1
    assert (result["bell"]["ideal"], result["grover-2"]["ideal"]) == (2, pytest.approx(1))
    assert result["grover-3"]["ideal"] == pytest.approx(0.9453125)


def test_the_limits_are_1_and_50_and_37_5_percent():
    result = score(counts_for())
    assert [result[t]["limit"] for t in ("bell", "grover-2", "grover-3")] == [1, 0.5, 0.375]


def test_glued_coins_do_not_pass_as_entangled():
    # perfect agreement when measured normally, a coin toss after the extra H gates
    assert not score(counts_for(bell_match=(SHOTS, SHOTS // 2)))["bell"]["passed"]


def test_bell_must_beat_its_limit_by_three_standard_errors():
    # sums of 1.04 and 1.08; the bar is just under 1.06
    assert not score(counts_for(bell_match=(3113, 3113)))["bell"]["passed"]
    assert score(counts_for(bell_match=(3154, 3154)))["bell"]["passed"]


@pytest.mark.parametrize("size, item, below, above", [("grover-2", "01", 2142, 2146), ("grover-3", "101", 1628, 1632)])
def test_the_worst_item_must_beat_the_limit_by_three_standard_errors(size, item, below, above):
    # the bar is about 52.34% (2,144 shots) for 2 qubits and 39.79% (1,630 shots) for 3
    assert not score(counts_for(**{f"item_{item}": below}))[size]["passed"]
    assert score(counts_for(**{f"item_{item}": above}))[size]["passed"]


def test_a_good_average_cannot_rescue_one_bad_item():
    result = score(counts_for(three=3900, item_101=1500))["grover-3"]
    assert result["average"] > 0.85
    assert result["worst_item"] == "101"
    assert result["worst"] == 1500 / SHOTS
    assert not result["passed"]


def test_a_prediction_hits_within_5_points_and_0_10_and_misses_beyond():
    predicted = {"bell": {"value": 1.9}, "grover-2": {"average": 0.95}, "grover-3": {"average": 0.80}}
    edge = {"bell": {"value": 1.8}, "grover-2": {"average": 0.90}, "grover-3": {"average": 0.75}}
    beyond = {"bell": {"value": 1.799}, "grover-2": {"average": 0.899}, "grover-3": {"average": 0.851}}
    assert [h["hit"] for h in hits(predicted, edge, TOLERANCE).values()] == [True, True, True]
    assert [h["hit"] for h in hits(predicted, beyond, TOLERANCE).values()] == [False, False, False]
    assert hits(predicted, edge, TOLERANCE)["grover-3"]["difference"] == pytest.approx(-0.05)
