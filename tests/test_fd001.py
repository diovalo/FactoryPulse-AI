import json

import numpy as np
import pandas as pd
import pytest

from factorypulse.fd001 import features as f
from factorypulse.fd001.source import ARCHIVE, ROOT, acquire, load, validate

OUT = ROOT / "data/processed/fd001-v1"


@pytest.fixture(scope="module")
def data():
    if not ARCHIVE.exists() or not (OUT / "manifest.json").exists():
        pytest.skip("Run python -m factorypulse.fd001 to enable official data checks")
    return load()


def test_corrupt_archive(tmp_path):
    path = tmp_path / "corrupt.zip"
    path.write_bytes(b"bad")
    with pytest.raises(ValueError, match="SHA-256"):
        acquire(path)


@pytest.mark.parametrize(
    "column,value", [("cycle", 1), ("cycle", 99), ("engine", 0), ("s04", np.nan), ("s04", np.inf)]
)
def test_bad_row(data, column, value):
    raw = data[0].copy()
    raw.loc[1, column] = value
    with pytest.raises(ValueError):
        validate(raw, 20631)


def test_train_only(data):
    raw = data[0]
    train, val = f.split(raw)
    assert train.engine.nunique() == 80 and val.engine.nunique() == 20
    assert set(train.engine).isdisjoint(val.engine)
    state = json.loads((OUT / "scaler.json").read_text())
    assert state == f.fit(train)
    altered = raw.copy()
    altered.loc[altered.engine.isin(val.engine), "s04"] += 10000
    assert f.fit(f.split(altered)[0]) == state
    assert len(state["sensors"]) == 14 and len(state["columns"]) == 70
    assert set(state["columns"]).isdisjoint({"engine", "cycle", "rul", "rul_capped"})
    np.testing.assert_allclose(f.transform(train, state).mean(), 0, atol=1e-5)


def test_causal_and_group_boundaries(data):
    train, _ = f.split(data[0])
    state = json.loads((OUT / "scaler.json").read_text())
    pair = train[train.engine.isin(train.engine.unique()[:2])].copy()
    base = f.transform(pair, state)
    first = pair.engine == pair.engine.iloc[0]
    pair.loc[first & (pair.cycle > 45), state["sensors"]] += 1000
    changed = f.transform(pair, state)
    assert not changed.equals(base)
    unchanged = ~first | (pair.cycle <= 45)
    pd.testing.assert_frame_equal(changed[unchanged], base[unchanged])
    pd.testing.assert_frame_equal(f.transform(pair.iloc[:45], state), base.iloc[:45])


@pytest.mark.parametrize("name,n", [("train", 14459), ("validation", 3272), ("test", 100)])
def test_all_windows(data, name, n):
    raw, test, labels, _ = data
    df = dict(zip(["train", "validation", "test"], [*f.split(raw), test], strict=True))[name]
    index = pd.read_csv(OUT / f"{name}_index.csv")
    seq = np.load(OUT / f"{name}_sequences.npy", mmap_mode="r")
    matrix = np.load(OUT / f"{name}_tabular.npy")
    assert seq.shape == (n, 30, 14) and matrix.shape == (n, 70)
    state = json.loads((OUT / "scaler.json").read_text())
    scaled = f.transform(df, state)
    end = df.groupby("engine").tail(1) if name == "test" else df[df.cycle >= 30]
    pd.testing.assert_frame_equal(
        index[["engine", "cycle"]], end[["engine", "cycle"]].reset_index(drop=True)
    )
    np.testing.assert_array_equal(matrix, scaled.loc[end.index])
    for offset in range(30):
        np.testing.assert_array_equal(
            seq[:, offset], scaled.loc[end.index - 29 + offset, state["sensors"]]
        )
    if name == "test":
        np.testing.assert_array_equal(index.rul, labels)
        assert "rul_capped" not in index
    else:
        expected = index.engine.map(df.groupby("engine").size()) - index.cycle
        np.testing.assert_array_equal(index.rul, expected)
        np.testing.assert_array_equal(index.rul_capped, expected.clip(upper=125))
