import numpy as np
import pandas as pd

from .source import SENSORS

SEED = 42
WINDOW = 30
ROLL = 10
CAP = 125
DOMINANT = 0.95


def split(df):
    ids = np.random.default_rng(SEED).permutation(df.engine.unique())
    return tuple(df[df.engine.isin(group)].reset_index(drop=True) for group in (ids[20:], ids[:20]))


def profile(df):
    data = df[SENSORS]
    stats = data.describe(percentiles=[0.05, 0.25, 0.5, 0.75, 0.95]).T
    stats["unique"] = data.nunique()
    stats["dominant_share"] = data.apply(lambda x: x.value_counts(normalize=True).max())
    stats["status"] = np.select(
        [stats.unique == 1, stats.dominant_share >= DOMINANT],
        ["constant", "near-constant"],
        default="retain",
    )
    return stats


def targets(df):
    return df.groupby("engine").cycle.transform("max") - df.cycle


def engineer(df, sensors):
    # All histories restart at engine boundaries and include only cycles through t.
    groups = []
    for _, g in df.groupby("engine", sort=False):
        x = g[sensors]
        rolling = x.rolling(ROLL, min_periods=1)
        lag = x.shift(ROLL - 1).fillna(x.iloc[0])
        elapsed = np.arange(len(x)).clip(1, ROLL - 1)
        groups.append(
            pd.concat(
                [
                    x,
                    rolling.mean().add_suffix("_mean"),
                    rolling.std(ddof=0).add_suffix("_std"),
                    (x - lag).div(elapsed, axis=0).add_suffix("_slope"),
                    (x - x.iloc[0]).add_suffix("_delta"),
                ],
                axis=1,
            )
        )
    return pd.concat(groups).loc[df.index]


def fit(train):
    stats = profile(train)
    sensors = stats.index[stats.status == "retain"].tolist()
    x = engineer(train, sensors)
    return {
        "sensors": sensors,
        "columns": list(x),
        "mean": x.mean().tolist(),
        "scale": x.std(ddof=0).replace(0, 1).tolist(),
    }


def transform(df, state):
    x = engineer(df, state["sensors"])
    if list(x) != state["columns"]:
        raise ValueError("Feature schema drift")
    scaled = ((x - np.array(state["mean"])) / np.array(state["scale"])).astype("float32")
    if not np.isfinite(scaled.to_numpy()).all():
        raise ValueError("Non-finite features")
    return scaled


def windows(df, scaled, sensors, final=False):
    chunks = []
    ends = []
    for idx in df.groupby("engine", sort=False).indices.values():
        if len(idx) < WINDOW:
            raise ValueError("Insufficient history")
        a = scaled[sensors].iloc[idx].to_numpy()
        w = np.lib.stride_tricks.sliding_window_view(a, WINDOW, axis=0).swapaxes(1, 2)
        chunks.append(w[-1:] if final else w)
        ends.extend(idx[-1:] if final else idx[WINDOW - 1 :])
    return np.concatenate(chunks), np.array(ends)
