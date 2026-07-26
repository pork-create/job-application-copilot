from fastapi import APIRouter, Depends, HTTPException, status

from app.api.dependencies import get_candidate_job_service, get_job_application_service
from app.application.services.candidate_jobs import CandidateJobService
from app.application.services.jobs import JobApplicationService
from app.domain.errors import AppError
from app.domain.schemas.jobs import CandidateJobDetail, ImportJobRequest, ImportJobResponse

router = APIRouter(prefix="/candidate-jobs", tags=["candidate-jobs"])


@router.post("/import", response_model=ImportJobResponse, status_code=status.HTTP_201_CREATED)
def import_candidate_job(
    payload: ImportJobRequest,
    service: CandidateJobService = Depends(get_candidate_job_service),
) -> ImportJobResponse:
    try:
        return service.import_job(payload)
    except AppError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.to_dict()) from exc


@router.get("", response_model=list[CandidateJobDetail])
def list_candidate_jobs(
    service: CandidateJobService = Depends(get_candidate_job_service),
) -> list[CandidateJobDetail]:
    return service.list_candidate_jobs()


@router.get("/{candidate_job_id}", response_model=CandidateJobDetail)
def get_candidate_job(
    candidate_job_id: int,
    service: CandidateJobService = Depends(get_candidate_job_service),
) -> CandidateJobDetail:
    candidate_job = service.get_candidate_job(candidate_job_id)
    if candidate_job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "candidate_job_not_found", "message": "候选岗位不存在", "details": {}},
        )
    return candidate_job


@router.delete("/{candidate_job_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_candidate_job(
    candidate_job_id: int,
    service: JobApplicationService = Depends(get_job_application_service),
) -> None:
    try:
        service.delete_candidate_job(candidate_job_id)
    except AppError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.to_dict()) from exc
