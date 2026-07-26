from abc import ABC, abstractmethod

from app.domain.schemas.jobs import CandidateJobDetail, JobApplicationDetail


class SpreadsheetSink(ABC):
    sink_type: str

    @abstractmethod
    def upsert_candidate_job(self, candidate_job: CandidateJobDetail) -> str:
        raise NotImplementedError

    @abstractmethod
    def insert_main_job(self, job: JobApplicationDetail) -> str:
        raise NotImplementedError

    @abstractmethod
    def update_main_job_status(self, job: JobApplicationDetail) -> str:
        raise NotImplementedError

    @abstractmethod
    def insert_interview_review(self, review) -> str:
        raise NotImplementedError
