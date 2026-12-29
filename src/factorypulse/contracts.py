"""Fail closed when a loaded MLflow model drifts from the FD001 serving contract."""

import numpy as np

SENSORS = [f"s{i:02}" for i in [2, 3, 4, 7, 8, 9, 11, 12, 13, 14, 15, 17, 20, 21]]
FEATURES = [s + suffix for suffix in ("", "_mean", "_std", "_slope", "_delta") for s in SENSORS]


def validate_state(state):
    if state.get("sensors") != SENSORS or state.get("columns") != FEATURES:
        raise ValueError("Unexpected feature order or sensor schema")
    for key in ("mean", "scale"):
        values = np.asarray(state.get(key), dtype=float)
        if values.shape != (70,) or not np.isfinite(values).all():
            raise ValueError(f"Invalid scaler {key}")
        if key == "scale" and (values <= 0).any():
            raise ValueError("Nonpositive scaler scale")


def validate_model(wrapper):
    signature = wrapper.metadata.signature
    if not signature or not signature.inputs or not signature.outputs:
        raise ValueError("Missing MLflow signature")
    for schema, names in [
        (signature.inputs, ["engine", "cycle", *SENSORS]),
        (signature.outputs, ["engine", "cycle", "prediction"]),
    ]:
        expected = ["long", "long", *(["double"] * (len(names) - 2))]
        if (
            [c.name for c in schema.inputs] != names
            or [c.type.name for c in schema.inputs] != expected
            or not all(c.required for c in schema.inputs)
        ):
            raise ValueError("Incompatible MLflow input or output schema")
    impl = wrapper.unwrap_python_model()
    validate_state(impl.state)
    if hasattr(impl.model, "encoder"):
        if impl.model.encoder.input_size != 14 or impl.model.head.out_features != 1:
            raise ValueError("Incompatible recurrent model")
    elif getattr(impl.model, "n_features_in_", None) != 70:
        raise ValueError("Incompatible tabular model")
