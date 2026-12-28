"""Generate aggregate and case-level FD001 diagnostics from verified TreeSHAP values."""

import argparse
import json

import numpy as np
import pandas as pd
from matplotlib.figure import Figure

from factorypulse.explain import LOCAL, MODELS, REPORT, verify
from factorypulse.fd001.source import digest
from factorypulse.training import DATA

TITLES = {"xgboost": "XGBoost", "forest": "Random Forest"}
COLORS = ["#007c82", "#36539b"]
INK = "#163049"


def chart(title, rows=1):
    fig = Figure(figsize=(12, 6 if rows == 1 else 8), layout="constrained")
    fig.suptitle(title, fontsize=17, color=INK)
    axes = fig.subplots(rows, 2)
    for ax in axes.flat:
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.tick_params(length=0, labelcolor=INK)
        ax.grid(axis="x", alpha=0.18)
        ax.set_axisbelow(True)
    return fig, axes


def ranking(data, key, labels):
    return pd.DataFrame(
        {name: np.abs(d[key]).mean(axis=0) for name, d in data.items()},
        index=data["xgboost"][labels],
    ).sort_values("xgboost", ascending=False)


def case(data, engine, cycle, dest):
    fig, axes = chart(
        f"FD001    /    Engine {engine}    ·    Cycle {cycle}    /    Sensor contributions"
    )
    values = {}
    features = {}
    summary = {}
    for ax, (name, d) in zip(axes, data.items(), strict=True):
        ids = np.flatnonzero((d["engine"] == engine) & (d["cycle"] == cycle))
        if len(ids) != 1:
            raise ValueError("No validation endpoint for that engine and cycle")
        i = ids.item()
        s = pd.Series(d["grouped"][i], index=d["sensors"])
        values[name] = s
        features[name] = pd.Series(d["values"][i], index=d["columns"])
        summary[name] = {
            "engine": int(engine),
            "cycle": int(cycle),
            "version": str(d["version"]),
            "base": float(d["base"]),
            "prediction": float(d["pred"][i]),
            "actual": int(d["rul"][i]),
        }
        s = s.loc[s.abs().sort_values().index]
        bars = ax.barh(s.index, s, color=np.where(s >= 0, COLORS[0], "#b44b25"))
        ax.axvline(0, color=INK, lw=0.8)
        ax.bar_label(bars, fmt="%+.2f", padding=4, fontsize=9)
        ax.margins(x=0.22)
        ax.set_title(
            f"{TITLES[name]}   ·   base {float(d['base']):.2f} → prediction {d['pred'][i]:.2f}   ·   actual {d['rul'][i]}",
            fontsize=11,
        )
        ax.set_xlabel("Change in predicted remaining life (cycles)")
    limits = np.array([ax.get_xlim() for ax in axes])
    for ax in axes:
        ax.set_xlim(limits[:, 0].min(), limits[:, 1].max())
    fig.savefig(dest.with_suffix(".png"), dpi=145)
    pd.DataFrame(values).to_csv(dest.with_suffix(".csv"), index_label="sensor")
    pd.DataFrame(features).to_csv(
        dest.with_name(dest.name + "_features.csv"), index_label="feature"
    )
    dest.with_suffix(".json").write_text(json.dumps(summary, indent=2) + "\n")


def read():
    return {name: dict(np.load(LOCAL / f"{name}.npz")) for name in MODELS}


def render():
    REPORT.mkdir(exist_ok=True, parents=True)
    data = read()
    first = data["xgboost"]
    meta = {}
    for name, d in data.items():
        for key in ["sensors", "columns", "engine", "cycle", "rul"]:
            np.testing.assert_array_equal(d[key], first[key])
        meta[name] = {k: str(d[k]) for k in ("version", "run_id", "shap_version")}
        meta[name].update(
            base=float(d["base"]),
            rows=len(d["pred"]),
            max_error=max(verify(float(d["base"]), d[k], d["pred"]) for k in ["values", "grouped"]),
            sha256=digest((LOCAL / f"{name}.npz").read_bytes()),
        )
    (REPORT / "audit.json").write_text(json.dumps(meta, indent=2) + "\n")
    fig, axes = chart("FD001    /    Global importance across validation windows")
    sensors = ranking(data, "grouped", "sensors")
    per_engine = []
    for name, d in data.items():
        means = pd.DataFrame(np.abs(d["grouped"]), columns=d["sensors"]).groupby(d["engine"]).mean()
        per_engine.append(means.assign(model=name))
    pd.concat(per_engine).to_csv(REPORT / "engine_importance.csv", index_label="engine")
    features = ranking(data, "values", "columns")
    for ax, table, title in zip(axes, [features, sensors], ["Features", "Sensors"], strict=True):
        table.to_csv(REPORT / f"{title.lower()}.csv", index_label="variable")
        top = table.loc[table.max(axis=1).nlargest(14).index[::-1]]
        y = np.arange(len(top))
        for i, name in enumerate(MODELS):
            ax.barh(
                y + 0.19 * (1 - 2 * i), top[name], height=0.36, color=COLORS[i], label=TITLES[name]
            )
        ax.set_yticks(y, top.index)
        ax.set_title(f"{title}   ·   14 of {len(table)}")
        ax.set_xlabel("Mean absolute contribution (cycles)")
        ax.legend(frameon=False, loc="lower right")
    fig.savefig(REPORT / "importance.png", dpi=145)
    engine = first["engine"].min()
    cycle = first["cycle"][(first["engine"] == engine) & (first["rul"] == 30)].item()
    case(data, engine, cycle, REPORT / "individual")
    raw = np.load(DATA / "validation_tabular.npy")
    trends = []
    for name, d in data.items():
        frame = pd.DataFrame(d["grouped"], columns=d["sensors"])
        for sensor in d["sensors"]:
            frame[sensor + "_z"] = raw[:, list(d["columns"]).index(sensor)]
        frame = frame.assign(rul=d["rul"], engine=d["engine"], prediction=d["pred"])
        frame = frame[frame.rul <= 100]
        if not (frame.groupby("rul").engine.nunique() == 20).all() or len(frame) != 2020:
            raise ValueError("Unequal engine coverage")
        trends.append(frame.drop(columns="engine").groupby("rul").mean().assign(model=name))
    pd.concat(trends).to_csv(REPORT / "trends.csv")
    fig, axes = chart(
        "FD001    /    Last 100 cycles to failure    ·    Mean of 20 validation engines", 2
    )
    for ax, sensor in zip(axes.flat, sensors.mean(axis=1).nlargest(4).index, strict=True):
        ax.axhline(0, color=INK, lw=0.6)
        for i, trend in enumerate(trends):
            ax.plot(trend.index, trend[sensor], color=COLORS[i], label=TITLES[MODELS[i]])
        right = ax.twinx()
        right.spines[["right", "left", "top"]].set_visible(False)
        right.plot(trends[0].index, trends[0][sensor + "_z"], color="#b44b25", ls="--", lw=1.2)
        right.set_ylabel("Sensor reading (z)", color="#b44b25")
        ax.invert_xaxis()
        ax.set(title=sensor, xlabel="Actual cycles remaining", ylabel="Contribution (cycles)")
        ax.legend(frameon=False, fontsize=9, loc="upper center", bbox_to_anchor=(0.62, 1))
    fig.savefig(REPORT / "degradation.png", dpi=145)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--case", nargs=2, type=int, metavar=("ENGINE", "CYCLE"))
    args = parser.parse_args()
    if args.case:
        case(read(), *args.case, LOCAL / f"case-{args.case[0]}-{args.case[1]}")
    else:
        render()
