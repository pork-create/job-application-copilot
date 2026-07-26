from app.domain.errors import NotFoundError, ValidationError
from app.domain.schemas.resumes import ApplicationSubmissionCreate
from app.infrastructure.repositories.sqlite import SQLiteJobApplicationRepository, SQLiteResumeRepository


class ResumeService:
    def __init__(self, repository: SQLiteResumeRepository, job_repository: SQLiteJobApplicationRepository, storage) -> None:
        self.repository = repository
        self.job_repository = job_repository
        self.storage = storage

    def upload_pdf(self, content: bytes, content_type: str, original_filename: str, name: str, description: str | None):
        if content_type != "application/pdf" or not content.startswith(b"%PDF"):
            raise ValidationError("invalid_resume_file", "仅支持 PDF 简历文件")
        if len(content) > 10 * 1024 * 1024:
            raise ValidationError("resume_file_too_large", "简历文件不能超过 10 MB")
        if not name.strip():
            raise ValidationError("resume_name_required", "请填写简历版本名称")
        file_path = self.storage.upload(content, original_filename or "resume.pdf")
        return self.repository.create_version(name.strip(), description, original_filename or "resume.pdf", file_path, len(content))

    def download_content(self, version_id: int) -> tuple[bytes, str]:
        version = self.repository.get_version(version_id)
        if version is None:
            raise NotFoundError("resume_version_not_found", "简历版本不存在")
        try:
            return self.storage.download(version.file_path), version.original_filename
        except FileNotFoundError as exc:
            raise NotFoundError("resume_file_not_found", "简历文件不存在")
        except Exception as exc:
            raise NotFoundError("resume_file_not_found", "简历文件不存在") from exc

    def delete_version(self, version_id: int) -> None:
        try:
            relative_path = self.repository.delete_version(version_id)
        except ValueError as exc:
            raise ValidationError("resume_version_in_use", "该简历已有关联投递记录，无法删除") from exc
        if relative_path is None:
            raise NotFoundError("resume_version_not_found", "简历版本不存在")
        self.storage.delete(relative_path)

    def create_submission(self, job_id: int, payload: ApplicationSubmissionCreate):
        if self.job_repository.get_by_id(job_id) is None:
            raise NotFoundError("job_not_found", "岗位不存在")
        if self.repository.get_version(payload.resume_version_id) is None:
            raise NotFoundError("resume_version_not_found", "简历版本不存在")
        return self.repository.create_submission(job_id, payload)

    def list_submissions(self, job_id: int):
        if self.job_repository.get_by_id(job_id) is None:
            raise NotFoundError("job_not_found", "岗位不存在")
        return self.repository.list_submissions(job_id)

    def delete_submission(self, job_id: int, submission_id: int) -> None:
        if not self.repository.delete_submission(job_id, submission_id):
            raise NotFoundError("application_submission_not_found", "投递记录不存在")
