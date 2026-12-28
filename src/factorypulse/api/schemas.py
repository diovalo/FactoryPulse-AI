"""Public response contracts for the replay and analysis endpoints."""

from pydantic import BaseModel, ConfigDict, FiniteFloat


class Health(BaseModel):
    status: str
    mode: str


class Ready(BaseModel):
    status: str
    champion: int
    postgresql: bool
    mlflow: bool


class Fleet(BaseModel):
    simulation: str
    cycle: int
    version: int
    total: int
    ended_before_cycle: int
    counts: dict[str, int]


class Observation(BaseModel):
    cycle: int
    readings: dict[str, FiniteFloat]


class HistoryResponse(BaseModel):
    engine: int
    simulation: str
    history: list[Observation]


class Candidate(BaseModel):
    version: int
    model: str
    run_id: str
    dataset_hash: str


class Registry(BaseModel):
    registry: str
    champion: int
    versions: list[Candidate]


class Score(BaseModel):
    model_config = ConfigDict(extra="allow")
    split: str
    target: str
    n: int
    rmse: FiniteFloat
    mae: FiniteFloat
    r2: FiniteFloat
    nasa: FiniteFloat


class Evaluation(BaseModel):
    timing: dict[str, FiniteFloat]
    scores: list[Score]


class Metrics(BaseModel):
    version: int
    model: str
    metrics: Evaluation


class Contributions(BaseModel):
    sensors: dict[str, FiniteFloat]
    features: dict[str, FiniteFloat]


class Local(Contributions):
    base: FiniteFloat


class Importance(BaseModel):
    version: int
    units: str
    importance: Contributions


class Drift(BaseModel):
    version: int
    rows: int
    threshold: float
    distances: dict[str, FiniteFloat]
    flagged_sensors: list[str]
    prediction_alert: bool | None


class Report(BaseModel):
    model_config = ConfigDict(extra="allow")
    version: int
    scenario: str
    run_id: str
    distances: dict[str, FiniteFloat]
    flagged_sensors: list[str]
    prediction_alert: bool
    rows: int
