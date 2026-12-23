"""Choosing the machine, and saving the prediction with its frozen circuits."""

import json
from datetime import datetime
from statistics import median

from qiskit import qpy

from circuits import SHOTS
from hardware import circuit_problems, simulate, transpile_for
from ideal import ideal_problems
from private import holds_secret
from rules import TOLERANCE, score

PREDICTION_SEEDS = [*range(12), 13, 14, 15, 42]  # fixed before any prediction (docs/decisions.md, section 4)


def calibration(backend):
    def median_error(gate):
        return median(p.error for p in backend.target[gate].values() if p and p.error is not None)

    return {
        "two_qubit_error": median_error("cz"),
        "readout_error": median_error("measure"),
        "calibrated": backend.properties().last_update_date.isoformat(),
    }


def choose_backend(calibrations):
    """Lowest median two-qubit error wins. Readout error only breaks an exact tie."""
    best = min(calibrations, key=lambda b: (calibrations[b]["two_qubit_error"], calibrations[b]["readout_error"]))
    best_readout = min(calibrations, key=lambda b: calibrations[b]["readout_error"])
    if calibrations[best]["readout_error"] == calibrations[best_readout]["readout_error"]:
        return best, "best on both median two-qubit error and median readout error"
    return best, f"the numbers disagree ({best_readout} has the better readout error), so two-qubit error decides"


def prediction_folders(predictions):
    """Every prediction ever made, oldest first."""
    folders = [f.parent for f in predictions.glob("*/prediction.json")]
    return sorted(folders, key=lambda f: datetime.fromisoformat(read_json(f / "prediction.json")["created"]))


def new_prediction_problems(root, today, by_hand, why):
    """A new prediction needs a new day, or another machine, and no job that is pending or has counts."""
    problems = []
    if (root / "results" / "counts.json").exists():
        problems.append("a job has returned counts, so the prediction it used is final")
    elif (root / "results" / "job.json").exists():
        problems.append("a job is pending. Fetch it first")
    earlier = [f.name for f in prediction_folders(root / "predictions")]
    from_today = [name for name in earlier if name.startswith(f"{today}-")]
    if from_today and (not by_hand or f"{today}-{by_hand}" in from_today):
        problems.append(f"{', '.join(from_today)} was made today and is still valid")
    if earlier and not (why and why.strip()):
        problems.append('earlier predictions exist, so say why a new one is needed: --why "..."')
    if why and holds_secret(why):
        problems.append("the reason holds something that looks like a token or CRN")
    return problems


def average_counts(runs):
    """Averaged, not added up, so the pass rule still sees 4,096 shots per circuit."""
    return {
        name: {item: sum(run[name].get(item, 0) for run in runs) / len(runs)
               for item in dict.fromkeys(i for run in runs for i in run[name])}
        for name in runs[0]
    }


def make_prediction(backend, folder, calibrations, reason, seeds, why_new=None):
    """Check, simulate and save. Saves nothing if a check fails, and never replaces a prediction."""
    if folder.exists():
        raise FileExistsError(f"{folder} already holds a prediction, and predictions are never replaced")

    circuits = transpile_for(backend)
    problems = circuit_problems(circuits, backend) + ideal_problems(circuits)
    if problems:
        raise RuntimeError("the transpiled circuits failed their checks:\n" + "\n".join(problems))

    counts = average_counts([simulate(backend, circuits, seed) for seed in seeds])
    result = score(counts)
    failed = [test for test, r in result.items() if not r["passed"]]
    if failed:
        raise RuntimeError(f"the noisy simulation missed the pass rules for: {', '.join(failed)}")

    folder.mkdir(parents=True)
    with open(folder / "circuits.qpy", "wb") as f:
        qpy.dump(circuits, f)
    prediction = {
        "created": datetime.now().astimezone().isoformat(timespec="seconds"),
        "backend": backend.name,
        "calibrations": calibrations,
        "reason": reason,
        "why_new": why_new,
        "expected_direction": "hardware comes out worse than predicted",
        "tolerance": TOLERANCE,
        "shots": SHOTS,
        "seeds": seeds,
        "circuits": [c.name for c in circuits],
        "score": result,
        "counts": counts,
    }
    write_json(folder / "prediction.json", prediction)
    return prediction


def load_prediction(folder):
    prediction = read_json(folder / "prediction.json")
    with open(folder / "circuits.qpy", "rb") as f:
        circuits = qpy.load(f)
    if [c.name for c in circuits] != prediction["circuits"]:
        raise RuntimeError(f"the circuits in {folder} are not the ones the prediction lists")
    return prediction, circuits


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def to_json(data):
    text = json.dumps(data, indent=2) + "\n"
    if holds_secret(text):
        raise ValueError("not saved: the data holds something that looks like a token or CRN")
    return text


def write_json(path, data):
    path.write_text(to_json(data), encoding="utf-8", newline="\n")
