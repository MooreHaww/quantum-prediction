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


RANGE = [0.40, 0.70]


@pytest.mark.parametrize("average, inside", [(0.40, True), (0.70, True), (0.55, True), (0.3999, False), (0.7001, False)])
def test_a_predicted_range_is_hit_only_inside_it_with_no_extra_margin(average, inside):
    predicted = {"grover-3": {"average": 0.61}}
    [judged] = hits(predicted, {"grover-3": {"average": average}}, {"grover-3": RANGE}).values()
    assert judged["hit"] is inside
    assert judged["difference"] == pytest.approx(average - 0.61)  # from the best guess, reported either way


def test_a_test_with_missing_circuits_gets_no_verdict_and_the_others_still_count():
    counts = counts_for()
    del counts["grover-101"]
    counts["grover-110"] = {}  # came back, but without a single shot
    result = score(counts)
    assert result["grover-3"] == {"missing": ["grover-101", "grover-110"], "passed": None}
    assert result["bell"]["passed"] and result["grover-2"]["passed"]
    assert hits(score(counts_for()), result, {"grover-2": 0.05, "grover-3": RANGE})["grover-3"]["hit"] is None

    del counts["bell-xx"]
    assert score(counts)["bell"] == {"missing": ["bell-xx"], "passed": None}


def test_unreadable_shots_count_as_wrong():
    counts = counts_for(bell_match=(SHOTS, SHOTS), two=SHOTS)
    counts["grover-10"] = {"10": 3596, "1-1": 400, "-1-1": 100}
    counts["bell-zz"] = {"00": 1948, "11": 1948, "0-1": 200}
    result = score(counts)
    assert result["grover-2"]["worst"] == 3596 / SHOTS
    assert result["bell"]["value"] == pytest.approx(2 - 2 * 200 / SHOTS)


def test_fewer_shots_are_scored_with_their_own_larger_error():
    # 40% is above the bar with 4,096 shots, but not with 1,000
    counts = counts_for(three=3300)
    counts["grover-101"] = {"101": 1639, "000": SHOTS - 1639}
    assert score(counts)["grover-3"]["passed"]
    counts["grover-101"] = {"101": 400, "000": 600}
    assert not score(counts)["grover-3"]["passed"]


@pytest.mark.parametrize(
    "size, item, found, other, found_in_1000", [("grover-2", "10", 2171, "11", 540), ("grover-3", "110", 1640, "111", 420)]
)
def test_every_item_must_beat_the_limit_not_only_the_one_found_least_often(size, item, found, other, found_in_1000):
    # 3 qubits: 40% of 4,096 shots leaves 37.7% after 3 standard errors, but 42% of 1,000 shots leaves only 37.3%
    counts = counts_for(**{f"item_{item}": found})
    assert score(counts)[size]["passed"]
    counts[f"grover-{other}"] = {other: found_in_1000, item: 1000 - found_in_1000}
    result = score(counts)[size]
    assert not result["passed"]
    assert (result["worst_item"], result["worst"]) == (other, found_in_1000 / 1000)
    assert result["worst"] - 3 * result["stderr"] < result["limit"]


@pytest.mark.parametrize(
    "test, circuit, right", [("bell", "bell-xx", "11"), ("grover-2", "grover-01", "01"), ("grover-3", "grover-101", "101")]
)
def test_a_circuit_with_fewer_than_1000_shots_cannot_pass_in_any_test(test, circuit, right):
    counts = counts_for()
    normal = score(counts)
    counts[circuit] = {right: 999}  # every shot is right, so the 3 standard errors alone would let it pass
    result = score(counts)
    assert result[test]["passed"] is False and result[test]["too_few_shots"] == {circuit: 999}
    assert set(result[test]) == set(normal[test])  # all its numbers are still there to be shown
    assert [name for name in normal if result[name]["passed"]] == [name for name in normal if name != test]
    counts[circuit] = {right: 1000}
    assert score(counts)[test]["passed"] and score(counts)[test]["too_few_shots"] == {}
