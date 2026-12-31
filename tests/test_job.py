import subprocess
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest
from qiskit_ibm_runtime.fake_provider import FakeKingston

import job
from circuits import SEED
from hardware import make_sampler
from prediction import load_prediction, make_prediction, read_json, write_json
from rules import TOLERANCE, hits, score


FAKE_CRN = ":".join(["crn", "v1", "made-up"])  # assembled, so it does not trip the commit check
PREDICTION = Path("C:/Users/someone/project/predictions/2026-12-23-ibm_fez")


@pytest.fixture(scope="module")
def prediction_and_circuits(tmp_path_factory):
    folder = tmp_path_factory.mktemp("made") / "p"
    make_prediction(FakeKingston(), folder, {}, "test", seeds=[SEED])
    return load_prediction(folder)


@pytest.fixture
def repo(tmp_path):
    """A git repo whose only commit, holding a prediction, is pushed to a second local repo."""

    def git(*args):
        subprocess.run(["git", "-C", str(tmp_path / "work"), *args], check=True, capture_output=True)

    subprocess.run(["git", "init", "--bare", str(tmp_path / "remote")], check=True, capture_output=True)
    subprocess.run(["git", "init", "-b", "main", str(tmp_path / "work")], check=True, capture_output=True)
    folder = tmp_path / "work" / "predictions" / "p"
    folder.mkdir(parents=True)
    write_json(folder / "prediction.json", {"any": "content"})
    (folder / "circuits.qpy").write_bytes(b"circuits")
    git("config", "user.name", "test")
    git("config", "user.email", "test@example.invalid")
    git("remote", "add", "origin", str(tmp_path / "remote"))
    git("add", ".")
    git("commit", "-m", "prediction")
    return SimpleNamespace(folder=folder, git=git, root=tmp_path / "work")


def test_a_committed_and_pushed_prediction_is_accepted(repo):
    repo.git("push", "-u", "origin", "main")
    assert job.publishing_problems(repo.folder) == []


def test_an_unpushed_prediction_is_refused(repo):
    assert any("pushed" in p for p in job.publishing_problems(repo.folder))
    repo.git("push", "-u", "origin", "main")
    repo.git("commit", "--allow-empty", "-m", "later change")
    assert any("pushed" in p for p in job.publishing_problems(repo.folder))


def test_any_uncommitted_change_is_refused_so_the_pass_rules_are_fixed_too(repo):
    repo.git("push", "-u", "origin", "main")
    (repo.root / "rules.py").write_text("limit = 0")
    assert any("uncommitted" in p for p in job.publishing_problems(repo.folder))


def test_a_prediction_hidden_by_gitignore_is_refused(repo):
    repo.git("rm", "-r", "--cached", "predictions")
    (repo.root / ".gitignore").write_text("predictions/\n")
    repo.git("add", ".gitignore")
    repo.git("commit", "-m", "hide it")
    repo.git("push", "-u", "origin", "main")
    assert any("not in git" in p for p in job.publishing_problems(repo.folder))


@pytest.fixture
def ready(prediction_and_circuits):
    prediction, circuits = prediction_and_circuits
    return {
        "prediction": prediction,
        "circuits": circuits,
        "backend": FakeKingston(),
        "status": SimpleNamespace(operational=True, status_msg="active"),
        "usage": {"usage_remaining_seconds": 600, "usage_limit_reached": False},
        "now": datetime.fromisoformat(prediction["created"]) + timedelta(minutes=5),
    }


def test_nothing_blocks_a_run_that_is_ready(ready):
    assert job.run_problems(**ready) == []


@pytest.mark.parametrize(
    "change, complaint",
    [
        ({"status": SimpleNamespace(operational=False, status_msg="active")}, "not running"),
        ({"status": SimpleNamespace(operational=True, status_msg="internal")}, "not running"),
        ({"usage": {"usage_remaining_seconds": 59}}, "59 s"),
        ({"usage": {}}, "free time"),
        ({"usage": {"usage_remaining_seconds": 600, "usage_limit_reached": True}}, "limit"),
    ],
)
def test_a_run_that_is_not_ready_is_blocked(ready, change, complaint):
    assert any(complaint in p for p in job.run_problems(**(ready | change)))


def test_60_seconds_left_is_enough(ready):
    assert job.run_problems(**(ready | {"usage": {"usage_remaining_seconds": 60}})) == []


def test_a_prediction_from_another_day_is_blocked(ready):
    ready["now"] += timedelta(days=1)
    assert any("same day" in p for p in job.run_problems(**ready))


def test_a_prediction_for_another_machine_is_blocked(ready):
    ready["prediction"] = ready["prediction"] | {"backend": "ibm_fez"}
    assert any("ibm_fez" in p for p in job.run_problems(**ready))


def test_a_prediction_that_missed_the_pass_rules_is_blocked(ready):
    counts = ready["prediction"]["counts"] | {"grover-110": {"110": 1000, "000": 3096}}
    ready["prediction"] = ready["prediction"] | {"counts": counts}
    assert any("noisy simulation" in p for p in job.run_problems(**ready))


def test_reserving_a_job_twice_is_refused(tmp_path, ready):
    # the file exists before the job is sent, so a crash while sending cannot lead to a second job
    path = tmp_path / "results" / "job.json"
    job.reserve(path, PREDICTION, ready["prediction"])
    assert read_json(path)["job_id"] is None
    with pytest.raises(FileExistsError):
        job.reserve(path, PREDICTION, ready["prediction"])


def test_the_job_file_holds_only_what_is_safe_to_publish(tmp_path, ready):
    path = tmp_path / "job.json"
    job.reserve(path, PREDICTION, ready["prediction"])
    job.save_job_id(path, "abc123")
    record = read_json(path)
    assert set(record) == {"job_id", "backend", "submitted", "prediction", "circuits"}
    assert record["job_id"] == "abc123"
    assert record["prediction"] == "2026-12-23-ibm_fez"  # no full path, which would show the user name
    assert record["circuits"] == ready["prediction"]["circuits"]


def test_a_sent_job_has_its_id_saved_and_the_next_step_shown(tmp_path, ready, capsys):
    path = tmp_path / "job.json"
    job.reserve(path, PREDICTION, ready["prediction"])
    job.record_sending(lambda: SimpleNamespace(job_id=lambda: "abc123"), path)
    assert read_json(path)["job_id"] == "abc123"
    shown = capsys.readouterr().out
    assert "abc123" in shown and "git add results/job.json" in shown and "git push" in shown
    assert job.RECOVERY not in shown


@pytest.mark.parametrize("problem", [ConnectionError, KeyboardInterrupt])
def test_an_interrupted_sending_shows_the_recovery_steps_and_keeps_the_job_file(tmp_path, ready, capsys, problem):
    def interrupted():
        raise problem

    path = tmp_path / "job.json"
    job.reserve(path, PREDICTION, ready["prediction"])
    with pytest.raises(problem):
        job.record_sending(interrupted, path)
    assert job.RECOVERY in capsys.readouterr().out
    assert read_json(path)["job_id"] is None


def test_a_refused_second_job_shows_the_recovery_steps_only_if_the_first_was_interrupted(tmp_path, ready):
    path = tmp_path / "job.json"
    job.reserve(path, PREDICTION, ready["prediction"])
    assert job.already_sent_message(path) == job.RECOVERY
    job.save_job_id(path, "abc123")
    assert job.already_sent_message(path) != job.RECOVERY


def test_the_readme_has_the_same_recovery_steps_as_the_terminal():
    readme = (Path(job.__file__).parent / "README.md").read_text(encoding="utf-8")
    assert all(line in readme for line in job.RECOVERY.splitlines())
    assert "git add results/job.json" in readme


def test_the_checks_run_again_after_the_prompt(monkeypatch):
    # the prompt can stay open for hours, even past midnight
    answers = iter(["ready", SystemExit("the prediction was not made on the same day")])

    def check():
        answer = next(answers)
        if isinstance(answer, SystemExit):
            raise answer
        return answer

    monkeypatch.setattr("builtins.input", lambda prompt: "ibm_fez")
    with pytest.raises(SystemExit, match="same day"):
        job.confirm(check, "ibm_fez")


def test_anything_but_the_machine_name_sends_nothing(monkeypatch):
    monkeypatch.setattr("builtins.input", lambda prompt: "yes")
    with pytest.raises(SystemExit, match="Not sent"):
        job.confirm(lambda: "ready", "ibm_fez")


def test_submitting_from_a_test_is_refused_before_anything_else_happens():
    with pytest.raises(RuntimeError, match="test"):
        job.submit(folder=None, job_file=None)


def test_connecting_to_ibm_from_a_test_is_refused():
    with pytest.raises(RuntimeError, match="test"):
        job.connect()


class FinishedJob:
    """Stands in for IBM's job object around a result simulated here."""

    def __init__(self, status, result=None, calibrated="2026-04-15T09:15:15+02:00"):
        self._status, self._result, self._calibrated = status, result, calibrated

    def status(self):
        return self._status

    def result(self):
        return self._result

    def usage(self):
        return 23

    def metrics(self):
        return {"timestamps": {"running": "2026-12-23T10:00:00Z"}, "instance": FAKE_CRN}

    def properties(self):
        return SimpleNamespace(last_update_date=datetime.fromisoformat(self._calibrated))


@pytest.fixture(scope="module")
def simulated_result(prediction_and_circuits):
    prediction, circuits = prediction_and_circuits
    return make_sampler(FakeKingston(), seed=7).run(circuits, shots=prediction["shots"]).result()


@pytest.fixture
def sent(tmp_path, ready):
    path = tmp_path / "results" / "job.json"
    calibrations = {"fake_kingston": {"calibrated": "2026-04-15T09:15:15+02:00"}}
    prediction = ready["prediction"] | {"calibrations": calibrations}
    job.reserve(path, PREDICTION, prediction)
    job.save_job_id(path, "abc123")
    return SimpleNamespace(file=path, prediction=prediction, circuits=ready["circuits"])


def test_a_finished_job_is_saved_and_scores_like_its_prediction(sent, simulated_result):
    saved = job.collect(FinishedJob("DONE", simulated_result), sent.file, sent.prediction, sent.circuits)
    on_disk = read_json(sent.file.parent / "counts.json")
    assert on_disk == saved
    assert (on_disk["job_id"], on_disk["usage_seconds"]) == ("abc123", 23)
    assert on_disk["started"] == "2026-12-23T10:00:00Z"
    assert on_disk["calibration_changed"] is False
    assert "crn:" not in (sent.file.parent / "counts.json").read_text()
    measured = score(on_disk["counts"])
    assert all(r["passed"] for r in measured.values())
    assert all(h["hit"] for h in hits(sent.prediction["score"], measured, TOLERANCE).values())


def test_a_recalibration_before_the_run_is_recorded(sent, simulated_result):
    late = FinishedJob("DONE", simulated_result, calibrated="2026-04-15T12:00:00+02:00")
    assert job.collect(late, sent.file, sent.prediction, sent.circuits)["calibration_changed"] is True


def test_saved_counts_are_final(sent, simulated_result):
    job.collect(FinishedJob("DONE", simulated_result), sent.file, sent.prediction, sent.circuits)
    with pytest.raises(FileExistsError):
        job.collect(FinishedJob("DONE", simulated_result), sent.file, sent.prediction, sent.circuits)


def test_counts_are_saved_before_anything_else_can_fail_and_the_details_can_be_added_later(sent, simulated_result):
    finished = FinishedJob("DONE", simulated_result)
    finished.metrics = lambda: 1 / 0
    with pytest.raises(ZeroDivisionError):
        job.collect(finished, sent.file, sent.prediction, sent.circuits)
    counts = read_json(sent.file.parent / "counts.json")["counts"]
    assert set(counts) == {c.name for c in sent.circuits}

    # another fetch adds the details, but does not read the counts again
    saved = job.collect(FinishedJob("DONE", result=None), sent.file, sent.prediction, sent.circuits)
    assert (saved["counts"], saved["started"]) == (counts, "2026-12-23T10:00:00Z")
    with pytest.raises(FileExistsError):
        job.collect(FinishedJob("DONE", simulated_result), sent.file, sent.prediction, sent.circuits)


def test_an_unfinished_job_changes_nothing(sent):
    assert job.collect(FinishedJob("QUEUED"), sent.file, sent.prediction, sent.circuits) is None
    assert [f.name for f in sent.file.parent.iterdir()] == ["job.json"]


@pytest.mark.parametrize("status", ["ERROR", "CANCELLED"])
def test_a_job_without_counts_is_kept_on_record_and_frees_the_way_for_one_more(sent, status):
    assert job.collect(FinishedJob(status), sent.file, sent.prediction, sent.circuits) is None
    assert not sent.file.exists()
    assert read_json(sent.file.parent / "job-abc123-no-counts.json")["status"] == status


def test_usage_that_ibm_has_not_worked_out_yet_is_not_saved_as_zero(sent, simulated_result):
    finished = FinishedJob("DONE", simulated_result)
    finished.usage = lambda: 0
    assert job.collect(finished, sent.file, sent.prediction, sent.circuits)["usage_seconds"] is None


def test_only_a_file_that_is_named_may_be_uncommitted(repo):
    repo.git("push", "-u", "origin", "main")
    (repo.root / "results").mkdir()
    (repo.root / "results" / "looks.json").write_text("[]")
    allowed = {"files": ["prediction.json"], "may_change": ["results/looks.json"]}
    assert any("uncommitted" in p for p in job.publishing_problems(repo.folder))
    assert job.publishing_problems(repo.folder, **allowed) == []
    repo.git("add", ".")
    repo.git("commit", "-m", "log")
    repo.git("push")
    (repo.root / "results" / "looks.json").write_text("[1]")
    assert job.publishing_problems(repo.folder, **allowed) == []
    (repo.root / "results" / "jobs.json").write_text("{}")
    assert any("uncommitted" in p for p in job.publishing_problems(repo.folder, **allowed))


def test_if_git_cannot_say_what_changed_nothing_is_sent(repo):
    repo.git("push", "-u", "origin", "main")
    (repo.root / ".git" / "index").write_bytes(b"damaged")
    assert any("uncommitted" in p for p in job.publishing_problems(repo.folder))
