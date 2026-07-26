from abc import ABC, abstractmethod

from app.domain.schemas.jobs import (
    CandidateJobCreate,
    CandidateJobDetail,
    InterviewQuestionSetCreate,
    InterviewQuestionSetDetail,
    InterviewEventCreateRequest,
    InterviewEventDetail,
    InterviewEventUpdateRequest,
    InterviewReviewCreate,
    InterviewReviewDetail,
    JobApplicationCreate,
    JobApplicationDetail,
    SyncEventCreate,
)
from app.domain.schemas.profile import Profile


class ProfileRepository(ABC):
    @abstractmethod
    def get(self) -> Profile | None:
        raise NotImplementedError

    @abstractmethod
    def save(self, profile: Profile) -> None:
        raise NotImplementedError


class CandidateJobRepository(ABC):
    @abstractmethod
    def create(self, payload: CandidateJobCreate):
        raise NotImplementedError

    @abstractmethod
    def list_all(self) -> list[CandidateJobDetail]:
        raise NotImplementedError

    @abstractmethod
    def get_by_id(self, candidate_job_id: int) -> CandidateJobDetail | None:
        raise NotImplementedError

    @abstractmethod
    def mark_confirmed(self, candidate_job_id: int, main_job_id: int) -> None:
        raise NotImplementedError

    @abstractmethod
    def set_external_candidate_record_id(self, candidate_job_id: int, external_id: str) -> None:
        raise NotImplementedError


class JobApplicationRepository(ABC):
    @abstractmethod
    def create(self, payload: JobApplicationCreate):
        raise NotImplementedError

    @abstractmethod
    def list_all(self) -> list[JobApplicationDetail]:
        raise NotImplementedError

    @abstractmethod
    def get_by_id(self, job_id: int) -> JobApplicationDetail | None:
        raise NotImplementedError

    @abstractmethod
    def set_external_main_record_id(self, job_id: int, external_id: str) -> None:
        raise NotImplementedError

    @abstractmethod
    def update_status(self, job_id: int, status: str, next_action: str | None) -> None:
        raise NotImplementedError

    @abstractmethod
    def update_details(self, job_id: int, next_action: str | None, notes: str | None) -> None:
        raise NotImplementedError

    @abstractmethod
    def delete_candidate_job_data(self, candidate_job_id: int) -> None:
        raise NotImplementedError


class InterviewArtifactRepository(ABC):
    @abstractmethod
    def create_question_set(self, payload: InterviewQuestionSetCreate) -> InterviewQuestionSetDetail:
        raise NotImplementedError

    @abstractmethod
    def create_review(self, payload: InterviewReviewCreate) -> InterviewReviewDetail:
        raise NotImplementedError

    @abstractmethod
    def get_review(self, review_id: int) -> InterviewReviewDetail | None:
        raise NotImplementedError

    @abstractmethod
    def update_review(self, review_id: int, payload: InterviewReviewCreate) -> InterviewReviewDetail:
        raise NotImplementedError

    @abstractmethod
    def list_question_sets(self, job_id: int) -> list[InterviewQuestionSetDetail]:
        raise NotImplementedError

    @abstractmethod
    def list_reviews(self, job_id: int) -> list[InterviewReviewDetail]:
        raise NotImplementedError

    @abstractmethod
    def create_event(self, job_id: int, payload: InterviewEventCreateRequest) -> InterviewEventDetail:
        raise NotImplementedError

    @abstractmethod
    def list_events(self, job_id: int | None = None) -> list[InterviewEventDetail]:
        raise NotImplementedError

    @abstractmethod
    def get_event(self, event_id: int) -> InterviewEventDetail | None:
        raise NotImplementedError

    @abstractmethod
    def update_event(self, event_id: int, payload: InterviewEventUpdateRequest) -> InterviewEventDetail:
        raise NotImplementedError


class SyncEventRepository(ABC):
    @abstractmethod
    def create(self, payload: SyncEventCreate) -> None:
        raise NotImplementedError
