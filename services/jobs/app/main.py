import hashlib
import json
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query, Response
from prometheus_client import Counter
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from hirehub.config import settings
from hirehub.db import db_ready, get_db, init_db
from hirehub.observability import setup_observability
from hirehub.redis_client import cache_bump, cache_get, cache_set, cache_version
from hirehub.security import CurrentUser, require_role

from .models import Job

settings.service_name = "jobs"
JOBS_CREATED = Counter("jobs_created_total", "Jobs posted")
CACHE = Counter("jobs_list_cache_total", "Job list cache lookups", ["result"])
LIST_TTL = 30


@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.auto_migrate:
        init_db()
    yield


app = FastAPI(title="HireHub Jobs Service", lifespan=lifespan)
setup_observability(app, {"database": db_ready})  # Redis is optional -> not part of readiness
router = APIRouter(prefix="/api/jobs", tags=["jobs"])
JobType = Literal["full-time", "part-time", "contract", "internship"]


class JobIn(BaseModel):
    title: str = Field(min_length=3, max_length=120)
    company: str = Field(min_length=2, max_length=80)
    location: str = Field(min_length=2, max_length=80)
    job_type: JobType = "full-time"
    remote: bool = False
    salary_min: int | None = Field(None, ge=0)
    salary_max: int | None = Field(None, ge=0)
    description: str = Field(min_length=20, max_length=5000)
    skills: list[str] = Field(default_factory=list, max_length=15)

    @field_validator("skills")
    @classmethod
    def clean_skills(cls, v: list[str]) -> list[str]:
        seen, out = set(), []
        for s in v:
            s = s.strip()[:30]
            if s and s.lower() not in seen:
                seen.add(s.lower())
                out.append(s)
        return out

    @model_validator(mode="after")
    def check_salary(self):
        if self.salary_min is not None and self.salary_max is not None and self.salary_max < self.salary_min:
            raise ValueError("salary_max must be >= salary_min")
        return self


class JobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    company: str
    location: str
    job_type: str
    remote: bool
    salary_min: int | None
    salary_max: int | None
    description: str
    skills: list[str]
    status: str
    recruiter_id: int
    created_at: datetime


class JobInternal(JobOut):
    recruiter_email: str


class JobPage(BaseModel):
    items: list[JobOut]
    total: int
    page: int
    page_size: int


def _owned_job(db: Session, job_id: int, user: CurrentUser) -> Job:
    job = db.get(Job, job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    if job.recruiter_id != user.id:
        raise HTTPException(403, "You do not own this job")
    return job


@router.get("", response_model=JobPage)
def list_jobs(
    response: Response,
    q: str | None = Query(None, max_length=100),
    location: str | None = Query(None, max_length=80),
    job_type: JobType | None = None,
    remote: bool | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=50),
    db: Session = Depends(get_db),
):
    params = {"q": q, "location": location, "job_type": job_type, "remote": remote, "page": page, "size": page_size}
    key = f"jobs:list:{cache_version('jobs')}:{hashlib.sha1(json.dumps(params, sort_keys=True).encode()).hexdigest()[:16]}"
    if (hit := cache_get(key)) is not None:
        CACHE.labels("hit").inc()
        response.headers["x-cache"] = "HIT"
        return hit
    CACHE.labels("miss").inc()
    response.headers["x-cache"] = "MISS"

    stmt = select(Job).where(Job.status == "open")
    if q:
        like = f"%{q}%"
        stmt = stmt.where(or_(Job.title.ilike(like), Job.company.ilike(like), Job.description.ilike(like)))
    if location:
        stmt = stmt.where(Job.location.ilike(f"%{location}%"))
    if job_type:
        stmt = stmt.where(Job.job_type == job_type)
    if remote is not None:
        stmt = stmt.where(Job.remote == remote)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(stmt.order_by(Job.created_at.desc(), Job.id.desc())
                      .offset((page - 1) * page_size).limit(page_size)).all()
    result = JobPage(items=[JobOut.model_validate(r) for r in rows], total=total, page=page, page_size=page_size)
    payload = json.loads(result.model_dump_json())
    cache_set(key, payload, LIST_TTL)
    return payload


@router.get("/mine", response_model=list[JobOut])
def my_jobs(user: CurrentUser = Depends(require_role("recruiter")), db: Session = Depends(get_db)):
    return db.scalars(select(Job).where(Job.recruiter_id == user.id).order_by(Job.created_at.desc())).all()


@router.get("/{job_id}", response_model=JobOut)
def get_job(job_id: int, db: Session = Depends(get_db)):
    job = db.get(Job, job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    return job


@router.post("", response_model=JobOut, status_code=201)
def create_job(body: JobIn, user: CurrentUser = Depends(require_role("recruiter")), db: Session = Depends(get_db)):
    job = Job(**body.model_dump(), recruiter_id=user.id, recruiter_email=user.email, status="open")
    db.add(job)
    db.commit()
    cache_bump("jobs")
    JOBS_CREATED.inc()
    return job


@router.put("/{job_id}", response_model=JobOut)
def update_job(job_id: int, body: JobIn, user: CurrentUser = Depends(require_role("recruiter")),
               db: Session = Depends(get_db)):
    job = _owned_job(db, job_id, user)
    for k, v in body.model_dump().items():
        setattr(job, k, v)
    db.commit()
    cache_bump("jobs")
    return job


@router.delete("/{job_id}", response_model=JobOut)
def close_job(job_id: int, user: CurrentUser = Depends(require_role("recruiter")), db: Session = Depends(get_db)):
    """Soft delete: closing keeps applications intact."""
    job = _owned_job(db, job_id, user)
    job.status = "closed"
    db.commit()
    cache_bump("jobs")
    return job


# Internal route: NOT exposed by the Ingress / nginx. Used by the applications service.
@app.get("/internal/jobs/{job_id}", response_model=JobInternal, tags=["internal"])
def internal_get_job(job_id: int, db: Session = Depends(get_db)):
    job = db.get(Job, job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    return job


app.include_router(router)
