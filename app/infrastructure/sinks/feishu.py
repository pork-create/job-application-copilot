import json
from urllib import error, request

from app.domain.schemas.jobs import CandidateJobDetail, InterviewReviewDetail, JobApplicationDetail
from app.infrastructure.config.settings import Settings


class FeishuSpreadsheetSink:
    sink_type = "feishu"

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def upsert_candidate_job(self, candidate_job: CandidateJobDetail) -> str:
        self._ensure_configured()
        return self._create_record(
            table_id=self.settings.feishu_candidate_table_id,
            fields={
                "公司": candidate_job.company,
                "岗位名称": candidate_job.job_title,
                "城市": "，".join(candidate_job.cities),
                "岗位链接": candidate_job.job_url,
                "JD 摘要": candidate_job.jd_summary,
                "匹配度": candidate_job.fit_score,
                "推荐优先级": candidate_job.priority.value,
                "入库建议": candidate_job.admission_recommendation.value,
                "排除原因": candidate_job.excluded_reason,
            },
        )

    def insert_main_job(self, job: JobApplicationDetail) -> str:
        self._ensure_configured()
        return self._create_record(
            table_id=self.settings.feishu_main_table_id,
            fields={
                "公司": job.company,
                "岗位名称": job.job_title,
                "城市": "，".join(job.cities),
                "岗位链接": job.job_url,
                "JD 摘要": job.jd_summary,
                "匹配度": job.fit_score,
                "投递优先级": job.priority.value,
                "当前状态": job.current_status.value,
                "下一步动作": job.next_action,
            },
        )

    def update_main_job_status(self, job: JobApplicationDetail) -> str:
        self._ensure_configured()
        if not job.external_main_record_id:
            raise RuntimeError("正式岗位缺少飞书 record_id，无法更新状态")
        return self._update_record(
            table_id=self.settings.feishu_main_table_id,
            record_id=job.external_main_record_id,
            fields={
                "当前状态": job.current_status.value,
                "下一步动作": job.next_action,
            },
        )

    def insert_interview_review(self, review: InterviewReviewDetail) -> str:
        self._ensure_configured()
        return self._create_record(
            table_id=self.settings.feishu_review_table_id,
            fields={
                "岗位记录ID": str(review.job_application_id),
                "面试轮次": review.round,
                "面试官类型": review.interviewer_type,
                "复盘总结": review.result.summary,
                "暴露问题": "\n".join(review.result.exposed_issues),
                "改进建议": "\n".join(review.result.improvement_actions),
            },
        )

    def _ensure_configured(self) -> None:
        if not self.settings.is_feishu_configured():
            raise RuntimeError("飞书配置不完整，无法启用 Feishu sink")

    def _create_record(self, table_id: str | None, fields: dict) -> str:
        if not table_id:
            raise RuntimeError("飞书表格 table_id 缺失")
        token = self._tenant_access_token()
        payload = {"fields": fields}
        req = request.Request(
            url=f"{self.settings.feishu_base_url.rstrip('/')}/bitable/v1/apps/{self.settings.feishu_app_token}/tables/{table_id}/records",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json; charset=utf-8",
            },
            method="POST",
        )
        with request.urlopen(req, timeout=20) as response:
            raw = json.loads(response.read().decode("utf-8"))
        record_id = raw.get("data", {}).get("record", {}).get("record_id")
        if not record_id:
            raise RuntimeError("飞书未返回 record_id")
        return str(record_id)

    def _update_record(self, table_id: str | None, record_id: str, fields: dict) -> str:
        if not table_id:
            raise RuntimeError("飞书表格 table_id 缺失")
        token = self._tenant_access_token()
        payload = {"fields": fields}
        req = request.Request(
            url=f"{self.settings.feishu_base_url.rstrip('/')}/bitable/v1/apps/{self.settings.feishu_app_token}/tables/{table_id}/records/{record_id}",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json; charset=utf-8",
            },
            method="PUT",
        )
        with request.urlopen(req, timeout=20) as response:
            raw = json.loads(response.read().decode("utf-8"))
        updated_record_id = raw.get("data", {}).get("record", {}).get("record_id")
        if not updated_record_id:
            raise RuntimeError("飞书更新记录时未返回 record_id")
        return str(updated_record_id)

    def _tenant_access_token(self) -> str:
        payload = {
            "app_id": self.settings.feishu_app_id,
            "app_secret": self.settings.feishu_app_secret,
        }
        req = request.Request(
            url=f"{self.settings.feishu_base_url.rstrip('/')}/auth/v3/tenant_access_token/internal",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json; charset=utf-8"},
            method="POST",
        )
        try:
            with request.urlopen(req, timeout=20) as response:
                raw = json.loads(response.read().decode("utf-8"))
        except (error.HTTPError, error.URLError, TimeoutError) as exc:
            if self.settings.feishu_strict_mode:
                raise
            raise RuntimeError(f"飞书认证失败：{exc}") from exc
        token = raw.get("tenant_access_token")
        if not token:
            raise RuntimeError("飞书 tenant_access_token 缺失")
        return str(token)
