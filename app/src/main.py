import logging
import os
import time
from contextlib import asynccontextmanager
from typing import Annotated

import uvicorn
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from logging_config import configure_logging

log = logging.getLogger("smarthome.rules")
version = os.environ.get("APP_VERSION", "dev")
release = 1
DeviceId = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=1, max_length=64, pattern=r"^[a-zA-Z0-9_-]+$"
    ),
]


class Measurement(BaseModel):
    model_config = ConfigDict(extra="forbid")
    device_id: DeviceId
    temperature_c: float = Field(allow_inf_nan=False)


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.threshold = int(os.environ["ALERT_THRESHOLD_C"])
    app.state.ready_at = time.monotonic() + 5
    log.info("application_start", extra={"fields": {
        "ALERT_THRESHOLD_C": app.state.threshold,
        "version": version,
        "release": release,
    }})
    try:
        yield
    finally:
        log.info("graceful_shutdown_complete", extra={"fields": {"version": version}})


app = FastAPI(title="SmartHome Rules", version=version, lifespan=lifespan)


@app.get("/")
async def index():
    return {"service": "rules", "version": version, "release": release}


@app.get("/health/live")
async def live():
    return {"status": "alive"}


@app.get("/health/ready")
async def ready():
    if time.monotonic() < app.state.ready_at:
        raise HTTPException(503, "warming up")
    return {"status": "ready"}


@app.post("/alerts/evaluate")
async def evaluate(measurement: Measurement):
    threshold = app.state.threshold
    alert = measurement.temperature_c >= threshold
    return {
        "device_id": measurement.device_id,
        "temperature_c": measurement.temperature_c,
        "threshold_c": threshold,
        "alert": alert,
        "severity": "warning" if alert else "info",
    }


if __name__ == "__main__":
    configure_logging()
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=int(os.environ.get("PORT", "8120")),
        access_log=False,
        timeout_graceful_shutdown=10,
    )
