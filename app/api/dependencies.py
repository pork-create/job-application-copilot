from functools import lru_cache

from app.application.services.candidate_jobs import CandidateJobService
from app.application.services.jobs import JobApplicationService
from app.application.services.profile import ProfileService
from app.application.services.resumes import ResumeService
from app.infrastructure.config.settings import Settings, get_settings
from app.infrastructure.db.database import Database
from app.infrastructure.llm.mock import MockLLMProvider
from app.infrastructure.llm.openai_provider import OpenAILLMProvider
from app.infrastructure.repositories.sqlite import (
    SQLiteCandidateJobRepository,
    SQLiteInterviewArtifactRepository,
    SQLiteJobApplicationRepository,
    SQLiteProfileRepository,
    SQLiteResumeRepository,
    SQLiteSyncEventRepository,
)
from app.infrastructure.sinks.feishu import FeishuSpreadsheetSink
from app.infrastructure.sinks.local import LocalSpreadsheetSink
from app.infrastructure.storage import LocalResumeStorage, SupabaseResumeStorage


@lru_cache
def get_database() -> Database:
    settings = get_settings()
    database = Database(settings.database_path, settings.database_url)
    database.initialize()
    return database


@lru_cache
def get_llm_provider():
    settings = get_settings()
    if settings.llm_provider == "openai" and settings.is_openai_configured():
        return OpenAILLMProvider(settings)
    return MockLLMProvider()


@lru_cache
def get_spreadsheet_sink():
    settings = get_settings()
    if settings.spreadsheet_sink == "feishu" and settings.is_feishu_configured():
        return FeishuSpreadsheetSink(settings)
    return LocalSpreadsheetSink()


def get_provider_status() -> dict[str, str | bool]:
    settings = get_settings()
    effective_llm = "openai" if settings.llm_provider == "openai" and settings.is_openai_configured() else "mock"
    effective_sink = "feishu" if settings.spreadsheet_sink == "feishu" and settings.is_feishu_configured() else "local"
    return {
        "requested_llm_provider": settings.llm_provider,
        "effective_llm_provider": effective_llm,
        "openai_configured": settings.is_openai_configured(),
        "requested_spreadsheet_sink": settings.spreadsheet_sink,
        "effective_spreadsheet_sink": effective_sink,
        "feishu_configured": settings.is_feishu_configured(),
    }


@lru_cache
def get_profile_service() -> ProfileService:
    database = get_database()
    settings: Settings = get_settings()
    profile_repository = SQLiteProfileRepository(database)
    return ProfileService(profile_repository, settings.default_profile())


@lru_cache
def get_candidate_job_service() -> CandidateJobService:
    database = get_database()
    profile_service = get_profile_service()
    return CandidateJobService(
        profile_service=profile_service,
        candidate_repository=SQLiteCandidateJobRepository(database),
        sync_event_repository=SQLiteSyncEventRepository(database),
        llm_provider=get_llm_provider(),
        spreadsheet_sink=get_spreadsheet_sink(),
    )


@lru_cache
def get_job_application_service() -> JobApplicationService:
    database = get_database()
    return JobApplicationService(
        candidate_repository=SQLiteCandidateJobRepository(database),
        job_repository=SQLiteJobApplicationRepository(database),
        interview_repository=SQLiteInterviewArtifactRepository(database),
        sync_event_repository=SQLiteSyncEventRepository(database),
        llm_provider=get_llm_provider(),
        spreadsheet_sink=get_spreadsheet_sink(),
    )


@lru_cache
def get_resume_service() -> ResumeService:
    database = get_database()
    settings = get_settings()
    storage = SupabaseResumeStorage(settings, database) if settings.is_supabase_configured() else LocalResumeStorage(settings.resume_storage_path)
    return ResumeService(
        repository=SQLiteResumeRepository(database),
        job_repository=SQLiteJobApplicationRepository(database),
        storage=storage,
    )
