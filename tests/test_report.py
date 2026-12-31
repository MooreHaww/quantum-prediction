from pathlib import Path

import pytest

from circuits import ITEMS
from figures import draw_circuits, draw_histogram
from report import headline, incomplete_text, jobs_table, looks_text, shots_text, table, tuna_headline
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


def test_both_headlines_and_both_documents_give_the_pass_rule_in_the_same_words():
    rule = ("at least 1,000 shots", "minus 3 of its own standard errors, must be above")
    headlines = [headline(score(counts_where(3277)), score(counts_where(3482)), RUN), text_for(counts_where(2294))]
    documents = [Path(name).read_text(encoding="utf-8") for name in ("README.md", "docs/decisions.md")]
    assert [all(words in text for words in rule) for text in headlines + documents] == [True] * 4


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


# the run on Tuna-9: the 3-qubit prediction is a range, and a test can be incomplete

TUNA_RUN = {"backend": "Tuna-9", "started": "2027-01-02T10:00:00+00:00"}


def predicted_range(low, high, best_guess=2458):  # 2458 of 4,096 shots is 60.0%
    return {"score": score(counts_where(best_guess)), "tolerance": TOLERANCE | {"grover-3": [low, high]}, "qubits": [4, 2, 5]}


def text_for(counts, low=0.4, high=0.7):
    return tuna_headline(score(counts), predicted_range(low, high), "abc1234", TUNA_RUN)


def test_the_tuna_headline_is_the_agreed_sentence_with_a_link_to_the_prediction():
    text = text_for(counts_where(2294))
    assert (
        "> On Tuna-9, a real 9-qubit quantum computer built by QuTech in Delft, 3-qubit Grover found the marked item "
        "**56.0%** of the time, averaged over all 8 items (ideal 94.5%, best classical 37.5%, "
        "[predicted before the run](../../commit/abc1234): 40.0% to 70.0%)."
    ) in text
    assert "**Beats the classical limit:** yes" in text
    assert ("every one of the 8 items needs at least 1,000 shots and, minus 3 of its own standard errors, "
            "must be above 37.5%.") in text
    assert "**Inside the predicted range:** yes, 4.0 points below the best guess of 60.0%" in text


@pytest.mark.parametrize(
    "counts, limits, beats, inside",
    [
        (counts_where(2294), (0.6, 0.7), "yes", "no"),
        (counts_where(2294, worst_111=1536), (0.4, 0.7), "no", "yes"),
        (counts_where(3000), (0.4, 0.7), "yes", "no"),
        (counts_where(1000), (0.4, 0.7), "no", "no"),
    ],
    ids=["below the range", "one bad item", "above the range", "both missed"],
)
def test_the_two_verdicts_are_independent(counts, limits, beats, inside):
    text = text_for(counts, *limits)
    assert f"**Beats the classical limit:** {beats}." in text
    assert f"**Inside the predicted range:** {inside}, " in text


def test_what_decides_the_classical_limit_is_given_with_its_number():
    text = text_for(counts_where(2294, worst_111=1536))
    assert "By that measure, the worst item is `111`: found 37.5% of the time, which leaves 35.2%." in text


def test_an_item_with_fewer_shots_decides_even_if_it_was_found_more_often_than_the_others():
    text = text_for(counts_where(1640) | {"grover-111": {"111": 420, "000": 580}})
    assert "**Beats the classical limit:** no." in text
    assert "By that measure, the worst item is `111`: found 42.0% of the time, which leaves 37.3%." in text
    assert "Too few shots" not in text  # 1,000 is enough


def test_too_few_shots_are_given_as_the_reason_even_if_every_item_is_above_the_limit():
    text = text_for(counts_where(2294) | {"grover-110": {"110": 1}, "grover-111": {"111": 999}})
    assert "**Beats the classical limit:** no." in text
    assert "which leaves 53.7%. Too few shots: `grover-110` (1), `grover-111` (999)." in text


def test_every_circuit_with_fewer_shots_than_asked_for_is_named_with_its_number():
    counts = counts_where(2294)
    asked = {"circuits": list(counts), "shots": 4096}
    assert shots_text(asked, counts) == ""
    counts["grover-111"] = {"111": 3000, "1-1": 1095}  # shots that can't be read did come back
    assert shots_text(asked, counts) == "**Fewer than 4,096 shots:** `grover-111` (4,095)."
    del counts["grover-01"]
    assert shots_text(asked, counts) == "**Fewer than 4,096 shots:** `grover-01` (0), `grover-111` (4,095)."
    counts["bell-xx"] = {"00": 500, "11": 499}
    text = shots_text(asked, counts)
    assert text.startswith("**Fewer than 4,096 shots:** `bell-xx` (999), `grover-01` (0), `grover-111` (4,095). ")
    assert "With fewer than 1,000 in one of its circuits, a test can't pass ([the rule](" in text

    link = "docs/decisions.md#noisy-simulation-and-hardware-must-beat-the-limit"
    heading = "### Noisy simulation and hardware: must beat the limit\n"
    assert link in text and heading in Path("docs/decisions.md").read_text(encoding="utf-8")


def test_the_small_line_has_the_date_the_qubits_and_what_best_classical_means():
    last = text_for(counts_where(2294)).splitlines()[-1]
    assert last.startswith("<sub>") and last.endswith("</sub>")
    for part in ("2027-01-02", "qubits 4, 2 and 5", "Quantum Inspire", "two oracle calls plus a final guess",
                 "not a practical speedup", "build the answer into the oracle"):
        assert part in last


def test_an_incomplete_3_qubit_test_says_so_instead_of_giving_a_number():
    counts = counts_where(2294)
    del counts["grover-110"]
    text = text_for(counts)
    assert "the 3-qubit Grover test is **incomplete**: `grover-110` returned no counts" in text
    assert "40.0% to 70.0%" in text and "abc1234" in text
    assert "found the marked item" not in text and "yes" not in text and " no." not in text
    assert "2027-01-02" in text


def test_the_table_shows_the_range_and_the_best_guess():
    prediction = predicted_range(0.4, 0.7)
    lines = table(score(counts_where(2294)), prediction["score"], prediction["tolerance"]).splitlines()
    average = next(r for r in lines if "3 qubits, average" in r)
    assert "40.0% to 70.0%, best guess 60.0%" in average and "hit (-4.0 points)" in average
    assert "hit (+0.0 points)" in next(r for r in lines if "2 qubits, average" in r)


def test_the_table_gives_no_verdict_on_an_incomplete_test_but_does_on_the_others():
    counts = counts_where(2294)
    del counts["grover-110"], counts["bell-xx"]
    prediction = predicted_range(0.4, 0.7)
    text = table(score(counts), prediction["score"], prediction["tolerance"])
    rows = [[c.strip() for c in r.split("|")] for r in text.splitlines()[2:]]
    assert len(rows) == 5
    for name, ideal, measured, limit, result, guess, hit in (r[1:8] for r in rows):
        assert ideal and guess
        if "2 qubits" in name:
            assert result in ("**passed**", "-") and "incomplete" not in measured
        else:
            assert measured == "incomplete" and result in ("no verdict", "-") and hit in ("no verdict", "not scored")


def test_the_reason_is_given_if_a_test_is_incomplete_because_a_completed_job_gave_no_counts():
    counts = counts_where(2294)
    del counts["grover-110"], counts["grover-111"], counts["bell-xx"]
    states = {"grover-110": "completed", "grover-111": "failed", "bell-xx": "failed", "grover-00": "completed"}
    plan = {"batches": [{"jobs": [{"circuit": name, "status": status} for name, status in states.items()]}]}
    text = incomplete_text(score(counts), plan)
    assert text.startswith("**Why the 3-qubit Grover test is incomplete:** Quantum Inspire reports `grover-110` as completed")
    assert "gave no counts" in text and "not sent again" in text
    assert "grover-111" not in text and "Bell" not in text  # their jobs failed, which is another reason
    assert incomplete_text(score(counts_where(2294)), plan) == ""

    link, heading = "docs/decisions.md#three-jobs-count-as-one-run", "### Three jobs count as one run\n"
    assert link in text and heading in Path("docs/decisions.md").read_text(encoding="utf-8")


def test_every_look_that_made_us_wait_is_counted():
    looks = [{"go": False}, {"go": False}, {"go": True}]
    assert "3 times" in looks_text(looks) and "waited 2 times" in looks_text(looks)
    assert "looks.json" in looks_text(looks)
    assert "checked 1 time," in looks_text([{"go": True}]) and "waited 0 times" in looks_text([{"go": True}])


def sent(number, names, counts=True):
    result = {"status": "completed", "counts": {"00": 1}} if counts else {"status": "failed", "counts": None}
    batch = {"id": number, "status": "finished", "sent": f"2027-01-02T10:0{number - 501}:00+00:00"}
    return batch | {"jobs": [{"circuit": n} | result for n in names]}


def test_every_job_is_listed_and_the_extra_ones_are_marked():
    never_sent = sent(503, ["grover-11"], counts=False) | {"sent": None}
    cut_off = sent(505, ["grover-11"], counts=False) | {"status": "planned"}  # queueing it never arrived
    lines = jobs_table([{"batches": [sent(501, ["bell-zz", "bell-xx"]), sent(502, ["grover-110"], counts=False), never_sent,
                                     sent(504, ["grover-110"]), cut_off]}]).splitlines()[2:]
    assert len(lines) == 3
    assert "501" in lines[0] and "2 of 2" in lines[0] and "extra" not in lines[0]
    assert "502" in lines[1] and "0 of 1 (failed)" in lines[1] and "extra" not in lines[1]
    assert "504" in lines[2] and "`grover-110`" in lines[2] and "extra" in lines[2] and "2027-01-02 10:03" in lines[2]
