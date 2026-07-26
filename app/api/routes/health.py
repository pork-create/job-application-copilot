from fastapi import APIRouter

from app.api.dependencies import get_provider_status
from app.infrastructure.config.settings import get_settings

router = APIRouter(tags=["system"])


@router.get("/auth/config")
def auth_config() -> dict[str, str | bool | None]:
    settings = get_settings()
    return {
        "enabled": settings.auth_required,
        "supabase_url": settings.supabase_url,
        "publishable_key": settings.supabase_publishable_key,
        "redirect_url": settings.app_url,
    }


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/system/providers")
def providers() -> dict[str, str | bool]:
    settings = get_settings()
    status = get_provider_status()
    status["database_path"] = settings.database_path
    return status


@router.get("/system/check")
def system_check() -> dict:
    settings = get_settings()
    provider_status = get_provider_status()
    return {
        "status": "ok",
        "providers": provider_status,
        "openai": {
            "configured": settings.is_openai_configured(),
            "missing_fields": settings.missing_openai_fields(),
            "base_url": settings.openai_base_url,
            "model": settings.openai_model,
        },
        "feishu": {
            "configured": settings.is_feishu_configured(),
            "missing_fields": settings.missing_feishu_fields(),
            "base_url": settings.feishu_base_url,
            "tables": {
                "candidate": settings.feishu_candidate_table_id,
                "main": settings.feishu_main_table_id,
                "review": settings.feishu_review_table_id,
            },
        },
    }
