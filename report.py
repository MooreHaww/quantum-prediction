"""The README text for a result. The ideal value always stands next to the measured one."""

from circuits import ideal_success
from prediction import prediction_folders, read_json
from qi import never_went_out
from rules import MIN_SHOTS, hits

BEST_CLASSICAL = (
    "\"Best classical\" means two oracle calls plus a final guess. "
    "This is not a practical speedup: we build the answer into the oracle ourselves."
)


def percent(x):
    return f"{100 * x:.1f}%"


def with_shots(circuits):
    return ", ".join(f"`{name}` ({shots:,})" for name, shots in circuits.items())


def what_decides(grover):
    """The pass rule in the same words as docs/decisions.md and the README, with the numbers that decide."""
    text = (
        f"What decides it: every one of the 8 items needs at least {MIN_SHOTS:,} shots and, minus 3 of its own standard "
        f"errors, must be above {percent(grover['limit'])}. By that measure, the worst item is `{grover['worst_item']}`: found "
        f"{percent(grover['worst'])} of the time, which leaves {percent(grover['worst'] - 3 * grover['stderr'])}."
    )
    too_few = with_shots(grover["too_few_shots"])
    return f"{text} Too few shots: {too_few}." if too_few else text


def headline(measured, predicted, run):
    grover = measured["grover-3"]
    return (
        f"> On a real IBM quantum computer, 3-qubit Grover found the marked item **{percent(grover['average'])}** "
        f"of the time, averaged over all 8 items (ideal {percent(grover['ideal'])}, "
        f"best classical {percent(grover['limit'])}, predicted {percent(predicted['grover-3']['average'])}).\n"
        f">\n> **{'Passed' if grover['passed'] else 'Missed'}**. {what_decides(grover)}\n\n"
        f"One run on `{run['backend']}` on {run['started'][:10]}. {BEST_CLASSICAL}"
    )


def tuna_headline(measured, prediction, commit, run):
    """The sentence agreed in docs/decisions.md, section 7. It never moves to another number."""
    grover, guess = measured["grover-3"], prediction["score"]["grover-3"]
    low, high = (percent(end) for end in prediction["tolerance"]["grover-3"])
    start = "> On Tuna-9, a real 9-qubit quantum computer built by QuTech in Delft, "
    compared = (
        f"(ideal {percent(guess['ideal'])}, best classical {percent(guess['limit'])}, "
        f"[predicted before the run](../../commit/{commit}): {low} to {high})."
    )
    a, b, c = prediction["qubits"]
    small = f"<sub>Run on {run['started'][:10]} on qubits {a}, {b} and {c}, through Quantum Inspire. {BEST_CLASSICAL}</sub>"
    if "missing" in grover:
        names = ", ".join(f"`{name}`" for name in grover["missing"])
        return f"{start}the 3-qubit Grover test is **incomplete**: {names} returned no counts {compared}\n\n{small}"

    judged = hits(prediction["score"], measured, prediction["tolerance"])["grover-3"]
    side = "above" if judged["difference"] >= 0 else "below"
    return (
        f"{start}3-qubit Grover found the marked item **{percent(grover['average'])}** of the time, "
        f"averaged over all 8 items {compared}\n>\n"
        f"> **Beats the classical limit:** {'yes' if grover['passed'] else 'no'}. {what_decides(grover)}\n>\n"
        f"> **Inside the predicted range:** {'yes' if judged['hit'] else 'no'}, "
        f"{100 * abs(judged['difference']):.1f} points {side} the best guess of {percent(guess['average'])}.\n\n{small}"
    )


def as_predicted(value, allowed, form):
    """A prediction is one number, or a range with a best guess."""
    return f"{form(allowed[0])} to {form(allowed[1])}, best guess {form(value)}" if isinstance(allowed, list) else form(value)


def table(measured, predicted, tolerance):
    judged = hits(predicted, measured, tolerance)
    rows = ["| Test | Ideal | Measured | Limit to beat | Result | Predicted | Prediction |", "|---|---|---|---|---|---|---|"]

    def row(name, ideal, value, limit, result, guess, prediction):
        rows.append(f"| {name} | {ideal} | {value} | {limit} | {result} | {guess} | {prediction} |")

    def found(test, key, form):
        return form(measured[test][key]) if key in measured[test] else "incomplete"

    def outcome(test):
        return {True: "**passed**", False: "**missed**", None: "no verdict"}[measured[test]["passed"]]

    def hit(test, form):
        verdict = judged[test]["hit"]
        return "no verdict" if verdict is None else f"{'hit' if verdict else 'miss'} ({form(judged[test]['difference'])})"

    def points(x):
        return f"{100 * x:+.1f} points"

    row("Bell, sum of the two correlation scores", "2.00", found("bell", "value", "{:.2f}".format), "1.00", outcome("bell"),
        f"{predicted['bell']['value']:.2f}", hit("bell", "{:+.2f}".format))
    for n in (2, 3):
        test = f"grover-{n}"
        p, item = predicted[test], measured[test].get("worst_item")
        worst = f" (`{item}`)" if item else ""
        row(f"Grover, {n} qubits, average", percent(p["ideal"]), found(test, "average", percent), "-", "-",
            as_predicted(p["average"], tolerance[test], percent), hit(test, points))
        row(f"Grover, {n} qubits, worst item{worst}", percent(p["ideal"]), found(test, "worst", percent),
            percent(p["limit"]), outcome(test), percent(p["worst"]), "not scored")
    return "\n".join(rows)


def shots_text(prediction, counts):
    """Every circuit that returned fewer shots than were asked for, with its number. Empty if there is none."""
    returned = {name: sum(counts.get(name, {}).values()) for name in prediction["circuits"]}
    fewer = {name: shots for name, shots in returned.items() if shots < prediction["shots"]}
    if not fewer:
        return ""
    text = f"**Fewer than {prediction['shots']:,} shots:** {with_shots(fewer)}."
    if any(0 < shots < MIN_SHOTS for shots in fewer.values()):
        text += (
            f" With fewer than {MIN_SHOTS:,} in one of its circuits, a test can't pass "
            "([the rule](docs/decisions.md#noisy-simulation-and-hardware-must-beat-the-limit))."
        )
    return text


def incomplete_text(measured, plan):
    """Why a test has no verdict, if a job of it was completed but gave no counts. Empty if there is no such test."""
    completed = {job["circuit"] for batch in plan["batches"] for job in batch["jobs"] if job["status"] == "completed"}
    reasons = []
    for test, name in {"bell": "Bell", "grover-2": "2-qubit Grover", "grover-3": "3-qubit Grover"}.items():
        lost = [f"`{circuit}`" for circuit in measured[test].get("missing", []) if circuit in completed]
        if lost:
            reasons.append(
                f"**Why the {name} test is incomplete:** Quantum Inspire reports {', '.join(lost)} as completed, but gave no "
                "counts. A completed circuit is not sent again, because that could look like a second try "
                "([the rule](docs/decisions.md#three-jobs-count-as-one-run))."
            )
    return "\n\n".join(reasons)


def looks_text(looks):
    def times(n):
        return f"{n} time{'' if n == 1 else 's'}"

    waited = sum(not look["go"] for look in looks)
    return (
        f"Right before sending, the newest numbers were checked {times(len(looks))}, and we waited {times(waited)}. "
        "Every check is in [results/looks.json](results/looks.json)."
    )


def jobs_table(plans):
    """Every job that was sent. A job is extra if one of its circuits had been sent before."""
    rows, seen = ["| Job | Sent (UTC) | Circuits | Returned counts |", "|---|---|---|---|"], set()
    for batch in [batch for plan in plans for batch in plan["batches"] if not never_went_out(batch)]:
        names = [job["circuit"] for job in batch["jobs"]]
        others = [job["status"] or "unknown" for job in batch["jobs"] if not job["counts"]]
        returned = f"{len(names) - len(others)} of {len(names)}" + (f" ({', '.join(sorted(set(others)))})" if others else "")
        rows.append(f"| {batch['id']}{' (extra)' if seen & set(names) else ''} | {batch['sent'][:16].replace('T', ' ')} "
                    f"| {', '.join(f'`{name}`' for name in names)} | {returned} |")
        seen |= set(names)
    return "\n".join(rows)


def prediction_list(predictions, in_force):
    rows = [
        "| Prediction | 3-qubit average, ideal | 3-qubit average, predicted | Why it was made | Scored |",
        "|---|---|---|---|---|",
    ]
    for folder in prediction_folders(predictions):
        saved = read_json(folder / "prediction.json")
        average = as_predicted(saved["score"]["grover-3"]["average"], saved["tolerance"]["grover-3"], percent)
        scored = "Yes, in force" if folder.name == in_force else "No, replaced"
        why = saved["why_new"] or "First prediction"
        rows.append(f"| `{folder.name}` | {percent(ideal_success(3))} | {average} | {why} | {scored} |")
    return "\n".join(rows)
