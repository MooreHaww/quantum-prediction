"""Circuit diagrams and histograms for the two example items, 10 and 110."""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from circuits import grover, ideal_distribution

EXAMPLES = ("10", "110")
IDEAL, RESULT = "#257de0", "#f47230"
INK, SOFT_INK, GRID, BASELINE = "#191919", "#666666", "#e7e7e7", "#c2c2c2"


def draw_circuits(folder):
    for item in EXAMPLES:
        figure = grover(item).draw("mpl", fold=-1)
        figure.savefig(folder / f"circuit-{item}.png", dpi=150, bbox_inches="tight")
        plt.close(figure)


def draw_histogram(item, counts, label, source, path):
    theory = ideal_distribution(f"grover-{item}")
    shots = sum(counts.values())
    figure, axes = plt.subplots(figsize=(7, 3.8))
    width, gap = 0.36, 0.02
    for side, name, color, values in (
        (-1, "Ideal", IDEAL, [100 * p for p in theory.values()]),
        (1, label, RESULT, [100 * counts.get(i, 0) / shots for i in theory]),
    ):
        places = [x + side * (width + gap) / 2 for x in range(len(theory))]
        axes.bar(places, values, width, label=name, color=color)
        # label only the marked item, the one the chart is about
        marked = list(theory).index(item)
        axes.annotate(f"{values[marked]:.1f}%", (places[marked], values[marked]), xytext=(4 * side, 3),
                      textcoords="offset points", ha="right" if side < 0 else "left", color=INK, fontsize=9)
    axes.set_title(f"Grover searching for {item}: {source}", loc="left", color=INK, fontsize=11, pad=26)
    axes.set_xticks(range(len(theory)), theory)
    axes.set_xlabel("Measured item", color=SOFT_INK)
    axes.set_ylabel("Share of shots (%)", color=SOFT_INK)
    axes.set_ylim(0, 108)
    axes.set_yticks(range(0, 101, 25))
    axes.grid(axis="y", color=GRID, linewidth=0.8)
    axes.set_axisbelow(True)
    axes.tick_params(colors=SOFT_INK, length=0)
    axes.spines[["top", "right", "left"]].set_visible(False)
    axes.spines["bottom"].set_color(BASELINE)
    axes.legend(loc="lower left", bbox_to_anchor=(-0.01, 1.0), ncols=2, frameon=False, labelcolor=SOFT_INK)
    figure.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(figure)
    return axes
