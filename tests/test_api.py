import os
import tempfile
import unittest

from fastapi.testclient import TestClient


class ApiTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        os.environ["JAC_DATABASE_PATH"] = f"{self.temp_dir.name}/api-test.db"
        os.environ["JAC_RESUME_STORAGE_PATH"] = f"{self.temp_dir.name}/resumes"

        from app.api.dependencies import (
            get_candidate_job_service,
            get_database,
            get_job_application_service,
            get_llm_provider,
            get_profile_service,
            get_spreadsheet_sink,
        )
        from app.infrastructure.config.settings import get_settings

        get_settings.cache_clear()
        get_database.cache_clear()
        get_profile_service.cache_clear()
        get_candidate_job_service.cache_clear()
        get_job_application_service.cache_clear()
        get_llm_provider.cache_clear()
        get_spreadsheet_sink.cache_clear()

        from app.main import app

        self.client = TestClient(app)

    def tearDown(self) -> None:
        for key in [
            "JAC_DATABASE_PATH",
            "JAC_RESUME_STORAGE_PATH",
            "JAC_LLM_PROVIDER",
            "JAC_SPREADSHEET_SINK",
            "JAC_OPENAI_API_KEY",
            "JAC_OPENAI_MODEL",
        ]:
            os.environ.pop(key, None)
        self.temp_dir.cleanup()

    def test_import_job_flow(self) -> None:
        home = self.client.get("/")
        self.assertEqual(home.status_code, 200)
        self.assertIn("Job Application Copilot", home.text)

        health = self.client.get("/health")
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.json()["status"], "ok")

        profile = self.client.get("/profile")
        self.assertEqual(profile.status_code, 200)
        self.assertEqual(profile.json()["min_fit_score"], 70)

        response = self.client.post(
            "/candidate-jobs/import",
            json={
                "job_text": "字节 2026秋招 AI产品经理 工作地点上海。岗位职责：负责 AI 产品规划和需求分析。岗位要求：理解大模型、Agent、数据分析。",
                "source": "manual",
                "search_batch": "manual-2026-07-15",
            },
        )
        self.assertEqual(response.status_code, 201)
        candidate_id = response.json()["candidate_job"]["id"]

        listing = self.client.get("/candidate-jobs")
        self.assertEqual(listing.status_code, 200)
        self.assertEqual(len(listing.json()), 1)

        detail = self.client.get(f"/candidate-jobs/{candidate_id}")
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.json()["company"], "字节")

        confirm = self.client.post(f"/jobs/from-candidate/{candidate_id}")
        self.assertEqual(confirm.status_code, 200)
        job_id = confirm.json()["job"]["id"]

        resume_upload = self.client.post(
            "/resumes?name=AI%20产品版&filename=resume.pdf",
            content=b"%PDF-1.4\nresume",
            headers={"content-type": "application/pdf"},
        )
        self.assertEqual(resume_upload.status_code, 201)
        resume_id = resume_upload.json()["id"]
        submission = self.client.post(
            f"/jobs/{job_id}/submissions",
            json={"resume_version_id": resume_id, "submitted_on": "2026-07-15", "channel": "官网"},
        )
        self.assertEqual(submission.status_code, 201)
        self.assertEqual(len(self.client.get(f"/jobs/{job_id}/submissions").json()), 1)
        self.assertEqual(self.client.delete(f"/resumes/{resume_id}").status_code, 400)

        status_update = self.client.patch(
            f"/jobs/{job_id}/status",
            json={"current_status": "待投递"},
        )
        self.assertEqual(status_update.status_code, 200)
        self.assertEqual(status_update.json()["job"]["current_status"], "待投递")

        details_update = self.client.patch(
            f"/jobs/{job_id}/details",
            json={"next_action": "今晚完成投递", "notes": "优先使用产品经理简历"},
        )
        self.assertEqual(details_update.status_code, 200)
        self.assertEqual(details_update.json()["job"]["next_action"], "今晚完成投递")
        self.assertEqual(details_update.json()["job"]["notes"], "优先使用产品经理简历")

        questions = self.client.post(
            f"/jobs/{job_id}/interview-questions",
            json={"round": "一面", "interviewer_type": "业务"},
        )
        self.assertEqual(questions.status_code, 200)
        self.assertEqual(questions.json()["question_set"]["round"], "一面")

        review = self.client.post(
            f"/jobs/{job_id}/interview-reviews",
            json={
                "round": "一面",
                "interviewer_type": "业务",
                "items": [
                    {
                        "question": "请介绍一个项目",
                        "answer": "我负责过一个 AI 产品项目",
                        "notes": "回答需要补充量化结果",
                    }
                ],
            },
        )
        self.assertEqual(review.status_code, 200)
        review_id = review.json()["review"]["id"]
        self.assertEqual(review.json()["review"]["status"], "draft")
        self.assertEqual(review.json()["review"]["items"][0]["notes"], "回答需要补充量化结果")

        updated_review = self.client.patch(
            f"/jobs/{job_id}/interview-reviews/{review_id}",
            json={
                "round": "一面",
                "interviewer_type": "业务",
                "items": [
                    {
                        "question": "请介绍一个项目",
                        "answer": "我负责过一个 AI 产品项目，并通过指标验证效果",
                        "notes": "补充量化结果",
                    }
                ],
            },
        )
        self.assertEqual(updated_review.status_code, 200)

        generated_review = self.client.post(
            f"/jobs/{job_id}/interview-reviews/{review_id}/generate",
        )
        self.assertEqual(generated_review.status_code, 200)
        self.assertIn("summary", generated_review.json()["review"]["result"])
        self.assertEqual(generated_review.json()["review"]["status"], "generated")

        empty_review = self.client.post(
            f"/jobs/{job_id}/interview-reviews",
            json={"round": "二面", "interviewer_type": "业务负责人", "items": [{"question": "", "answer": "", "notes": ""}]},
        )
        self.assertEqual(empty_review.status_code, 200)
        empty_generation = self.client.post(
            f"/jobs/{job_id}/interview-reviews/{empty_review.json()['review']['id']}/generate",
        )
        self.assertEqual(empty_generation.status_code, 400)

        question_listing = self.client.get(f"/jobs/{job_id}/interview-questions")
        self.assertEqual(question_listing.status_code, 200)
        self.assertEqual(len(question_listing.json()), 1)
        review_listing = self.client.get(f"/jobs/{job_id}/interview-reviews")
        self.assertEqual(review_listing.status_code, 200)
        self.assertEqual(len(review_listing.json()), 2)

        event = self.client.post(
            f"/jobs/{job_id}/interview-events",
            json={
                "round": "一面",
                "scheduled_at": "2026-07-19T15:00:00+08:00",
                "interviewer_type": "业务面试官",
                "result": "待进行",
                "notes": "重点准备项目指标和方案取舍",
            },
        )
        self.assertEqual(event.status_code, 201)
        event_id = event.json()["id"]
        updated_event = self.client.patch(
            f"/jobs/{job_id}/interview-events/{event_id}",
            json={"result": "通过"},
        )
        self.assertEqual(updated_event.status_code, 200)
        self.assertEqual(updated_event.json()["result"], "通过")
        event_listing = self.client.get(f"/jobs/{job_id}/interview-events")
        self.assertEqual(len(event_listing.json()), 1)

        workspace_listing = self.client.get("/workspace/jobs")
        self.assertEqual(workspace_listing.status_code, 200)
        self.assertEqual(workspace_listing.json()[0]["candidate_id"], candidate_id)
        workspace_detail = self.client.get(f"/workspace/jobs/{candidate_id}")
        self.assertEqual(workspace_detail.status_code, 200)
        self.assertEqual(len(workspace_detail.json()["interview_events"]), 1)
        interview_calendar = self.client.get("/workspace/interviews")
        self.assertEqual(interview_calendar.status_code, 200)
        self.assertEqual(len(interview_calendar.json()), 1)

        applied = self.client.patch(
            f"/jobs/{job_id}/status",
            json={"current_status": "已投递"},
        )
        self.assertEqual(applied.status_code, 200)
        rejected = self.client.patch(
            f"/jobs/{job_id}/status",
            json={"current_status": "拒绝"},
        )
        self.assertEqual(rejected.status_code, 200)

        overview = self.client.get("/dashboard/overview")
        self.assertEqual(overview.status_code, 200)
        self.assertEqual(overview.json()["summary"]["job_total"], 1)
        self.assertEqual(overview.json()["summary"]["rejected_count"], 1)
        self.assertEqual(overview.json()["high_priority_jobs"], [])
        self.assertIn("todo_items", overview.json())

        deleted = self.client.delete(f"/candidate-jobs/{candidate_id}")
        self.assertEqual(deleted.status_code, 204)
        self.assertEqual(self.client.get(f"/candidate-jobs/{candidate_id}").status_code, 404)
        self.assertEqual(self.client.get(f"/jobs/{job_id}").status_code, 404)
        self.assertEqual(self.client.get("/workspace/jobs").json(), [])
        self.assertEqual(self.client.get("/workspace/interviews").json(), [])

    def test_provider_fallback_status(self) -> None:
        os.environ["JAC_LLM_PROVIDER"] = "openai"
        os.environ["JAC_SPREADSHEET_SINK"] = "feishu"

        from app.api.dependencies import (
            get_candidate_job_service,
            get_database,
            get_job_application_service,
            get_llm_provider,
            get_profile_service,
            get_spreadsheet_sink,
        )
        from app.infrastructure.config.settings import get_settings

        get_settings.cache_clear()
        get_database.cache_clear()
        get_profile_service.cache_clear()
        get_candidate_job_service.cache_clear()
        get_job_application_service.cache_clear()
        get_llm_provider.cache_clear()
        get_spreadsheet_sink.cache_clear()

        providers = self.client.get("/system/providers")
        self.assertEqual(providers.status_code, 200)
        payload = providers.json()
        self.assertEqual(payload["requested_llm_provider"], "openai")
        self.assertEqual(payload["effective_llm_provider"], "mock")
        self.assertEqual(payload["requested_spreadsheet_sink"], "feishu")
        self.assertEqual(payload["effective_spreadsheet_sink"], "local")

        system_check = self.client.get("/system/check")
        self.assertEqual(system_check.status_code, 200)
        check_payload = system_check.json()
        self.assertFalse(check_payload["openai"]["configured"])
        self.assertIn("JAC_OPENAI_API_KEY", check_payload["openai"]["missing_fields"])
        self.assertFalse(check_payload["feishu"]["configured"])
        self.assertIn("JAC_FEISHU_APP_ID", check_payload["feishu"]["missing_fields"])


if __name__ == "__main__":
    unittest.main()
