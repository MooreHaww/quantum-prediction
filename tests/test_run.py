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
    monkeypatch.setattr(run.job, "connect", lambda: SimpleNamespace(backend=machines.__getitem__))
    return tmp_path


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


def test_choosing_a_machine_by_hand_is_recorded_as_such(stand_in_for_ibm):
    run.main(["predict", "--backend", "ibm_fez"])
    [folder] = (stand_in_for_ibm / "predictions").iterdir()
    assert folder.name.endswith("-ibm_fez")
    assert "by hand" in read_json(folder / "prediction.json")["reason"]
