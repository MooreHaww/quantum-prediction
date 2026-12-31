"""Pass rules and prediction scoring (docs/decisions.md, sections 3 and 4). Raw counts only."""

from math import sqrt

from circuits import ITEMS, classical_limit, ideal_success

TOLERANCE = {"bell": 0.10, "grover-2": 0.05, "grover-3": 0.05}
MIN_SHOTS = 1000  # with only a few shots, the standard error says little: it is 0 for one hit in one shot
FLOAT_SLACK = 1e-9  # keeps 0.95 - 0.90 from counting as more than 0.05


def score(counts):
    """Turn {circuit name: counts} into a result and a pass or miss for each test.

    A test with a circuit that has no counts gets no verdict. Every shot counts, so an unreadable one is a wrong one.
    A test with a circuit that has fewer than MIN_SHOTS can't pass.
    """

    def without_counts(names):
        return [name for name in names if not sum(counts.get(name, {}).values())]

    def too_few_shots(names):
        return {name: shots for name in names if (shots := sum(counts[name].values())) < MIN_SHOTS}

    result, names = {}, ["bell-zz", "bell-xx"]
    if missing := without_counts(names):
        result["bell"] = {"missing": missing, "passed": None}
    else:
        correlations, variances = [], []
        for name in names:
            shots = sum(counts[name].values())
            c = 2 * (counts[name].get("00", 0) + counts[name].get("11", 0)) / shots - 1
            correlations.append(c)
            variances.append((1 - c**2) / shots)
        value, stderr, too_few = sum(correlations), sqrt(sum(variances)), too_few_shots(names)
        result["bell"] = {
            "value": value,
            "stderr": stderr,
            "limit": 1,
            "ideal": 2,
            "too_few_shots": too_few,
            "passed": value - 3 * stderr > 1 and not too_few,
        }

    for n, items in ITEMS.items():
        names = [f"grover-{item}" for item in items]
        if missing := without_counts(names):
            result[f"grover-{n}"] = {"missing": missing, "passed": None}
            continue
        success, stderr = {}, {}
        for item in items:
            c = counts[f"grover-{item}"]
            shots = sum(c.values())
            success[item] = c.get(item, 0) / shots
            stderr[item] = sqrt(success[item] * (1 - success[item]) / shots)
        left = {item: success[item] - 3 * stderr[item] for item in items}
        worst_item = min(left, key=left.get)  # every item must beat the limit, so the one with the least left decides
        limit, too_few = classical_limit(n), too_few_shots(names)
        result[f"grover-{n}"] = {
            "average": sum(success.values()) / len(success),
            "worst": success[worst_item],
            "worst_item": worst_item,
            "stderr": stderr[worst_item],
            "limit": limit,
            "ideal": ideal_success(n),
            "too_few_shots": too_few,
            "passed": left[worst_item] > limit and not too_few,
        }
    return result


def hits(predicted, measured, tolerance):
    """Compare two scores, with the tolerances saved in the prediction. Worst items are not judged.

    A tolerance is a number, for that far on either side, or a [low, high] range to land inside.
    """
    judged = {}
    for test, allowed in tolerance.items():
        if "missing" in measured[test]:
            judged[test] = {"hit": None}
            continue
        key = "value" if test == "bell" else "average"
        value = measured[test][key]
        difference = value - predicted[test][key]
        in_range = isinstance(allowed, list) and allowed[0] <= value <= allowed[1]
        judged[test] = {
            "predicted": predicted[test][key],
            "measured": value,
            "difference": difference,
            "hit": in_range if isinstance(allowed, list) else abs(difference) <= allowed + FLOAT_SLACK,
        }
    return judged
