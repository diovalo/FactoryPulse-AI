from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
from mlflow.models import infer_signature

from factorypulse.contracts import FEATURES, SENSORS, validate_model, validate_state


def state():
    return {"columns": FEATURES, "sensors": SENSORS, "mean": [0] * 70, "scale": [1] * 70}


@pytest.mark.parametrize(
    ("key", "bad"),
    [
        ("columns", FEATURES[::-1]),
        ("sensors", SENSORS[:-1]),
        ("scale", [0] * 70),
        ("scale", [1] * 69),
        ("mean", [np.nan] * 70),
        ("columns", FEATURES[:-1] + ["rul"]),
    ],
)
def test_bad_preprocessing(key, bad):
    with pytest.raises(ValueError):
        validate_state({**state(), key: bad})


def test_reject_label_and_dimensions():
    x = pd.DataFrame({"engine": [1], "cycle": [30], **{s: [1.0] for s in SENSORS}})
    y = x[["engine", "cycle"]].assign(prediction=4.0)
    impl = SimpleNamespace(state=state(), model=SimpleNamespace(n_features_in_=70))
    wrapper = SimpleNamespace(
        metadata=SimpleNamespace(signature=infer_signature(x, y)), unwrap_python_model=lambda: impl
    )
    validate_model(wrapper)
    impl.model.n_features_in_ = 69
    with pytest.raises(ValueError, match="tabular"):
        validate_model(wrapper)
    wrapper.metadata.signature = infer_signature(x.assign(rul=7), y)
    with pytest.raises(ValueError, match="schema"):
        validate_model(wrapper)
    wrapper.metadata.signature = infer_signature(x, y.rename(columns={"prediction": "target"}))
    with pytest.raises(ValueError, match="schema"):
        validate_model(wrapper)
