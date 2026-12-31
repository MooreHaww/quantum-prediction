"""tuna.py: the prediction, the rehearsal, the checks before sending, and what happens to the results.

Nothing here reaches the dashboard, Quantum Inspire or a machine. The numbers and the server are made up.
"""

import re
import shutil
import subprocess
from datetime import datetime, timedelta, timezone
from itertools import count
from pathlib import Path
from types import SimpleNamespace

import pytest

import qi
import tuna
from chip import read_counts, row_circuits, to_text
from circuits import all_circuits
from private import read_json, write_json
from rules import TOLERANCE, score
from stand_in import SIMULATOR, TUNA_9, dashboard, run_text

NOW = datetime(2027, 1, 2, 9, 30, tzinfo=timezone.utc)
NAMES = [c.name for c in all_circuits()]
PYTHON = Path(qi.__file__).parent / ".venv-qi" / "Scripts" / "python.exe"
with_the_real_tools = pytest.mark.skipif(not PYTHON.exists(), reason="needs .venv-qi (README.md says how to make it)")


@pytest.fixture(scope="module")
def returned():
    """What Tuna-9 would return for the 14 circuits if it made no errors, the way it writes it."""
    return {c.name: run_text(to_text(c, (4, 2, 5)), 4096, TUNA_9) for c in row_circuits()}


@pytest.fixture(scope="module")
def perfect(returned):
    """The same counts, once they are read."""
    return {c.name: read_counts(to_text(c, (4, 2, 5)), returned[c.name]) for c in row_circuits()}


@pytest.fixture
def one_seed(monkeypatch):
    """A real simulation, but with one seed instead of 16, and without starting .venv-qi."""
    monkeypatch.setattr(tuna, "PREDICTION_SEEDS", [1])
    monkeypatch.setattr(tuna, "check_texts", lambda *args: None)


@pytest.fixture
def quick(one_seed, monkeypatch, perfect):
    """No simulation at all, for tests about something else."""
    monkeypatch.setattr(tuna, "best_row", lambda *args: (4, 2, 5))
    monkeypatch.setattr(tuna, "simulated", lambda *args: perfect)


# 1. the prediction


def test_a_prediction_is_made_with_the_16_agreed_seeds():
    assert tuna.PREDICTION_SEEDS == [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 14, 15, 42]


def test_a_prediction_saves_the_range_the_best_guess_and_the_exact_texts(tmp_path, one_seed):
    folder = tuna.make_prediction(tmp_path, NOW, None, dashboard())
    assert folder == tmp_path / "predictions" / "2027-01-02-Tuna-9"
    saved = read_json(folder / "prediction.json")
    low, high = saved["ends"]["low"]["grover-3"]["average"], saved["ends"]["high"]["grover-3"]["average"]
    assert low < saved["score"]["grover-3"]["average"] < high
    assert saved["tolerance"] == {"bell": 0.10, "grover-2": 0.05, "grover-3": [low, high]}
    assert saved["qubits"] in ([4, 2, 5], [5, 2, 4])
    assert (saved["backend"], saved["shots"], saved["circuits"]) == ("Tuna-9", 4096, NAMES)
    assert saved["created"] == "2027-01-02T09:30:00+00:00"
    assert saved["numbers"]["readout"]["4"] == pytest.approx(0.015)
    for circuit in row_circuits():
        assert (folder / f"{circuit.name}.cq").read_bytes() == to_text(circuit, saved["qubits"]).encode()
    assert len(list(folder.iterdir())) == 15
    assert saved["low_end_misses"] == ["grover-3"]  # about 35%, below the 39.8% needed


def test_a_low_end_that_passes_every_rule_misses_nothing(tmp_path, quick):
    assert read_json(tuna.make_prediction(tmp_path, NOW, None, dashboard()) / "prediction.json")["low_end_misses"] == []


def test_nothing_is_saved_if_the_best_guess_misses_a_pass_rule(tmp_path, one_seed):
    with pytest.raises(SystemExit, match="best guess.*grover-3"):
        tuna.make_prediction(tmp_path, NOW, None, dashboard(bell={"2-4": 0.12, "2-5": 0.12}))
    assert list(tmp_path.iterdir()) == []


def test_nothing_is_saved_without_three_qubits_in_a_row_with_fresh_numbers(tmp_path, quick):
    history = dashboard()
    history["readout"]["5"] = [2.0, 2.0, 2.0]  # shown every minute, but not measured in the last 6 hours
    with pytest.raises(SystemExit, match="fresh"):
        tuna.make_prediction(tmp_path, NOW, None, history)
    assert list(tmp_path.iterdir()) == []


def test_nothing_is_saved_if_the_lab_reads_the_texts_differently(tmp_path, monkeypatch, perfect):
    monkeypatch.setattr(tuna, "best_row", lambda *args: (4, 2, 5))
    monkeypatch.setattr(tuna, "simulated", lambda *args: perfect)
    monkeypatch.setattr(tuna, "qi_tool", lambda *args: '{"bell-zz": []}')
    with pytest.raises(SystemExit, match="bell-zz"):
        tuna.make_prediction(tmp_path, NOW, None, dashboard())
    assert list(tmp_path.iterdir()) == []


@with_the_real_tools
def test_the_texts_are_checked_with_the_labs_own_reader(tmp_path):
    circuits = row_circuits()
    tuna.write_texts(tmp_path, circuits, (4, 2, 5))
    tuna.check_texts(tmp_path, circuits, (4, 2, 5))
    with pytest.raises(SystemExit, match="grover-110"):
        tuna.check_texts(tmp_path, circuits, (4, 2, 1))


def test_a_day_is_a_utc_day_even_when_the_pc_is_already_a_day_further(tmp_path, quick):
    half_past_one_at_night = datetime(2027, 1, 3, 1, 30, tzinfo=timezone(timedelta(hours=3)))
    assert tuna.make_prediction(tmp_path, half_past_one_at_night, None, dashboard()).name == "2027-01-02-Tuna-9"
    problems = tuna.new_problems(tmp_path, half_past_one_at_night, "second try")
    assert any("2027-01-02-Tuna-9" in p for p in problems)
    assert tuna.new_problems(tmp_path, half_past_one_at_night + timedelta(hours=2), "the day passed") == []


def jobs(root, **changes):
    """A results/jobs.json in which every one of the 14 jobs looks the same."""
    batch = {"id": 501, "sent": "2027-01-01T10:00:00+00:00", "status": "finished", "started": None, "finished": None}
    job = {"sha256": "", "id": 9001, "status": "completed", "shots": None, "counts": None} | changes
    plan = {"prediction": "2027-01-01-Tuna-9", "backend_type_id": 6, "shots": 4096}
    plan |= {"batches": [batch | {"jobs": [job | {"circuit": name} for name in NAMES]}]}
    (root / "results").mkdir(exist_ok=True)
    write_json(root / "results" / "jobs.json", plan)
    return plan


def texts_of(plan, root):
    """The 14 texts that were sent for this plan, in their place."""
    folder = root / "predictions" / plan["prediction"]
    folder.mkdir(parents=True)
    tuna.write_texts(folder, row_circuits(), (4, 2, 5))
    return folder


@pytest.mark.parametrize(
    "state, complaint",
    [({"status": "running"}, "pending"), ({"status": "planned"}, "pending"), ({"status": None}, "pending"),
     ({"status": "completed", "counts": {"00": 1}}, "final"), ({"status": "failed"}, None), ({"status": "cancelled"}, None),
     ({"status": "completed"}, None)],
    ids=["running", "waiting", "cut off", "has counts", "failed", "cancelled", "ended without counts"],
)
def test_a_new_prediction_is_refused_while_a_job_is_pending_or_once_there_are_counts(tmp_path, state, complaint):
    jobs(tmp_path, **state)
    problems = tuna.new_problems(tmp_path, NOW, "the first jobs failed")
    assert problems == [] if complaint is None else any(complaint in p for p in problems)


def test_jobs_that_never_went_out_do_not_block_a_new_prediction(tmp_path):
    plan = jobs(tmp_path, status="planned")
    plan["batches"][0]["status"] = "planned"  # what the server says of a job that was created but never queued
    write_json(tmp_path / "results" / "jobs.json", plan)
    assert tuna.new_problems(tmp_path, NOW, "the day passed") == []


def test_a_later_prediction_must_say_why_without_personal_details(tmp_path, quick):
    tuna.make_prediction(tmp_path, NOW - timedelta(days=1), None, dashboard())
    assert any("--why" in p for p in tuna.new_problems(tmp_path, NOW, None))
    assert any("email" in p for p in tuna.new_problems(tmp_path, NOW, "mail " + "@".join(["some.one", "example.com"])))
    folder = tuna.make_prediction(tmp_path, NOW, "Tuna-9 was offline", dashboard())
    assert read_json(folder / "prediction.json")["why_new"] == "Tuna-9 was offline"


# 2. the rehearsal


@pytest.fixture(scope="module")
def rehearsed():
    """What Quantum Inspire's simulator should return, once it is read: 2,048 shots per circuit, without noise."""
    texts = {c.name: to_text(c, (4, 2, 5)) for c in row_circuits()}
    return {name: read_counts(text, run_text(text, 2048, SIMULATOR)) for name, text in texts.items()}


def test_the_made_up_simulator_answers_like_the_real_one():
    """The real answers are those of the rehearsal of 2026-12-31. It did not pass, because we expected another order.

    Back then, every text measured into the bits 0, 1 and 2, whatever the qubits were.
    """
    real = read_json(Path(__file__).parent / "rehearsal-2026-12-31.json")["counts"]
    for circuit in row_circuits():
        bit = count()
        sent = re.sub(r"b\[\d+\] =", lambda _: f"b[{next(bit)}] =", to_text(circuit, (4, 2, 5)))
        made_up = run_text(sent, 2048, SIMULATOR)
        assert set(made_up) == set(real[circuit.name])
        assert all(abs(n - real[circuit.name][string]) < 0.03 * 2048 for string, n in made_up.items())


def test_the_made_up_machines_order_their_answers_as_the_real_ones_do():
    """This was tried on both real machines on 2026-12-25 (docs/decisions.md, section 7). Only qubit 0 is 1."""
    text = "qubit[2] q\nbit[2] b\nRy(3.1415926536) q[0]\nb[0] = measure q[1]\nb[1] = measure q[0]\n"
    assert run_text(text, 200, SIMULATOR) == {"01": 200}  # by qubit
    assert run_text(text, 200, TUNA_9) == {"10": 200}  # by bit


@pytest.mark.parametrize("machine", [SIMULATOR, TUNA_9], ids=["simulator", "Tuna-9"])
def test_the_answers_of_both_machines_are_read_the_right_way(tmp_path, machine):
    """From the saved answers to the pass mark, the same way as in the real run."""
    plan = jobs(tmp_path, status="completed")
    folder = texts_of(plan, tmp_path)
    for job in plan["batches"][0]["jobs"]:
        job["counts"] = run_text((folder / f"{job['circuit']}.cq").read_text(encoding="utf-8"), 2048, machine)
    write_json(tmp_path / "results" / "jobs.json", plan)
    tuna.save_counts(tmp_path)
    assert tuna.rehearsal_problems(read_json(tmp_path / "results" / "counts.json")["counts"]) == []
    assert read_json(tmp_path / "results" / "jobs.json") == plan  # every answer stays as it came


def test_a_rehearsal_that_matches_theory_passes(rehearsed):
    assert tuna.rehearsal_problems(rehearsed) == []


def test_a_wrong_bit_order_fails_the_rehearsal(rehearsed):
    turned_round = {name: {bits[::-1]: n for bits, n in c.items()} for name, c in rehearsed.items()}
    failed = {p.split(":")[0] for p in tuna.rehearsal_problems(turned_round)}
    assert failed == {"grover-01", "grover-10", "grover-001", "grover-011", "grover-100", "grover-110"}


@pytest.mark.parametrize(
    "name, counts",
    [
        ("bell-zz", {"00": 941, "11": 1107}),  # 45.9%, and 4 points from 50% is allowed
        ("bell-xx", {"00": 1024, "11": 1023, "01": 1}),
        ("grover-10", {"10": 2047, "00": 1}),
        ("grover-110", {"110": 1894, "000": 154}),  # 92.5%, and 2 points from 94.53% is allowed
        ("grover-110", {"110": 1935, "000": 112, "1-1": 1}),
        ("grover-110", {"110": 1935, "000": 112}),
        ("grover-110", {}),
        ("grover-110", None),
    ],
    ids=["bell off balance", "bell mismatch", "2 qubits not certain", "3 qubits too low", "unreadable shot",
         "a shot missing", "no shots", "no result"],
)
def test_the_rehearsal_mark_is_that_of_the_ideal_simulator_with_no_shot_missing(rehearsed, name, counts):
    [problem] = tuna.rehearsal_problems(rehearsed | {name: counts})
    assert problem.startswith(name)


def test_sending_needs_a_passed_rehearsal_with_the_current_code(tmp_path, monkeypatch, rehearsed):
    assert any("no rehearsal" in p for p in tuna.rehearsal_missing(tmp_path))
    tuna.record_rehearsal(tmp_path, NOW, rehearsed)
    assert tuna.rehearsal_missing(tmp_path) == []
    saved = read_json(tmp_path / "results" / "rehearsal.json")
    assert (saved["passed"], saved["finished"], saved["counts"]) == (True, "2027-01-02T09:30:00+00:00", rehearsed)

    monkeypatch.setattr(tuna, "sending_code", lambda: "something newer")
    assert any("changed" in p for p in tuna.rehearsal_missing(tmp_path))


def test_a_failed_rehearsal_is_recorded_and_does_not_open_the_way(tmp_path, rehearsed):
    tuna.record_rehearsal(tmp_path, NOW, rehearsed | {"grover-10": {"01": 2048}})
    assert any("did not pass" in p for p in tuna.rehearsal_missing(tmp_path))
    assert read_json(tmp_path / "results" / "rehearsal.json")["problems"][0].startswith("grover-10")


def test_a_change_in_any_part_of_the_sending_code_is_noticed_but_line_endings_are_not(tmp_path, monkeypatch):
    for name in tuna.SENDING_CODE:
        (tmp_path / name).write_text((tuna.ROOT / name).read_text(encoding="utf-8"), encoding="utf-8", newline="\n")
    monkeypatch.setattr(tuna, "ROOT", tmp_path)
    before, seen = tuna.sending_code(), set()
    for name in tuna.SENDING_CODE:
        text = (tmp_path / name).read_text(encoding="utf-8")
        (tmp_path / name).write_text(text, encoding="utf-8", newline="\r\n")
        assert tuna.sending_code() == before
        (tmp_path / name).write_text(text + "\n# changed\n", encoding="utf-8")
        seen.add(tuna.sending_code())
        (tmp_path / name).write_text(text, encoding="utf-8")
    assert before not in seen and len(seen) == len(tuna.SENDING_CODE)
    assert set(tuna.SENDING_CODE) == {
        "qi.py", "tuna.py", "job.py", "chip.py", "circuits.py", "private.py", "requirements-qi-lock.txt"
    }


# 3. what must be true before anything is sent


def git(folder, *args):
    subprocess.run(["git", "-C", str(folder), *args], check=True, capture_output=True)


@pytest.fixture(scope="module")
def ready_once(tmp_path_factory, perfect, rehearsed):
    """A repo in which today's prediction and its 14 texts are committed together and pushed, after a rehearsal."""
    both = tmp_path_factory.mktemp("ready")
    root, folder = both / "work", both / "work" / "predictions" / "2027-01-02-Tuna-9"
    folder.mkdir(parents=True)
    tuna.write_texts(folder, row_circuits(), (4, 2, 5))
    prediction = {
        "created": "2027-01-02T08:00:00+00:00", "why_new": None, "backend": "Tuna-9", "qubits": [4, 2, 5], "circuits": NAMES,
        "shots": 4096, "score": score(perfect), "counts": perfect, "tolerance": TOLERANCE | {"grover-3": [0.4, 0.99]},
        "low_end_misses": [],
    }
    write_json(folder / "prediction.json", prediction)
    tuna.record_rehearsal(root, NOW, rehearsed)
    subprocess.run(["git", "init", "--bare", str(both / "remote")], check=True, capture_output=True)
    subprocess.run(["git", "init", "-b", "main", str(root)], check=True, capture_output=True)
    git(root, "config", "user.name", "test")
    git(root, "config", "user.email", "test@example.invalid")
    git(root, "remote", "add", "origin", "../remote")
    git(root, "add", ".")
    git(root, "commit", "-m", "prediction")
    git(root, "push", "-u", "origin", "main")
    return both, prediction


@pytest.fixture
def ready(ready_once, tmp_path):
    """A copy for each test, with its own copy of the place it is pushed to."""
    both, prediction = ready_once
    shutil.copytree(both, tmp_path, dirs_exist_ok=True)
    root = tmp_path / "work"
    return SimpleNamespace(root=root, folder=root / "predictions" / "2027-01-02-Tuna-9", prediction=prediction)


def blocks(ready, now=NOW):
    return tuna.guard_problems(ready.root, ready.folder, read_json(ready.folder / "prediction.json"), now)


def test_nothing_blocks_a_run_that_is_ready(ready):
    assert blocks(ready) == []


def test_the_log_of_last_looks_is_the_only_file_that_may_be_uncommitted(ready):
    write_json(ready.root / "results" / "looks.json", [])
    assert blocks(ready) == []
    write_json(ready.root / "results" / "jobs.json", {})
    assert any("uncommitted" in p for p in blocks(ready))


@pytest.mark.parametrize("file", ["grover-110.cq", "prediction.json"])
def test_a_file_that_differs_from_the_pushed_commit_is_refused_even_if_the_change_is_pushed_too(ready, file):
    path = ready.folder / file
    path.write_text(path.read_text(encoding="utf-8").replace("4", "3", 1), encoding="utf-8", newline="\n")
    assert any(file in p and "pushed" in p for p in blocks(ready))
    git(ready.root, "commit", "-am", "change it")
    git(ready.root, "push")
    assert any(file in p and "pushed" in p for p in blocks(ready))


def test_a_text_that_was_not_committed_together_with_the_prediction_is_refused(ready):
    last = ready.folder / "grover-111.cq"
    text = last.read_text(encoding="utf-8")
    git(ready.root, "rm", "-q", "predictions/2027-01-02-Tuna-9/grover-111.cq")
    git(ready.root, "commit", "--amend", "-m", "prediction without one text")
    git(ready.root, "push", "--force")
    last.write_text(text, encoding="utf-8", newline="\n")
    git(ready.root, "add", ".")
    git(ready.root, "commit", "-m", "the text comes later")
    git(ready.root, "push")
    [problem] = blocks(ready)
    assert "grover-111.cq" in problem


def test_an_unpushed_prediction_is_refused(ready):
    git(ready.root, "update-ref", "-d", "refs/remotes/origin/main")
    assert any("not pushed" in p for p in blocks(ready))
    assert any("no pushed commit" in p for p in blocks(ready))
    assert len(blocks(ready)) == 2  # not one line for each of the 15 files


def test_other_line_endings_are_not_a_difference(ready):
    text = ready.folder / "grover-110.cq"
    text.write_text(text.read_text(encoding="utf-8"), encoding="utf-8", newline="\r\n")
    assert not any("grover-110.cq" in p for p in blocks(ready))


@pytest.mark.parametrize(
    "now, complaint",
    [
        ("2027-01-02T23:54:00+00:00", None),
        ("2027-01-03T02:54:00+03:00", None),  # already the next day here, but still the same UTC day
        ("2027-01-02T23:56:00+00:00", "5 minutes"),
        ("2027-01-03T00:00:00+00:00", "today"),
        ("2027-01-01T23:00:00+00:00", "today"),
        ("2027-01-02T01:00:00+03:00", "today"),
    ],
)
def test_a_prediction_can_only_be_sent_on_its_own_utc_day(ready, now, complaint):
    problems = blocks(ready, datetime.fromisoformat(now))
    assert problems == [] if complaint is None else complaint in problems[0]
    in_local_time = ready.prediction | {"created": "2027-01-03T01:00:00+03:00"}  # still 2 January in UTC
    problems = tuna.guard_problems(ready.root, ready.folder, in_local_time, datetime.fromisoformat(now))
    assert problems == [] if complaint is None else complaint in problems[0]


def test_sending_is_refused_without_a_rehearsal_or_when_the_prediction_misses_or_is_for_another_machine(ready):
    (ready.root / "results" / "rehearsal.json").unlink()
    counts = ready.prediction["counts"] | {"grover-110": {"000": 4096}}
    changed = ready.prediction | {"backend": "ibm_fez", "counts": counts}
    problems = tuna.guard_problems(ready.root, ready.folder, changed, NOW)
    for complaint in ("rehears", "ibm_fez", "grover-3"):
        assert any(complaint in p for p in problems)


def test_a_replaced_prediction_can_no_longer_be_sent(ready):
    newer = ready.root / "predictions" / "2027-01-03-Tuna-9"
    newer.mkdir()
    write_json(newer / "prediction.json", ready.prediction | {"created": "2027-01-03T08:00:00+00:00"})
    (ready.root / "README.md").write_text("2027-01-02-Tuna-9")
    assert any("replaced by 2027-01-03-Tuna-9" in p for p in blocks(ready))


# 4. the last look


RECORD = {"id": 6, "name": "Tuna-9", "status": "idle", "nqubits": 9, "max_number_of_shots": 131072,
          "max_jobs_per_batch_job": 5, "topology": [[2, 4], [2, 5]], "gateset": ["Ry", "Rz", "CZ"],
          "default_compiler_config": {"decomposition": [{"path": "x"}]}}


@pytest.fixture
def looking(tmp_path, monkeypatch, quick):
    """Take a last look with made-up numbers and a made-up record of the chip."""

    def look(history=None, record=RECORD, now=NOW):
        def read(answer):
            if isinstance(answer, Exception):
                raise answer
            return answer

        monkeypatch.setattr(tuna, "read_dashboard", lambda: read(history or dashboard()))
        monkeypatch.setattr(tuna, "read_record", lambda name: read(record))
        entry = tuna.look(tmp_path, "2027-01-02-Tuna-9", (4, 2, 5), now)
        assert read_json(tmp_path / "results" / "looks.json")[-1] == entry
        return entry

    return look


def test_a_last_look_that_passes_is_logged_with_its_time_numbers_and_result(looking):
    history = dashboard()
    history["readout"]["4"] = [1.0, 1.0, 3.0]
    history["t1"]["7"] = [10.0, 11.0]  # another qubit, which is not ours
    entry = looking(history)
    assert entry["go"] is True and entry["problems"] == []
    assert (entry["time"], entry["prediction"], entry["status"]) == ("2027-01-02T09:30:00+00:00", "2027-01-02-Tuna-9", "idle")
    assert entry["numbers"]["readout"] == {"4": 0.03, "2": pytest.approx(0.012), "5": pytest.approx(0.02)}  # the newest
    assert set(entry["numbers"]["t1"]) == {"4", "2", "5"} and set(entry["numbers"]["bell"]) == {"2-4", "2-5"}
    assert entry["best_guess"]["grover-3"]["average"] == pytest.approx(121 / 128, abs=0.001)


def test_the_last_look_uses_the_newest_numbers_and_the_best_guess(tmp_path, monkeypatch, one_seed):
    history = dashboard()
    for series in history["bell"].values():
        series.append(12.0)  # fine for hours, and now 12%
    monkeypatch.setattr(tuna, "read_dashboard", lambda: history)
    monkeypatch.setattr(tuna, "read_record", lambda name: RECORD)
    entry = tuna.look(tmp_path, "p", (4, 2, 5), NOW)
    assert entry["go"] is False and "grover-3" in entry["problems"][0]
    assert not entry["best_guess"]["grover-3"]["passed"]


def test_every_reason_to_wait_is_logged_and_no_look_is_ever_overwritten(looking, tmp_path):
    old = dashboard()
    old["t1"]["5"] = [20.0, 20.0, 20.0]
    waits = [
        (looking(record=RECORD | {"status": "calibrating"}), "calibrating"),
        (looking(old), "6 hours"),
        (looking(history=OSError("offline")), "OSError"),
        (looking(record=KeyError("items")), "KeyError"),
    ]
    for entry, reason in waits:
        assert entry["go"] is False and any(reason in p for p in entry["problems"])
    assert looking()["go"] is True
    assert [e["go"] for e in read_json(tmp_path / "results" / "looks.json")] == [False] * 4 + [True]


# 5. the question before sending


def test_the_question_shows_the_time_left_and_the_local_deadline(ready):
    entry = {"time": "2027-01-02T09:25:00+00:00", "best_guess": ready.prediction["score"]}
    text = tuna.last_check(ready.root, ready.folder, ready.prediction, entry, ["grover-110"], NOW)
    midnight = datetime(2027, 1, 3, tzinfo=timezone.utc).astimezone()
    assert "14 h 25 min" in text and f"{midnight - timedelta(minutes=5):%H:%M}" in text
    assert "grover-110" in text and "4096 shots" in text and "94.5%" in text


def test_a_last_look_counts_for_10_minutes(ready):
    entry = {"time": "2027-01-02T09:19:59+00:00", "best_guess": ready.prediction["score"]}
    with pytest.raises(SystemExit, match="10 minutes"):
        tuna.last_check(ready.root, ready.folder, ready.prediction, entry, NAMES, NOW)


def test_the_guards_are_checked_again_when_the_question_is_answered(ready):
    entry = {"time": "2027-01-02T23:54:00+00:00", "best_guess": ready.prediction["score"]}
    late = datetime(2027, 1, 2, 23, 58, tzinfo=timezone.utc)
    with pytest.raises(SystemExit, match="5 minutes"):
        tuna.last_check(ready.root, ready.folder, ready.prediction, entry, NAMES, late)


# 6. the jobs and their counts


def test_the_first_plan_holds_all_14_circuits_and_a_later_one_adds_only_what_is_sent_again(ready):
    file = tuna.plan_jobs(ready.root, ready.folder, 6, 4096, NAMES)
    plan = read_json(file)
    assert (plan["prediction"], plan["backend_type_id"], plan["shots"]) == ("2027-01-02-Tuna-9", 6, 4096)
    assert [[j["circuit"] for j in b["jobs"]] for b in plan["batches"]] == [NAMES[:5], NAMES[5:10], NAMES[10:]]
    tuna.plan_jobs(ready.root, ready.folder, 6, 4096, NAMES)
    assert read_json(file) == plan  # nothing of it went out yet, so nothing is added

    for batch in plan["batches"]:
        batch |= {"sent": "2027-01-02T10:00:00+00:00", "status": "finished"}
    write_json(file, plan)
    tuna.plan_jobs(ready.root, ready.folder, 6, 4096, ["grover-110"])
    later = read_json(file)
    assert later["batches"][:3] == plan["batches"]
    assert [j["circuit"] for j in later["batches"][3]["jobs"]] == ["grover-110"]


def test_jobs_of_an_earlier_prediction_are_kept_in_a_file_of_their_own(ready):
    old = jobs(ready.root, status="failed")
    tuna.plan_jobs(ready.root, ready.folder, 6, 4096, NAMES)
    assert read_json(ready.root / "results" / "jobs-2027-01-01-Tuna-9.json") == old
    assert len(read_json(ready.root / "results" / "jobs.json")["batches"]) == 3


def test_the_counts_are_saved_for_the_readme_as_far_as_they_are_there(tmp_path):
    jobs(tmp_path, status="running")
    tuna.save_counts(tmp_path)
    assert not (tmp_path / "results" / "counts.json").exists()

    plan = jobs(tmp_path, status="completed", counts={"000000000": 4096})
    texts_of(plan, tmp_path)
    plan["batches"][0]["jobs"][3]["counts"] = None
    plan["batches"][0]["started"] = "2027-01-01T10:20:00+00:00"
    plan["batches"].append(plan["batches"][0] | {"started": "2027-01-01T10:10:00+00:00", "jobs": []})
    plan["batches"].append(plan["batches"][0] | {"started": "2027-01-01T10:30:00+00:00"})
    write_json(tmp_path / "results" / "jobs.json", plan)
    tuna.save_counts(tmp_path)
    saved = read_json(tmp_path / "results" / "counts.json")
    assert (saved["backend"], saved["started"]) == ("Tuna-9", "2027-01-01T10:20:00+00:00")
    assert list(saved["counts"]) == [n for n in NAMES if n != NAMES[3]]


def went_out(plan):
    """Every job of the plan went out and returned counts. Returns the jobs, to change some of them."""
    everything = [job for batch in plan["batches"] for job in batch["jobs"]]
    for batch in plan["batches"]:
        batch |= {"sent": "2027-01-02T10:00:00+00:00", "status": "finished"}
    for job in everything:
        job |= {"status": "completed", "counts": {"00": 1}}
    return everything


def test_only_circuits_that_are_free_go_out_and_a_finished_run_sends_nothing(ready):
    def to_send(plan):
        return tuna.names_to_send(plan, ready.folder.name, NAMES)

    assert to_send(None) == NAMES
    plan = read_json(tuna.plan_jobs(ready.root, ready.folder, 6, 4096, NAMES))
    assert to_send(plan) == NAMES  # written down, but nothing of it went out
    everything = went_out(plan)
    everything[3] |= {"status": "failed", "counts": None}
    everything[7] |= {"status": "running", "counts": None}
    everything[8] |= {"status": "completed", "counts": None}
    assert to_send(plan) == [NAMES[3]]
    everything[3] |= {"status": "running"}
    with pytest.raises(SystemExit, match="Nothing to send"):
        to_send(plan)
    plan["batches"][2]["status"] = "planned"  # created, but the server says it was never queued
    for job in everything[10:]:
        job |= {"status": "planned", "counts": None}
    assert to_send(plan) == NAMES[10:]


@pytest.mark.parametrize("state, allowed", [({"status": "failed"}, True), ({"status": "running"}, False),
                                            ({"status": "completed"}, True),
                                            ({"status": "completed", "counts": {"00": 1}}, False)])
def test_a_new_prediction_is_sent_only_if_the_jobs_of_the_earlier_one_all_ended_without_counts(ready, state, allowed):
    plan = jobs(ready.root, status="failed")
    plan["batches"][0]["jobs"][5] |= state
    if allowed:
        assert tuna.names_to_send(plan, ready.folder.name, NAMES) == NAMES
    else:
        with pytest.raises(SystemExit, match="2027-01-01-Tuna-9"):
            tuna.names_to_send(plan, ready.folder.name, NAMES)


def test_the_state_of_the_run_says_what_is_missing_and_what_may_be_sent_again(ready):
    plan = read_json(tuna.plan_jobs(ready.root, ready.folder, 6, 4096, NAMES))
    everything = went_out(plan)
    assert tuna.state_text(plan) == "14 of 14 circuits have counts."
    everything[3] |= {"status": "failed", "counts": None}
    everything[7] |= {"status": "running", "counts": None}
    text = tuna.state_text(plan)
    assert "12 of 14" in text and "grover-01: failed" in text and "grover-001: running" in text
    assert text.endswith("May be sent today, with the same submit command: grover-01")
    plan["batches"][2]["status"] = "planned"
    everything[13] |= {"status": "planned", "counts": None}
    text = tuna.state_text(plan)
    assert "grover-111: never went out" in text and text.endswith("submit command: grover-01, grover-111")


def test_the_report_puts_the_result_the_range_the_waits_and_the_jobs_together(ready, returned):
    file = tuna.plan_jobs(ready.root, ready.folder, 6, 4096, NAMES)
    plan = read_json(file)
    for number, batch in enumerate(plan["batches"]):
        batch |= {"id": 501 + number, "sent": "2027-01-02T10:00:00+00:00", "started": "2027-01-02T10:05:00+00:00"}
        for job in batch["jobs"]:
            job["counts"] = returned[job["circuit"]]
    write_json(file, plan)
    write_json(ready.root / "results" / "looks.json", [{"go": False}, {"go": True}])
    write_json(ready.folder / "prediction.json", ready.prediction | {"low_end_misses": ["grover-3"]})
    with pytest.raises(SystemExit, match="no counts"):
        tuna.report(ready.root)
    tuna.save_counts(ready.root)
    text = tuna.report(ready.root)
    commit = subprocess.run(["git", "-C", str(ready.root), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    for part in ("**94.5%**", f"../../commit/{commit}", "40.0% to 99.0%", "waited 1 time", "| 503 |", "3 qubits, worst item"):
        assert part in text
    assert "said before the run that its low end misses the pass rule for `grover-3`" in text
    write_json(ready.folder / "prediction.json", ready.prediction)
    assert "low end misses" not in tuna.report(ready.root)


def test_the_report_says_why_a_test_is_incomplete_if_a_completed_job_gave_no_counts(ready, returned):
    file = tuna.plan_jobs(ready.root, ready.folder, 6, 4096, NAMES)
    plan = read_json(file)
    for job in went_out(plan):
        job["counts"] = None if job["circuit"] == "grover-110" else returned[job["circuit"]]
    write_json(file, plan)
    write_json(ready.root / "results" / "looks.json", [{"go": True}])
    tuna.save_counts(ready.root)
    text = tuna.report(ready.root)
    assert "**incomplete**: `grover-110` returned no counts" in text
    assert "**Why the 3-qubit Grover test is incomplete:**" in text


def test_a_circuit_with_fewer_shots_is_saved_and_named_with_its_number_but_not_sent_again(ready, returned):
    file = tuna.plan_jobs(ready.root, ready.folder, 6, 4096, NAMES)
    plan, few = read_json(file), {"bell-xx": {"00": 250, "11": 249}, "grover-110": {"110": 3000}}
    answers = {"bell-xx": {"000000000": 250, "000010100": 249}, "grover-110": {"000010100": 3000}}
    for job in went_out(plan):
        job["counts"] = answers.get(job["circuit"], returned[job["circuit"]])
    write_json(file, plan)
    write_json(ready.root / "results" / "looks.json", [{"go": True}])
    tuna.save_counts(ready.root)
    saved = read_json(ready.root / "results" / "counts.json")["counts"]
    assert {name: saved[name] for name in few} == few
    text = tuna.report(ready.root)
    assert "**Fewer than 4,096 shots:** `bell-xx` (499), `grover-110` (3,000)." in text
    assert "| Bell, sum of the two correlation scores | 2.00 | 2.00 | 1.00 | **missed** |" in text
    with pytest.raises(SystemExit, match="Nothing to send"):
        tuna.names_to_send(plan, ready.folder.name, NAMES)


# 7. the login


@pytest.mark.parametrize("command", [["rehearse"], ["submit", "2027-01-02-Tuna-9"], ["fetch"]])
def test_a_command_that_uses_the_login_never_runs_from_a_test_and_always_ends_with_the_logout_reminder(
    command, capsys, monkeypatch, tmp_path
):
    monkeypatch.setattr(tuna, "LOCK", tmp_path / "lock")
    with pytest.raises(RuntimeError, match="never run from a test"):
        tuna.main(command)
    assert r".venv-qi\Scripts\qi logout" in capsys.readouterr().out


def test_only_one_window_at_a_time_can_use_the_login(capsys, monkeypatch, tmp_path):
    monkeypatch.setattr(tuna, "LOCK", tmp_path / "lock")
    with tuna.one_window(), pytest.raises(SystemExit, match="another window"):
        tuna.main(["fetch"])
    assert "logout" not in capsys.readouterr().out  # the first window still needs the login
    with pytest.raises(RuntimeError, match="never run from a test"):  # free again
        tuna.main(["fetch"])


def test_predict_shows_the_range_and_what_to_do_next(tmp_path, monkeypatch, quick, capsys):
    monkeypatch.setattr(tuna, "ROOT", tmp_path)
    monkeypatch.setattr(tuna, "utc_now", lambda: NOW)
    monkeypatch.setattr(tuna, "read_dashboard", dashboard)
    tuna.main(["predict"])
    text = capsys.readouterr().out
    assert "4-2-5" in text and "94.5% to 94.5%, best guess 94.5%" in text
    assert "git add predictions/2027-01-02-Tuna-9" in text and "python tuna.py submit 2027-01-02-Tuna-9" in text
    assert "logout" not in text  # it used no login
    links = re.findall(r"\]\((predictions/[^)]+)\)", text)  # for the README, next to the diagrams
    assert [Path(link).name for link in links] == ["2027-01-02-Tuna-9", "grover-10.cq", "grover-110.cq"]
    assert all((tmp_path / link).exists() for link in links)
    with pytest.raises(SystemExit, match="made today"):
        tuna.main(["predict", "--why", "again"])


def test_the_readme_has_the_same_recovery_steps_as_the_terminal():
    readme = (tuna.ROOT / "README.md").read_text(encoding="utf-8")
    for line in tuna.RECOVERY.splitlines():
        assert line in readme


def test_the_login_steps_of_the_tool_are_refused_too():
    for step in ("compile", "send", "fetch"):
        with pytest.raises(RuntimeError, match="never run from a test"):
            tuna.qi_tool(step, "x")
