"""When a second prediction may be made, and which one counts (docs/decisions.md, section 4)."""

import subprocess
from datetime import date
from types import SimpleNamespace

import pytest

import job
import run
from prediction import new_prediction_problems, write_json
from report import prediction_list

TODAY = date(2026, 12, 28)


def add_prediction(root, name, why=None):
    folder = root / "predictions" / name
    folder.mkdir(parents=True)
    content = {"created": f"{name[:10]}T09:00:00+00:00", "backend": name[11:], "why_new": why}
    tolerance = {"grover-3": [0.4, 0.9] if "Tuna" in name else 0.05}
    write_json(folder / "prediction.json", content | {"score": {"grover-3": {"average": 0.862}}, "tolerance": tolerance})
    (folder / "circuits.qpy").write_bytes(b"circuits")
    return folder


def problems(root, by_hand=None, why="the machine was down"):
    return new_prediction_problems(root, TODAY, by_hand, why)


def test_the_first_prediction_needs_no_explanation(tmp_path):
    assert problems(tmp_path, why=None) == []


def test_a_new_prediction_is_allowed_once_the_day_has_passed(tmp_path):
    add_prediction(tmp_path, "2026-12-27-ibm_kingston")
    assert problems(tmp_path) == []


def test_a_new_prediction_must_say_why(tmp_path):
    add_prediction(tmp_path, "2026-12-27-ibm_kingston")
    assert any("--why" in p for p in problems(tmp_path, why=None))
    assert any("--why" in p for p in problems(tmp_path, why="  "))


def test_a_second_prediction_on_the_same_day_is_refused(tmp_path):
    add_prediction(tmp_path, "2026-12-28-ibm_kingston")
    assert any("today" in p for p in problems(tmp_path))
    assert any("today" in p for p in problems(tmp_path, by_hand="ibm_kingston"))


def test_changing_machine_by_hand_is_still_allowed_on_the_same_day(tmp_path):
    add_prediction(tmp_path, "2026-12-28-ibm_kingston")
    assert problems(tmp_path, by_hand="ibm_fez") == []


@pytest.mark.parametrize("job_id", ["abc123", None], ids=["pending", "interrupted while sending"])
def test_no_new_prediction_while_a_job_is_pending(tmp_path, job_id):
    add_prediction(tmp_path, "2026-12-27-ibm_kingston")
    (tmp_path / "results").mkdir()
    write_json(tmp_path / "results" / "job.json", {"job_id": job_id})
    assert any("pending" in p for p in problems(tmp_path))
    assert any("pending" in p for p in problems(tmp_path, by_hand="ibm_fez"))


def test_no_new_prediction_once_a_job_has_returned_counts(tmp_path):
    add_prediction(tmp_path, "2026-12-27-ibm_kingston")
    (tmp_path / "results").mkdir()
    write_json(tmp_path / "results" / "counts.json", {})
    assert any("returned counts" in p for p in problems(tmp_path))


def test_a_job_that_ended_without_counts_does_not_block_a_new_prediction(tmp_path):
    add_prediction(tmp_path, "2026-12-27-ibm_kingston")
    (tmp_path / "results").mkdir()
    write_json(tmp_path / "results" / "job-abc123-no-counts.json", {"job_id": "abc123", "status": "ERROR"})
    assert problems(tmp_path) == []


def test_the_predict_command_applies_the_rule_before_doing_anything_else(tmp_path, monkeypatch):
    add_prediction(tmp_path, "2020-01-01-ibm_kingston")
    monkeypatch.setattr(run, "ROOT", tmp_path)
    monkeypatch.setattr(run, "rehearse_all", lambda: pytest.fail("went ahead"))
    with pytest.raises(SystemExit, match="--why"):
        run.main(["predict"])


def test_only_the_newest_prediction_can_be_sent(tmp_path):
    old = add_prediction(tmp_path, "2026-12-27-ibm_kingston")
    new = add_prediction(tmp_path, "2026-12-28-ibm_fez", "the machine was down")
    (tmp_path / "README.md").write_text(f"{old.name} {new.name}")
    assert job.standing_problems(new) == []
    assert any(new.name in p for p in job.standing_problems(old))


def test_sending_is_refused_until_the_readme_lists_every_earlier_prediction(tmp_path):
    add_prediction(tmp_path, "2026-12-27-ibm_kingston")
    new = add_prediction(tmp_path, "2026-12-28-ibm_kingston", "the machine was down")
    (tmp_path / "README.md").write_text("nothing about it")
    assert any("2026-12-27-ibm_kingston" in p for p in job.standing_problems(new))


def test_sending_again_after_a_job_without_counts_needs_the_readme_to_name_that_job(tmp_path):
    folder = add_prediction(tmp_path, "2026-12-28-ibm_kingston")
    (tmp_path / "results").mkdir()
    write_json(tmp_path / "results" / "job-abc123-no-counts.json", {"job_id": "abc123", "status": "ERROR"})
    (tmp_path / "README.md").write_text("nothing about it")
    assert any("abc123" in p for p in job.standing_problems(folder))
    (tmp_path / "README.md").write_text("Job `abc123` ended without counts.")
    assert job.standing_problems(folder) == []


@pytest.fixture
def two_pushed_predictions(tmp_path):
    root = tmp_path / "work"

    def git(*args):
        subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)

    subprocess.run(["git", "init", "--bare", str(tmp_path / "remote")], check=True, capture_output=True)
    subprocess.run(["git", "init", "-b", "main", str(root)], check=True, capture_output=True)
    old = add_prediction(root, "2026-12-27-ibm_kingston")
    new = add_prediction(root, "2026-12-28-ibm_kingston", "the machine was down")
    git("config", "user.name", "test")
    git("config", "user.email", "test@example.invalid")
    git("remote", "add", "origin", str(tmp_path / "remote"))
    git("add", ".")
    git("commit", "-m", "predictions")
    git("push", "-u", "origin", "main")
    return SimpleNamespace(old=old, new=new, git=git)


def test_earlier_predictions_that_are_still_committed_are_fine(two_pushed_predictions):
    assert job.publishing_problems(two_pushed_predictions.new) == []


@pytest.mark.parametrize("damage", ["deleted", "edited"])
def test_deleting_or_editing_an_earlier_prediction_is_caught_even_when_pushed(two_pushed_predictions, damage):
    repo = two_pushed_predictions
    old = repo.old / "prediction.json"
    old.unlink() if damage == "deleted" else old.write_text("{}")
    repo.git("add", "-A")
    repo.git("commit", "-m", "tidy up")
    repo.git("push")
    assert any("changed or deleted" in p for p in job.publishing_problems(repo.new))


def test_the_readme_list_shows_every_prediction_why_it_exists_and_which_one_is_scored(tmp_path):
    add_prediction(tmp_path, "2026-12-27-ibm_kingston")
    add_prediction(tmp_path, "2026-12-28-ibm_fez", "Kingston was down")
    lines = prediction_list(tmp_path / "predictions", in_force="2026-12-28-ibm_fez").splitlines()
    old = next(r for r in lines if "2026-12-27-ibm_kingston" in r)
    new = next(r for r in lines if "2026-12-28-ibm_fez" in r)
    assert "First prediction" in old and "No, replaced" in old
    assert "Kingston was down" in new and "Yes, in force" in new
    assert "94.5%" in old and "86.2%" in old  # the ideal stands beside every predicted value too

    add_prediction(tmp_path, "2026-12-31-Tuna-9", "IBM asks for a card")
    last = prediction_list(tmp_path / "predictions", in_force="2026-12-31-Tuna-9").splitlines()[-1]
    assert "40.0% to 90.0%, best guess 86.2%" in last
