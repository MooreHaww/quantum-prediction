"""How often would the 3-qubit range have held? This gives the numbers on the range in README.md.

    python range_check.py        takes about 4 minutes on 8 cores, and needs no login and no internet

At 53 moments in two weeks of Tuna-9's published numbers, it makes the range the way a prediction does. Then it simulates
what the machine would have given 1.5 hours later, for six guesses at what the lab does not publish. So this is simulation
against simulation, not real hardware. data/README.md says where the numbers come from.
"""

import csv
import os
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path
from statistics import median

from chip import row_circuits
from noise import CASES, HOURS, PANELS, best_row, newest, numbers, rows, simulated
from rules import score

DATA = Path(__file__).parent / "data"
WINDOW, LATER = timedelta(hours=HOURS), timedelta(hours=1.5)
SEEDS = [1, 2, 3, 4]  # a prediction averages over 16, which would take four times as long here

# what may be true: the gate error as a share of the pair's Bell-state error, and one of the two published phase times
SHARES = {"typical (35% of the Bell-state error)": 0.35, "twice as high": 0.7, "as high as the whole Bell-state error": 1.0}
TRUTHS = [(share, t2) for share in SHARES.values() for t2 in ("t2_ramsey", "t2_echo")]


def read_table(name):
    with open(DATA / name, encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def last_hours(table, end):
    """The 6 hours before a moment, in the form that noise.read_dashboard gives."""
    history = {name: {} for name in PANELS}
    lines = [line for line in table if end - WINDOW <= datetime.fromisoformat(line["time"]) <= end]
    for column in list(table[0])[1:]:
        name, label = column.split()
        history[name][label] = [float(line[column]) for line in lines if line[column]]
    return history


def moments(table):
    """Every 6 hours from the second day on, and the last moment that has numbers 1.5 hours later."""
    times = [datetime.fromisoformat(line["time"]) for line in table]
    picked, due = [], times[0] + timedelta(days=1)
    for t in times:
        if t >= due:
            picked.append(t)
            due = t + WINDOW
    return [*picked, times[-1] - LATER]


def check(moment):
    """The scores of the range and its best guess at one moment, and of every possible truth 1.5 hours later."""
    table, circuits = read_table("tuna-9.csv"), row_circuits()
    found, later = numbers(last_hours(table, moment), median), numbers(last_hours(table, moment + LATER), newest)
    if not rows(found):
        return None
    row = best_row(found, circuits, SEEDS[:1])

    def scores(published, cases):
        return {case: score(simulated(published, row, case, circuits, SEEDS)) for case in cases}

    return scores(found, CASES) | scores(later, TRUTHS)


def shares():
    """The gate error as a share of the Bell-state error on Tuna-17, where the lab publishes both."""
    return [float(line["cz_error"]) / float(line[period]) for line in read_table("tuna-17.csv") for period in list(line)[2:]]


def summary(results):
    """The numbers on the range, as README.md gives them."""
    fresh = [result for result in results if result]
    n = len(fresh)

    def average(result, case):
        return result[case]["grover-3"]["average"]

    def passed(case):
        return sum(all(test["passed"] for test in result[case].values()) for result in fresh)

    def inside(truth):
        return sum(average(r, "low") <= average(r, truth) <= average(r, "high") for r in fresh)

    def beats(truth):
        return sum(result[truth]["grover-3"]["passed"] for result in fresh)

    def counted(count, share):
        found = sorted(count(truth) for truth in TRUTHS if truth[0] == share)
        return f"{found[0]} to {found[1]} of {n}" if found[0] < found[1] else f"{found[0]} of {n}"

    low, guess, high = (100 * median(average(r, case) for r in fresh) for case in ("low", "best_guess", "high"))
    width = 100 * median(average(r, "high") - average(r, "low") for r in fresh)
    return "\n".join([
        f"{n} of {len(results)} moments had fresh numbers. The best guess passed every rule at {passed('best_guess')} of "
        f"them, and the low end at {passed('low')}.",
        f"The range typically ran from {low:.1f}% to {high:.1f}%, {width:.1f} points wide, with a best guess of {guess:.1f}%.",
        "",
        "| If the unpublished gate error is | Inside the range | Beats the classical limit |",
        "|---|---|---|",
        *(f"| {name} | {counted(inside, share)} | {counted(beats, share)} |" for name, share in SHARES.items()),
    ])


def main():
    os.environ["OMP_NUM_THREADS"] = "1"  # one core for each process, so that they don't slow each other down
    print(f"On Tuna-17, the gate error was typically {median(shares()):.0%} of the Bell-state error, "
          f"from {min(shares()):.0%} to {max(shares()):.0%}.")
    results, todo = [], moments(read_table("tuna-9.csv"))
    with ProcessPoolExecutor() as pool:
        for moment, result in zip(todo, pool.map(check, todo)):
            results.append(result)
            print(f"{moment:%d %b %H:%M} UTC is done, {len(results)} of {len(todo)}", flush=True)
    print(f"\n{summary(results)}")


if __name__ == "__main__":
    main()
