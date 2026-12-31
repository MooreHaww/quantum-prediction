"""Tokens, CRNs and personal details stay out of files, commits and messages. All of them here are made up."""

import logging
import shutil
import subprocess
import warnings
from pathlib import Path
from types import SimpleNamespace

import pytest
from qiskit_ibm_runtime import Batch, Session

import job
from hardware import make_sampler
from prediction import new_prediction_problems
from private import holds_secret, mask, read_json, run_masked, write_json

ROOT = Path(__file__).parent.parent
# put together here, so that this file does not trip the commit check itself
TOKEN = "Ab1_" + "x" * 40
CRN = ":".join(["crn", "v1", "bluemix", "public", "quantum-computing", "us-east", "a/123", "456", "", ""])
JWT = ".".join("eyJ" + part * 20 for part in ("aB1", "cD2_", "eF3-"))  # what a Quantum Inspire login token looks like
SECRETS = {
    "token": TOKEN,
    "crn": CRN,
    "crn in a link": CRN.replace(":", "%3A"),
    "login token": JWT,
    "login token cut short": JWT[:14],
    "middle of a login token": JWT.split(".")[1],
    "token of another form, by its name": 'refresh_token": "' + "Zk39xQ-made_up-7hPq2LrT5",
    "email address": "@".join(["some.one", "mail.example.com"]),
    "user number": 'team_member_id": ' + "12345",
    "user number as the login shows it": "Using member ID " + "12345",
}


def files_git_would_take():
    listed = ["git", "-C", str(ROOT), "ls-files", "--cached", "--others", "--exclude-standard", "-z"]
    names = subprocess.run(listed, check=True, capture_output=True, text=True).stdout.split("\0")
    return [ROOT / n for n in names if n and (ROOT / n).exists()]


# 1. .gitignore


@pytest.mark.parametrize(
    "name",
    [".env", ".env.local", "qiskit-ibm.json", ".qiskit/anything", "apikey.json", "apikey (1).json", "token.txt",
     "my-token.txt", "credentials.json", "id.pem", "ibm.key", "runtime.log", "logs/today.txt",
     ".quantuminspire/config.json", ".venv-qi/anything"],
)
def test_credential_and_log_files_are_ignored(name):
    assert subprocess.run(["git", "-C", str(ROOT), "check-ignore", "-q", "--no-index", name]).returncode == 0


@pytest.mark.parametrize(
    "name",
    ["predictions/p/prediction.json", "predictions/p/circuits.qpy", "predictions/p/grover-10.cq", "results/job.json",
     "results/jobs.json", "results/counts.json", "results/looks.json", "results/rehearsal.json"],
)
def test_files_the_project_must_publish_are_not_ignored(name):
    assert subprocess.run(["git", "-C", str(ROOT), "check-ignore", "-q", "--no-index", name]).returncode == 1


# 2. nothing secret in files or commits


@pytest.mark.parametrize("secret", SECRETS.values(), ids=SECRETS)
def test_a_token_or_crn_is_recognised_wherever_it_stands(secret):
    assert holds_secret(f'token="{secret}"')
    assert holds_secret(f"see {secret}.")
    assert holds_secret(secret.encode("utf-16").replace(b"\0", b"").decode("latin-1"))


def test_ordinary_text_is_not_mistaken_for_a_secret():
    assert not holds_secret("the instance CRN starts with crn:v1 and the token is 44 characters")
    assert not holds_secret("d1c2" * 10)  # a git commit id
    assert not holds_secret("test_grover_uses_one_oracle_call_for_2_qubits")
    assert not holds_secret("the refresh_token and the user_id are stored in config.json")
    assert not holds_secret("@pytest.fixture, qiskit==2.6.3 and rho @ gate.conj()")
    assert not holds_secret("mail test@example.invalid or support@quantum-inspire.com")  # both are public


def test_no_file_in_this_repo_trips_the_commit_check():
    assert [f.name for f in files_git_would_take() if holds_secret(f.read_bytes().decode("latin-1"))] == []


@pytest.mark.parametrize("secret", SECRETS.values(), ids=SECRETS)
def test_a_secret_is_never_written_to_a_project_file(tmp_path, secret):
    with pytest.raises(ValueError, match="token or CRN") as error:
        write_json(tmp_path / "x.json", {"nested": [secret]})
    assert secret not in str(error.value)
    with pytest.raises(ValueError, match="token or CRN"):
        job.reserve(tmp_path / "job.json", tmp_path, {"backend": secret, "circuits": []})
    assert list(tmp_path.iterdir()) == []


def test_a_crash_while_saving_leaves_the_old_file_whole(tmp_path, monkeypatch):
    write_json(tmp_path / "jobs.json", {"id": 1})

    def crash(path, text, **kwargs):
        with open(path, "w") as f:
            f.write(text[:3])
        raise KeyboardInterrupt

    monkeypatch.setattr(Path, "write_text", crash)
    with pytest.raises(KeyboardInterrupt):
        write_json(tmp_path / "jobs.json", {"id": 2})
    assert read_json(tmp_path / "jobs.json") == {"id": 1}


def test_a_secret_in_the_reason_for_a_prediction_is_refused_before_anything_is_made(tmp_path):
    assert any("token or CRN" in p for p in new_prediction_problems(tmp_path, "2026-12-28", None, f"used {TOKEN}"))


@pytest.fixture
def hooked_repo(tmp_path):
    """A throwaway repo with this project's hooks switched on."""
    git = lambda *a: subprocess.run(["git", "-C", str(tmp_path), *a], capture_output=True, text=True)  # noqa: E731
    git("init", "-b", "main")
    git("config", "user.name", "test")
    git("config", "user.email", "test@example.invalid")
    git("config", "core.hooksPath", (ROOT / ".githooks").as_posix())
    return SimpleNamespace(path=tmp_path, git=git)


def commits(repo):
    return repo.git("rev-list", "--all", "--count").stdout.strip()


def test_an_ordinary_commit_goes_through(hooked_repo):
    (hooked_repo.path / "notes.md").write_text("nothing secret")
    hooked_repo.git("add", ".")
    result = hooked_repo.git("commit", "-m", "notes")
    assert (result.returncode, commits(hooked_repo)) == (0, "1"), result.stderr


@pytest.mark.parametrize("encoding", ["utf-8", "utf-16"])
@pytest.mark.parametrize("secret", SECRETS.values(), ids=SECRETS)
def test_a_commit_holding_a_secret_is_blocked_without_showing_it(hooked_repo, secret, encoding):
    file = hooked_repo.path / "my notes.md"
    file.write_text(f"key {secret}", encoding=encoding)
    hooked_repo.git("add", ".")
    file.write_text("cleaned up, but only after staging it")
    result = hooked_repo.git("commit", "-m", "notes")
    assert result.returncode != 0 and commits(hooked_repo) == "0"
    assert "my notes.md" in result.stderr
    assert secret not in result.stderr


def test_a_secret_in_the_commit_message_is_blocked(hooked_repo):
    (hooked_repo.path / "notes.md").write_text("nothing secret")
    hooked_repo.git("add", ".")
    assert hooked_repo.git("commit", "-m", f"use {TOKEN}").returncode != 0
    assert commits(hooked_repo) == "0"


def test_a_commit_is_blocked_when_the_check_itself_cannot_run(hooked_repo, tmp_path_factory):
    hooks = tmp_path_factory.mktemp("project") / ".githooks"  # no .venv and no private.py beside it
    shutil.copytree(ROOT / ".githooks", hooks)
    hooked_repo.git("config", "core.hooksPath", hooks.as_posix())
    (hooked_repo.path / "notes.md").write_text("nothing secret")
    hooked_repo.git("add", ".")
    assert hooked_repo.git("commit", "-m", "notes").returncode != 0


# 3. nothing secret in errors, warnings or logs


@pytest.mark.parametrize("secret", SECRETS.values(), ids=SECRETS)
def test_errors_warnings_and_logs_are_masked(secret, capsys, caplog, monkeypatch):
    monkeypatch.setattr(warnings, "showwarning", warnings.showwarning)
    factory = logging.getLogRecordFactory()

    def fails():
        warnings.simplefilter("always")
        warnings.warn(f"limit reached, see {secret} for more", stacklevel=1)
        logging.getLogger("qiskit_ibm_runtime").warning("Invalid instance %s", secret)
        try:
            raise KeyError(secret)
        except KeyError as cause:
            raise RuntimeError(f"no access to {secret}. Try again") from cause

    try:
        with warnings.catch_warnings(), pytest.raises(SystemExit) as stop:
            run_masked(fails)
    finally:
        logging.setLogRecordFactory(factory)
    shown = capsys.readouterr().err + caplog.text + str(stop.value)
    assert secret not in shown
    assert "limit reached" in shown and "Invalid instance" in shown and "no access to" in shown


def test_a_damaged_token_is_masked_even_though_it_no_longer_looks_like_one():
    message = "Invalid `token` value. Expected a non-empty string, got '['half-a-token']'."
    assert "half-a-token" not in mask(message)


# 4. Open Plan only


def service_with(plans, active=CRN):
    listed = [{"crn": crn, "plan": plan} for crn, plan in plans]
    return SimpleNamespace(instances=lambda: listed, active_instance=lambda: active)


def test_the_open_plan_is_accepted():
    service = service_with([(CRN + "other", "premium"), (CRN, "open")])
    assert job.plan_problems(service, SimpleNamespace(_instance=CRN)) == []


@pytest.mark.parametrize(
    "service",
    [
        service_with([(CRN, "pay-as-you-go")]),
        service_with([(CRN, "unknown")]),
        service_with([(CRN, "")]),
        service_with([(CRN, None)]),
        service_with([]),
        service_with([(CRN + "other", "open")]),
        service_with([(CRN, "open"), (CRN, "premium")]),
        service_with([(CRN, "open")], active=CRN + "other"),
        service_with([(None, "open")], active=None),
        SimpleNamespace(instances=lambda: [{}], active_instance=lambda: CRN),
        SimpleNamespace(instances=lambda: 1 / 0, active_instance=lambda: CRN),
    ],
    ids=["paid", "unknown", "empty", "none", "no instances", "not listed", "contradictory", "other instance active",
         "no crn", "no plan field", "lookup fails"],
)
def test_any_doubt_about_the_plan_refuses_the_job(service):
    backend = SimpleNamespace(_instance=service.active_instance() if service.active_instance() is None else CRN)
    [problem] = job.plan_problems(service, backend)
    assert "Open Plan" in problem
    assert not holds_secret(problem)


def test_a_failed_plan_lookup_is_told_apart_from_a_paid_plan():
    def offline():
        raise ConnectionError(CRN)

    backend = SimpleNamespace(_instance=CRN)
    [failed] = job.plan_problems(SimpleNamespace(instances=offline, active_instance=lambda: CRN), backend)
    [paid] = job.plan_problems(service_with([(CRN, "premium")]), backend)
    assert "ConnectionError" in failed and "Error" not in paid
    assert not holds_secret(failed)


def test_a_machine_that_does_not_say_its_instance_refuses_the_job():
    assert job.plan_problems(service_with([(CRN, "open")]), SimpleNamespace()) != []


# 5. submit guards


@pytest.fixture
def pushed(tmp_path):
    work = tmp_path / "work"
    git = lambda *a: subprocess.run(["git", "-C", str(work), *a], check=True, capture_output=True)  # noqa: E731
    for args in (["--bare", str(tmp_path / "remote")], ["-b", "main", str(work)]):
        subprocess.run(["git", "init", *args], check=True, capture_output=True)
    folder = work / "predictions" / "p"
    folder.mkdir(parents=True)
    (folder / "prediction.json").write_text("{}")
    (folder / "circuits.qpy").write_bytes(b"circuits")
    git("config", "user.name", "test")
    git("config", "user.email", "test@example.invalid")
    git("remote", "add", "origin", str(tmp_path / "remote"))
    return SimpleNamespace(folder=folder, git=git, root=work)


@pytest.mark.parametrize("missing", ["prediction.json", "circuits.qpy"])
def test_both_prediction_files_must_be_in_git(pushed, missing):
    (pushed.root / ".gitignore").write_text(missing)
    pushed.git("add", ".")
    pushed.git("commit", "-m", "x")
    pushed.git("push", "-u", "origin", "main")
    assert any("not in git" in p for p in job.publishing_problems(pushed.folder))


def test_saved_counts_block_another_job_even_if_the_job_file_is_gone(tmp_path):
    (tmp_path / "counts.json").write_text("{}")
    assert job.already_sent(tmp_path / "job.json")
    with pytest.raises(FileExistsError):
        job.reserve(tmp_path / "job.json", tmp_path, {"backend": "ibm_fez", "circuits": []})
    assert not (tmp_path / "job.json").exists()


def test_nothing_counts_as_sent_in_a_fresh_project(tmp_path):
    assert not job.already_sent(tmp_path / "results" / "job.json")


# 6. live machines in disguise


@pytest.mark.parametrize("wrapper", [Batch, Session])
def test_a_batch_or_session_is_not_taken_for_a_simulator(wrapper):
    for real in (False, True):
        with pytest.raises(ValueError, match="real job"):
            make_sampler(object.__new__(wrapper), real=real)


def test_an_unknown_kind_of_machine_is_refused():
    for mode in (None, "ibm_fez", object()):
        with pytest.raises(ValueError, match="real job"):
            make_sampler(mode)


# 7. a real remote


def test_tracking_a_local_branch_does_not_count_as_pushed(pushed):
    pushed.git("add", ".")
    pushed.git("commit", "-m", "x")
    pushed.git("branch", "side")
    pushed.git("branch", "--set-upstream-to=side")
    assert any("not pushed" in p for p in job.publishing_problems(pushed.folder))


# 8. every package version is fixed


@pytest.mark.parametrize("name", ["requirements", "requirements-qi"])
def test_the_lock_file_pins_every_package_and_agrees_with_the_requirements(name):
    locked = (ROOT / f"{name}-lock.txt").read_text().split()
    assert all("==" in line for line in locked)
    assert set((ROOT / f"{name}.txt").read_text().split()) <= set(locked)
