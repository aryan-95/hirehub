import os

import httpx
from fastapi import HTTPException

from hirehub.logging_setup import request_id_ctx

JOBS_URL = os.getenv("JOBS_URL", "http://jobs:8000")


def fetch_job(job_id: int) -> dict | None:
    """Service-to-service call. Propagates the request id for tracing."""
    try:
        r = httpx.get(f"{JOBS_URL}/internal/jobs/{job_id}", timeout=3.0,
                      headers={"x-request-id": request_id_ctx.get()})
    except httpx.HTTPError:
        raise HTTPException(503, "Jobs service unavailable")
    if r.status_code == 404:
        return None
    if r.status_code >= 400:
        raise HTTPException(503, "Jobs service error")
    return r.json()
