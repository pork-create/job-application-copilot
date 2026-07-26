from datetime import date, datetime

from pydantic import BaseModel, Field


class ResumeVersionDetail(BaseModel):
    id: int
    name: str
    description: str | None = None
    original_filename: str
    file_path: str
    file_size: int
    created_at: datetime


class ApplicationSubmissionCreate(BaseModel):
    resume_version_id: int
    submitted_on: date
    channel: str = Field(min_length=1)
    submission_url: str | None = None
    notes: str | None = None


class ApplicationSubmissionDetail(ApplicationSubmissionCreate):
    id: int
    job_application_id: int
    resume_name: str
    created_at: datetime
