"""Diagnostic panels for raw RUL, with consistent axes within each split."""

import numpy as np
from matplotlib.figure import Figure

NAMES = ["Mean baseline", "Linear regression", "Random forest", "XGBoost", "LSTM"]


def plot(rows, out):
    for split, title in [
        ("official", "Official test  /  100 final observations"),
        ("validation", "Validation  /  3,272 windows across 20 engines"),
    ]:
        data = rows[rows.split == split]
        fig = Figure(figsize=(15, 7), layout="constrained")
        axes = fig.subplots(2, 5, sharex="row", sharey="row")
        fig.suptitle("FD001     " + title, fontsize=17, color="#143452")
        bound = 160 if split == "official" else 250
        bins = np.arange(-160 if split == "validation" else -100, 105, 5)
        for i, (_, g) in enumerate(data.groupby("model", sort=False)):
            a, b = axes[:, i]
            a.set_title(NAMES[i], color="#143452")
            a.plot([-30, bound], [-30, bound], ls="--", color="#788897", lw=1)
            for late, color in [(False, "#007c86"), (True, "#c25a2d")]:
                part = g[(g.error > 0) == late]
                a.scatter(
                    part.rul,
                    part.prediction,
                    color=color,
                    s=10 if split == "official" else 3,
                    alpha=0.75 if split == "official" else 0.18,
                    linewidths=0,
                )
                b.hist(part.error, bins=bins, color=color)
            a.set(xlabel="Actual RUL", xlim=(-5, bound), ylim=(-50, bound))
            b.axvline(0, color="#143452", lw=1)
            b.set(xlabel="Predicted − actual (cycles)", xlim=(bins[0], bins[-1]))
            b.set_title(f"{(g.error < 0).sum()} early  /  {(g.error > 0).sum()} late", fontsize=10)
            for ax in (a, b):
                ax.spines[["top", "right"]].set_visible(False)
                ax.grid(axis="y", alpha=0.12)
        axes[0, 0].set_ylabel("Predicted RUL")
        axes[1, 0].set_ylabel("Count")
        fig.savefig(out / f"{split}.png", dpi=135)
