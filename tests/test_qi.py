"""qi.py: handing the circuits to Quantum Inspire's own tools, and reading the counts back.

Every server here is the made-up one in stand_in.py, on this PC. No real login is ever used.
"""

import json
import os
import re
import subprocess
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

import qi
from chip import read_counts, row_circuits, steps, to_text
from private import read_json, write_json
from rules import score
from stand_in import ACCESS, USER_NUMBER, StandIn, serve

ROW = (4, 2, 5)
TOKEN = "eyJ" + "madeup" * 4  # assembled, so it does not trip the commit check
PYTHON = Path(qi.__file__).parent / ".venv-qi" / "Scripts" / "python.exe"
with_the_real_tools = pytest.mark.skipif(not PYTHON.exists(), reason="needs .venv-qi (README.md says how to make it)")


@pytest.fixture(scope="module")
def circuits():
    return row_circuits()


@pytest.fixture
def folder(tmp_path, circuits):
    texts = tmp_path / "texts"
    texts.mkdir()
    for circuit in circuits:
        (texts / f"{circuit.name}.cq").write_text(to_text(circuit, ROW), encoding="utf-8", newline="\n")
    return texts


def run_qi(*args, home):
    environment = os.environ | dict.fromkeys(["USERPROFILE", "HOME", "TEMP", "TMP"], str(home))
    command = [str(PYTHON), qi.__file__, *map(str, args)]
    return subprocess.run(command, capture_output=True, text=True, encoding="utf-8", env=environment)


@pytest.fixture
def online(tmp_path):
    """The real login tool, with a made-up login in an empty home folder and a made-up server on this PC."""
    servers = []

    def start(stand_in, shots=None, access=ACCESS):
        server = serve(stand_in, shots)
        servers.append(server)
        host = f"http://127.0.0.1:{server.server_port}"
        tokens = {"access_token": access, "refresh_token": "made-up", "expires_in": 3600, "generated_at": time.time()}
        login = {"tokens": tokens, "team_member_id": USER_NUMBER, "well_known_endpoint": f"{host}/.well-known"}
        home = tmp_path / "home"
        (home / ".quantuminspire").mkdir(parents=True)
        file = home / ".quantuminspire" / "config.json"
        file.write_text(json.dumps({"auths": {host: login}, "default_host": host}))
        return SimpleNamespace(run=lambda *args: run_qi(*args, home=home))

    yield start
    for server in servers:
        server.shutdown()


@pytest.fixture
def jobs_file(tmp_path, folder, circuits):
    file = tmp_path / "jobs.json"
    plan = {"backend_type_id": 6, "shots": 4096, "batches": []}
    write_json(file, qi.add_jobs(plan, [c.name for c in circuits], folder))
    return file


@pytest.fixture(scope="module")
def names(circuits):
    return [c.name for c in circuits]


def every_job(file):
    return [job for batch in read_json(file)["batches"] for job in batch["jobs"]]


def counts_in(file):
    return {job["circuit"]: job["counts"] for job in every_job(file) if job["counts"]}


def read_in(file, folder):
    """The saved counts, read with the texts that were sent."""
    return {name: read_counts((folder / f"{name}.cq").read_text(encoding="utf-8"), c) for name, c in counts_in(file).items()}


# 1. what would be sent is what was simulated


@with_the_real_tools
def test_the_labs_own_reader_sees_exactly_the_circuits_that_were_simulated(folder, circuits, tmp_path):
    seen = run_qi("read", folder, home=tmp_path)
    assert json.loads(seen.stdout) == {c.name: steps(c, ROW) for c in circuits}, seen.stderr


@with_the_real_tools
def test_any_change_to_a_text_is_noticed(tmp_path, circuits):
    circuit = next(c for c in circuits if c.name == "grover-110")
    text = to_text(circuit, ROW)
    lines = text.splitlines()
    first_cz = next(i for i, line in enumerate(lines) if line.startswith("CZ"))
    changed = {
        "other-order": [*lines[:first_cz], lines[first_cz + 1], lines[first_cz], *lines[first_cz + 2:]],
        "other-angle": text.replace("Ry(1.5707963268)", "Ry(1.6580627894)", 1).splitlines(),
        "other-qubit": text.replace("CZ q[4], q[2]", "CZ q[4], q[1]", 1).splitlines(),
        "other-gate": text.replace("Ry(1.5707963268)", "Rx(1.5707963268)", 1).splitlines(),
        "other-bits": text.replace("b[2] =", "b[9] =").replace("b[4] =", "b[2] =").replace("b[9] =", "b[4] =").splitlines(),
        "gate-missing": [*lines[:first_cz], *lines[first_cz + 1:]],
        "unchanged": lines,
    }
    for name, new in changed.items():
        (tmp_path / f"{name}.cq").write_text("\n".join(new) + "\n", encoding="utf-8", newline="\n")
    seen = json.loads(run_qi("read", tmp_path, home=tmp_path).stdout)
    assert [name for name, read in seen.items() if read == steps(circuit, ROW)] == ["unchanged"]


# 2. what the server makes of it (compile only)


@with_the_real_tools
def test_the_server_check_compares_what_each_circuit_does_not_how_it_is_written(folder, online):
    text = {file.stem: file.read_text(encoding="utf-8") for file in folder.iterdir()}
    quarter = "Ry(1.5707963268) q[4]"
    cz = next(line for line in text["grover-000"].splitlines() if line.startswith("CZ"))
    answers = {
        # written differently, but it does the same
        "grover-00": [text["grover-00"].replace(quarter, "Y90 q[4]")],
        "grover-01": [text["grover-01"].replace("Rz(3.1415926536)", "Z").replace("1.5707963268", "1.5707963")],
        "grover-10": [text["grover-10"].replace(f"{quarter}\n", "Ry(0.7853981634) q[4]\n" * 2)],
        # really different
        "grover-000": [text["grover-000"].replace(cz, f"{cz}\n{cz}\n{cz}", 1)],
        "grover-001": [text["grover-001"].replace("Ry(1.5707963268)", "Ry(1.6580627894)", 1)],
        "grover-010": [text["grover-010"].replace("q[4]", "q[1]")],
        "grover-011": [text["grover-011"].replace("b[2]", "b[9]").replace("b[4]", "b[2]").replace("b[9]", "b[4]")],
        "grover-100": [text["grover-100"], text["grover-101"]],
        # the same gates, but not at the same moment
        "bell-zz": [text["bell-zz"].replace(cz, f"{cz}\nreset q[4]", 1)],
        "bell-xx": ["\n".join(sorted(text["bell-xx"].splitlines(), key=lambda line: line.startswith("Ry"))) + "\n"],
        # nothing to compare with
        "grover-110": [],
        "grover-111": [f"version 3.0\nqubit q\n{TOKEN} q\n"],
    }
    stand_in = StandIn()
    stand_in.compile = lambda sent: next((a for name, a in answers.items() if text[name] == sent), [sent])
    result = online(stand_in).run("compile", folder, 6)
    verdicts = dict(line.split(": ", 1) for line in result.stdout.splitlines() if line.startswith(("bell", "grover")))
    assert result.returncode == 1
    same = {"grover-00", "grover-01", "grover-10", "grover-11", "grover-101"}
    assert {n for n, v in verdicts.items() if v == "the same"} == same, result.stdout
    assert "in the middle" in verdicts["bell-zz"] and "in the middle" in verdicts["bell-xx"]
    assert "CZ" in verdicts["grover-000"]
    assert "does something else" in verdicts["grover-001"] and "does something else" in verdicts["grover-100"]
    assert "qubits" in verdicts["grover-010"]
    assert "bits" in verdicts["grover-011"]
    assert "could not be checked" in verdicts["grover-110"] and "could not be checked" in verdicts["grover-111"]
    assert stand_in.jobs == {} and stand_in.batches == {}  # nothing was run
    assert TOKEN not in result.stdout + result.stderr


@with_the_real_tools
def test_the_server_check_refuses_a_gate_that_turns_around_x_even_if_it_does_the_same(folder, online):
    """Rx is reported to turn the wrong way on Tuna-9, and H would be turned into other gates."""
    zz, xx = ((folder / f"{name}.cq").read_text(encoding="utf-8") for name in ("bell-zz", "bell-xx"))
    rx = re.sub(r"Ry\((\S+)\) (\S+)", r"Rz(-1.5707963268) \2\nRx(\1) \2\nRz(1.5707963268) \2", zz)
    h = re.sub(r"Rz\(3\.1415926536\) (\S+)\nRy\(1\.5707963268\) \1", r"H \1", xx)
    assert "Rx" in rx and "H q" in h
    stand_in = StandIn()
    stand_in.compile = lambda sent: [{zz: rx, xx: h}.get(sent, sent)]
    result = online(stand_in).run("compile", folder, 6)
    assert result.returncode == 1 and result.stdout.count(": the same") == 12
    assert "bell-zz: turns a qubit around x" in result.stdout and "bell-xx: turns a qubit around x" in result.stdout


@with_the_real_tools
def test_the_server_check_passes_when_every_circuit_comes_back_the_same(folder, online):
    result = online(StandIn()).run("compile", folder, 6)
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout.count(": the same") == 14


# 3. sending


def test_the_circuits_go_out_as_three_jobs_in_the_agreed_order(jobs_file, folder):
    stand_in = StandIn()
    qi.send(stand_in, jobs_file, folder)
    names = [[job["circuit"].split("-")[1] for job in batch["jobs"]] for batch in read_json(jobs_file)["batches"]]
    assert names == [["zz", "xx", "00", "01", "10"], ["11", "000", "001", "010", "011"], ["100", "101", "110", "111"]]
    assert [b["backend"] for b in stand_in.batches.values()] == [6, 6, 6]
    assert {j["asked"] for j in stand_in.jobs.values()} == {4096}
    sent = [j["text"] for j in stand_in.jobs.values()]
    assert sent == [(folder / f"{job['circuit']}.cq").read_text(encoding="utf-8") for job in every_job(jobs_file)]


def test_every_id_is_saved_before_anything_is_queued(jobs_file, folder):
    stand_in, seen = StandIn(), []
    stand_in.on_queue = lambda: seen.append([job["id"] for job in every_job(jobs_file)])
    qi.send(stand_in, jobs_file, folder)
    assert seen == [list(range(9001, 9015))] * 3


def test_a_text_that_changed_after_the_plan_was_made_stops_everything(jobs_file, folder):
    stand_in, last = StandIn(), folder / "grover-111.cq"
    last.write_text(last.read_text().replace("Ry", "Rx", 1), newline="\n")
    with pytest.raises(SystemExit, match="grover-111"):
        qi.send(stand_in, jobs_file, folder)
    assert stand_in.batches == {} and stand_in.jobs == {}


def test_jobs_that_were_already_created_are_not_created_or_queued_again(jobs_file, folder):
    stand_in = StandIn()
    qi.send(stand_in, jobs_file, folder)
    qi.send(stand_in, jobs_file, folder)
    assert len(stand_in.batches) == 3 and len(stand_in.jobs) == 14


def test_an_interruption_while_creating_jobs_leaves_nothing_running(jobs_file, folder):
    stand_in = StandIn()
    stand_in.failing = {"new_job": 7}
    with pytest.raises(ConnectionError):
        qi.send(stand_in, jobs_file, folder)
    assert [b["status"] for b in stand_in.batches.values()] == ["planned", "planned"]
    assert [job["id"] for job in every_job(jobs_file)][:8] == [*range(9001, 9008), None]


def test_after_an_interrupted_queueing_only_the_jobs_that_never_went_out_may_be_sent(jobs_file, folder, names):
    stand_in = StandIn()
    stand_in.failing = {"queue": 1}
    with pytest.raises(ConnectionError):
        qi.send(stand_in, jobs_file, folder)
    assert qi.free_to_send(read_json(jobs_file), names) == names[10:]  # the second job may have gone out
    qi.fetch(stand_in, jobs_file)
    plan = read_json(jobs_file)
    assert [job["status"] for job in every_job(jobs_file)] == ["completed"] * 5 + ["planned"] * 9
    assert qi.free_to_send(plan, names) == names[5:] and qi.pending(plan) == []


@pytest.mark.parametrize("state", ["running", "planned"])
def test_a_job_that_went_out_is_pending_until_it_ends(jobs_file, folder, names, state):
    stand_in = StandIn()
    stand_in.finish = lambda text: state  # while a job waits in the queue, it still says "planned"
    qi.send(stand_in, jobs_file, folder)
    for _ in range(2):  # before the server is asked, and after
        plan = read_json(jobs_file)
        assert qi.pending(plan) == names and qi.free_to_send(plan, names) == []
        qi.fetch(stand_in, jobs_file)
    assert {job["status"] for job in every_job(jobs_file)} == {state}


@pytest.mark.parametrize("kind", ["failing", "losing"])
@pytest.mark.parametrize("step, calls", [("new_batch", 0), ("new_batch", 2), ("new_job", 0), ("new_job", 7),
                                         ("new_job", 9), ("new_job", 13), ("queue", 0), ("queue", 1), ("queue", 2)])
def test_after_any_interruption_every_circuit_runs_exactly_once(jobs_file, folder, names, kind, step, calls):
    """failing: the call never arrives. losing: it does, but we never hear about it."""
    stand_in = StandIn()
    setattr(stand_in, kind, {step: calls})
    with pytest.raises(ConnectionError):
        qi.send(stand_in, jobs_file, folder)
    setattr(stand_in, kind, {})
    qi.fetch(stand_in, jobs_file)
    plan = read_json(jobs_file)
    write_json(jobs_file, qi.add_jobs(plan, qi.free_to_send(plan, names), folder))  # what submit does
    qi.send(stand_in, jobs_file, folder)
    assert qi.free_to_send(read_json(jobs_file), names) == []  # everything went out now
    qi.fetch(stand_in, jobs_file)
    ran = sorted(job["text"] for job in stand_in.jobs.values() if job["status"] == "completed")
    assert ran == sorted(file.read_text(encoding="utf-8") for file in folder.iterdir())
    assert list(qi.final_counts(read_json(jobs_file))) == names
    assert len(stand_in.batches) <= 4  # Quantum Inspire allows 5 per user


@pytest.mark.parametrize("state, free", [("failed", True), ("cancelled", True), ("planned", False), ("running", False),
                                         ("completed", False), (None, False)])
def test_a_circuit_may_be_sent_again_only_when_its_job_is_confirmed_failed_or_cancelled(jobs_file, state, free):
    plan = read_json(jobs_file)
    for batch in plan["batches"]:
        batch |= {"sent": "2027-01-02T10:00:00+00:00", "status": "finished"}
        for job in batch["jobs"]:
            job["status"] = state
    assert qi.free_to_send(plan, ["grover-10", "grover-110"]) == (["grover-10", "grover-110"] if free else [])


def test_a_circuit_with_counts_is_never_sent_again_even_if_its_job_failed(jobs_file):
    plan = read_json(jobs_file)
    plan["batches"][0]["jobs"][0] |= {"status": "failed", "counts": {"00": 3}}
    assert qi.free_to_send(plan, ["bell-zz"]) == []


def test_if_the_original_job_still_returns_counts_those_are_the_ones_that_count(jobs_file, folder):
    plan = read_json(jobs_file)
    plan["batches"][0] |= {"sent": "2027-01-02T10:00:00+00:00", "status": "finished"}
    plan["batches"][0]["jobs"][0] |= {"status": "failed"}
    qi.add_jobs(plan, ["bell-zz"], folder)
    plan["batches"][-1]["jobs"][0] |= {"status": "completed", "counts": {"11": 2}}
    assert qi.final_counts(plan) == {"bell-zz": {"11": 2}}
    plan["batches"][0]["jobs"][0] |= {"counts": {"00": 1}}
    assert qi.final_counts(plan) == {"bell-zz": {"00": 1}}


def test_a_circuit_that_gets_counts_after_all_is_taken_out_of_a_job_that_never_went_out(jobs_file, folder, names):
    plan = read_json(jobs_file)
    for batch in plan["batches"]:
        batch |= {"sent": "2027-01-02T10:00:00+00:00", "status": "finished"}
        for job in batch["jobs"]:
            job |= {"status": "completed", "counts": {"00": 1}}
    for job in plan["batches"][0]["jobs"][:2]:
        job |= {"status": "failed", "counts": None}
    qi.add_jobs(plan, qi.free_to_send(plan, names), folder)  # to be sent again, but sending was cut off
    plan["batches"][0]["jobs"][0]["counts"] = {"00": 1}
    qi.add_jobs(plan, qi.free_to_send(plan, names), folder)
    assert [[job["circuit"] for job in batch["jobs"]] for batch in plan["batches"][3:]] == [["bell-xx"]]


# 4. fetching


def test_fetched_counts_are_read_in_the_right_bit_order(jobs_file, folder):
    stand_in = StandIn()
    qi.send(stand_in, jobs_file, folder)
    qi.fetch(stand_in, jobs_file)
    assert counts_in(jobs_file)["grover-10"] == {"000000100": 4096}  # saved as it came: only qubit 2 is 1
    counts = read_in(jobs_file, folder)
    assert all(test["passed"] for test in score(counts).values())
    assert counts["grover-10"] == {"10": 4096}

    turned_round = {name: {bits[::-1]: n for bits, n in c.items()} for name, c in counts.items()}
    assert not score(turned_round)["grover-2"]["passed"] and not score(turned_round)["grover-3"]["passed"]


def test_counts_that_are_saved_are_never_replaced(jobs_file, folder):
    stand_in = StandIn()
    qi.send(stand_in, jobs_file, folder)
    qi.fetch(stand_in, jobs_file)
    first = counts_in(jobs_file)
    stand_in.job = lambda number: {"status": "completed", "shots": 1, "counts": {"00": 1}}
    qi.fetch(stand_in, jobs_file)
    assert counts_in(jobs_file) == first


def test_a_failed_job_is_asked_again_in_case_it_still_returns_counts(jobs_file, folder):
    stand_in = StandIn()
    stand_in.finish = lambda text: "failed"
    qi.send(stand_in, jobs_file, folder)
    qi.fetch(stand_in, jobs_file)
    assert {job["status"] for job in every_job(jobs_file)} == {"failed"} and counts_in(jobs_file) == {}
    stand_in.jobs[9001]["status"] = "completed"
    qi.fetch(stand_in, jobs_file)
    assert list(counts_in(jobs_file)) == ["bell-zz"]


def test_a_completed_job_without_counts_is_not_sent_again_but_late_counts_are_still_saved(jobs_file, folder, names):
    stand_in = StandIn()
    qi.send(stand_in, jobs_file, folder)
    on_time = stand_in.job
    stand_in.job = lambda number: on_time(number) | ({"shots": None, "counts": None} if number == 9001 else {})
    qi.fetch(stand_in, jobs_file)
    assert every_job(jobs_file)[0]["status"] == "completed" and "bell-zz" not in counts_in(jobs_file)
    assert qi.free_to_send(read_json(jobs_file), names) == []
    stand_in.job = on_time
    qi.fetch(stand_in, jobs_file)
    assert "bell-zz" in counts_in(jobs_file)


def test_unreadable_and_missing_shots_are_kept_exactly_as_they_come(jobs_file, folder):
    stand_in = StandIn()
    qi.send(stand_in, jobs_file, folder)
    odd = {"00": 1900, "11": 1900, "0-1": 90}
    stand_in.job = lambda number: {"status": "completed", "shots": 3890, "counts": odd}
    qi.fetch(stand_in, jobs_file)
    assert every_job(jobs_file)[0]["counts"] == odd
    assert every_job(jobs_file)[0]["shots"] == 3890


# 5. the whole way through the real login tool


@with_the_real_tools
def test_the_real_login_tool_sends_and_fetches_and_nothing_personal_is_saved(jobs_file, folder, online):
    stand_in = StandIn()
    tool = online(stand_in)
    sent = tool.run("send", jobs_file, folder)
    assert sent.returncode == 0, sent.stdout + sent.stderr
    fetched = tool.run("fetch", jobs_file)
    assert fetched.returncode == 0, fetched.stdout + fetched.stderr
    assert [b["status"] for b in stand_in.batches.values()] == ["finished"] * 3
    assert all(test["passed"] for test in score(read_in(jobs_file, folder)).values())

    saved = read_json(jobs_file)
    assert set(saved) == {"backend_type_id", "shots", "batches"}
    assert all(set(b) == {"id", "sent", "status", "started", "finished", "jobs"} for b in saved["batches"])
    assert all(set(j) == {"circuit", "sha256", "id", "status", "shots", "counts"} for j in every_job(jobs_file))
    assert saved["batches"][0]["started"] == "2027-01-02T09:00:00+00:00"
    everything = jobs_file.read_text() + sent.stdout + sent.stderr + fetched.stdout + fetched.stderr
    assert str(USER_NUMBER) not in everything and ACCESS not in everything


@with_the_real_tools
def test_a_failed_job_without_results_does_not_stop_the_others_from_being_saved(jobs_file, folder, online):
    stand_in = StandIn()
    stand_in.finish = lambda text: "failed" if text == (folder / "bell-zz.cq").read_text() else "completed"
    tool = online(stand_in)
    assert tool.run("send", jobs_file, folder).returncode == 0
    fetched = tool.run("fetch", jobs_file)
    assert fetched.returncode == 0, fetched.stderr
    assert every_job(jobs_file)[0]["status"] == "failed" and every_job(jobs_file)[0]["counts"] is None
    assert len(counts_in(jobs_file)) == 13


@with_the_real_tools
def test_the_real_login_tool_goes_on_with_what_never_went_out(jobs_file, folder, online):
    stand_in = StandIn()
    stand_in.failing = {"queue": 1}
    tool = online(stand_in)
    broken = tool.run("send", jobs_file, folder)
    assert broken.returncode != 0
    assert str(USER_NUMBER) not in broken.stderr and ACCESS not in broken.stderr
    stand_in.failing = {}
    for command in (["fetch", jobs_file], ["send", jobs_file, folder]):
        assert tool.run(*command).returncode == 0
    assert [j["status"] for j in stand_in.jobs.values()] == ["completed"] * 14 and len(stand_in.batches) == 3


@with_the_real_tools
def test_a_server_that_accepts_another_number_of_shots_gets_nothing_to_run(jobs_file, folder, online):
    stand_in = StandIn()
    result = online(stand_in, shots=1024).run("send", jobs_file, folder)
    assert result.returncode != 0 and "1024" in result.stderr and "4096" in result.stderr
    assert {b["status"] for b in stand_in.batches.values()} == {"planned"}


@with_the_real_tools
def test_counts_that_are_not_numbers_are_never_saved(jobs_file, folder, online):
    stand_in = StandIn()
    tool = online(stand_in)
    assert tool.run("send", jobs_file, folder).returncode == 0
    stand_in.job = lambda number: {"status": "completed", "shots": 1, "counts": {"00": f"user {USER_NUMBER}"}}
    assert tool.run("fetch", jobs_file).returncode != 0
    assert str(USER_NUMBER) not in jobs_file.read_text()


@with_the_real_tools
def test_a_login_that_is_no_longer_accepted_shows_the_login_command(jobs_file, folder, online):
    result = online(StandIn(), access=TOKEN).run("send", jobs_file, folder)
    assert result.returncode != 0
    assert r".venv-qi\Scripts\qi login" in result.stderr and "Traceback" not in result.stderr
    assert TOKEN not in result.stdout + result.stderr


@with_the_real_tools
def test_without_a_login_the_exact_command_is_shown(jobs_file, tmp_path):
    (tmp_path / "empty").mkdir()
    result = run_qi("fetch", jobs_file, home=tmp_path / "empty")
    assert result.returncode != 0
    assert r".venv-qi\Scripts\qi login" in result.stderr
    assert "Traceback" not in result.stderr


@with_the_real_tools
@pytest.mark.parametrize("host", ["https://api.quantum-inspire.com", "https://somewhere.example.com"])
def test_a_test_can_never_reach_a_real_server(jobs_file, tmp_path, host):
    home = tmp_path / "home"
    (home / ".quantuminspire").mkdir(parents=True)
    login = {"tokens": {"access_token": ACCESS, "refresh_token": "made-up", "expires_in": 3600}, "team_member_id": USER_NUMBER}
    (home / ".quantuminspire" / "config.json").write_text(json.dumps({"auths": {host: login}, "default_host": host}))
    result = run_qi("fetch", jobs_file, home=home)
    assert result.returncode != 0 and "refused" in result.stderr
