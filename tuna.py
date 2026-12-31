"""The Tuna-9 run: the prediction, the rehearsal, sending, and fetching (docs/decisions.md, section 7).

    python tuna.py rehearse              every login step of the run, on the lab's own simulator       (login)
    python tuna.py predict               reads the public dashboard, simulates here, saves the prediction and circuits
    python tuna.py submit <prediction>   checks everything, asks once, and sends the three jobs        (login)
    python tuna.py fetch                 saves the state of every job, and its counts                  (login)
    python tuna.py report                prints the README text for the saved counts
"""

import argparse
import json
import msvcrt
import shutil
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from datetime import datetime, time, timedelta, timezone
from hashlib import sha256
from pathlib import Path
from statistics import median
from time import sleep

from chip import NAME, chip_problems, read_counts, read_record, row_circuits, steps, to_text
from circuits import SHOTS, all_circuits, ideal_distribution
from hardware import circuit_problems
from ideal import ideal_problems, sampled_ok
from job import confirm, publishing_problems, refuse_in_tests, standing_problems
from noise import CASES, HOURS, Machine, best_row, newest, numbers, read_dashboard, rows, simulated
from prediction import PREDICTION_SEEDS, new_prediction_problems, prediction_folders
from private import read_json, run_masked, write_json
from qi import LOG_IN, add_jobs, final_counts, free_to_send, never_went_out, pending
from report import (
    as_predicted,
    incomplete_text,
    jobs_table,
    looks_text,
    percent,
    prediction_list,
    shots_text,
    table,
    tuna_headline,
)
from rules import TOLERANCE, score

ROOT = Path(__file__).parent
LOCK = Path(tempfile.gettempdir()) / "quantum-prediction.lock"
SIMULATOR, REHEARSAL_ROW = "QX emulator", (4, 2, 5)
LOOK_COUNTS_FOR = timedelta(minutes=10)
CLOSED = timedelta(minutes=5)  # before midnight UTC, because sending everything takes a moment
REHEARSAL_SHOTS = 2048  # the most the lab's simulator takes
# what turns a circuit into a job and its answer into counts, and asks before sending. Any change needs a new rehearsal
SENDING_CODE = ["circuits.py", "chip.py", "tuna.py", "job.py", "qi.py", "private.py", "requirements-qi-lock.txt"]

LOG_OUT = r"""
Done for today? Then log out, also if you stopped, are waiting, or the run is not complete:
    .venv-qi\Scripts\qi logout"""

COMMIT_THE_JOBS = r"""
Now commit and push the results folder, so the job IDs are safe:
    git add results
    git commit -m "Record the Tuna-9 jobs"
    git push
Then: .venv\Scripts\python tuna.py fetch"""

RECOVERY = r"""
Sending was interrupted. Every job that can run is saved in results/jobs.json, and no circuit is sent twice.
1. Run `.venv\Scripts\python tuna.py fetch`. It asks what became of every job.
2. Commit and push results/.
3. Run the same submit command again. It goes on with the jobs that never went out.""".strip()


def utc_now():
    return datetime.now(timezone.utc)


def stamp(moment):
    return moment.astimezone(timezone.utc).isoformat(timespec="seconds")


def qi_tool(*args):
    """Run qi.py in its own environment. Everything but `read` uses the login, so it can never run from a test."""
    offline = args[0] == "read"
    if not offline:
        refuse_in_tests()
    python = ROOT / ".venv-qi" / "Scripts" / "python.exe"
    if not python.exists():
        raise SystemExit(".venv-qi is missing. README.md says how to make it.")
    sys.stdout.flush()  # so that our own lines and those of qi.py appear in the right order
    command = [str(python), str(ROOT / "qi.py"), *map(str, args)]
    result = subprocess.run(command, stdout=subprocess.PIPE if offline else None, text=True, encoding="utf-8")
    if result.returncode:
        raise SystemExit(f"Stopped: the step `{args[0]}` did not succeed.")
    return result.stdout


# The prediction


def new_problems(root, now, why):
    """A new prediction needs a new UTC day, and no job that is pending or has returned counts."""
    problems = new_prediction_problems(root, now.astimezone(timezone.utc).date(), None, why)
    plan = sent_before(root)
    if plan and final_counts(plan):
        problems.append("the jobs have returned counts, so the prediction they used is final")
    elif plan and pending(plan):
        problems.append("jobs are pending. Fetch them first")
    return problems


def missed(result):
    return [test for test, r in result.items() if not r["passed"]]


def write_texts(folder, circuits, row):
    for circuit in circuits:
        (folder / f"{circuit.name}.cq").write_text(to_text(circuit, row), encoding="utf-8", newline="\n")


def check_texts(folder, circuits, row):
    """The lab's own reader must see exactly what was simulated: the same gates, qubits, order and measurements."""
    seen = json.loads(qi_tool("read", folder))
    different = [c.name for c in circuits if seen.get(c.name) != steps(c, row)]
    if different:
        raise SystemExit(f"Stopped: the lab's reader sees something else in {', '.join(different)}")


def make_prediction(root, now, why, history):
    """Choose the qubits, simulate, check and save. Saves nothing if a check fails, and never replaces a prediction."""
    now = now.astimezone(timezone.utc)
    found, circuits = numbers(history, median), row_circuits()
    if not rows(found):
        raise SystemExit(f"No prediction: no three qubits in a row have fresh numbers from the last {HOURS} hours.")
    row = best_row(found, circuits, PREDICTION_SEEDS)
    problems = circuit_problems(circuits, Machine(found, row, "best_guess")) + ideal_problems(circuits)
    if problems:
        raise RuntimeError("the circuits failed their checks:\n" + "\n".join(problems))

    counts = {case: simulated(found, row, case, circuits, PREDICTION_SEEDS) for case in CASES}
    ends = {case: score(c) for case, c in counts.items()}
    best_guess = ends.pop("best_guess")
    if missed(best_guess):
        raise SystemExit(f"No prediction: the best guess misses the pass rules for {', '.join(missed(best_guess))}.")

    prediction = {
        "created": stamp(now),
        "backend": NAME,
        "qubits": row,
        "reason": f"the highest best guess for 3 qubits among {len(rows(found))} rows with fresh numbers",
        "why_new": why,
        "expected_direction": "hardware comes out worse than predicted",
        "tolerance": TOLERANCE | {"grover-3": [ends[end]["grover-3"]["average"] for end in ("low", "high")]},
        "low_end_misses": missed(ends["low"]),
        "shots": SHOTS,
        "seeds": PREDICTION_SEEDS,
        "circuits": [c.name for c in circuits],
        "score": best_guess,
        "ends": ends,
        "numbers": found,
        "counts": counts["best_guess"],
    }
    folder = root / "predictions" / f"{now:%Y-%m-%d}-{NAME}"
    with tempfile.TemporaryDirectory() as draft:
        draft = Path(draft)
        write_texts(draft, circuits, row)
        check_texts(draft, circuits, row)
        write_json(draft / "prediction.json", prediction)
        shutil.copytree(draft, folder)
    return folder


# The rehearsal, on the lab's own simulator


def rehearsal_problems(counts):
    """The pass mark: every shot is there and readable, and the counts pass the marks of our own ideal simulator."""
    problems = []
    for name in [c.name for c in all_circuits()]:
        found, theory = counts.get(name) or {}, ideal_distribution(name)
        complete = sum(found.values()) == REHEARSAL_SHOTS and set(found) <= set(theory)
        if not (complete and sampled_ok(name, found, theory, REHEARSAL_SHOTS)):
            problems.append(f"{name}: {found or 'no counts'} is not what theory says for {REHEARSAL_SHOTS} shots")
    return problems


def sending_code():
    """A checksum of the code that sends and fetches. Line endings don't count, because git may change them."""
    return sha256(b"\0".join((ROOT / name).read_bytes().replace(b"\r\n", b"\n") for name in SENDING_CODE)).hexdigest()


def record_rehearsal(root, now, counts):
    problems = rehearsal_problems(counts)
    record = {
        "finished": stamp(now),
        "passed": not problems,
        "problems": problems,
        "code": sending_code(),
        "counts": counts,
    }
    (root / "results").mkdir(exist_ok=True)
    write_json(root / "results" / "rehearsal.json", record)
    return problems


def rehearsal_missing(root):
    """Sending needs a rehearsal that passed with exactly the code that would send now."""
    file = root / "results" / "rehearsal.json"
    if not file.exists():
        return ["there was no rehearsal yet"]
    record = read_json(file)
    if not record["passed"]:
        return ["the last rehearsal did not pass"]
    if record["code"] != sending_code():
        return ["the sending code changed after the last rehearsal, so rehearse again"]
    return []


# Before sending


def prediction_commit(folder):
    """The pushed commit that added the prediction, or None."""
    found = git(folder, "log", "--diff-filter=A", "--format=%H", "@{upstream}", "--", "prediction.json").stdout.split()
    return found[-1] if found else None


def git(folder, *args):
    return subprocess.run(["git", "-C", str(folder), *args], capture_output=True, text=True, encoding="utf-8")


def pushed_problems(folder, files):
    """Everything that will be sent must be in the pushed commit with the prediction, exactly as it is here."""
    commit = prediction_commit(folder)
    if commit is None:
        return ["the prediction is in no pushed commit"]

    def is_the_same(file):
        pushed = git(folder, "show", f"{commit}:./{file}")
        return pushed.returncode == 0 and pushed.stdout == (folder / file).read_text(encoding="utf-8")

    return [f"{file} is not what was pushed with the prediction" for file in files if not is_the_same(file)]


def deadline(now):
    """The last moment to send on this UTC day."""
    tomorrow = now.astimezone(timezone.utc).date() + timedelta(days=1)
    return datetime.combine(tomorrow, time(), timezone.utc) - CLOSED


def guard_problems(root, folder, prediction, now):
    """What stands in the way of sending, as far as it can be checked without a login. An empty list means nothing."""
    problems = []
    if stamp(datetime.fromisoformat(prediction["created"]))[:10] != stamp(now)[:10]:
        problems.append("the prediction was not made today (UTC)")
    elif now >= deadline(now):
        problems.append("nothing is sent in the last 5 minutes before midnight UTC")
    problems += publishing_problems(folder, ["prediction.json"], may_change=["results/looks.json"])
    problems += pushed_problems(folder, ["prediction.json", *(f"{name}.cq" for name in prediction["circuits"])])
    problems += standing_problems(folder) + rehearsal_missing(root)
    if prediction["backend"] != NAME:
        problems.append(f"the prediction is for {prediction['backend']}, not {NAME}")
    problems += [f"the best guess misses the pass rule for {test}" for test in missed(score(prediction["counts"]))]
    return problems


def look(root, prediction_name, row, now):
    """The last look before sending: would the newest numbers still predict a pass? It is logged either way."""
    entry = {"time": stamp(now), "prediction": prediction_name, "go": False, "problems": []}
    try:
        record, found = read_record(NAME), numbers(read_dashboard(), newest)
    except Exception as error:  # whatever went wrong, we can't tell, so we wait
        entry["problems"].append(f"the public numbers of {NAME} can't be read ({type(error).__name__})")
    else:
        ours = {str(q) for q in row}
        entry["status"] = record["status"]
        entry["numbers"] = {
            name: {label: v for label, v in series.items() if set(label.split("-")) <= ours}
            for name, series in found.items()
        }
        entry["problems"] += chip_problems(record, row)
        if row in rows(found):
            entry["best_guess"] = score(simulated(found, row, "best_guess", row_circuits(), PREDICTION_SEEDS))
            entry["problems"] += [f"the newest best guess misses {test}" for test in missed(entry["best_guess"])]
        else:
            entry["problems"].append(f"qubits {row} have no complete numbers from the last {HOURS} hours")
        entry["go"] = not entry["problems"]
    file = root / "results" / "looks.json"
    file.parent.mkdir(exist_ok=True)
    write_json(file, [*(read_json(file) if file.exists() else []), entry])
    return entry


def sent_before(root):
    """The record of every job sent so far, or None."""
    file = root / "results" / "jobs.json"
    return read_json(file) if file.exists() else None


def last_check(root, folder, prediction, entry, names, now):
    """Runs before the question and again after the answer, because a question can stay open for hours."""
    problems = guard_problems(root, folder, prediction, now)
    if now - datetime.fromisoformat(entry["time"]) > LOOK_COUNTS_FOR:
        problems.append("the last look is more than 10 minutes old. Run submit again for a new one")
    stop_if("Not sent", problems)
    end = deadline(now)
    minutes = (end - now) // timedelta(minutes=1)
    return (
        f"\nReady to send to {NAME}, {prediction['shots']} shots each:\n  {', '.join(names)}\n"
        f"With the newest numbers, the best guess for 3 qubits is {percent(entry['best_guess']['grover-3']['average'])}.\n"
        f"Time left today: {minutes // 60} h {minutes % 60} min, until {end.astimezone():%H:%M} here ({end:%H:%M} UTC)."
    )


def stop_if(what, problems):
    if problems:
        raise SystemExit(f"{what}:\n- " + "\n- ".join(problems))


# The jobs


def plan_jobs(root, folder, backend, shots, names):
    """Write down which circuits go into which job, before anything is sent. Earlier jobs stay on record."""
    file = root / "results" / "jobs.json"
    file.parent.mkdir(exist_ok=True)
    plan = {"prediction": folder.name, "backend_type_id": backend, "shots": shots, "batches": []}
    earlier = sent_before(root)
    if earlier and earlier["prediction"] == folder.name:
        plan = earlier
    elif earlier:
        file.rename(file.with_name(f"jobs-{earlier['prediction']}.json"))
    write_json(file, add_jobs(plan, names, folder))
    return file


def names_to_send(plan, prediction_name, names):
    """The circuits that may go out now. plan is the record of everything sent before, or None."""
    if plan is None:
        return names
    if plan["prediction"] != prediction_name:
        if final_counts(plan) or pending(plan):
            raise SystemExit(f"Not sent: jobs of {plan['prediction']} are waiting or have returned counts")
        return names
    free = free_to_send(plan, names)
    if not free:
        raise SystemExit("Nothing to send: every circuit has counts, or a job that is not known to have failed")
    return free


def state_text(plan):
    last = {
        job["circuit"]: "never went out" if never_went_out(batch) else job["status"]
        for batch in plan["batches"] for job in batch["jobs"]
    }
    counts, again = final_counts(plan), free_to_send(plan, list(last))
    lines = [f"{len(counts)} of {len(last)} circuits have counts."]
    lines += [f"  {name}: {status}" for name, status in last.items() if name not in counts]
    if again:
        lines.append(f"May be sent today, with the same submit command: {', '.join(again)}")
    return "\n".join(lines)


def readable_counts(root, plan):
    """The counts of every circuit, read with the text that was sent. jobs.json keeps every answer as it came."""
    texts = root / "predictions" / plan["prediction"]
    return {name: read_counts((texts / f"{name}.cq").read_text(encoding="utf-8"), counts)
            for name, counts in final_counts(plan).items()}


def save_counts(root):
    """The counts in the form that report and figures read. Nothing is saved while there are none."""
    plan = read_json(root / "results" / "jobs.json")
    started = [b["started"] or b["sent"] for b in plan["batches"] if any(j["counts"] for j in b["jobs"])]
    if started:
        saved = {"backend": NAME, "started": min(started), "counts": readable_counts(root, plan)}
        write_json(root / "results" / "counts.json", saved)


def report(root):
    """The README text for the saved counts."""
    results = root / "results"
    if not (results / "counts.json").exists():
        raise SystemExit("There are no counts yet.")
    plan, run = read_json(results / "jobs.json"), read_json(results / "counts.json")
    folder = root / "predictions" / plan["prediction"]
    prediction, measured = read_json(folder / "prediction.json"), score(run["counts"])
    earlier = [read_json(file) for file in sorted(results.glob("jobs-*.json"))]
    low = ", ".join(f"`{test}`" for test in prediction["low_end_misses"])
    return "\n\n".join(filter(None, [
        tuna_headline(measured, prediction, prediction_commit(folder), run),
        table(measured, prediction["score"], prediction["tolerance"]),
        shots_text(prediction, run["counts"]),
        incomplete_text(measured, plan),
        low and f"The prediction said before the run that its low end misses the pass rule for {low}.",
        looks_text(read_json(results / "looks.json")),
        jobs_table([*earlier, plan]),
        prediction_list(folder.parent, folder.name),
    ]))


# The commands


def rehearse(root):
    """Every step of the real run that needs the login, with the lab's simulator in place of Tuna-9."""
    refuse_in_tests()
    simulator, circuits = read_record(SIMULATOR), row_circuits()
    if simulator["is_hardware"]:
        raise SystemExit(f"Stopped: {SIMULATOR} is listed as a real machine")
    with tempfile.TemporaryDirectory() as place:
        place = Path(place)
        folder = place / "predictions" / "rehearsal"
        folder.mkdir(parents=True)
        write_texts(folder, circuits, REHEARSAL_ROW)
        check_texts(folder, circuits, REHEARSAL_ROW)
        chip = read_record(NAME)
        stop_if("Stopped", chip_problems(chip | {"status": "idle"}, REHEARSAL_ROW))  # its state does not matter today
        print(f"The server check for {NAME}. Nothing runs on it.")
        qi_tool("compile", folder, chip["id"])
        names = [c.name for c in circuits]
        file = plan_jobs(place, folder, simulator["id"], REHEARSAL_SHOTS, names)
        qi_tool("send", file, folder)
        print("Waiting for the simulator, for at most 10 minutes.")
        for _ in range(60):
            plan = settle(place)
            if len(final_counts(plan)) + len(free_to_send(plan, names)) == len(names):
                break
            sleep(10)
        counts = readable_counts(place, plan)
    problems = record_rehearsal(root, utc_now(), counts)
    stop_if("The rehearsal did not pass. The counts are in results/rehearsal.json", problems)
    print("The rehearsal passed. Commit and push results/rehearsal.json.")


def predict(root, why):
    """No login: the dashboard is public, and everything else happens on this PC."""
    now = utc_now()
    stop_if("No new prediction", new_problems(root, now, why))
    print("Simulating every three qubits in a row. This takes a few minutes.")
    folder = make_prediction(root, now, why, read_dashboard())
    saved = read_json(folder / "prediction.json")
    guess, tolerance = saved["score"], saved["tolerance"]
    print(f"\nPrediction for {NAME}, qubits {'-'.join(map(str, saved['qubits']))}:")
    print(f"  3 qubits: {as_predicted(guess['grover-3']['average'], tolerance['grover-3'], percent)} (ideal 94.5%)")
    print(f"  2 qubits: {percent(guess['grover-2']['average'])} (ideal 100.0%)")
    print(f"  Bell sum: {guess['bell']['value']:.2f} (ideal 2.00)")
    if saved["low_end_misses"]:
        print(f"At the low end of the range, this would miss the pass rule for {', '.join(saved['low_end_misses'])}.")
    if len(prediction_folders(folder.parent)) > 1:
        print(f"\nPut this list in README.md:\n\n{prediction_list(folder.parent, folder.name)}")
    texts = f"predictions/{folder.name}"
    print("\nPut this under the diagrams in README.md:\n")
    print(f"The [exact text of all 14 circuits]({texts}), as it is sent to {NAME}, is committed with the prediction. "
          f"For the two examples: [`10`]({texts}/grover-10.cq) and [`110`]({texts}/grover-110.cq).")
    print(f"\nCommit it, with everything in one commit, and push it:\n    git add {texts}")
    print(f"\nThen send it before {deadline(now).astimezone():%H:%M} here. {LOG_IN}")
    print(rf"After that: .venv\Scripts\python tuna.py submit {folder.name}")


def settle(root):
    """Ask what became of every job, and save the counts that are there."""
    file = root / "results" / "jobs.json"
    qi_tool("fetch", file)
    save_counts(root)
    return read_json(file)


def submit(root, name):
    """Send the run after one confirmation. Nothing runs on a machine before that question. Uses the login."""
    refuse_in_tests()
    folder, file = root / "predictions" / name, root / "results" / "jobs.json"
    prediction = read_json(folder / "prediction.json")
    stop_if("Not sent", guard_problems(root, folder, prediction, utc_now()))
    row = tuple(prediction["qubits"])
    check_texts(folder, row_circuits(), row)

    before = sent_before(root)
    if before and settle(root) != before:
        raise SystemExit("Not sent: the state of the earlier jobs changed. Commit and push results/, then submit again.")
    names = names_to_send(before, name, prediction["circuits"])

    backend = read_record(NAME)["id"]
    print(f"The server check for {NAME}. Nothing runs yet.")
    qi_tool("compile", folder, backend)
    entry = look(root, name, row, utc_now())
    stop_if("Not sent. Wait, and run submit again later. This look is saved in results/looks.json", entry["problems"])
    confirm(lambda: last_check(root, folder, prediction, entry, names, utc_now()), NAME, "the run")
    plan_jobs(root, folder, backend, prediction["shots"], names)
    try:
        qi_tool("send", file, folder)
    except BaseException:  # Ctrl+C too
        print(f"\n{RECOVERY}\n")
        raise
    print(COMMIT_THE_JOBS)


def fetch(root):
    """Bring the record of every job up to date, and save the counts that are there. Uses the login."""
    refuse_in_tests()
    if not (root / "results" / "jobs.json").exists():
        raise SystemExit("Nothing was sent yet.")
    print(state_text(settle(root)))
    print(r"Now commit and push results/. For the README text: .venv\Scripts\python tuna.py report")


@contextmanager
def one_window():
    """One command with the login at a time. Two could overwrite each other's job IDs, and then send circuits twice.

    Windows lets go of the file by itself when the command ends, also after a crash.
    """
    with open(LOCK, "a") as file:
        try:
            msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            raise SystemExit("Not started: another window is still busy with rehearse, submit or fetch.") from None
        yield


def main(arguments=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("rehearse", "fetch", "report"):
        commands.add_parser(name)
    commands.add_parser("predict").add_argument("--why", help="why a new prediction is needed, if one exists already")
    commands.add_parser("submit").add_argument("prediction", help="folder name inside predictions/")
    args = parser.parse_args(arguments)
    if args.command == "predict":
        return predict(ROOT, args.why)
    if args.command == "report":
        return print(report(ROOT))
    with one_window():
        try:
            if args.command == "submit":
                submit(ROOT, args.prediction)
            else:
                {"rehearse": rehearse, "fetch": fetch}[args.command](ROOT)
        finally:
            print(LOG_OUT)


if __name__ == "__main__":
    run_masked(main)
