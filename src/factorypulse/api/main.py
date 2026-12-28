"""FactoryPulse FD001 HTTP interface."""

import time
from typing import Annotated, Literal
from uuid import uuid4

import pandas as pd
from fastapi import APIRouter, FastAPI, HTTPException, Path, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from mlflow.exceptions import MlflowException
from pydantic import BaseModel, ConfigDict, Field, FiniteFloat, create_model, model_validator
from sqlalchemy.exc import SQLAlchemyError

from factorypulse.api import schemas as schema
from factorypulse.api import service as svc
from factorypulse.api.store import rows
from factorypulse.config import Settings
from factorypulse.logging_config import configure_logging

log = configure_logging(Settings().log_level)
app = FastAPI(
    title="FactoryPulse AI",
    version="1.0.0",
    description="FD001 educational simulator. Historical validation replay. No aircraft maintenance use.",
)
api = APIRouter(prefix="/api/v1")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5174", "http://localhost:5174"],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
    expose_headers=["X-Request-ID"],
)
Engine = Annotated[int, Path(ge=1, le=100)]
Cycle = Annotated[int, Query(ge=30, le=1000)]
Version = Annotated[int | None, Query(ge=1, le=2147483647)]
Status = Literal["critical", "warning", "normal"]
SIM = "FD001 validation replay"


class Estimate(BaseModel):
    engine: int
    cycle: int
    version: int
    prediction: FiniteFloat


class Explanation(Estimate):
    explanation: schema.Local


class Snapshot(Estimate):
    status: Status


class Batch(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    engines: list[Annotated[int, Field(ge=1, le=100)]] = Field(min_length=1, max_length=20)
    cycle: int = Field(ge=30, le=1000)
    version: int | None = Field(default=None, ge=1, le=2147483647)

    @model_validator(mode="after")
    def unique(self):
        if len(set(self.engines)) != len(self.engines):
            raise ValueError("Duplicate engine IDs")
        return self


Reading = create_model(
    "Reading",
    __config__=ConfigDict(extra="forbid", strict=True),
    cycle=(Annotated[int, Field(ge=1, le=1000)], ...),
    **{s: (Annotated[FiniteFloat, Field(ge=-1e8, le=1e8)], ...) for s in svc.SENSORS},
)


class History(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    engine: int = Field(ge=1, le=2147483647)
    readings: list[Reading] = Field(min_length=30, max_length=1000)

    @model_validator(mode="after")
    def ordered(self):
        if any(r.cycle != i for i, r in enumerate(self.readings, 1)):
            raise ValueError("Supply consecutive cycles starting at one")
        return self

    def frame(self):
        return pd.DataFrame([r.model_dump() for r in self.readings]).assign(engine=self.engine)


@app.middleware("http")
async def access(request: Request, call_next):
    rid = uuid4().hex
    start = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception as exc:  # noqa: BLE001 - prevent internal details reaching HTTP clients
        log.error("request=%s failure=%s", rid, type(exc).__name__)
        response = JSONResponse({"detail": "Internal service error"}, status_code=500)
    response.headers["X-Request-ID"] = rid
    log.info(
        "request=%s method=%s route=%s status=%s ms=%.2f",
        rid,
        request.method,
        getattr(request.scope.get("route"), "path", "unknown"),
        response.status_code,
        (time.perf_counter() - start) * 1000,
    )
    return response


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    return JSONResponse(
        {"detail": [{k: e[k] for k in ("loc", "msg", "type")} for e in exc.errors()]},
        status_code=422,
    )


@app.exception_handler(SQLAlchemyError)
@app.exception_handler(MlflowException)
async def unavailable(request, exc):
    log.error("Dependency failure %s", type(exc).__name__)
    return JSONResponse({"detail": "Service dependency unavailable"}, status_code=503)


@app.get("/health", tags=["Health"])
def health() -> schema.Health:
    return {"status": "ok", "mode": SIM}


@app.get("/ready", tags=["Health"])
def ready() -> schema.Ready:
    v = svc.resolve()
    if rows("SELECT count(*) AS n FROM estimates WHERE version=:v", v=v)[0]["n"] != 3272:
        raise HTTPException(503, "Incomplete replay")
    with svc.lock:
        svc.model(v)
    return {"status": "ready", "champion": v, "postgresql": True, "mlflow": True}


def snapshot(cycle, version):
    version = svc.resolve(version)
    data = rows(
        """SELECT DISTINCT ON (engine) engine,cycle,version,prediction FROM estimates
        WHERE cycle<=:c AND version=:v ORDER BY engine,cycle DESC""",
        c=cycle,
        v=version,
    )
    return [
        Snapshot(
            **d,
            status="critical"
            if d["prediction"] <= 15
            else "warning"
            if d["prediction"] <= 40
            else "normal",
        )
        for d in data
    ]


@api.get("/fleet/summary", tags=["Fleet"])
def summary(cycle: Cycle = 125, version: Version = None) -> schema.Fleet:
    data = snapshot(cycle, version)
    if not data:
        raise HTTPException(503, "Replay unavailable")
    return {
        "simulation": SIM,
        "cycle": cycle,
        "version": data[0].version,
        "total": len(data),
        "ended_before_cycle": sum(d.cycle < cycle for d in data),
        "counts": {k: sum(d.status == k for d in data) for k in ("normal", "warning", "critical")},
    }


@api.get("/engines", tags=["Fleet"])
def engines(
    cycle: Cycle = 125, version: Version = None, status: Status | None = None
) -> list[Snapshot]:
    return [d for d in snapshot(cycle, version) if status is None or d.status == status]


@api.get("/maintenance/alerts", tags=["Fleet"])
def alerts(cycle: Cycle = 125, version: Version = None) -> list[Snapshot]:
    """Simulation only. Critical at 15 or fewer predicted cycles, warning through 40."""
    return sorted(
        [d for d in snapshot(cycle, version) if d.status != "normal"], key=lambda d: d.prediction
    )


@api.get("/engines/{engine}", tags=["Fleet"])
def detail(engine: Engine, cycle: Cycle = 125, version: Version = None) -> Snapshot:
    for d in snapshot(cycle, version):
        if d.engine == engine:
            return d
    raise HTTPException(404, "Unknown validation engine")


@api.get("/engines/{engine}/sensors", tags=["Fleet"])
def history(
    engine: Engine, start: int = Query(1, ge=1, le=1000), end: int = Query(1000, ge=1, le=1000)
) -> schema.HistoryResponse:
    if start > end:
        raise HTTPException(422, "Invalid cycle interval")
    data = rows(
        "SELECT cycle,readings FROM observations WHERE engine=:e AND cycle BETWEEN :lo AND :hi ORDER BY cycle",
        e=engine,
        lo=start,
        hi=end,
    )
    if not data:
        raise HTTPException(404, "History unavailable")
    return {"engine": engine, "simulation": SIM, "history": data}


@api.get("/engines/{engine}/prediction", tags=["Inference"])
def prediction(engine: Engine, cycle: Cycle = 125, version: Version = None) -> Estimate:
    return batch(Batch(engines=[engine], cycle=cycle, version=version))[0]


@api.post("/predictions/batch", tags=["Inference"])
def batch(body: Batch) -> list[Estimate]:
    result = svc.predict(svc.histories(body.engines, body.cycle), svc.resolve(body.version))
    return (
        result.groupby("engine")
        .tail(1)
        .set_index("engine")
        .loc[body.engines]
        .reset_index()
        .to_dict("records")
    )


@api.post("/predictions", tags=["Inference"])
def predict_history(body: History, version: Version = None) -> Estimate:
    """Score the last supplied cycle from a complete, unscaled sensor history."""
    return svc.predict(body.frame(), svc.resolve(version)).iloc[-1].to_dict()


@api.get("/models/versions", tags=["Models"])
def versions() -> schema.Registry:
    champion = svc.resolve()
    return {
        "registry": svc.NAME,
        "champion": champion,
        "versions": rows(
            "SELECT version,model,run_id,dataset_hash FROM candidates ORDER BY version"
        ),
    }


@api.get("/models/metrics", tags=["Models"])
def metrics(version: Version = None) -> list[schema.Metrics]:
    return rows(
        "SELECT version,model,metrics FROM candidates WHERE version=coalesce(:v,version) ORDER BY version",
        v=svc.resolve(version) if version else None,
    )


@api.get("/explanations/global", tags=["Explainability"])
def importance(version: Version = None) -> schema.Importance:
    v = svc.resolve(version)
    data = rows("SELECT importance FROM candidates WHERE version=:v", v=v)[0]["importance"]
    if not data:
        raise HTTPException(409, "SHAP unavailable for this model")
    return {"version": v, "units": "cycles", "importance": data}


@api.get("/engines/{engine}/explanation", tags=["Explainability"])
def explanation(engine: Engine, cycle: Cycle = 125, version: Version = None) -> Explanation:
    data = rows(
        "SELECT engine,cycle,version,prediction,explanation FROM estimates WHERE engine=:e AND cycle=:c AND version=:v",
        e=engine,
        c=cycle,
        v=svc.resolve(version),
    )
    if not data:
        raise HTTPException(404, "Unknown endpoint")
    if not data[0]["explanation"]:
        raise HTTPException(409, "SHAP unavailable for this model")
    return data[0]


@api.get("/monitoring/drift", tags=["Monitoring"])
def reports() -> list[schema.Report]:
    return [r["report"] for r in rows("SELECT report FROM drift_reports ORDER BY scenario")]


@api.post("/monitoring/drift", tags=["Monitoring"])
def monitor(body: History, version: Version = None) -> schema.Drift:
    """Compare eligible windows to training data. Requires at least 59 cycles."""
    return svc.drift(body.frame(), svc.resolve(version))


@api.post("/explanations", tags=["Explainability"])
def explain_history(body: History, version: Version = None) -> Explanation:
    """TreeSHAP for the last supplied cycle. Contributions explain associations only."""
    return svc.explain(body.frame(), svc.resolve(version))


app.include_router(api)
