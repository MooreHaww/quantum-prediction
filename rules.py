"""Pass rules and prediction scoring (docs/decisions.md, sections 3 and 4). Raw counts only."""

from math import sqrt

from circuits import ITEMS, classical_limit, ideal_success

TOLERANCE = {"bell": 0.10, "grover-2": 0.05, "grover-3": 0.05}
FLOAT_SLACK = 1e-9  # keeps 0.95 - 0.90 from counting as more than 0.05


def score(counts):
    """Turn {circuit name: counts} into a result and a pass or miss for each test."""
    correlations, variances = [], []
    for name in ("bell-zz", "bell-xx"):
        shots = sum(counts[name].values())
        c = 2 * (counts[name].get("00", 0) + counts[name].get("11", 0)) / shots - 1
        correlations.append(c)
        variances.append((1 - c**2) / shots)
    value, stderr = sum(correlations), sqrt(sum(variances))
    result = {
        "bell": {"value": value, "stderr": stderr, "limit": 1, "ideal": 2, "passed": value - 3 * stderr > 1}
    }

    for n, items in ITEMS.items():
        success, shots = {}, {}
        for item in items:
            c = counts[f"grover-{item}"]
            shots[item] = sum(c.values())
            success[item] = c.get(item, 0) / shots[item]
        worst_item = min(success, key=success.get)
        worst = success[worst_item]
        stderr = sqrt(worst * (1 - worst) / shots[worst_item])
        limit = classical_limit(n)
        result[f"grover-{n}"] = {
            "average": sum(success.values()) / len(success),
            "worst": worst,
            "worst_item": worst_item,
            "stderr": stderr,
            "limit": limit,
            "ideal": ideal_success(n),
            "passed": worst - 3 * stderr > limit,
        }
    return result


def hits(predicted, measured, tolerance):
    """Compare two scores, with the tolerances saved in the prediction. Worst items are not judged."""
    judged = {}
    for test, allowed in tolerance.items():
        key = "value" if test == "bell" else "average"
        difference = measured[test][key] - predicted[test][key]
        judged[test] = {
            "predicted": predicted[test][key],
            "measured": measured[test][key],
            "difference": difference,
            "hit": abs(difference) <= allowed + FLOAT_SLACK,
        }
    return judged
