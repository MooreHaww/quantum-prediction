"""The circuits for Tuna-9: only Ry, Rz and CZ, on three qubits in a row, and the text that is sent."""

import io
import json
from math import degrees, pi

import pytest
from qiskit import QuantumCircuit

import chip
from chip import chip_problems, read_counts, row_circuits, steps, to_text
from circuits import all_circuits, ideal_distribution
from hardware import two_qubit_depth
from ideal import exact_probabilities, ideal_problems


@pytest.fixture(scope="module")
def circuits():
    return row_circuits()


def test_the_14_circuits_use_only_ry_rz_and_cz(circuits):
    assert [c.name for c in circuits] == [c.name for c in all_circuits()]
    used = {s.operation.name for c in circuits for s in c.data}
    assert used == {"ry", "rz", "cz", "barrier", "measure"}


def test_they_still_equal_theory_and_are_no_deeper_than_before(circuits):
    assert ideal_problems(circuits) == []
    assert max(two_qubit_depth(c) for c in circuits) == 39


def test_every_angle_is_a_multiple_of_45_degrees_so_rounding_to_5_changes_nothing(circuits):
    angles = {round(degrees(s.operation.params[0]), 6) for c in circuits for s in c.data if s.operation.params}
    assert all(angle % 45 == 0 for angle in angles), angles


@pytest.mark.parametrize("backwards", [["ry"], ["rz"], ["ry", "rz"]], ids="+".join)
def test_a_gate_that_turns_the_wrong_way_would_not_change_the_result(circuits, backwards):
    # Rx is reported to do this on Tuna-9 (docs/quantum-inspire.md), which is why it is left out
    for circuit in circuits:
        turned = circuit.copy_empty_like()
        for s in circuit.data:
            angle = [-p for p in s.operation.params]
            turned.append(type(s.operation)(*angle) if s.operation.name in backwards else s.operation, s.qubits, s.clbits)
        before, after = exact_probabilities(circuit), exact_probabilities(turned)
        for item in ideal_distribution(circuit.name):
            assert after.get(item, 0) == pytest.approx(before.get(item, 0), abs=1e-9)


def small():
    """Its bit 0 is on the third qubit of the row, and its bit 1 on the second."""
    circuit = QuantumCircuit(3, 2, name="small")
    circuit.rz(pi / 2, 2)
    circuit.ry(-pi / 4, 1)
    circuit.cz(1, 2)
    circuit.barrier(1, 2)
    circuit.measure([1, 2], [1, 0])
    return circuit


def test_a_circuit_is_written_as_text_on_the_chosen_qubits_and_each_is_measured_into_the_bit_with_its_number():
    assert to_text(small(), (4, 2, 5)) == (
        "version 3.0\n\nqubit[9] q\nbit[9] b\n\n"
        "Rz(1.5707963268) q[5]\nRy(-0.7853981634) q[2]\nCZ q[2], q[5]\n"
        "barrier q[2]\nbarrier q[5]\nb[5] = measure q[5]\nb[2] = measure q[2]\n"
    )
    assert steps(small(), (4, 2, 5))[-2:] == [["measure", [5], 5], ["measure", [2], 2]]


def test_an_answer_is_read_by_qubit_and_written_in_the_order_of_the_circuits_own_bits():
    answer = {"000000000": 1, "000100000": 2, "000000100": 3, "000100100": 4}  # none, qubit 5, qubit 2, both
    assert read_counts(to_text(small(), (4, 2, 5)), answer) == {"00": 1, "01": 2, "10": 3, "11": 4}


def test_zeros_that_are_missing_on_the_left_change_nothing():
    assert read_counts(to_text(small(), (4, 2, 5)), {"000000100": 3, "100": 1}) == {"10": 4}


@pytest.mark.parametrize("answer", ["000000001", "0000-10100", "0-1", "0000000100", "01", "10", "11", "001000000"])
def test_an_answer_that_does_not_fit_counts_as_wrong_and_is_never_taken_for_an_item(answer):
    """A 1 at a qubit that is not measured, a -1, too many places, what only looks like an item, or the order turned round."""
    counts = {"000000100": 3, answer: 5}
    assert read_counts(to_text(small(), (4, 2, 5)), counts) == {"10": 3, f"unreadable {answer}": 5}


@pytest.mark.parametrize("gate", ["rx", "h", "x", "cx", "reset"])
def test_a_circuit_with_any_other_gate_is_never_written(gate):
    circuit = QuantumCircuit(3, 1, name="bad")
    getattr(circuit, gate)(*{"rx": (pi, 0), "cx": (0, 1)}.get(gate, (0,)))
    with pytest.raises(ValueError, match=f"bad.*{gate}"):
        to_text(circuit, (4, 2, 5))


def record(**changes):
    """The parts of Tuna-9's public record that matter here, as published on 2026-12-31."""
    pairs = [[0, 1], [0, 2], [1, 3], [1, 4], [2, 4], [2, 5], [3, 6], [4, 6], [4, 7], [5, 7], [6, 8], [7, 8]]
    return {"id": 6, "name": "Tuna-9", "status": "idle", "nqubits": 9, "max_number_of_shots": 131072,
            "max_jobs_per_batch_job": 5, "topology": pairs + [p[::-1] for p in pairs],
            "gateset": ["Rx", "Ry", "Rz", "H", "CZ", "measure", "barrier"],
            "default_compiler_config": {"mapping": [], "routing": [], "optimization": [], "decomposition": [{"path": "x"}]},
            } | changes


@pytest.mark.parametrize("status", ["idle", "executing"])
def test_the_chip_is_ready_when_it_is_idle_or_running_someone_elses_job(status):
    assert chip_problems(record(status=status), (4, 2, 5)) == []


@pytest.mark.parametrize(
    "changes, complaint",
    [
        ({"status": "offline"}, "offline"),
        ({"status": "calibrating"}, "calibrating"),
        ({"status": "benchmarking"}, "benchmarking"),
        ({"status": None}, "None"),
        ({"max_number_of_shots": 4095}, "4095 shots"),
        ({"max_jobs_per_batch_job": 4}, "4 circuits"),
        ({"nqubits": 17}, "17 qubits"),
        ({"topology": [[2, 4], [4, 2]]}, "2-5"),
        ({"gateset": ["Ry", "CZ"]}, "Rz"),
        ({"default_compiler_config": {"optimization": [{"path": "x"}], "decomposition": []}}, "optimization"),
    ],
    ids=lambda v: v if isinstance(v, str) else "",
)
def test_anything_that_no_longer_fits_the_prediction_means_waiting(changes, complaint):
    [problem] = chip_problems(record(**changes), (4, 2, 5))
    assert complaint in problem


def test_the_public_record_is_found_by_its_name_and_only_if_there_is_exactly_one(monkeypatch):
    def published(*records):
        answer = io.BytesIO(json.dumps({"items": records}).encode())
        monkeypatch.setattr(chip.urllib.request, "urlopen", lambda *args, **kwargs: answer)

    published(record(id=5, name="Tuna-5"), record())
    assert chip.read_record("Tuna-9")["id"] == 6
    for records in ([], [record(), record(id=7)]):
        published(*records)
        with pytest.raises(ValueError):
            chip.read_record("Tuna-9")
