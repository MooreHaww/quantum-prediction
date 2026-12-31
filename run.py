"""Commands for the whole flow. See README.md for the order.

    python run.py rehearse             free, local: everything but IBM, on both saved snapshots
    python run.py figures              free, local: circuit diagrams and histograms
    python run.py predict              reads live calibrations, simulates here, saves the prediction
    python run.py submit <prediction>  sends the one real job, after you confirm
    python run.py fetch                saves the counts once the job is done
    python run.py report               prints the README text for the saved counts
"""

import argparse
import tempfile
from datetime import datetime
from pathlib import Path

from qiskit_ibm_runtime.fake_provider import FakeFez, FakeKingston

import job
from circuits import SEED, SHOTS
from figures import EXAMPLES, draw_circuits, draw_histogram
from hardware import make_sampler, read_counts, simulate, transpile_for
from prediction import (
    PREDICTION_SEEDS,
    calibration,
    choose_backend,
    load_prediction,
    make_prediction,
    new_prediction_problems,
    prediction_folders,
    read_json,
)
from private import run_masked
from report import headline, percent, prediction_list, shots_text, table
from rules import score

ROOT = Path(__file__).parent
MACHINES = ("ibm_kingston", "ibm_fez")


def rehearse(backend):
    """The real run's steps on a saved snapshot: check, predict, freeze, reload, run, read, judge."""
    with tempfile.TemporaryDirectory() as folder:
        folder = Path(folder) / "rehearsal"
        make_prediction(backend, folder, {backend.name: calibration(backend)}, "rehearsal", seeds=[SEED])
        prediction, circuits = load_prediction(folder)
    result = make_sampler(backend, seed=1).run(circuits, shots=prediction["shots"]).result()
    measured = score(read_counts(result, circuits))
    print(f"\nRehearsal on {backend.name} (simulated)\n\n{table(measured, prediction['score'], prediction['tolerance'])}")
    if not all(test["passed"] for test in measured.values()):
        raise SystemExit(f"The rehearsal on {backend.name} missed the pass rules.")
    return measured


def rehearse_all():
    for machine in (FakeKingston(), FakeFez()):
        rehearse(machine)


def predict(by_hand=None, why=None):
    today = datetime.now().date()
    problems = new_prediction_problems(ROOT, today, by_hand, why)
    if problems:
        raise SystemExit("No new prediction:\n- " + "\n- ".join(problems))
    rehearse_all()
    service = job.connect()
    backends = {name: service.backend(name) for name in MACHINES}
    calibrations = {name: calibration(backend) for name, backend in backends.items()}
    name, reason = choose_backend(calibrations)
    if by_hand and by_hand != name:
        name, reason = by_hand, f"chosen by hand. The calibration rule would pick {name}: {reason}"
    folder = ROOT / "predictions" / f"{today}-{name}"
    print(f"\nSimulating {name} {len(PREDICTION_SEEDS)} times. This takes a few minutes.")
    prediction = make_prediction(backends[name], folder, calibrations, reason, seeds=PREDICTION_SEEDS, why_new=why)
    print(f"\nPrediction for {name}: {reason}")
    predicted = prediction["score"]
    print(f"Bell sum {predicted['bell']['value']:.2f} (ideal 2.00)")
    for n in (2, 3):
        grover = predicted[f"grover-{n}"]
        print(f"{n} qubits: average {percent(grover['average'])} (ideal {percent(grover['ideal'])})")
    if len(prediction_folders(folder.parent)) > 1:
        print(f"\nPut this list in README.md:\n\n{prediction_list(folder.parent, folder.name)}")
    print(f"\nCommit and push it, then today: python run.py submit {folder.name}")


def figures():
    images, counts_file = ROOT / "images", ROOT / "results" / "counts.json"
    images.mkdir(exist_ok=True)
    draw_circuits(images)
    if counts_file.exists():
        saved = read_json(counts_file)
        counts, label, source = saved["counts"], "Measured", f"{saved['backend']}, {saved['started'][:10]}"
    else:
        backend = FakeKingston()
        circuits = [c for c in transpile_for(backend) if c.name in [f"grover-{i}" for i in EXAMPLES]]
        counts, label, source = simulate(backend, circuits, seed=1), "Simulated", "simulated noise, not hardware"
    for item in [item for item in EXAMPLES if f"grover-{item}" in counts]:
        draw_histogram(item, counts[f"grover-{item}"], label, source, images / f"histogram-{item}.png")


def report():
    saved = read_json(ROOT / "results" / "counts.json")
    record = read_json(ROOT / "results" / "job.json")
    prediction, _ = load_prediction(ROOT / "predictions" / record["prediction"])
    measured = score(saved["counts"])
    print(headline(measured, prediction["score"], saved))
    print(f"\n{table(measured, prediction['score'], prediction['tolerance'])}\n")
    if fewer := shots_text(prediction, saved["counts"]):
        print(f"{fewer}\n")
    if len(prediction_folders(ROOT / "predictions")) > 1:
        print(f"Every prediction made:\n\n{prediction_list(ROOT / 'predictions', record['prediction'])}\n")
    print(f"Job `{saved['job_id']}`, {SHOTS} shots per circuit, {saved['usage_seconds']} s of QPU time.")
    changed = {True: "changed", False: "did not change", None: "could not be compared"}[saved["calibration_changed"]]
    print(f"The machine's calibration {changed} between the prediction and the run.")


def main(arguments=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("rehearse", "figures", "fetch", "report"):
        commands.add_parser(name)
    predict_parser = commands.add_parser("predict")
    predict_parser.add_argument("--backend", choices=MACHINES, help="override the calibration rule")
    predict_parser.add_argument("--why", help="why a new prediction is needed, for the README, if one exists already")
    commands.add_parser("submit").add_argument("prediction", help="folder name inside predictions/")
    args = parser.parse_args(arguments)

    job_file = ROOT / "results" / "job.json"
    if args.command == "rehearse":
        rehearse_all()
    elif args.command == "figures":
        figures()
    elif args.command == "predict":
        predict(args.backend, args.why)
    elif args.command == "submit":
        job.submit(ROOT / "predictions" / args.prediction, job_file)
    elif args.command == "fetch":
        if job.fetch(job_file):
            report()
    elif args.command == "report":
        report()


if __name__ == "__main__":
    run_masked(main)
