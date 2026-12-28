import json
import shutil

import numpy as np
import pandas as pd
import pytest
from threadpoolctl import threadpool_limits

from factorypulse import training as t


def test_reject_overlapping_ids():
    with pytest.raises(ValueError, match="overlapping"):
        t.check_split(range(1, 81), range(80, 101))


def test_reject_corrupt_inputs(tmp_path):
    (tmp_path / "manifest.json").write_text(json.dumps({"outputs": {"scaler.json": "invalid"}}))
    (tmp_path / "scaler.json").write_text("{}")
    with pytest.raises(ValueError, match="Hash mismatch"):
        t.inputs(tmp_path)


@pytest.fixture(scope="module")
def partitions(tmp_path_factory):
    if not (t.DATA / "manifest.json").exists():
        pytest.skip("Requires Phase 2 products")
    # Prove the loader works without any official test files or archive in its input directory.
    root = tmp_path_factory.mktemp("partitions")
    for pattern in ("manifest.json", "scaler.json", "train_*", "validation_*"):
        for path in t.DATA.glob(pattern):
            shutil.copyfile(path, root / path.name)
    return t.inputs(root)


def test_features(partitions):
    train, val, state, hashes = partitions
    assert len(train.y) == 14459 and len(val.y) == 3272
    assert all(name.startswith(("train_", "validation_", "scaler.")) for name in hashes)
    assert set(train.index.engine).isdisjoint(val.index.engine)
    assert train.y.max() == 125
    assert not set(state["columns"]) & set(train.index.columns)


def test_saved_candidates(partitions):
    if not (t.OUT / "manifest.json").exists():
        pytest.skip("Requires Phase 3 training")
    train, val, _, hashes = partitions
    manifest = json.loads((t.OUT / "manifest.json").read_text())
    assert hashes == manifest["inputs"]
    for file, h in manifest["outputs"].items():
        assert t.digest((t.OUT / file).read_bytes()) == h
    saved = pd.read_csv(t.OUT / "validation.csv", float_precision="round_trip")
    pd.testing.assert_frame_equal(saved[val.index.columns], val.index)
    t.torch.set_num_threads(4)
    with threadpool_limits(limits=4):
        for file in ("naive.joblib", "linear.joblib", "forest.joblib", "xgboost.ubj", "lstm.pt"):
            model = t.restore(t.OUT / file)
            pred = t.predict(model, val)
            np.testing.assert_array_equal(pred, saved[file.split(".")[0]])
            if file == "naive.joblib":
                np.testing.assert_allclose(pred, train.y.mean())
            val.y[:] = 0
            np.testing.assert_array_equal(pred, t.predict(model, val))
