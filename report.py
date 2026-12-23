"""The README text for a result. The ideal value always stands next to the measured one."""

from circuits import ideal_success
from prediction import prediction_folders, read_json
from rules import hits


def percent(x):
    return f"{100 * x:.1f}%"


def headline(measured, predicted, run):
    grover = measured["grover-3"]
    worst = f"the worst item, `{grover['worst_item']}`, was found {percent(grover['worst'])} of the time"
    if grover["passed"]:
        verdict = f"**Passed**: {worst}, above the best classical {percent(grover['limit'])} by more than 3 standard errors."
    else:
        verdict = f"**Missed**: {worst}, not above the best classical {percent(grover['limit'])} by 3 standard errors."
    return (
        f"> On a real IBM quantum computer, 3-qubit Grover found the marked item **{percent(grover['average'])}** "
        f"of the time, averaged over all 8 items (ideal {percent(grover['ideal'])}, "
        f"best classical {percent(grover['limit'])}, predicted {percent(predicted['grover-3']['average'])}).\n"
        f">\n> {verdict}\n\n"
        f"One run on `{run['backend']}` on {run['started'][:10]}. \"Best classical\" means two oracle calls plus a "
        "final guess. This is not a practical speedup: we build the answer into the oracle ourselves."
    )


def table(measured, predicted, tolerance):
    judged = hits(predicted, measured, tolerance)
    rows = ["| Test | Ideal | Measured | Limit to beat | Result | Predicted | Prediction |", "|---|---|---|---|---|---|---|"]

    def row(name, ideal, value, limit, result, guess, prediction):
        rows.append(f"| {name} | {ideal} | {value} | {limit} | {result} | {guess} | {prediction} |")

    def outcome(test):
        return "**passed**" if measured[test]["passed"] else "**missed**"

    def hit(test, difference):
        return f"{'hit' if judged[test]['hit'] else 'miss'} ({difference})"

    bell = measured["bell"]
    row("Bell, sum of the two correlation scores", "2.00", f"{bell['value']:.2f}", "1.00", outcome("bell"),
        f"{predicted['bell']['value']:.2f}", hit("bell", f"{judged['bell']['difference']:+.2f}"))
    for n in (2, 3):
        test = f"grover-{n}"
        m, p = measured[test], predicted[test]
        points = f"{100 * judged[test]['difference']:+.1f} points"
        row(f"Grover, {n} qubits, average", percent(m["ideal"]), percent(m["average"]), "-", "-",
            percent(p["average"]), hit(test, points))
        row(f"Grover, {n} qubits, worst item (`{m['worst_item']}`)", percent(m["ideal"]), percent(m["worst"]),
            percent(m["limit"]), outcome(test), percent(p["worst"]), "not scored")
    return "\n".join(rows)


def prediction_list(predictions, in_force):
    rows = [
        "| Prediction | 3-qubit average, ideal | 3-qubit average, predicted | Why it was made | Scored |",
        "|---|---|---|---|---|",
    ]
    for folder in prediction_folders(predictions):
        saved = read_json(folder / "prediction.json")
        average = percent(saved["score"]["grover-3"]["average"])
        scored = "Yes, in force" if folder.name == in_force else "No, replaced"
        why = saved["why_new"] or "First prediction"
        rows.append(f"| `{folder.name}` | {percent(ideal_success(3))} | {average} | {why} | {scored} |")
    return "\n".join(rows)
