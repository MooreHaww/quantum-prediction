"""Reading Tuna-9's published numbers, and simulating our circuits with that much noise. Nothing here is live."""

from math import exp, pi
from statistics import median

import pytest
from qiskit import QuantumCircuit

from chip import row_circuits
from circuits import SHOTS, ideal_success
from hardware import circuit_problems
from noise import PANELS, Machine, best_row, newest, numbers, read_panel, rows, simulated
from prediction import PREDICTION_SEEDS
from rules import score
from stand_in import made_up

FRESH = [1.0, 2.0, 2.0, 5.0]  # the dashboard repeats a value every minute until the next measurement


def perfect(**changes):
    found = {name: dict.fromkeys("245", 1e12 if name.startswith("t") else 0) for name in PANELS}
    return found | {"bell": {"2-4": 0, "2-5": 0}} | changes


def test_a_chart_is_read_as_one_list_of_values_per_qubit_or_pair():
    def line(label, values):
        fields = [{"name": "Time"}, {"name": "Value", "config": {"displayNameFromDS": label}}]
        return {"schema": {"fields": fields}, "data": {"values": [[1, 2, 3], values]}}

    answer = {"results": {"A": {"frames": [line("q0", [1.5, None, 2.5]), line("q3q1", [4, 5, 6])]},
                          "B": {"frames": [line("Average", [9, 9, 9])]}}}
    assert read_panel(answer) == {"0": [1.5, 2.5], "1-3": [4, 5, 6]}


def test_the_prediction_uses_medians_and_the_last_look_uses_the_newest_values():
    history = {"t1": {"4": FRESH}, "readout": {"4": FRESH}}
    assert numbers(history, median) == {"t1": {"4": 2.0}, "readout": {"4": pytest.approx(0.02)}}
    assert numbers(history, newest) == {"t1": {"4": 5.0}, "readout": {"4": pytest.approx(0.05)}}


@pytest.mark.parametrize("values", [[], [3.0], [3.0, 3.0, 3.0]], ids=["none", "one", "never changed"])
def test_what_was_not_measured_in_the_last_6_hours_is_left_out(values):
    assert numbers({"t1": {"4": values, "2": FRESH}}, median) == {"t1": {"2": 2.0}}


@pytest.mark.parametrize("name, wrong", [("t1", 0), ("t1", -3), ("t1", float("nan")), ("readout", -1), ("readout", 100)])
def test_an_impossible_value_counts_as_missing(name, wrong):
    assert numbers({name: {"4": [1.0, 2.0, wrong]}}, newest) == {name: {}}


def test_only_rows_with_every_number_can_be_chosen_and_both_directions_are_tried():
    assert rows(made_up()) == [(4, 2, 5), (5, 2, 4)]
    assert rows(made_up(t1={"4": 25, "2": 30})) == []
    assert rows(made_up(bell={"2-4": 0.018})) == []


def test_the_simulated_machine_accepts_our_circuits():
    assert circuit_problems(row_circuits(), Machine(made_up(), (4, 2, 5), "best_guess")) == []


# worked out with a separate exact simulation, written only to check this one: Bell sum, 2-qubit and 3-qubit average
EXPECTED = {
    "low": (1.831, 0.9288, 0.3503),
    "best_guess": (1.860, 0.9517, 0.5708),
    "high": (1.868, 0.9579, 0.6514),
}


@pytest.mark.parametrize("case", EXPECTED)
def test_the_noise_agrees_with_a_separate_exact_simulation(case):
    result = score(simulated(made_up(), (4, 2, 5), case, row_circuits(), PREDICTION_SEEDS[:4]))
    bell, two, three = EXPECTED[case]
    assert result["bell"]["value"] == pytest.approx(bell, abs=0.01)
    assert result["grover-2"]["average"] == pytest.approx(two, abs=0.005)
    assert result["grover-3"]["average"] == pytest.approx(three, abs=0.005)


def test_a_case_can_also_be_given_as_a_share_and_a_phase_time():
    def counts(case):
        return simulated(made_up(), (4, 2, 5), case, row_circuits()[:3], [1])

    assert counts((0.35, "t2_echo")) == counts("best_guess") != counts((1.0, "t2_ramsey")) == counts("low")


def test_without_noise_the_simulation_gives_the_ideal_result():
    result = score(simulated(perfect(), (4, 2, 5), "low", row_circuits(), [1]))
    assert (result["bell"]["value"], result["grover-2"]["worst"]) == (2, 1)
    assert result["grover-3"]["average"] == pytest.approx(ideal_success(3), abs=0.005)


def chance_of_one(circuit, found):
    circuit.measure_all()
    counts = simulated(found, (4, 2, 5), "low", [circuit], [1])[circuit.name]
    return sum(n for item, n in counts.items() if item[-1] == "1") / SHOTS


def test_a_waiting_qubit_decays():
    # the first qubit is flipped and then waits while the other two do 50 gates of 60 ns
    circuit = QuantumCircuit(3, name="wait")
    circuit.ry(pi, 0)
    circuit.cz(0, 1)
    for _ in range(50):
        circuit.cz(1, 2)
    found = perfect(t1={"4": 3.0, "2": 1e12, "5": 1e12}, t2_ramsey={"4": 6.0, "2": 1e12, "5": 1e12})
    assert chance_of_one(circuit, found) == pytest.approx(exp(-3.08 / 3.0), abs=0.03)


def test_a_qubit_that_starts_wrong_is_counted():
    circuit = QuantumCircuit(3, name="start")
    circuit.rz(pi, 0)
    assert chance_of_one(circuit, perfect(start={"4": 0.2, "2": 0, "5": 0})) == pytest.approx(0.2, abs=0.03)


def test_the_row_with_the_highest_best_guess_is_chosen():
    # 4-2-5 and 4-2-0 share everything except the last qubit, and qubit 0 is read badly
    found = made_up()
    for name in PANELS:
        found[name] |= {"0-2": 0.02} if name == "bell" else {"0": found[name]["5"]}
    found["readout"]["0"] = 0.30
    assert set(best_row(found, row_circuits(), [1])) == {4, 2, 5}
