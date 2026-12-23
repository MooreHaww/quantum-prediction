import pytest

from circuits import ITEMS
from figures import draw_circuits, draw_histogram
from report import headline, table
from rules import TOLERANCE, score

RUN = {"backend": "ibm_kingston", "started": "2026-12-28T10:00:00Z"}


def counts_where(good_3, worst_111=None, shots=4096):
    counts = {name: {"00": 2000, "11": 2000, "01": 96} for name in ("bell-zz", "bell-xx")}
    for item in ITEMS[2]:
        counts[f"grover-{item}"] = {item: 4000, "11" if item != "11" else "00": 96}
    for item in ITEMS[3]:
        good = worst_111 if item == "111" and worst_111 else good_3
        counts[f"grover-{item}"] = {item: good, "111" if item != "111" else "000": shots - good}
    return counts


def test_headline_gives_the_measured_average_with_everything_it_is_compared_to():
    text = headline(score(counts_where(3277)), score(counts_where(3482)), RUN)
    assert "found the marked item **80.0%** of the time, averaged over all 8 items" in text
    assert "(ideal 94.5%, best classical 37.5%, predicted 85.0%)" in text
    assert "**Passed**" in text


def test_headline_names_the_machine_and_date_and_explains_the_classical_limit():
    text = headline(score(counts_where(3277)), score(counts_where(3482)), RUN)
    assert "One run on `ibm_kingston` on 2026-12-28" in text
    assert "two oracle calls plus a final guess" in text
    assert "build the answer into the oracle" in text


def test_a_miss_stands_beside_the_headline_even_with_a_good_average():
    text = headline(score(counts_where(3277, worst_111=1200)), score(counts_where(3482)), RUN)
    assert "**Missed**" in text
    assert "Passed" not in text
    assert "`111`" in text


def test_every_measured_value_in_the_table_has_its_ideal_beside_it():
    rows = [r.split("|") for r in table(score(counts_where(3277)), score(counts_where(3482)), TOLERANCE).splitlines()]
    header = [c.strip() for c in rows[0]]
    ideal, measured = header.index("Ideal"), header.index("Measured")
    assert measured == ideal + 1
    assert len(rows) == 2 + 5  # Bell, then average and worst item for each size
    assert all(r[ideal].strip() and r[measured].strip() for r in rows[2:])


def test_the_table_scores_averages_as_hit_or_miss_but_not_worst_items():
    lines = table(score(counts_where(3277)), score(counts_where(3800)), TOLERANCE).splitlines()
    average = next(r for r in lines if "3 qubits, average" in r)
    worst = next(r for r in lines if "3 qubits, worst" in r)
    assert "miss (-12.8 points)" in average
    assert "not scored" in worst


@pytest.mark.parametrize("item", ["10", "110"])
def test_histogram_shows_ideal_and_measured_side_by_side(tmp_path, item):
    path = tmp_path / "h.png"
    axes = draw_histogram(item, counts_where(3277)[f"grover-{item}"], "Simulated", "old snapshot", path)
    ideal, measured = [[bar.get_height() for bar in group] for group in axes.containers]
    position = ITEMS[len(item)].index(item)
    assert ideal[position] == pytest.approx({"10": 100, "110": 94.53125}[item])
    assert measured[position] == pytest.approx({"10": 4000, "110": 3277}[item] / 4096 * 100)
    assert "old snapshot" in axes.get_title(loc="left")
    assert [t.get_text() for t in axes.get_legend().get_texts()] == ["Ideal", "Simulated"]
    assert path.stat().st_size > 0


def test_circuit_diagrams_are_drawn_for_both_examples(tmp_path):
    draw_circuits(tmp_path)
    assert sorted(f.name for f in tmp_path.iterdir()) == ["circuit-10.png", "circuit-110.png"]
