from app.application.services.profile import ProfileService
from app.domain.enums import AdmissionRecommendation, SyncAction
from app.domain.errors import NotFoundError
from app.domain.rules.filtering import evaluate_job_filter
from app.domain.rules.scoring import derive_recommendation
from app.domain.schemas.jobs import (
    CandidateJobCreate,
    CandidateJobDetail,
    ImportJobRequest,
    ImportJobResponse,
    SyncEventCreate,
)
from app.infrastructure.llm.base import LLMProvider
from app.infrastructure.repositories.base import CandidateJobRepository, SyncEventRepository
from app.infrastructure.sinks.base import SpreadsheetSink


class CandidateJobService:
    def __init__(
        self,
        profile_service: ProfileService,
        candidate_repository: CandidateJobRepository,
        sync_event_repository: SyncEventRepository,
        llm_provider: LLMProvider,
        spreadsheet_sink: SpreadsheetSink,
    ) -> None:
        self.profile_service = profile_service
        self.candidate_repository = candidate_repository
        self.sync_event_repository = sync_event_repository
        self.llm_provider = llm_provider
        self.spreadsheet_sink = spreadsheet_sink

    def import_job(self, payload: ImportJobRequest) -> ImportJobResponse:
        profile = self.profile_service.get_profile()
        parsed_job = self.llm_provider.parse_job_description(payload)
        filter_result = evaluate_job_filter(profile, parsed_job)
        score_result = self.llm_provider.score_job_fit(profile, parsed_job, filter_result)
        recommendation = derive_recommendation(filter_result, score_result.fit_score, profile.min_fit_score)

        candidate = self.candidate_repository.create(
            CandidateJobCreate(
                search_batch=payload.search_batch,
                source=payload.source,
                job_url=str(payload.job_url) if payload.job_url else None,
                job_text=payload.job_text,
                parsed_job=parsed_job,
                filter_result=filter_result,
                score_result=score_result,
                company=parsed_job.company,
                job_title=parsed_job.job_title,
                job_directions=parsed_job.job_direction,
                cities=parsed_job.city,
                jd_summary=parsed_job.jd_summary,
                fit_score=score_result.fit_score,
                priority=score_result.priority,
                admission_recommendation=recommendation,
                excluded_reason=filter_result.excluded_reason,
                is_confirmed=False,
                is_synced_to_main=False,
            )
        )

        try:
            external_id = self.spreadsheet_sink.upsert_candidate_job(candidate)
            self.candidate_repository.set_external_candidate_record_id(candidate.id, external_id)
            self.sync_event_repository.create(
                SyncEventCreate.success(
                    entity_type="candidate_job",
                    entity_id=candidate.id,
                    action=SyncAction.UPSERT_CANDIDATE,
                    sink_type=self.spreadsheet_sink.sink_type,
                    payload={"external_id": external_id},
                )
            )
        except Exception as exc:
            self.sync_event_repository.create(
                SyncEventCreate.failure(
                    entity_type="candidate_job",
                    entity_id=candidate.id,
                    action=SyncAction.UPSERT_CANDIDATE,
                    sink_type=self.spreadsheet_sink.sink_type,
                    error_message=str(exc),
                )
            )

        created = self.get_candidate_job(candidate.id)
        if created is None:
            raise NotFoundError("candidate_job_not_found", "候选岗位不存在")

        return ImportJobResponse(
            candidate_job=created,
            parsed_job=parsed_job,
            filter_result=filter_result,
            score_result=score_result,
        )

    def list_candidate_jobs(self) -> list[CandidateJobDetail]:
        return self.candidate_repository.list_all()

    def get_candidate_job(self, candidate_job_id: int) -> CandidateJobDetail | None:
        return self.candidate_repository.get_by_id(candidate_job_id)
