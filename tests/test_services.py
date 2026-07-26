import tempfile
import unittest
from pathlib import Path

from app.application.services.candidate_jobs import CandidateJobService
from app.application.services.jobs import JobApplicationService
from app.application.services.profile import ProfileService
from app.domain.schemas.jobs import (
    CreateInterviewReviewRequest,
    GenerateInterviewQuestionsRequest,
    ImportJobRequest,
    UpdateJobStatusRequest,
)
from app.infrastructure.config.settings import get_settings
from app.infrastructure.db.database import Database
from app.infrastructure.llm.mock import MockLLMProvider
from app.infrastructure.repositories.sqlite import (
    SQLiteCandidateJobRepository,
    SQLiteInterviewArtifactRepository,
    SQLiteJobApplicationRepository,
    SQLiteProfileRepository,
    SQLiteSyncEventRepository,
)
from app.infrastructure.sinks.local import LocalSpreadsheetSink


class ServicesTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Database(str(Path(self.temp_dir.name) / "test.db"))
        self.database.initialize()

        settings = get_settings()
        profile_repository = SQLiteProfileRepository(self.database)
        self.profile_service = ProfileService(profile_repository, settings.default_profile())
        self.candidate_service = CandidateJobService(
            profile_service=self.profile_service,
            candidate_repository=SQLiteCandidateJobRepository(self.database),
            sync_event_repository=SQLiteSyncEventRepository(self.database),
            llm_provider=MockLLMProvider(),
            spreadsheet_sink=LocalSpreadsheetSink(),
        )
        self.job_service = JobApplicationService(
            candidate_repository=SQLiteCandidateJobRepository(self.database),
            job_repository=SQLiteJobApplicationRepository(self.database),
            interview_repository=SQLiteInterviewArtifactRepository(self.database),
            sync_event_repository=SQLiteSyncEventRepository(self.database),
            llm_provider=MockLLMProvider(),
            spreadsheet_sink=LocalSpreadsheetSink(),
        )

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_import_and_confirm_job(self) -> None:
        response = self.candidate_service.import_job(
            ImportJobRequest(
                job_text="字节跳动 2026秋招 AI产品经理 工作地点上海。岗位职责：负责 AI 产品规划和需求分析。岗位要求：理解大模型、Agent、数据分析。",
                source="manual",
                search_batch="manual-2026-07-15",
            )
        )
        self.assertEqual(response.candidate_job.company, "字节")
        self.assertGreaterEqual(response.score_result.fit_score, 70)

        confirm_response = self.job_service.confirm_candidate_job(response.candidate_job.id)
        self.assertEqual(confirm_response.job.company, "字节")
        self.assertEqual(confirm_response.job.current_status, "待评估")

    def test_status_questions_and_review(self) -> None:
        response = self.candidate_service.import_job(
            ImportJobRequest(
                job_text="字节 2026秋招 AI产品经理 工作地点上海。岗位职责：负责 AI 产品规划和需求分析。岗位要求：理解大模型、Agent、数据分析。",
                source="manual",
            )
        )
        job = self.job_service.confirm_candidate_job(response.candidate_job.id).job

        updated = self.job_service.update_job_status(
            job.id,
            UpdateJobStatusRequest(current_status="待投递"),
        )
        self.assertEqual(updated.job.current_status, "待投递")

        question_set = self.job_service.generate_interview_questions(
            job.id,
            GenerateInterviewQuestionsRequest(round="一面", interviewer_type="业务"),
        )
        self.assertEqual(question_set.question_set.round, "一面")
        self.assertGreaterEqual(len(question_set.question_set.result.questions), 1)

        review = self.job_service.create_interview_review(
            job.id,
            CreateInterviewReviewRequest(
                round="一面",
                interviewer_type="业务",
                raw_questions=["请介绍项目"],
                raw_answers=["我负责了一个 AI 产品项目"],
            ),
        )
        self.assertEqual(review.review.round, "一面")
        self.assertGreaterEqual(len(review.review.result.improvement_actions), 1)


if __name__ == "__main__":
    unittest.main()
