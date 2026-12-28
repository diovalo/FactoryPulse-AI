from matplotlib.figure import Figure

from .features import profile
from .source import SENSORS


def report(train, out):
    stats = profile(train)
    stats.to_csv(out / "sensor_stats.csv", index_label="sensor")
    life = train.groupby("engine").cycle.max()
    life.to_csv(out / "lifetimes.csv", header=["cycles"])
    fig = Figure(figsize=(14, 11), layout="constrained")
    fig.suptitle("FD001   /   Sensor distributions across training cycles", fontsize=19)
    for ax, s in zip(
        fig.subplots(5, 5).flat,
        SENSORS + ["setting1", "setting2", "setting3", "lifetime"],
        strict=True,
    ):
        values = life if s == "lifetime" else train[s]
        status = stats.loc[s, "status"] if s in SENSORS else "context"
        ax.hist(
            values,
            bins=32,
            color={"retain": "#007f83", "context": "#345486"}.get(status, "#bf7228"),
        )
        ax.set_title(s + "  ·  " + status, fontsize=10)
        ax.tick_params(labelsize=8)
        ax.spines[["top", "right"]].set_visible(False)
    fig.savefig(out / "distributions.png", dpi=120)
    fig = Figure(figsize=(12, 5), layout="constrained")
    left, right = fig.subplots(1, 2)
    left.hist(life, bins=14, color="#245581", edgecolor="white")
    left.set(title="Training engine lifetimes", xlabel="Cycles to failure", ylabel="Engines")
    for s, col in zip(
        ["s04", "s11", "s12", "s20"], ["#1164ac", "#008877", "#c26916", "#7848a1"], strict=True
    ):
        z = (train[s] - stats.loc[s, "mean"]) / stats.loc[s, "std"]
        avg = z.groupby(life[train.engine].to_numpy() - train.cycle.to_numpy()).mean().sort_index()
        right.plot(avg.loc[:120], label=s, color=col)
    right.invert_xaxis()
    right.set(
        title="Final 120 cycles before failure",
        xlabel="Cycles remaining",
        ylabel="Mean standardized reading",
    )
    right.legend(frameon=False)
    for ax in (left, right):
        ax.spines[["top", "right"]].set_visible(False)
    fig.savefig(out / "degradation.png", dpi=140)
