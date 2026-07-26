from abc import ABC, abstractmethod

from app.domain.schemas.jobs import (
    CreateInterviewReviewRequest,
    FilterResult,
    GenerateInterviewQuestionsRequest,
    ImportJobRequest,
    InterviewQuestionResult,
    InterviewReviewResult,
    ParsedJob,
    ScoreResult,
)
from app.domain.schemas.profile import Profile


class LLMProvider(ABC):
    @abstractmethod
    def parse_job_description(self, payload: ImportJobRequest) -> ParsedJob:
        raise NotImplementedError

    @abstractmethod
    def score_job_fit(self, profile: Profile, parsed_job: ParsedJob, filter_result: FilterResult) -> ScoreResult:
        raise NotImplementedError

    @abstractmethod
    def generate_interview_questions(
        self,
        job,
        payload: GenerateInterviewQuestionsRequest,
    ) -> InterviewQuestionResult:
        raise NotImplementedError

    @abstractmethod
    def generate_interview_review(
        self,
        job,
        payload: CreateInterviewReviewRequest,
    ) -> InterviewReviewResult:
        raise NotImplementedError
