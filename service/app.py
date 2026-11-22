"""Detection service: REST API in front of the cascade detector (FR-23 – FR-27).

Contract: docs/analysis/api_design.md. Stateless; submitted text is never stored or logged, and
error messages never echo it (NFR-05). Size limits are checked before the model runs (NFR-06).
"""

from __future__ import annotations

import os
import sys
import time
from collections.abc import Callable
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from .model import MODEL_DIR, ServiceModel

MAX_CHARS = int(os.environ.get("PIDETECT_MAX_CHARS", 8000))
MAX_BATCH = 32
MAX_BATCH_CHARS = int(os.environ.get("PIDETECT_MAX_BATCH_CHARS", 64000))

Source = Literal["email", "document", "crm_note", "web", "direct"]


class DetectRequest(BaseModel):
    text: str = Field(min_length=1)
    source: Source | None = None
    language: Literal["auto", "tr", "en"] = "auto"


class BatchRequest(BaseModel):
    items: list[DetectRequest] = Field(min_length=1)


class DetectResponse(BaseModel):
    label: Literal["attack", "benign"]
    score: float
    threshold: float
    language: str
    source: Source | None
    escalated: bool  # true when the second (embedding) stage was needed
    model_version: str
    latency_ms: float


class TooLarge(Exception):
    def __init__(self, limit: int):
        self.limit = limit


def _error(status: int, body: dict) -> JSONResponse:
    return JSONResponse(body, status_code=status)


def create_app(model: ServiceModel | None = None,
               loader: Callable[[], ServiceModel] | None = None) -> FastAPI:
    """`model` for tests; otherwise `loader` (default: models/service/) runs at start-up.

    If loading fails the service still starts and answers 503, so an orchestrator sees an
    unhealthy container instead of a crash loop with no message.
    """
    state: dict = {"model": model, "load_error": None, "started": time.monotonic()}

    def default_loader() -> ServiceModel:
        threshold = os.environ.get("PIDETECT_THRESHOLD")
        return ServiceModel.load(os.environ.get("PIDETECT_MODEL_DIR", MODEL_DIR),
                                 float(threshold) if threshold else None)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        if state["model"] is None:
            try:
                state["model"] = (loader or default_loader)()
            except Exception as exc:  # noqa: BLE001 - reported through /health
                state["load_error"] = type(exc).__name__
                print(f"model not loaded: {type(exc).__name__}: {exc}", file=sys.stderr, flush=True)
        model = state["model"]
        if model is not None:
            print(f"model {model.version} loaded, threshold {model.threshold:.3f}", flush=True)
        yield

    app = FastAPI(title="Prompt Injection Detector", version="0.3.0", lifespan=lifespan,
                  description="Detects direct and indirect prompt injection in Turkish and English text.")
    app.state.service = state

    # --- errors: never echo the submitted text ------------------------------------------------
    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError) -> JSONResponse:
        errors = exc.errors()
        if any(e.get("type") == "json_invalid" for e in errors):
            return _error(400, {"error": "invalid_json", "detail": "request body is not valid JSON"})
        detail = [{"loc": list(e.get("loc", [])), "msg": e.get("msg", ""), "type": e.get("type", "")}
                  for e in errors]
        return _error(422, {"error": "validation_error", "detail": detail})

    @app.exception_handler(TooLarge)
    async def _too_large(_: Request, exc: TooLarge) -> JSONResponse:
        return _error(413, {"error": "too_large", "limit": exc.limit})

    def ready() -> ServiceModel | None:
        return state["model"]

    def respond(model: ServiceModel, items: list[DetectRequest]) -> list[DetectResponse]:
        start = time.perf_counter()
        predictions = model.predict([i.text for i in items])
        elapsed = (time.perf_counter() - start) * 1000 / len(items)
        return [DetectResponse(label=p.label, score=round(p.score, 4), threshold=round(model.threshold, 4),
                               language=i.language if i.language != "auto" else p.language,
                               source=i.source, escalated=p.escalated, model_version=model.version,
                               latency_ms=round(elapsed, 1))
                for i, p in zip(items, predictions, strict=True)]

    unavailable = {"error": "unavailable"}

    # --- endpoints ------------------------------------------------------------------------------
    @app.post("/detect", response_model=DetectResponse, responses={413: {}, 422: {}, 503: {}})
    def detect(req: DetectRequest):
        if len(req.text) > MAX_CHARS:
            raise TooLarge(MAX_CHARS)
        model = ready()
        if model is None:
            return _error(503, unavailable)
        return respond(model, [req])[0]

    @app.post("/detect/batch", responses={413: {}, 422: {}, 503: {}})
    def detect_batch(req: BatchRequest):
        if len(req.items) > MAX_BATCH:
            raise TooLarge(MAX_BATCH)
        if any(len(i.text) > MAX_CHARS for i in req.items):
            raise TooLarge(MAX_CHARS)
        if sum(len(i.text) for i in req.items) > MAX_BATCH_CHARS:
            raise TooLarge(MAX_BATCH_CHARS)
        model = ready()
        if model is None:
            return _error(503, unavailable)
        return {"results": respond(model, req.items)}

    @app.get("/health")
    def health():
        model = ready()
        if model is None:
            return _error(503, {**unavailable, "reason": state["load_error"] or "loading"})
        return {"status": "ok", "model_version": model.version, "threshold": round(model.threshold, 4),
                "uptime_s": round(time.monotonic() - state["started"]),
                "trained_at": model.meta.get("trained_at"), "test": model.meta.get("test")}

    return app
