import statistics

import pandas as pd
import pytest

from factorypulse import lstm_seeds as study


def fixture_scores():
    return pd.DataFrame(
        {
            "split": split,
            "n": n,
            "target": target,
            "seed": seed,
            **dict.fromkeys(study.METRICS, float(seed)),
        }
        for split, n in [("validation", 3272), ("official", 100)]
        for target in ["raw", "capped125"]
        for seed in study.SEEDS
    )


def test_study_uses_sample_deviation_and_all_five_seeds():
    assert len(set(study.SEEDS)) == len(study.SEEDS) == 5
    results = study.summarize(fixture_scores())
    assert len(results) == 4 * len(study.METRICS)
    assert results["mean"].eq(statistics.mean(study.SEEDS)).all()
    assert results["std"].eq(statistics.stdev(study.SEEDS)).all()
    assert results.minimum.eq(min(study.SEEDS)).all()
    assert results.maximum.eq(max(study.SEEDS)).all()


@pytest.mark.parametrize("column,value", [("seed", 43), ("n", 1), ("rmse", float("nan"))])
def test_bad_study(column, value):
    scores = fixture_scores()
    scores.loc[0, column] = value
    with pytest.raises(ValueError):
        study.summarize(scores)


def test_protect_existing_results(tmp_path):
    with pytest.raises(FileExistsError):
        study.run("cpu", tmp_path)
