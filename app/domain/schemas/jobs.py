from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, Field, HttpUrl

from app.domain.enums import AdmissionRecommendation, InterviewEventResult, JobStatus, Priority, SyncAction


class ImportJobRequest(BaseModel):
    job_text: str = Field(min_length=20)
    job_url: HttpUrl | None = None
    source: str = "manual"
    search_batch: str | None = None


class ParsedJob(BaseModel):
    company: str
    job_title: str
    job_direction: list[str]
    city: list[str]
    job_type: str
    responsibilities: list[str]
    requirements: list[str]
    keywords: list[str]
    deadline: date | None = None
    jd_summary: str = Field(max_length=150)


class FilterResult(BaseModel):
    passed: bool
    excluded_reason: str | None = None
    filter_notes: list[str]


class ScoreResult(BaseModel):
    fit_score: int = Field(ge=0, le=100)
    priority: Priority
    resume_version: str
    recommendation: str
    strengths: list[str]
    risks: list[str]
    next_action: str


class CandidateJobCreate(BaseModel):
    search_batch: str | None = None
    source: str
    job_url: str | None = None
    job_text: str
    parsed_job: ParsedJob
    filter_result: FilterResult
    score_result: ScoreResult
    company: str
    job_title: str
    job_directions: list[str]
    cities: list[str]
    jd_summary: str
    fit_score: int
    priority: Priority
    admission_recommendation: AdmissionRecommendation
    excluded_reason: str | None = None
    is_confirmed: bool = False
    is_synced_to_main: bool = False


class CandidateJobDetail(BaseModel):
    id: int
    search_batch: str | None = None
    source: str
    job_url: str | None = None
    job_text: str
    company: str
    job_title: str
    job_directions: list[str]
    cities: list[str]
    jd_summary: str
    fit_score: int
    priority: Priority
    admission_recommendation: AdmissionRecommendation
    excluded_reason: str | None = None
    is_confirmed: bool
    is_synced_to_main: bool
    external_candidate_record_id: str | None = None
    parsed_job: ParsedJob
    filter_result: FilterResult
    score_result: ScoreResult
    created_at: datetime
    updated_at: datetime


class ImportJobResponse(BaseModel):
    candidate_job: CandidateJobDetail
    parsed_job: ParsedJob
    filter_result: FilterResult
    score_result: ScoreResult


class JobApplicationCreate(BaseModel):
    candidate_job_id: int
    company: str
    job_title: str
    job_directions: list[str]
    cities: list[str]
    job_url: str | None = None
    job_text: str
    jd_summary: str
    deadline: date | None = None
    fit_score: int
    priority: Priority
    recommended_resume_version: str
    current_status: JobStatus
    next_action: str | None = None
    final_result: str | None = None
    referral_notes: str | None = None
    notes: str | None = None


class JobApplicationDetail(BaseModel):
    id: int
    candidate_job_id: int
    company: str
    job_title: str
    job_directions: list[str]
    cities: list[str]
    job_url: str | None = None
    job_text: str
    jd_summary: str
    deadline: date | None = None
    fit_score: int
    priority: Priority
    recommended_resume_version: str
    current_status: JobStatus
    next_action: str | None = None
    final_result: str | None = None
    referral_notes: str | None = None
    notes: str | None = None
    external_main_record_id: str | None = None
    created_at: datetime
    updated_at: datetime


class ConfirmCandidateResponse(BaseModel):
    job: JobApplicationDetail


class UpdateJobStatusRequest(BaseModel):
    current_status: JobStatus
    next_action: str | None = None


class UpdateJobStatusResponse(BaseModel):
    job: JobApplicationDetail


class UpdateJobDetailsRequest(BaseModel):
    next_action: str | None = None
    notes: str | None = None


class InterviewQuestion(BaseModel):
    question: str
    intent: str


class InterviewQuestionResult(BaseModel):
    job_record_id: int
    round: str
    interviewer_type: str
    questions: list[InterviewQuestion]
    follow_ups: list[str]
    evaluation_dimensions: list[str]


class GenerateInterviewQuestionsRequest(BaseModel):
    round: str
    interviewer_type: str


class InterviewQuestionSetCreate(BaseModel):
    job_application_id: int
    round: str
    interviewer_type: str
    result: InterviewQuestionResult


class InterviewQuestionSetDetail(BaseModel):
    id: int
    job_application_id: int
    round: str
    interviewer_type: str
    result: InterviewQuestionResult
    created_at: datetime


class GenerateInterviewQuestionsResponse(BaseModel):
    question_set: InterviewQuestionSetDetail


class CreateInterviewReviewRequest(BaseModel):
    round: str
    interviewer_type: str
    raw_questions: list[str]
    raw_answers: list[str]


class InterviewReviewItem(BaseModel):
    question: str = ""
    answer: str = ""
    notes: str = ""


class InterviewReviewDraftRequest(BaseModel):
    round: str = Field(min_length=1)
    interviewer_type: str = Field(min_length=1)
    items: list[InterviewReviewItem] = Field(default_factory=list)


class InterviewReviewResult(BaseModel):
    summary: str
    strengths: list[str] = Field(default_factory=list)
    exposed_issues: list[str]
    improvement_actions: list[str]
    next_actions: list[str] = Field(default_factory=list)


class InterviewReviewCreate(BaseModel):
    job_application_id: int
    round: str
    interviewer_type: str
    items: list[InterviewReviewItem]
    result: InterviewReviewResult | None = None
    status: str = "draft"


class InterviewReviewDetail(BaseModel):
    id: int
    job_application_id: int
    round: str
    interviewer_type: str
    items: list[InterviewReviewItem]
    result: InterviewReviewResult | None = None
    status: str
    created_at: datetime
    updated_at: datetime


class CreateInterviewReviewResponse(BaseModel):
    review: InterviewReviewDetail


class InterviewEventCreateRequest(BaseModel):
    round: str = Field(min_length=1)
    scheduled_at: datetime | None = None
    interviewer_type: str = Field(min_length=1)
    result: InterviewEventResult = InterviewEventResult.SCHEDULED
    notes: str | None = None


class InterviewEventUpdateRequest(BaseModel):
    round: str | None = None
    scheduled_at: datetime | None = None
    interviewer_type: str | None = None
    result: InterviewEventResult | None = None
    notes: str | None = None


class InterviewEventDetail(BaseModel):
    id: int
    job_application_id: int
    round: str
    scheduled_at: datetime | None = None
    interviewer_type: str
    result: InterviewEventResult
    notes: str | None = None
    created_at: datetime
    updated_at: datetime


class SyncEventCreate(BaseModel):
    entity_type: str
    entity_id: int
    sink_type: str
    action: SyncAction
    success: bool
    error_message: str | None = None
    payload: dict[str, Any] = Field(default_factory=dict)

    @classmethod
    def success(
        cls,
        entity_type: str,
        entity_id: int,
        sink_type: str,
        action: SyncAction,
        payload: dict[str, Any] | None = None,
    ) -> "SyncEventCreate":
        return cls(
            entity_type=entity_type,
            entity_id=entity_id,
            sink_type=sink_type,
            action=action,
            success=True,
            payload=payload or {},
        )

    @classmethod
    def failure(
        cls,
        entity_type: str,
        entity_id: int,
        sink_type: str,
        action: SyncAction,
        error_message: str,
        payload: dict[str, Any] | None = None,
    ) -> "SyncEventCreate":
        return cls(
            entity_type=entity_type,
            entity_id=entity_id,
            sink_type=sink_type,
            action=action,
            success=False,
            error_message=error_message,
            payload=payload or {},
        )
