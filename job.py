"""The single hardware job: what must be true first, sending it, and collecting the counts."""

import subprocess
import sys
from datetime import datetime

from qiskit_ibm_runtime import QiskitRuntimeService

from hardware import MAX_EXECUTION_SECONDS, circuit_problems, make_sampler, read_counts
from prediction import load_prediction, prediction_folders, read_json, to_json, write_json
from rules import score


def refuse_in_tests():
    if "pytest" in sys.modules:
        raise RuntimeError("this step reaches IBM, so it can never run from a test")


def connect():
    refuse_in_tests()
    # uses the account saved on this PC; only ever a free-plan instance if none was saved with it
    return QiskitRuntimeService(plans_preference=["open"])


def publishing_problems(folder):
    """The prediction and the pass rules must be committed and pushed before the job is sent."""

    def git(*args):
        return subprocess.run(["git", "-C", str(folder), *args], capture_output=True, text=True)

    problems = []
    if git("ls-files", "--error-unmatch", "prediction.json", "circuits.qpy").returncode != 0:
        problems.append(f"prediction.json or circuits.qpy in {folder.name} is not in git")
    if git("status", "--porcelain").stdout.strip():
        problems.append("the repo has uncommitted changes")
    on_a_remote = git("rev-parse", "--symbolic-full-name", "@{upstream}").stdout.startswith("refs/remotes/")
    unpushed = git("log", "--oneline", "@{upstream}..HEAD")
    if not on_a_remote or unpushed.returncode != 0 or unpushed.stdout.strip():
        problems.append("the latest commits are not pushed")
    if git("log", "--oneline", "--no-renames", "--diff-filter=MD", "--", "..").stdout.strip():
        problems.append("an earlier prediction was changed or deleted after it was committed")
    return problems


def standing_problems(folder):
    """Only the newest prediction is in force, and the README must list the ones it replaced."""
    *replaced, newest = prediction_folders(folder.parent)
    problems = []
    if folder.name != newest.name:
        problems.append(f"{folder.name} was replaced by {newest.name}")
    readme = (folder.parent.parent / "README.md").read_text(encoding="utf-8") if replaced else ""
    problems += [f"README.md does not list the earlier prediction {f.name}" for f in replaced if f.name not in readme]
    return problems


def run_problems(prediction, circuits, backend, status, seconds_left, now):
    problems = circuit_problems(circuits, backend)
    if prediction["backend"] != backend.name:
        problems.append(f"the prediction is for {prediction['backend']}, not {backend.name}")
    if not all(test["passed"] for test in score(prediction["counts"]).values()):
        problems.append("the noisy simulation missed the pass rules")
    if datetime.fromisoformat(prediction["created"]).astimezone().date() != now.astimezone().date():
        problems.append("the prediction was not made on the same day")
    if not status.operational or status.status_msg != "active":
        problems.append(f"{backend.name} is not running (status: {status.status_msg})")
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
    except Exception:  # refuse below, whatever went wrong
        pass
    return ["cannot confirm that the job would run on the free Open Plan"]


def already_sent(job_file):
    return job_file.exists() or (job_file.parent / "counts.json").exists()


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


def submit(folder, job_file):
    """Send the one real job. Uses real QPU time."""
    refuse_in_tests()
    if already_sent(job_file):
        raise SystemExit("results/ holds a job or its counts: one was sent, or was being sent. Not sending another.")
    prediction, circuits = load_prediction(folder)
    problems = publishing_problems(folder) + standing_problems(folder)
    if problems:
        raise SystemExit("Not sent:\n- " + "\n- ".join(problems))

    service = connect()
    backend = service.backend(prediction["backend"])
    seconds_left = service.usage().get("usage_remaining_seconds")
    problems = run_problems(prediction, circuits, backend, backend.status(), seconds_left, datetime.now())
    problems += plan_problems(service, backend)
    if problems:
        raise SystemExit("Not sent:\n- " + "\n- ".join(problems))

    print(f"Ready: {len(circuits)} circuits x {prediction['shots']} shots on {backend.name}.")
    print(f"{seconds_left} s of free time left, and the job is capped at {MAX_EXECUTION_SECONDS} s.")
    if input(f"Type {backend.name} to send the one real job: ").strip() != backend.name:
        raise SystemExit("Not sent.")

    reserve(job_file, folder, prediction)
    print("Sending. If this fails, look for the job on IBM's Workloads page before doing anything else.")
    job = make_sampler(backend, real=True).run(circuits, shots=prediction["shots"])
    print(f"Job ID: {job.job_id()}")
    save_job_id(job_file, job.job_id())


def collect(job, job_file, prediction, circuits):
    """Save the counts of a finished job, once. Returns None if there are no counts to save."""
    counts_file = job_file.parent / "counts.json"
    if counts_file.exists():
        raise FileExistsError(f"{counts_file} exists, and saved counts are final")

    record = read_json(job_file)
    status = job.status()
    if status in ("ERROR", "CANCELLED"):
        write_json(job_file, record | {"status": status})
        job_file.rename(job_file.parent / f"job-{record['job_id']}-no-counts.json")
        print(f"The job ended as {status} without counts. One more may be sent, and the README must mention this one.")
        return None
    if status != "DONE":
        print(f"The job is {status}. Try again later.")
        return None

    counts = read_counts(job.result(), circuits)
    properties = job.properties()
    calibrated = properties.last_update_date if properties else None
    predicted_from = prediction["calibrations"][prediction["backend"]]["calibrated"]
    saved = {
        "job_id": record["job_id"],
        "backend": record["backend"],
        "started": job.metrics().get("timestamps", {}).get("running"),
        "usage_seconds": job.usage() or None,  # IBM reports 0 until it has worked the usage out
        "calibrated": calibrated.isoformat() if calibrated else None,
        "calibration_changed": calibrated != datetime.fromisoformat(predicted_from) if calibrated else None,
        "counts": counts,
    }
    write_json(counts_file, saved)
    return saved


def fetch(job_file):
    refuse_in_tests()
    record = read_json(job_file)
    if record["job_id"] is None:
        raise SystemExit("results/job.json has no job ID: sending was interrupted. Check IBM's Workloads page.")
    prediction, circuits = load_prediction(job_file.parent.parent / "predictions" / record["prediction"])
    return collect(connect().job(record["job_id"]), job_file, prediction, circuits)
