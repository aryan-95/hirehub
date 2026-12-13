"""Metrics, request IDs, access logs, /health /ready /metrics for every service."""
import logging
import socket
import time
import uuid
from typing import Callable

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

from .config import settings
from .logging_setup import request_id_ctx, setup_logging

REQUESTS = Counter("http_requests_total", "HTTP requests", ["service", "method", "path", "status"])
LATENCY = Histogram(
    "http_request_duration_seconds", "HTTP request latency", ["service", "method", "path"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10),
)
_SKIP = {"/metrics", "/health", "/ready"}
log = logging.getLogger("access")
POD = socket.gethostname()


def setup_observability(app: FastAPI, readiness: dict[str, Callable[[], bool]] | None = None) -> None:
    setup_logging()
    readiness = readiness or {}

    @app.middleware("http")
    async def observe(request: Request, call_next):
        rid = request.headers.get("x-request-id") or uuid.uuid4().hex[:12]
        token = request_id_ctx.set(rid)
        start = time.perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            response.headers["x-request-id"] = rid
            response.headers["x-served-by"] = f"{settings.service_name}/{POD}"
            return response
        finally:
            elapsed = time.perf_counter() - start
            route = request.scope.get("route")
            path = route.path if route else "unmatched"  # template, avoids label explosion
            if request.url.path not in _SKIP:
                REQUESTS.labels(settings.service_name, request.method, path, str(status)).inc()
                LATENCY.labels(settings.service_name, request.method, path).observe(elapsed)
                log.info("request", extra={
                    "method": request.method, "path": request.url.path, "status": status,
                    "duration_ms": round(elapsed * 1000, 1),
                })
            request_id_ctx.reset(token)

    @app.get("/health", include_in_schema=False)
    def health():  # liveness: process is up
        return {"status": "ok", "service": settings.service_name, "pod": POD}

    @app.get("/ready", include_in_schema=False)
    def ready():  # readiness: dependencies reachable
        results, ok = {}, True
        for name, fn in readiness.items():
            try:
                res = bool(fn())
            except Exception:
                res = False
            results[name] = res
            ok = ok and res
        return JSONResponse({"status": "ready" if ok else "not_ready", "checks": results},
                            status_code=200 if ok else 503)

    @app.get("/metrics", include_in_schema=False)
    def metrics():
        return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
