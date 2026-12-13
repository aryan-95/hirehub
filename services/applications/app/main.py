from contextlib import asynccontextmanager
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, FastAPI, HTTPException
from prometheus_client import Counter
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from hirehub.config import settings
from hirehub.db import db_ready, get_db, init_db
from hirehub.events import publish
from hirehub.observability import setup_observability
from hirehub.security import CurrentUser, require_role

from .jobs_client import fetch_job
from .models import Application

settings.service_name = "applications"
APPS_CREATED = Counter("applications_created_total", "Applications submitted")
STATUS_CHANGES = Counter("application_status_changes_total", "Status changes", ["status"])
STATUSES = ("applied", "reviewing", "interview", "offered", "rejected")
Status = Literal["applied", "reviewing", "interview", "offered", "rejected"]


@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.auto_migrate:
        init_db()
    yield


app = FastAPI(title="HireHub Applications Service", lifespan=lifespan)
setup_observability(app, {"database": db_ready})
router = APIRouter(prefix="/api/applications", tags=["applications"])


class ApplyIn(BaseModel):
    job_id: int
    cover_letter: str = Field("", max_length=3000)


class StatusIn(BaseModel):
    status: Status


class ApplicationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    job_id: int
    job_title: str
    company: str
    candidate_name: str
    candidate_email: str
    cover_letter: str
    status: str
    created_at: datetime
    updated_at: datetime


@router.post("", response_model=ApplicationOut, status_code=201)
def apply(body: ApplyIn, user: CurrentUser = Depends(require_role("candidate")), db: Session = Depends(get_db)):
    job = fetch_job(body.job_id)
    if job is None:
        raise HTTPException(404, "Job not found")
    if job["status"] != "open":
        raise HTTPException(409, "This job is closed")
    if db.scalar(select(Application.id).where(Application.job_id == body.job_id, Application.candidate_id == user.id)):
        raise HTTPException(409, "You already applied to this job")
    app_row = Application(
        job_id=job["id"], job_title=job["title"], company=job["company"],
        recruiter_id=job["recruiter_id"], recruiter_email=job["recruiter_email"],
        candidate_id=user.id, candidate_email=user.email, candidate_name=user.name,
        cover_letter=body.cover_letter.strip(), status="applied",
    )
    db.add(app_row)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "You already applied to this job")
    APPS_CREATED.inc()
    publish("application.created", {
        "application_id": app_row.id, "job_title": app_row.job_title, "company": app_row.company,
        "candidate_name": app_row.candidate_name, "candidate_email": app_row.candidate_email,
        "recruiter_email": app_row.recruiter_email,
    })
    return app_row


@router.get("/mine", response_model=list[ApplicationOut])
def my_applications(user: CurrentUser = Depends(require_role("candidate")), db: Session = Depends(get_db)):
    return db.scalars(select(Application).where(Application.candidate_id == user.id)
                      .order_by(Application.created_at.desc())).all()


@router.get("/stats")
def stats(user: CurrentUser = Depends(require_role("recruiter")), db: Session = Depends(get_db)):
    by_status = {s: 0 for s in STATUSES}
    for status, n in db.execute(select(Application.status, func.count()).where(
            Application.recruiter_id == user.id).group_by(Application.status)):
        by_status[status] = n
    by_job = {str(j): n for j, n in db.execute(select(Application.job_id, func.count()).where(
        Application.recruiter_id == user.id).group_by(Application.job_id))}
    return {"total": sum(by_status.values()), "by_status": by_status, "by_job": by_job}


@router.get("/job/{job_id}", response_model=list[ApplicationOut])
def job_applications(job_id: int, user: CurrentUser = Depends(require_role("recruiter")),
                     db: Session = Depends(get_db)):
    return db.scalars(select(Application).where(Application.job_id == job_id, Application.recruiter_id == user.id)
                      .order_by(Application.created_at.desc())).all()


@router.patch("/{application_id}/status", response_model=ApplicationOut)
def update_status(application_id: int, body: StatusIn, user: CurrentUser = Depends(require_role("recruiter")),
                  db: Session = Depends(get_db)):
    row = db.get(Application, application_id)
    if not row or row.recruiter_id != user.id:
        raise HTTPException(404, "Application not found")
    if row.status != body.status:
        row.status = body.status
        db.commit()
        STATUS_CHANGES.labels(body.status).inc()
        publish("application.status_changed", {
            "application_id": row.id, "job_title": row.job_title, "company": row.company,
            "candidate_name": row.candidate_name, "candidate_email": row.candidate_email, "status": row.status,
        })
    return row


app.include_router(router)
