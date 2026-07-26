from fastapi import APIRouter, Depends, HTTPException, status

from app.api.dependencies import get_job_application_service
from app.application.services.jobs import JobApplicationService
from app.domain.errors import AppError
from app.domain.schemas.jobs import (
    ConfirmCandidateResponse,
    CreateInterviewReviewResponse,
    GenerateInterviewQuestionsRequest,
    GenerateInterviewQuestionsResponse,
    InterviewEventCreateRequest,
    InterviewEventDetail,
    InterviewEventUpdateRequest,
    InterviewQuestionSetDetail,
    InterviewReviewDraftRequest,
    InterviewReviewDetail,
    JobApplicationDetail,
    UpdateJobStatusRequest,
    UpdateJobStatusResponse,
    UpdateJobDetailsRequest,
)

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.post("/from-candidate/{candidate_job_id}", response_model=ConfirmCandidateResponse)
def confirm_candidate_job(
    candidate_job_id: int,
    service: JobApplicationService = Depends(get_job_application_service),
) -> ConfirmCandidateResponse:
    try:
        return service.confirm_candidate_job(candidate_job_id)
    except AppError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.to_dict()) from exc


@router.get("", response_model=list[JobApplicationDetail])
def list_jobs(
    service: JobApplicationService = Depends(get_job_application_service),
) -> list[JobApplicationDetail]:
    return service.list_jobs()


@router.get("/{job_id}", response_model=JobApplicationDetail)
def get_job(
    job_id: int,
    service: JobApplicationService = Depends(get_job_application_service),
) -> JobApplicationDetail:
    job = service.get_job(job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "job_not_found", "message": "岗位不存在", "details": {}},
        )
    return job


@router.patch("/{job_id}/status", response_model=UpdateJobStatusResponse)
def update_job_status(
    job_id: int,
    payload: UpdateJobStatusRequest,
    service: JobApplicationService = Depends(get_job_application_service),
) -> UpdateJobStatusResponse:
    try:
        return service.update_job_status(job_id, payload)
    except AppError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.to_dict()) from exc


@router.patch("/{job_id}/details", response_model=UpdateJobStatusResponse)
def update_job_details(
    job_id: int,
    payload: UpdateJobDetailsRequest,
    service: JobApplicationService = Depends(get_job_application_service),
) -> UpdateJobStatusResponse:
    try:
        return service.update_job_details(job_id, payload)
    except AppError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.to_dict()) from exc


@router.post("/{job_id}/interview-questions", response_model=GenerateInterviewQuestionsResponse)
def generate_interview_questions(
    job_id: int,
    payload: GenerateInterviewQuestionsRequest,
    service: JobApplicationService = Depends(get_job_application_service),
) -> GenerateInterviewQuestionsResponse:
    try:
        return service.generate_interview_questions(job_id, payload)
    except AppError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.to_dict()) from exc


@router.post("/{job_id}/interview-reviews", response_model=CreateInterviewReviewResponse)
def create_interview_review(
    job_id: int,
    payload: InterviewReviewDraftRequest,
    service: JobApplicationService = Depends(get_job_application_service),
) -> CreateInterviewReviewResponse:
    try:
        return service.create_interview_review_draft(job_id, payload)
    except AppError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.to_dict()) from exc


@router.patch("/{job_id}/interview-reviews/{review_id}", response_model=CreateInterviewReviewResponse)
def update_interview_review(
    job_id: int,
    review_id: int,
    payload: InterviewReviewDraftRequest,
    service: JobApplicationService = Depends(get_job_application_service),
) -> CreateInterviewReviewResponse:
    try:
        return service.update_interview_review(job_id, review_id, payload)
    except AppError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.to_dict()) from exc


@router.post("/{job_id}/interview-reviews/{review_id}/generate", response_model=CreateInterviewReviewResponse)
def generate_interview_review(
    job_id: int,
    review_id: int,
    service: JobApplicationService = Depends(get_job_application_service),
) -> CreateInterviewReviewResponse:
    try:
        return service.generate_interview_review(job_id, review_id)
    except AppError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.to_dict()) from exc


@router.get("/{job_id}/interview-questions", response_model=list[InterviewQuestionSetDetail])
def list_interview_questions(
    job_id: int,
    service: JobApplicationService = Depends(get_job_application_service),
) -> list[InterviewQuestionSetDetail]:
    try:
        return service.list_interview_questions(job_id)
    except AppError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.to_dict()) from exc


@router.get("/{job_id}/interview-reviews", response_model=list[InterviewReviewDetail])
def list_interview_reviews(
    job_id: int,
    service: JobApplicationService = Depends(get_job_application_service),
) -> list[InterviewReviewDetail]:
    try:
        return service.list_interview_reviews(job_id)
    except AppError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.to_dict()) from exc


@router.get("/{job_id}/interview-events", response_model=list[InterviewEventDetail])
def list_interview_events(
    job_id: int,
    service: JobApplicationService = Depends(get_job_application_service),
) -> list[InterviewEventDetail]:
    try:
        return service.list_interview_events(job_id)
    except AppError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.to_dict()) from exc


@router.post("/{job_id}/interview-events", response_model=InterviewEventDetail, status_code=status.HTTP_201_CREATED)
def create_interview_event(
    job_id: int,
    payload: InterviewEventCreateRequest,
    service: JobApplicationService = Depends(get_job_application_service),
) -> InterviewEventDetail:
    try:
        return service.create_interview_event(job_id, payload)
    except AppError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.to_dict()) from exc


@router.patch("/{job_id}/interview-events/{event_id}", response_model=InterviewEventDetail)
def update_interview_event(
    job_id: int,
    event_id: int,
    payload: InterviewEventUpdateRequest,
    service: JobApplicationService = Depends(get_job_application_service),
) -> InterviewEventDetail:
    try:
        return service.update_interview_event(job_id, event_id, payload)
    except AppError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.to_dict()) from exc
