import json

import pytest
from qiskit_aer import AerSimulator
from qiskit_ibm_runtime.fake_provider import FakeFez, FakeKingston

import prediction
from circuits import all_circuits
from hardware import transpile_for
from ideal import ideal_problems
from prediction import calibration, choose_backend, load_prediction, make_prediction
from rules import score


def cal(two_qubit, readout):
    return {"two_qubit_error": two_qubit, "readout_error": readout, "calibrated": "2026-12-23T08:00:00+00:00"}


def test_calibration_reads_the_median_errors_of_a_machine():
    # medians worked out from the snapshot files while writing docs/research.md
    assert calibration(FakeKingston())["two_qubit_error"] == pytest.approx(0.00182777, abs=1e-7)
    assert calibration(FakeFez())["two_qubit_error"] == pytest.approx(0.00390338, abs=1e-7)
    assert calibration(FakeFez())["readout_error"] == pytest.approx(0.00756836, abs=1e-7)
    assert calibration(FakeKingston())["calibrated"].startswith("2026-04-15")


def test_the_machine_better_on_both_numbers_is_chosen():
    name, reason = choose_backend({"ibm_kingston": cal(0.004, 0.02), "ibm_fez": cal(0.003, 0.01)})
    assert name == "ibm_fez"
    assert "both" in reason


def test_two_qubit_error_decides_when_the_numbers_disagree():
    name, reason = choose_backend({"ibm_kingston": cal(0.002, 0.02), "ibm_fez": cal(0.004, 0.01)})
    assert name == "ibm_kingston"
    assert "disagree" in reason


@pytest.fixture(scope="module")
def saved(tmp_path_factory):
    folder = tmp_path_factory.mktemp("predictions") / "2026-12-23-fake_kingston"
    make_prediction(FakeKingston(), folder, {"fake_kingston": cal(0.002, 0.01)}, "test reason")
    return folder


def test_a_saved_prediction_records_what_was_predicted_and_why(saved):
    data = json.loads((saved / "prediction.json").read_text(encoding="utf-8"))
    assert data["backend"] == "fake_kingston"
    assert data["calibrations"] == {"fake_kingston": cal(0.002, 0.01)}
    assert data["reason"] == "test reason"
    assert data["tolerance"] == {"bell": 0.10, "grover-2": 0.05, "grover-3": 0.05}
    assert data["expected_direction"] == "hardware comes out worse than predicted"
    assert data["score"] == score(data["counts"])
    assert data["score"]["grover-3"]["average"] < 0.93


def test_the_frozen_circuits_come_back_exactly_as_saved(saved):
    _, circuits = load_prediction(saved)
    assert circuits == transpile_for(FakeKingston())
    assert [c.name for c in circuits] == [c.name for c in all_circuits()]
    assert ideal_problems(circuits) == []


def test_a_saved_prediction_is_never_replaced(saved):
    before = (saved / "prediction.json").read_bytes()
    with pytest.raises(FileExistsError):
        make_prediction(FakeKingston(), saved, {}, "second try")
    assert (saved / "prediction.json").read_bytes() == before


def test_nothing_is_saved_when_a_circuit_check_fails(tmp_path, monkeypatch):
    monkeypatch.setattr(prediction, "transpile_for", lambda backend: all_circuits())  # not transpiled
    with pytest.raises(RuntimeError, match="fake_kingston has no"):
        make_prediction(FakeKingston(), tmp_path / "p", {}, "")
    assert not (tmp_path / "p").exists()


def test_nothing_is_saved_when_the_noisy_simulation_fails_the_pass_rules(tmp_path, monkeypatch):
    coin_tosses = {
        c.name: {item: 4096 // 2**c.num_clbits for item in map(lambda i: f"{i:0{c.num_clbits}b}", range(2**c.num_clbits))}
        for c in all_circuits()
    }
    monkeypatch.setattr(prediction, "simulate", lambda backend, circuits, seed: coin_tosses)
    with pytest.raises(RuntimeError, match="noisy simulation"):
        make_prediction(FakeKingston(), tmp_path / "p", {}, "")
    assert not (tmp_path / "p").exists()


def test_simulating_never_hands_the_machine_itself_to_the_sampler(monkeypatch):
    modes = []

    def spy(mode, seed=None):
        modes.append(mode)
        raise InterruptedError

    monkeypatch.setattr("hardware.make_sampler", spy)
    with pytest.raises(InterruptedError):
        prediction.simulate(FakeKingston(), [], seed=1)
    assert isinstance(modes[0], AerSimulator)
