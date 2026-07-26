from app.domain.enums import JobStatus, SyncAction
from app.domain.errors import ConflictError, NotFoundError, ValidationError
from app.domain.schemas.jobs import (
    ConfirmCandidateResponse,
    CreateInterviewReviewRequest,
    CreateInterviewReviewResponse,
    GenerateInterviewQuestionsRequest,
    GenerateInterviewQuestionsResponse,
    InterviewEventCreateRequest,
    InterviewEventDetail,
    InterviewEventUpdateRequest,
    InterviewQuestionSetCreate,
    InterviewReviewCreate,
    InterviewReviewDetail,
    InterviewReviewDraftRequest,
    JobApplicationCreate,
    JobApplicationDetail,
    SyncEventCreate,
    UpdateJobStatusRequest,
    UpdateJobStatusResponse,
    UpdateJobDetailsRequest,
)
from app.infrastructure.llm.base import LLMProvider
from app.infrastructure.repositories.base import (
    CandidateJobRepository,
    InterviewArtifactRepository,
    JobApplicationRepository,
    SyncEventRepository,
)
from app.infrastructure.sinks.base import SpreadsheetSink


class JobApplicationService:
    def __init__(
        self,
        candidate_repository: CandidateJobRepository,
        job_repository: JobApplicationRepository,
        interview_repository: InterviewArtifactRepository,
        sync_event_repository: SyncEventRepository,
        llm_provider: LLMProvider,
        spreadsheet_sink: SpreadsheetSink,
    ) -> None:
        self.candidate_repository = candidate_repository
        self.job_repository = job_repository
        self.interview_repository = interview_repository
        self.sync_event_repository = sync_event_repository
        self.llm_provider = llm_provider
        self.spreadsheet_sink = spreadsheet_sink

    def confirm_candidate_job(self, candidate_job_id: int) -> ConfirmCandidateResponse:
        candidate = self.candidate_repository.get_by_id(candidate_job_id)
        if candidate is None:
            raise NotFoundError("candidate_job_not_found", "候选岗位不存在")
        if candidate.is_confirmed:
            raise ConflictError("candidate_job_already_confirmed", "候选岗位已经确认过")

        job = self.job_repository.create(
            JobApplicationCreate(
                candidate_job_id=candidate.id,
                company=candidate.company,
                job_title=candidate.job_title,
                job_directions=candidate.job_directions,
                cities=candidate.cities,
                job_url=candidate.job_url,
                job_text=candidate.job_text,
                jd_summary=candidate.jd_summary,
                deadline=candidate.parsed_job.deadline,
                fit_score=candidate.fit_score,
                priority=candidate.priority,
                recommended_resume_version=candidate.score_result.resume_version,
                current_status=JobStatus.TO_EVALUATE,
                next_action=candidate.score_result.next_action,
                final_result=None,
                referral_notes=None,
                notes=None,
            )
        )
        self.candidate_repository.mark_confirmed(candidate.id, job.id)

        try:
            external_id = self.spreadsheet_sink.insert_main_job(job)
            self.job_repository.set_external_main_record_id(job.id, external_id)
            self.sync_event_repository.create(
                SyncEventCreate.success(
                    entity_type="job_application",
                    entity_id=job.id,
                    action=SyncAction.INSERT_MAIN_JOB,
                    sink_type=self.spreadsheet_sink.sink_type,
                    payload={"external_id": external_id},
                )
            )
        except Exception as exc:
            self.sync_event_repository.create(
                SyncEventCreate.failure(
                    entity_type="job_application",
                    entity_id=job.id,
                    action=SyncAction.INSERT_MAIN_JOB,
                    sink_type=self.spreadsheet_sink.sink_type,
                    error_message=str(exc),
                )
            )

        created = self.get_job(job.id)
        if created is None:
            raise NotFoundError("job_not_found", "岗位不存在")
        return ConfirmCandidateResponse(job=created)

    def list_jobs(self) -> list[JobApplicationDetail]:
        return self.job_repository.list_all()

    def get_job(self, job_id: int) -> JobApplicationDetail | None:
        return self.job_repository.get_by_id(job_id)

    def delete_candidate_job(self, candidate_job_id: int) -> None:
        candidate = self.candidate_repository.get_by_id(candidate_job_id)
        if candidate is None:
            raise NotFoundError("candidate_job_not_found", "候选岗位不存在")
        self.job_repository.delete_candidate_job_data(candidate_job_id)

    def update_job_status(self, job_id: int, payload: UpdateJobStatusRequest) -> UpdateJobStatusResponse:
        job = self.get_job(job_id)
        if job is None:
            raise NotFoundError("job_not_found", "岗位不存在")

        self._validate_status_transition(job.current_status, payload.current_status)
        next_action = payload.next_action or self._derive_next_action(payload.current_status)
        self.job_repository.update_status(job_id, payload.current_status.value, next_action)

        updated = self.get_job(job_id)
        if updated is None:
            raise NotFoundError("job_not_found", "岗位不存在")

        try:
            external_id = self.spreadsheet_sink.update_main_job_status(updated)
            self.sync_event_repository.create(
                SyncEventCreate.success(
                    entity_type="job_application",
                    entity_id=job_id,
                    action=SyncAction.UPDATE_MAIN_JOB_STATUS,
                    sink_type=self.spreadsheet_sink.sink_type,
                    payload={"external_id": external_id, "status": updated.current_status.value},
                )
            )
        except Exception as exc:
            self.sync_event_repository.create(
                SyncEventCreate.failure(
                    entity_type="job_application",
                    entity_id=job_id,
                    action=SyncAction.UPDATE_MAIN_JOB_STATUS,
                    sink_type=self.spreadsheet_sink.sink_type,
                    error_message=str(exc),
                )
            )
        return UpdateJobStatusResponse(job=updated)

    def update_job_details(self, job_id: int, payload: UpdateJobDetailsRequest) -> UpdateJobStatusResponse:
        self._require_job(job_id)
        self.job_repository.update_details(job_id, payload.next_action, payload.notes)
        updated = self.get_job(job_id)
        if updated is None:
            raise NotFoundError("job_not_found", "岗位不存在")
        return UpdateJobStatusResponse(job=updated)

    def generate_interview_questions(
        self,
        job_id: int,
        payload: GenerateInterviewQuestionsRequest,
    ) -> GenerateInterviewQuestionsResponse:
        job = self.get_job(job_id)
        if job is None:
            raise NotFoundError("job_not_found", "岗位不存在")

        result = self.llm_provider.generate_interview_questions(job, payload)
        question_set = self.interview_repository.create_question_set(
            InterviewQuestionSetCreate(
                job_application_id=job.id,
                round=payload.round,
                interviewer_type=payload.interviewer_type,
                result=result,
            )
        )
        return GenerateInterviewQuestionsResponse(question_set=question_set)

    def create_interview_review(
        self,
        job_id: int,
        payload: CreateInterviewReviewRequest,
    ) -> CreateInterviewReviewResponse:
        job = self.get_job(job_id)
        if job is None:
            raise NotFoundError("job_not_found", "岗位不存在")
        if len(payload.raw_questions) != len(payload.raw_answers):
            raise ValidationError("review_length_mismatch", "问题数量和回答数量必须一致")

        result = self.llm_provider.generate_interview_review(job, payload)
        review = self.interview_repository.create_review(
            InterviewReviewCreate(
                job_application_id=job.id,
                round=payload.round,
                interviewer_type=payload.interviewer_type,
                items=[
                    {"question": question, "answer": payload.raw_answers[index], "notes": ""}
                    for index, question in enumerate(payload.raw_questions)
                ],
                result=result,
                status="generated",
            )
        )

        try:
            external_id = self.spreadsheet_sink.insert_interview_review(review)
            self.sync_event_repository.create(
                SyncEventCreate.success(
                    entity_type="interview_review",
                    entity_id=review.id,
                    action=SyncAction.INSERT_INTERVIEW_REVIEW,
                    sink_type=self.spreadsheet_sink.sink_type,
                    payload={"external_id": external_id},
                )
            )
        except Exception as exc:
            self.sync_event_repository.create(
                SyncEventCreate.failure(
                    entity_type="interview_review",
                    entity_id=review.id,
                    action=SyncAction.INSERT_INTERVIEW_REVIEW,
                    sink_type=self.spreadsheet_sink.sink_type,
                    error_message=str(exc),
                )
            )
        return CreateInterviewReviewResponse(review=review)

    def create_interview_review_draft(
        self,
        job_id: int,
        payload: InterviewReviewDraftRequest,
    ) -> CreateInterviewReviewResponse:
        job = self._require_job(job_id)
        review = self.interview_repository.create_review(
            InterviewReviewCreate(
                job_application_id=job.id,
                round=payload.round,
                interviewer_type=payload.interviewer_type,
                items=payload.items,
            )
        )
        return CreateInterviewReviewResponse(review=review)

    def update_interview_review(
        self,
        job_id: int,
        review_id: int,
        payload: InterviewReviewDraftRequest,
    ) -> CreateInterviewReviewResponse:
        review = self._require_review(job_id, review_id)
        updated_review = self.interview_repository.update_review(
            review_id,
            InterviewReviewCreate(
                job_application_id=job_id,
                round=payload.round,
                interviewer_type=payload.interviewer_type,
                items=payload.items,
                result=review.result,
                status="stale" if review.result else "draft",
            ),
        )
        return CreateInterviewReviewResponse(review=updated_review)

    def generate_interview_review(
        self,
        job_id: int,
        review_id: int,
    ) -> CreateInterviewReviewResponse:
        job = self._require_job(job_id)
        review = self._require_review(job_id, review_id)
        complete_items = [item for item in review.items if item.question.strip() and item.answer.strip()]
        if not complete_items:
            raise ValidationError("review_has_no_complete_items", "请至少填写一组完整的面试问题和回答后再生成复盘")
        result = self.llm_provider.generate_interview_review(
            job,
            CreateInterviewReviewRequest(
                round=review.round,
                interviewer_type=review.interviewer_type,
                raw_questions=[item.question for item in complete_items],
                raw_answers=[item.answer for item in complete_items],
            ),
        )
        generated_review = self.interview_repository.update_review(
            review_id,
            InterviewReviewCreate(
                job_application_id=job_id,
                round=review.round,
                interviewer_type=review.interviewer_type,
                items=review.items,
                result=result,
                status="generated",
            ),
        )
        try:
            external_id = self.spreadsheet_sink.insert_interview_review(generated_review)
            self.sync_event_repository.create(
                SyncEventCreate.success(
                    entity_type="interview_review",
                    entity_id=generated_review.id,
                    action=SyncAction.INSERT_INTERVIEW_REVIEW,
                    sink_type=self.spreadsheet_sink.sink_type,
                    payload={"external_id": external_id},
                )
            )
        except Exception as exc:
            self.sync_event_repository.create(
                SyncEventCreate.failure(
                    entity_type="interview_review",
                    entity_id=generated_review.id,
                    action=SyncAction.INSERT_INTERVIEW_REVIEW,
                    sink_type=self.spreadsheet_sink.sink_type,
                    error_message=str(exc),
                )
            )
        return CreateInterviewReviewResponse(review=generated_review)

    def _require_review(self, job_id: int, review_id: int) -> InterviewReviewDetail:
        review = self.interview_repository.get_review(review_id)
        if review is None or review.job_application_id != job_id:
            raise NotFoundError("interview_review_not_found", "面试复盘不存在")
        return review

    def list_interview_questions(self, job_id: int):
        self._require_job(job_id)
        return self.interview_repository.list_question_sets(job_id)

    def list_interview_reviews(self, job_id: int):
        self._require_job(job_id)
        return self.interview_repository.list_reviews(job_id)

    def list_interview_events(self, job_id: int) -> list[InterviewEventDetail]:
        self._require_job(job_id)
        return self.interview_repository.list_events(job_id)

    def list_all_interview_events(self) -> list[InterviewEventDetail]:
        return self.interview_repository.list_events()

    def create_interview_event(
        self,
        job_id: int,
        payload: InterviewEventCreateRequest,
    ) -> InterviewEventDetail:
        self._require_job(job_id)
        return self.interview_repository.create_event(job_id, payload)

    def update_interview_event(
        self,
        job_id: int,
        event_id: int,
        payload: InterviewEventUpdateRequest,
    ) -> InterviewEventDetail:
        self._require_job(job_id)
        event = self.interview_repository.get_event(event_id)
        if event is None or event.job_application_id != job_id:
            raise NotFoundError("interview_event_not_found", "面试事件不存在")
        return self.interview_repository.update_event(event_id, payload)

    def _require_job(self, job_id: int) -> JobApplicationDetail:
        job = self.get_job(job_id)
        if job is None:
            raise NotFoundError("job_not_found", "岗位不存在")
        return job

    def _validate_status_transition(self, old_status: JobStatus, new_status: JobStatus) -> None:
        if old_status == new_status:
            return

        allowed = {
            JobStatus.TO_EVALUATE: {JobStatus.TO_APPLY, JobStatus.ABANDONED},
            JobStatus.TO_APPLY: {JobStatus.APPLIED, JobStatus.ABANDONED},
            JobStatus.APPLIED: {JobStatus.ASSESSMENT, JobStatus.FIRST_ROUND, JobStatus.NO_FEEDBACK, JobStatus.REJECTED},
            JobStatus.ASSESSMENT: {JobStatus.FIRST_ROUND, JobStatus.REJECTED, JobStatus.NO_FEEDBACK},
            JobStatus.FIRST_ROUND: {JobStatus.SECOND_ROUND, JobStatus.FINAL_BUSINESS, JobStatus.HR_ROUND, JobStatus.REJECTED},
            JobStatus.SECOND_ROUND: {JobStatus.FINAL_BUSINESS, JobStatus.HR_ROUND, JobStatus.REJECTED},
            JobStatus.FINAL_BUSINESS: {JobStatus.HR_ROUND, JobStatus.OFFER, JobStatus.REJECTED},
            JobStatus.HR_ROUND: {JobStatus.OFFER, JobStatus.REJECTED},
            JobStatus.OFFER: set(),
            JobStatus.REJECTED: set(),
            JobStatus.ABANDONED: set(),
            JobStatus.NO_FEEDBACK: {JobStatus.ABANDONED},
        }
        if new_status not in allowed.get(old_status, set()):
            raise ConflictError(
                "invalid_job_status_transition",
                "岗位状态流转不合法",
                {"from": old_status.value, "to": new_status.value},
            )

    def _derive_next_action(self, status: JobStatus) -> str | None:
        mapping = {
            JobStatus.TO_APPLY: "整理定制化简历并尽快投递",
            JobStatus.APPLIED: "记录投递时间并准备笔试或首轮面试材料",
            JobStatus.ASSESSMENT: "准备常见测评题和限时笔试场景",
            JobStatus.FIRST_ROUND: "准备项目经历、指标拆解和岗位动机",
            JobStatus.SECOND_ROUND: "补充业务理解和方案取舍案例",
            JobStatus.FINAL_BUSINESS: "聚焦业务价值、资源取舍和跨团队推进",
            JobStatus.HR_ROUND: "准备薪资、地点、到岗时间和稳定性表达",
            JobStatus.OFFER: "跟进 offer 细节并评估是否接受",
            JobStatus.REJECTED: "记录拒绝原因并复盘薄弱环节",
            JobStatus.ABANDONED: "标记放弃原因，避免重复投入",
            JobStatus.NO_FEEDBACK: "设置跟进提醒，避免长时间悬空",
        }
        return mapping.get(status)
