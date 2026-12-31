"""The single hardware job: what must be true first, sending it, and collecting the counts."""

import subprocess
import sys
from datetime import datetime

from qiskit_ibm_runtime import QiskitRuntimeService

from hardware import MAX_EXECUTION_SECONDS, circuit_problems, make_sampler, read_counts
from prediction import load_prediction, prediction_folders
from private import read_json, to_json, write_json
from rules import score

RECOVERY = """\
Sending was interrupted, so IBM may or may not have the job. Do not send again yet.
1. Open the Workloads page on quantum.cloud.ibm.com. Wait a few minutes, reload, and look for the job.
2. If it is there, put its ID in results/job.json in place of null, in double quotes. Then commit and push that file, and fetch.
3. Only if it is definitely not there, delete results/job.json. Then you can submit again.
If you are not sure, keep the file. Deleting it while IBM has the job allows a second one."""

COMMIT_THE_JOB = """\
Now commit and push the job file, so the ID is safe and no other copy of the repo can send a second job:
    git add results/job.json
    git commit -m "Record the hardware job"
    git push"""


def refuse_in_tests():
    if "pytest" in sys.modules:
        raise RuntimeError("this step needs a login, so it can never run from a test")


def connect():
    refuse_in_tests()
    # uses the account saved on this PC; only ever a free-plan instance if none was saved with it
    return QiskitRuntimeService(plans_preference=["open"])


def publishing_problems(folder, files=("prediction.json", "circuits.qpy"), may_change=()):
    """The prediction and the pass rules must be committed and pushed before the job is sent."""

    def git(*args):
        return subprocess.run(["git", "-C", str(folder), *args], capture_output=True, text=True)

    problems = []
    if git("ls-files", "--error-unmatch", *files).returncode != 0:
        problems.append(f"{' or '.join(files)} in {folder.name} is not in git")
    left_out = [f":(top,exclude){file}" for file in may_change]
    changed = git("status", "--porcelain", "--untracked-files=all", "--", ":(top)", *left_out)
    if changed.returncode != 0 or changed.stdout.strip():
        problems.append("the repo has uncommitted changes")
    on_a_remote = git("rev-parse", "--symbolic-full-name", "@{upstream}").stdout.startswith("refs/remotes/")
    unpushed = git("log", "--oneline", "@{upstream}..HEAD")
    if not on_a_remote or unpushed.returncode != 0 or unpushed.stdout.strip():
        problems.append("the latest commits are not pushed")
    if git("log", "--oneline", "--no-renames", "--diff-filter=MD", "--", "..").stdout.strip():
        problems.append("an earlier prediction was changed or deleted after it was committed")
    return problems


def standing_problems(folder):
    """Only the newest prediction is in force. The README must list the ones it replaced, and any job without counts."""
    *replaced, newest = prediction_folders(folder.parent)
    problems = []
    if folder.name != newest.name:
        problems.append(f"{folder.name} was replaced by {newest.name}")
    root = folder.parent.parent
    failed = [read_json(f)["job_id"] for f in root.glob("results/job-*-no-counts.json")]
    readme = (root / "README.md").read_text(encoding="utf-8") if replaced or failed else ""
    problems += [f"README.md does not list the earlier prediction {f.name}" for f in replaced if f.name not in readme]
    problems += [f"README.md does not mention job {j}, which ended without counts" for j in failed if j not in readme]
    return problems


def run_problems(prediction, circuits, backend, status, usage, now):
    problems = circuit_problems(circuits, backend)
    if prediction["backend"] != backend.name:
        problems.append(f"the prediction is for {prediction['backend']}, not {backend.name}")
    if not all(test["passed"] for test in score(prediction["counts"]).values()):
        problems.append("the noisy simulation missed the pass rules")
    if datetime.fromisoformat(prediction["created"]).astimezone().date() != now.astimezone().date():
        problems.append("the prediction was not made on the same day")
    if not status.operational or status.status_msg != "active":
        problems.append(f"{backend.name} is not running (status: {status.status_msg})")
    seconds_left = usage.get("usage_remaining_seconds")
    if usage.get("usage_limit_reached"):
        problems.append("IBM says the usage limit is reached, so the job would not run")
    if seconds_left is None:
        problems.append("IBM did not say how much free time is left")
    elif seconds_left < MAX_EXECUTION_SECONDS:
        problems.append(f"only {seconds_left} s of free time left, {MAX_EXECUTION_SECONDS} s needed")
    return problems


def plan_problems(service, backend):
    """The job may only go to an Open Plan instance. Any doubt about the plan refuses it."""
    try:
        crn = backend._instance  # the instance this job would be sent to
        plans = {i.get("plan") for i in service.instances() if i.get("crn") == crn}
        if crn and service.active_instance() == crn and plans == {"open"}:
            return []
        why = "IBM does not list its instance as open"
    except Exception as error:  # refuse, whatever went wrong
        why = f"the check failed with {type(error).__name__}"
    return [f"cannot confirm that the job would run on the free Open Plan: {why}"]


def already_sent(job_file):
    return job_file.exists() or (job_file.parent / "counts.json").exists()


def already_sent_message(job_file):
    if job_file.exists() and read_json(job_file)["job_id"] is None:
        return RECOVERY
    return "results/ holds a job or its counts, so one was already sent. Not sending another."


def reserve(job_file, folder, prediction):
    """Create the job file before sending. It fails if one exists, so a second job cannot go out."""
    if already_sent(job_file):
        raise FileExistsError(f"{job_file.parent.name} already holds a job or its counts")
    job_file.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "job_id": None,
        "backend": prediction["backend"],
        "submitted": datetime.now().astimezone().isoformat(timespec="seconds"),
        "prediction": folder.name,
        "circuits": prediction["circuits"],
    }
    text = to_json(record)
    with open(job_file, "x", encoding="utf-8", newline="\n") as f:
        f.write(text)


def save_job_id(job_file, job_id):
    write_json(job_file, read_json(job_file) | {"job_id": job_id})


def record_sending(send, job_file):
    """Call send() and save the ID of the job it returns. If that is interrupted, say how to recover."""
    try:
        job_id = send().job_id()
        print(f"Job ID: {job_id}")
        save_job_id(job_file, job_id)
    except BaseException:  # Ctrl+C too
        print(f"\n{RECOVERY}\n")
        raise
    print(COMMIT_THE_JOB)


def confirm(check, name, what="the one real job"):
    """Check, ask, then check again: the prompt can stay open for hours, even past midnight."""
    print(check())
    if input(f"Type {name} to send {what}: ").strip() != name:
        raise SystemExit("Not sent.")
    check()


def submit(folder, job_file):
    """Send the one real job. Uses real QPU time."""
    refuse_in_tests()
    if already_sent(job_file):
        raise SystemExit(already_sent_message(job_file))
    prediction, circuits = load_prediction(folder)
    problems = publishing_problems(folder) + standing_problems(folder)
    if problems:
        raise SystemExit("Not sent:\n- " + "\n- ".join(problems))

    service = connect()
    backend = service.backend(prediction["backend"])

    def check():
        status, usage = backend.status(), service.usage()
        problems = run_problems(prediction, circuits, backend, status, usage, datetime.now())
        problems += plan_problems(service, backend)
        if problems:
            raise SystemExit("Not sent:\n- " + "\n- ".join(problems))
        return (
            f"Ready: {len(circuits)} circuits x {prediction['shots']} shots on {backend.name}.\n"
            f"{usage['usage_remaining_seconds']} s of free time left, and the job is capped at {MAX_EXECUTION_SECONDS} s.\n"
            f"Jobs already waiting there: {status.pending_jobs}. This one should run today, like its prediction."
        )

    confirm(check, backend.name)
    reserve(job_file, folder, prediction)
    print("Sending.")
    record_sending(lambda: make_sampler(backend, real=True).run(circuits, shots=prediction["shots"]), job_file)


def collect(job, job_file, prediction, circuits):
    """Save the counts of a finished job, once, then the run details. Returns None if there are no counts to save."""
    counts_file = job_file.parent / "counts.json"
    record = read_json(job_file)
    saved = read_json(counts_file) if counts_file.exists() else None
    if saved and "started" in saved:
        raise FileExistsError(f"{counts_file} exists, and saved counts are final")

    status = job.status()
    if status in ("ERROR", "CANCELLED"):
        write_json(job_file, record | {"status": status})
        job_file.rename(job_file.parent / f"job-{record['job_id']}-no-counts.json")
        print(f"Job {record['job_id']} ended as {status} without counts. One more may be sent, once README.md names this one.")
        print("Commit and push results/ and README.md first.")
        return None
    if status != "DONE":
        print(f"The job is {status}. Try again later.")
        return None

    if not saved:
        counts = read_counts(job.result(), circuits)
        saved = {"job_id": record["job_id"], "backend": record["backend"], "counts": counts}
        write_json(counts_file, saved)
    print("The counts are saved. If reading the run details fails now, fetch again to add them.")
    properties = job.properties()
    calibrated = properties.last_update_date if properties else None
    predicted_from = prediction["calibrations"][prediction["backend"]]["calibrated"]
    saved |= {
        "started": job.metrics().get("timestamps", {}).get("running"),
        "usage_seconds": job.usage() or None,  # IBM reports 0 until it has worked the usage out
        "calibrated": calibrated.isoformat() if calibrated else None,
        "calibration_changed": calibrated != datetime.fromisoformat(predicted_from) if calibrated else None,
    }
    write_json(counts_file, saved)
    print("Now commit and push results/.")
    return saved


def fetch(job_file):
    refuse_in_tests()
    record = read_json(job_file)
    if record["job_id"] is None:
        raise SystemExit(RECOVERY)
    prediction, circuits = load_prediction(job_file.parent.parent / "predictions" / record["prediction"])
    return collect(connect().job(record["job_id"]), job_file, prediction, circuits)
