from fastapi import APIRouter, Body, Depends, HTTPException, Query, Request, Response, status
from fastapi.responses import Response

from app.api.dependencies import get_resume_service
from app.application.services.resumes import ResumeService
from app.domain.errors import AppError
from app.domain.schemas.resumes import ApplicationSubmissionCreate, ApplicationSubmissionDetail, ResumeVersionDetail


router = APIRouter(tags=["resumes"])


@router.get("/resumes", response_model=list[ResumeVersionDetail])
def list_resumes(service: ResumeService = Depends(get_resume_service)):
    return service.repository.list_versions()


@router.post("/resumes", response_model=ResumeVersionDetail, status_code=status.HTTP_201_CREATED)
async def upload_resume(
    request: Request,
    name: str = Query(min_length=1),
    description: str | None = Query(default=None),
    filename: str = Query(default="resume.pdf"),
    service: ResumeService = Depends(get_resume_service),
):
    try:
        return service.upload_pdf(await request.body(), request.headers.get("content-type", ""), filename, name, description)
    except AppError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.to_dict()) from exc


@router.get("/resumes/{version_id}/download")
def download_resume(version_id: int, service: ResumeService = Depends(get_resume_service)):
    try:
        content, filename = service.download_content(version_id)
        return Response(
            content=content,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
    except AppError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.to_dict()) from exc


@router.delete("/resumes/{version_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_resume(version_id: int, service: ResumeService = Depends(get_resume_service)) -> Response:
    try:
        service.delete_version(version_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    except AppError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.to_dict()) from exc


@router.get("/jobs/{job_id}/submissions", response_model=list[ApplicationSubmissionDetail])
def list_submissions(job_id: int, service: ResumeService = Depends(get_resume_service)):
    try:
        return service.list_submissions(job_id)
    except AppError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.to_dict()) from exc


@router.post("/jobs/{job_id}/submissions", response_model=ApplicationSubmissionDetail, status_code=status.HTTP_201_CREATED)
def create_submission(job_id: int, payload: ApplicationSubmissionCreate, service: ResumeService = Depends(get_resume_service)):
    try:
        return service.create_submission(job_id, payload)
    except AppError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.to_dict()) from exc


@router.delete("/jobs/{job_id}/submissions/{submission_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_submission(job_id: int, submission_id: int, service: ResumeService = Depends(get_resume_service)) -> Response:
    try:
        service.delete_submission(job_id, submission_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    except AppError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.to_dict()) from exc
