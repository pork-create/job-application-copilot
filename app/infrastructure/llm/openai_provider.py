import json
from urllib import error, request

from app.domain.schemas.jobs import (
    CreateInterviewReviewRequest,
    FilterResult,
    GenerateInterviewQuestionsRequest,
    ImportJobRequest,
    InterviewQuestion,
    InterviewQuestionResult,
    InterviewReviewResult,
    JobApplicationDetail,
    ParsedJob,
    ScoreResult,
)
from app.domain.schemas.profile import Profile
from app.infrastructure.config.settings import Settings
from app.infrastructure.llm.mock import MockLLMProvider


class OpenAILLMProvider:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.fallback = MockLLMProvider()

    def parse_job_description(self, payload: ImportJobRequest) -> ParsedJob:
        schema = {
            "type": "object",
            "properties": {
                "company": {"type": "string"},
                "job_title": {"type": "string"},
                "job_direction": {"type": "array", "items": {"type": "string"}},
                "city": {"type": "array", "items": {"type": "string"}},
                "job_type": {"type": "string"},
                "responsibilities": {"type": "array", "items": {"type": "string"}},
                "requirements": {"type": "array", "items": {"type": "string"}},
                "keywords": {"type": "array", "items": {"type": "string"}},
                "deadline": {"type": ["string", "null"]},
                "jd_summary": {"type": "string"},
            },
            "required": [
                "company",
                "job_title",
                "job_direction",
                "city",
                "job_type",
                "responsibilities",
                "requirements",
                "keywords",
                "deadline",
                "jd_summary",
            ],
            "additionalProperties": False,
        }
        system_prompt = (
            "你是一个岗位 JD 解析器。请把输入的岗位描述解析为结构化 JSON。"
            "无法识别的公司填'未知公司'，无法识别的城市填['未知']，无法识别截止日期填 null。"
            "jd_summary 控制在 150 字以内。"
        )
        user_prompt = f"请解析以下岗位 JD：\n\n{payload.job_text}"
        try:
            data = self._request_json(schema_name="parsed_job", schema=schema, system_prompt=system_prompt, user_prompt=user_prompt)
            return ParsedJob.model_validate(data)
        except Exception:
            if self.settings.openai_strict_mode:
                raise
            return self.fallback.parse_job_description(payload)

    def score_job_fit(self, profile: Profile, parsed_job: ParsedJob, filter_result: FilterResult) -> ScoreResult:
        schema = {
            "type": "object",
            "properties": {
                "fit_score": {"type": "integer"},
                "priority": {"type": "string"},
                "resume_version": {"type": "string"},
                "recommendation": {"type": "string"},
                "strengths": {"type": "array", "items": {"type": "string"}},
                "risks": {"type": "array", "items": {"type": "string"}},
                "next_action": {"type": "string"},
            },
            "required": [
                "fit_score",
                "priority",
                "resume_version",
                "recommendation",
                "strengths",
                "risks",
                "next_action",
            ],
            "additionalProperties": False,
        }
        system_prompt = "你是求职投递分析助手，请根据岗位和用户偏好返回结构化评分 JSON。"
        user_prompt = json.dumps(
            {
                "profile": profile.model_dump(),
                "parsed_job": parsed_job.model_dump(mode="json"),
                "filter_result": filter_result.model_dump(),
            },
            ensure_ascii=False,
        )
        try:
            data = self._request_json(schema_name="score_result", schema=schema, system_prompt=system_prompt, user_prompt=user_prompt)
            return ScoreResult.model_validate(data)
        except Exception:
            if self.settings.openai_strict_mode:
                raise
            return self.fallback.score_job_fit(profile, parsed_job, filter_result)

    def generate_interview_questions(
        self,
        job: JobApplicationDetail,
        payload: GenerateInterviewQuestionsRequest,
    ) -> InterviewQuestionResult:
        schema = {
            "type": "object",
            "properties": {
                "job_record_id": {"type": "integer"},
                "round": {"type": "string"},
                "interviewer_type": {"type": "string"},
                "questions": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "question": {"type": "string"},
                            "intent": {"type": "string"},
                        },
                        "required": ["question", "intent"],
                        "additionalProperties": False,
                    },
                },
                "follow_ups": {"type": "array", "items": {"type": "string"}},
                "evaluation_dimensions": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["job_record_id", "round", "interviewer_type", "questions", "follow_ups", "evaluation_dimensions"],
            "additionalProperties": False,
        }
        system_prompt = "你是面试准备助手，请输出结构化面试题 JSON。"
        user_prompt = json.dumps(
            {"job": job.model_dump(mode="json"), "request": payload.model_dump()},
            ensure_ascii=False,
        )
        try:
            data = self._request_json(schema_name="interview_questions", schema=schema, system_prompt=system_prompt, user_prompt=user_prompt)
            data["questions"] = [InterviewQuestion.model_validate(item).model_dump() for item in data["questions"]]
            return InterviewQuestionResult.model_validate(data)
        except Exception:
            if self.settings.openai_strict_mode:
                raise
            return self.fallback.generate_interview_questions(job, payload)

    def generate_interview_review(
        self,
        job: JobApplicationDetail,
        payload: CreateInterviewReviewRequest,
    ) -> InterviewReviewResult:
        schema = {
            "type": "object",
            "properties": {
                "summary": {"type": "string"},
                "strengths": {"type": "array", "items": {"type": "string"}},
                "exposed_issues": {"type": "array", "items": {"type": "string"}},
                "improvement_actions": {"type": "array", "items": {"type": "string"}},
                "next_actions": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["summary", "strengths", "exposed_issues", "improvement_actions", "next_actions"],
            "additionalProperties": False,
        }
        system_prompt = "你是面试复盘助手，请输出结构化复盘 JSON。"
        user_prompt = json.dumps(
            {"job": job.model_dump(mode="json"), "review_input": payload.model_dump()},
            ensure_ascii=False,
        )
        try:
            data = self._request_json(schema_name="interview_review", schema=schema, system_prompt=system_prompt, user_prompt=user_prompt)
            return InterviewReviewResult.model_validate(data)
        except Exception:
            if self.settings.openai_strict_mode:
                raise
            return self.fallback.generate_interview_review(job, payload)

    def _request_json(self, schema_name: str, schema: dict, system_prompt: str, user_prompt: str) -> dict:
        if not self.settings.is_openai_configured():
            raise RuntimeError("OpenAI 配置不完整")

        payload = {
            "model": self.settings.openai_model,
            "input": [
                {"role": "system", "content": [{"type": "input_text", "text": system_prompt}]},
                {"role": "user", "content": [{"type": "input_text", "text": user_prompt}]},
            ],
            "text": {
                "format": {
                    "type": "json_schema",
                    "name": schema_name,
                    "schema": schema,
                    "strict": True,
                }
            },
        }
        req = request.Request(
            url=f"{self.settings.openai_base_url.rstrip('/')}/responses",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.settings.openai_api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with request.urlopen(req, timeout=self.settings.openai_timeout_seconds) as response:
                raw = json.loads(response.read().decode("utf-8"))
            text = self._extract_text(raw)
            return json.loads(text)
        except (error.URLError, error.HTTPError, TimeoutError, KeyError, json.JSONDecodeError, ValueError):
            raise

    def _extract_text(self, response_json: dict) -> str:
        if "output_text" in response_json and isinstance(response_json["output_text"], str):
            return response_json["output_text"]
        for item in response_json.get("output", []):
            for content in item.get("content", []):
                text = content.get("text")
                if text:
                    return text
        raise KeyError("No text content found in OpenAI response")
