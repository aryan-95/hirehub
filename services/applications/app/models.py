from datetime import datetime, timezone

from sqlalchemy import DateTime, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from hirehub.db import Base


def _now():
    return datetime.now(timezone.utc)


class Application(Base):
    __tablename__ = "applications"
    __table_args__ = (UniqueConstraint("job_id", "candidate_id", name="uq_job_candidate"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    job_id: Mapped[int] = mapped_column(Integer, index=True)
    job_title: Mapped[str] = mapped_column(String(120))  # snapshot: no cross-service joins
    company: Mapped[str] = mapped_column(String(80))
    recruiter_id: Mapped[int] = mapped_column(Integer, index=True)
    recruiter_email: Mapped[str] = mapped_column(String(255))
    candidate_id: Mapped[int] = mapped_column(Integer, index=True)
    candidate_email: Mapped[str] = mapped_column(String(255))
    candidate_name: Mapped[str] = mapped_column(String(100))
    cover_letter: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(20), default="applied", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)
