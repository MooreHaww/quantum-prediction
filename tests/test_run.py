from types import SimpleNamespace

import pytest
from qiskit_ibm_runtime.fake_provider import FakeFez, FakeKingston

import run
from prediction import read_json, write_json


@pytest.mark.parametrize("machine", [FakeKingston, FakeFez])
def test_the_full_rehearsal_passes(machine, capsys):
    measured = run.rehearse(machine())
    assert all(test["passed"] for test in measured.values())
    assert "3 qubits, worst item" in capsys.readouterr().out


@pytest.mark.parametrize("command", [["predict"], ["submit", "any"], ["fetch"]])
def test_commands_that_reach_ibm_are_refused_from_a_test(command, tmp_path, monkeypatch):
    monkeypatch.setattr(run, "rehearse_all", lambda: None)
    monkeypatch.setattr(run, "ROOT", tmp_path)
    with pytest.raises(RuntimeError, match="test"):
        run.main(command)


@pytest.fixture
def stand_in_for_ibm(tmp_path, monkeypatch):
    """The predict command only reads calibrations, so saved snapshots can play the live machines."""
    machines = {"ibm_kingston": FakeKingston(), "ibm_fez": FakeFez()}
    monkeypatch.setattr(run, "rehearse_all", lambda: None)
    monkeypatch.setattr(run, "ROOT", tmp_path)
    monkeypatch.setattr(run, "PREDICTION_SEEDS", [42])  # one seed is enough here, 16 take minutes
    monkeypatch.setattr(run.job, "connect", lambda: SimpleNamespace(backend=machines.__getitem__))
    return tmp_path


def test_a_real_prediction_uses_all_16_agreed_seeds(monkeypatch, tmp_path):
    machines = {"ibm_kingston": FakeKingston(), "ibm_fez": FakeFez()}
    used = []

    def spy(*args, seeds, **kwargs):
        used.extend(seeds)
        raise InterruptedError

    monkeypatch.setattr(run, "rehearse_all", lambda: None)
    monkeypatch.setattr(run, "ROOT", tmp_path)
    monkeypatch.setattr(run.job, "connect", lambda: SimpleNamespace(backend=machines.__getitem__))
    monkeypatch.setattr(run, "make_prediction", spy)
    with pytest.raises(InterruptedError):
        run.main(["predict"])
    assert used == [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 14, 15, 42]


def test_predict_then_report_for_a_finished_job(stand_in_for_ibm, capsys):
    root = stand_in_for_ibm
    run.main(["predict"])
    [folder] = (root / "predictions").iterdir()
    prediction = read_json(folder / "prediction.json")
    assert folder.name.endswith("-ibm_kingston")  # the lower two-qubit error of the two snapshots
    assert set(prediction["calibrations"]) == {"ibm_kingston", "ibm_fez"}
    assert "disagree" in prediction["reason"]
    assert "Measured" not in capsys.readouterr().out  # nothing has been measured yet

    (root / "results").mkdir()
    write_json(root / "results" / "job.json", {"job_id": "abc123", "prediction": folder.name})
    saved = {"job_id": "abc123", "backend": "ibm_kingston", "started": "2026-12-28T10:00:00Z", "usage_seconds": 23}
    write_json(root / "results" / "counts.json", saved | {"calibration_changed": True, "counts": prediction["counts"]})
    run.main(["report"])
    text = capsys.readouterr().out
    assert "One run on `ibm_kingston` on 2026-12-28" in text
    assert "hit (+0.0 points)" in text
    assert "calibration changed" in text
    assert "Fewer than" not in text

    fewer = prediction["counts"] | {"bell-xx": {"00": 250, "11": 249}}
    write_json(root / "results" / "counts.json", saved | {"calibration_changed": True, "counts": fewer})
    run.main(["report"])
    assert "**Fewer than 4,096 shots:** `bell-xx` (499)." in capsys.readouterr().out


def test_the_tolerances_saved_with_the_prediction_decide_even_if_the_rules_change_later(stand_in_for_ibm, capsys):
    root = stand_in_for_ibm
    run.main(["predict"])
    [folder] = (root / "predictions").iterdir()
    prediction = read_json(folder / "prediction.json")
    strict = {test: -1 for test in prediction["tolerance"]}  # nothing can hit these
    write_json(folder / "prediction.json", prediction | {"tolerance": strict})
    (root / "results").mkdir()
    write_json(root / "results" / "job.json", {"job_id": "abc123", "prediction": folder.name})
    saved = {"job_id": "abc123", "backend": "ibm_kingston", "started": "2026-12-28T10:00:00Z", "usage_seconds": 23}
    write_json(root / "results" / "counts.json", saved | {"calibration_changed": True, "counts": prediction["counts"]})
    capsys.readouterr()
    run.main(["report"])
    text = capsys.readouterr().out
    assert "miss (+0.0 points)" in text and "hit (" not in text


def test_choosing_a_machine_by_hand_is_recorded_as_such(stand_in_for_ibm):
    run.main(["predict", "--backend", "ibm_fez"])
    [folder] = (stand_in_for_ibm / "predictions").iterdir()
    assert folder.name.endswith("-ibm_fez")
    assert "by hand" in read_json(folder / "prediction.json")["reason"]


def test_figures_leave_the_histogram_of_a_circuit_without_counts_as_it_is(tmp_path, monkeypatch):
    monkeypatch.setattr(run, "ROOT", tmp_path)
    (tmp_path / "results").mkdir()
    saved = {"backend": "Tuna-9", "started": "2027-01-02T10:00:00+00:00", "counts": {"grover-10": {"10": 4096}}}
    write_json(tmp_path / "results" / "counts.json", saved)
    run.main(["figures"])
    assert (tmp_path / "images" / "histogram-10.png").exists()
    assert not (tmp_path / "images" / "histogram-110.png").exists()
