import os
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel

from app.domain.schemas.profile import Profile


class Settings(BaseModel):
    app_name: str = "Job Application Copilot"
    database_path: str = "data/job_application_copilot.db"
    database_url: str | None = None
    resume_storage_path: str = "data/resumes"
    supabase_url: str | None = None
    supabase_publishable_key: str | None = None
    supabase_service_key: str | None = None
    supabase_resume_bucket: str = "resumes"
    app_url: str | None = None
    auth_required: bool = False
    llm_provider: str = "mock"
    spreadsheet_sink: str = "local"

    openai_api_key: str | None = None
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str | None = None
    openai_timeout_seconds: int = 30
    openai_strict_mode: bool = False

    feishu_app_id: str | None = None
    feishu_app_secret: str | None = None
    feishu_app_token: str | None = None
    feishu_candidate_table_id: str | None = None
    feishu_main_table_id: str | None = None
    feishu_review_table_id: str | None = None
    feishu_base_url: str = "https://open.feishu.cn/open-apis"
    feishu_strict_mode: bool = False

    def default_profile(self) -> Profile:
        return Profile(
            target_roles=["AI产品经理", "产品经理", "B端产品经理", "数据产品经理", "商业产品经理"],
            keywords=["AI产品", "大模型", "Agent", "AIGC", "产品经理", "B端", "企业服务", "数据产品"],
            exclude_keywords=["销售", "客服", "纯运营", "社招", "外包", "实习"],
            target_companies=["阿里", "腾讯", "字节", "美团", "快手", "小红书", "百度", "网易", "京东", "拼多多"],
            blacklist_companies=[],
            target_cities=["杭州", "上海", "北京", "深圳"],
            acceptable_cities=["广州", "南京", "苏州", "成都"],
            min_fit_score=70,
            candidate_confirm_required=True,
            search_mode="conservative",
            search_frequency="manual",
        )

    def ensure_data_dir(self) -> None:
        Path(self.database_path).parent.mkdir(parents=True, exist_ok=True)
        Path(self.resume_storage_path).mkdir(parents=True, exist_ok=True)

    def is_openai_configured(self) -> bool:
        return bool(self.openai_api_key and self.openai_model)

    def is_supabase_configured(self) -> bool:
        return bool(
            self.database_url
            and self.supabase_url
            and self.supabase_publishable_key
            and self.supabase_service_key
        )

    def is_auth_configured(self) -> bool:
        return bool(self.auth_required and self.supabase_url and self.supabase_publishable_key and self.supabase_service_key)

    def is_feishu_configured(self) -> bool:
        required_values = [
            self.feishu_app_id,
            self.feishu_app_secret,
            self.feishu_app_token,
            self.feishu_candidate_table_id,
            self.feishu_main_table_id,
            self.feishu_review_table_id,
        ]
        return all(bool(value) for value in required_values)

    def missing_openai_fields(self) -> list[str]:
        missing: list[str] = []
        if not self.openai_api_key:
            missing.append("JAC_OPENAI_API_KEY")
        if not self.openai_model:
            missing.append("JAC_OPENAI_MODEL")
        return missing

    def missing_feishu_fields(self) -> list[str]:
        fields = {
            "JAC_FEISHU_APP_ID": self.feishu_app_id,
            "JAC_FEISHU_APP_SECRET": self.feishu_app_secret,
            "JAC_FEISHU_APP_TOKEN": self.feishu_app_token,
            "JAC_FEISHU_CANDIDATE_TABLE_ID": self.feishu_candidate_table_id,
            "JAC_FEISHU_MAIN_TABLE_ID": self.feishu_main_table_id,
            "JAC_FEISHU_REVIEW_TABLE_ID": self.feishu_review_table_id,
        }
        return [name for name, value in fields.items() if not value]


@lru_cache
def get_settings() -> Settings:
    settings = Settings(
        app_name=os.getenv("JAC_APP_NAME", "Job Application Copilot"),
        database_path=os.getenv("JAC_DATABASE_PATH", "data/job_application_copilot.db"),
        database_url=os.getenv("JAC_DATABASE_URL"),
        resume_storage_path=os.getenv("JAC_RESUME_STORAGE_PATH", "data/resumes"),
        supabase_url=os.getenv("JAC_SUPABASE_URL"),
        supabase_publishable_key=os.getenv("JAC_SUPABASE_PUBLISHABLE_KEY"),
        supabase_service_key=os.getenv("JAC_SUPABASE_SERVICE_KEY"),
        supabase_resume_bucket=os.getenv("JAC_SUPABASE_RESUME_BUCKET", "resumes"),
        app_url=os.getenv("JAC_APP_URL"),
        auth_required=os.getenv("JAC_AUTH_REQUIRED", "false").lower() == "true",
        llm_provider=os.getenv("JAC_LLM_PROVIDER", "mock"),
        spreadsheet_sink=os.getenv("JAC_SPREADSHEET_SINK", "local"),
        openai_api_key=os.getenv("JAC_OPENAI_API_KEY"),
        openai_base_url=os.getenv("JAC_OPENAI_BASE_URL", "https://api.openai.com/v1"),
        openai_model=os.getenv("JAC_OPENAI_MODEL"),
        openai_timeout_seconds=int(os.getenv("JAC_OPENAI_TIMEOUT_SECONDS", "30")),
        openai_strict_mode=os.getenv("JAC_OPENAI_STRICT_MODE", "false").lower() == "true",
        feishu_app_id=os.getenv("JAC_FEISHU_APP_ID"),
        feishu_app_secret=os.getenv("JAC_FEISHU_APP_SECRET"),
        feishu_app_token=os.getenv("JAC_FEISHU_APP_TOKEN"),
        feishu_candidate_table_id=os.getenv("JAC_FEISHU_CANDIDATE_TABLE_ID"),
        feishu_main_table_id=os.getenv("JAC_FEISHU_MAIN_TABLE_ID"),
        feishu_review_table_id=os.getenv("JAC_FEISHU_REVIEW_TABLE_ID"),
        feishu_base_url=os.getenv("JAC_FEISHU_BASE_URL", "https://open.feishu.cn/open-apis"),
        feishu_strict_mode=os.getenv("JAC_FEISHU_STRICT_MODE", "false").lower() == "true",
    )
    settings.ensure_data_dir()
    return settings
