from fastapi import APIRouter, Depends, HTTPException, status

from app.api.dependencies import get_candidate_job_service, get_job_application_service
from app.application.services.candidate_jobs import CandidateJobService
from app.application.services.jobs import JobApplicationService


router = APIRouter(prefix="/workspace", tags=["workspace"])

ENDED_STATUSES = {"Offer", "拒绝", "放弃", "无反馈"}


@router.get("/jobs")
def workspace_jobs(
    candidate_service: CandidateJobService = Depends(get_candidate_job_service),
    job_service: JobApplicationService = Depends(get_job_application_service),
) -> list[dict]:
    candidates = candidate_service.list_candidate_jobs()
    jobs_by_candidate = {job.candidate_job_id: job for job in job_service.list_jobs()}
    return [_workspace_job(candidate, jobs_by_candidate.get(candidate.id)) for candidate in candidates]


@router.get("/jobs/{candidate_job_id}")
def workspace_job_detail(
    candidate_job_id: int,
    candidate_service: CandidateJobService = Depends(get_candidate_job_service),
    job_service: JobApplicationService = Depends(get_job_application_service),
) -> dict:
    candidate = candidate_service.get_candidate_job(candidate_job_id)
    if candidate is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "candidate_job_not_found", "message": "候选岗位不存在", "details": {}},
        )
    job = next((item for item in job_service.list_jobs() if item.candidate_job_id == candidate_job_id), None)
    return {
        "candidate": candidate,
        "job": job,
        "interview_events": [] if job is None else job_service.list_interview_events(job.id),
        "question_sets": [] if job is None else job_service.list_interview_questions(job.id),
        "reviews": [] if job is None else job_service.list_interview_reviews(job.id),
    }


@router.get("/interviews")
def workspace_interviews(
    job_service: JobApplicationService = Depends(get_job_application_service),
) -> list[dict]:
    jobs_by_id = {job.id: job for job in job_service.list_jobs()}
    results: list[dict] = []
    for event in job_service.list_all_interview_events():
        job = jobs_by_id.get(event.job_application_id)
        if job is None:
            continue
        results.append({"event": event, "job": job})
    return results


def _workspace_job(candidate, job) -> dict:
    current_status = None if job is None else job.current_status.value
    return {
        "candidate_id": candidate.id,
        "job_id": None if job is None else job.id,
        "company": candidate.company,
        "job_title": candidate.job_title,
        "cities": candidate.cities,
        "job_directions": candidate.job_directions,
        "fit_score": candidate.fit_score,
        "priority": candidate.priority.value,
        "recommendation": candidate.admission_recommendation.value,
        "is_confirmed": candidate.is_confirmed,
        "current_status": current_status,
        "next_action": candidate.score_result.next_action if job is None else job.next_action,
        "is_ended": current_status in ENDED_STATUSES,
        "updated_at": candidate.updated_at if job is None else job.updated_at,
    }
