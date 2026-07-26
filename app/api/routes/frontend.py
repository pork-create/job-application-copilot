from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse

from app.api.dependencies import get_candidate_job_service, get_job_application_service, get_resume_service
from app.application.services.candidate_jobs import CandidateJobService
from app.application.services.jobs import JobApplicationService
from app.application.services.resumes import ResumeService
from app.domain.enums import InterviewEventResult, JobStatus

router = APIRouter(tags=["frontend"])

FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend"


@router.get("/")
def frontend_home() -> FileResponse:
    return FileResponse(FRONTEND_DIR / "index.html")


@router.get("/dashboard/overview")
def dashboard_overview(
    candidate_service: CandidateJobService = Depends(get_candidate_job_service),
    job_service: JobApplicationService = Depends(get_job_application_service),
    resume_service: ResumeService = Depends(get_resume_service),
) -> dict:
    candidates = candidate_service.list_candidate_jobs()
    jobs = job_service.list_jobs()

    status_counts = Counter(job.current_status.value for job in jobs)
    priority_counts = Counter(job.priority.value for job in jobs)
    recommendation_counts = Counter(candidate.admission_recommendation.value for candidate in candidates)
    todo_items = _build_todo_items(candidates, jobs, job_service, resume_service)
    game_progress = _build_game_progress(jobs, job_service, resume_service)

    todo_statuses = {"待评估", "待投递", "笔试/测评", "一面", "二面", "业务终面", "HR面"}
    action_items = [
        {
            "id": job.id,
            "company": job.company,
            "job_title": job.job_title,
            "priority": job.priority.value,
            "status": job.current_status.value,
            "next_action": job.next_action,
        }
        for job in jobs
        if job.current_status.value in todo_statuses
    ][:8]

    high_priority_jobs = [
        {
            "id": job.id,
            "company": job.company,
            "job_title": job.job_title,
            "status": job.current_status.value,
            "priority": job.priority.value,
            "fit_score": job.fit_score,
        }
        for job in jobs
        if job.priority.value in {"S", "A"}
        and job.current_status.value not in {"拒绝", "放弃"}
    ][:6]

    recent_candidates = [
        {
            "id": candidate.id,
            "company": candidate.company,
            "job_title": candidate.job_title,
            "recommendation": candidate.admission_recommendation.value,
            "priority": candidate.priority.value,
            "fit_score": candidate.fit_score,
        }
        for candidate in candidates[:6]
    ]

    return {
        "summary": {
            "candidate_total": len(candidates),
            "job_total": len(jobs),
            "to_apply": status_counts.get("待投递", 0),
            "in_progress": sum(status_counts.get(status, 0) for status in ["笔试/测评", "一面", "二面", "业务终面", "HR面"]),
            "offer_count": status_counts.get("Offer", 0),
            "rejected_count": status_counts.get("拒绝", 0),
            "no_feedback_count": status_counts.get("无反馈", 0),
        },
        "funnel": {
            "候选池": len(candidates),
            "待评估": status_counts.get("待评估", 0),
            "待投递": status_counts.get("待投递", 0),
            "已投递": status_counts.get("已投递", 0),
            "面试中": sum(status_counts.get(status, 0) for status in ["一面", "二面", "业务终面", "HR面"]),
            "Offer": status_counts.get("Offer", 0),
        },
        "priority_distribution": {
            "S": priority_counts.get("S", 0),
            "A": priority_counts.get("A", 0),
            "B": priority_counts.get("B", 0),
            "C": priority_counts.get("C", 0),
        },
        "candidate_recommendations": recommendation_counts,
        "action_items": action_items,
        "high_priority_jobs": high_priority_jobs,
        "recent_candidates": recent_candidates,
        "todo_items": todo_items,
        "game_progress": game_progress,
    }


def _build_game_progress(jobs, job_service: JobApplicationService, resume_service: ResumeService) -> dict:
    submission_count = 0
    generated_review_count = 0
    active_interview_count = 0
    offer_count = 0
    active_statuses = {"笔试/测评", "一面", "二面", "业务终面", "HR面"}
    for job in jobs:
        submission_count += len(resume_service.list_submissions(job.id))
        generated_review_count += sum(review.status == "generated" for review in job_service.list_interview_reviews(job.id))
        active_interview_count += job.current_status.value in active_statuses
        offer_count += job.current_status == JobStatus.OFFER
    experience = submission_count * 10 + generated_review_count * 20 + active_interview_count * 30 + offer_count * 100
    level = 1 + experience // 100
    return {
        "experience": experience,
        "level": level,
        "progress": experience % 100,
        "next_level_experience": 100,
        "coins": submission_count,
        "active_bosses": active_interview_count,
    }


def _build_todo_items(candidates, jobs, job_service: JobApplicationService, resume_service: ResumeService) -> list[dict]:
    candidate_ids = {candidate.id: candidate.id for candidate in candidates}
    now = datetime.now(timezone.utc)
    upcoming_deadline = now + timedelta(days=3)
    todo_items: list[dict] = []

    for job in jobs:
        candidate_id = candidate_ids.get(job.candidate_job_id)
        if candidate_id is None:
            continue

        if job.current_status == JobStatus.TO_APPLY:
            todo_items.append(
                {
                    "type": "apply",
                    "candidate_id": candidate_id,
                    "job_id": job.id,
                    "company": job.company,
                    "job_title": job.job_title,
                    "title": "完成岗位投递",
                    "description": job.next_action or "补充简历并完成投递",
                    "priority": job.priority.value,
                    "due_at": None,
                }
            )

        for event in job_service.list_interview_events(job.id):
            if (
                event.result == InterviewEventResult.SCHEDULED
                and event.scheduled_at is not None
                and now <= event.scheduled_at <= upcoming_deadline
            ):
                todo_items.append(
                    {
                        "type": "interview",
                        "candidate_id": candidate_id,
                        "job_id": job.id,
                        "event_id": event.id,
                        "company": job.company,
                        "job_title": job.job_title,
                        "title": f"准备{event.round}",
                        "description": event.notes or f"{event.interviewer_type} · {event.scheduled_at:%m/%d %H:%M}",
                        "priority": job.priority.value,
                        "due_at": event.scheduled_at,
                    }
                )

        for review in job_service.list_interview_reviews(job.id):
            is_stale_draft = review.status == "draft" and review.updated_at <= now - timedelta(days=3)
            if review.status == "draft":
                todo_items.append(
                    {
                        "type": "review",
                        "candidate_id": candidate_id,
                        "job_id": job.id,
                        "review_id": review.id,
                        "company": job.company,
                        "job_title": job.job_title,
                        "title": "完善面试复盘" if is_stale_draft else "继续编辑面试复盘",
                        "description": f"{review.round} · {review.interviewer_type}",
                        "priority": job.priority.value,
                        "due_at": review.updated_at,
                    }
                )

        active_post_application_statuses = {"已投递"}
        if job.current_status.value in active_post_application_statuses:
            submissions = resume_service.list_submissions(job.id)
            if submissions:
                latest_submission = submissions[0]
                days_since_submission = (date.today() - latest_submission.submitted_on).days
                followup_steps = [(14, "标记无反馈或放弃"), (7, "建议跟进"), (3, "检查状态")]
                for days, title in followup_steps:
                    if days_since_submission >= days:
                        due_date = latest_submission.submitted_on + timedelta(days=days)
                        todo_items.append(
                            {
                                "type": "followup",
                                "candidate_id": candidate_id,
                                "job_id": job.id,
                                "company": job.company,
                                "job_title": job.job_title,
                                "title": title,
                                "description": f"投递于 {latest_submission.submitted_on:%m/%d}，已过去 {days_since_submission} 天",
                                "priority": job.priority.value,
                                "due_at": due_date,
                            }
                        )
                        break

    type_order = {"interview": 0, "followup": 1, "apply": 2, "review": 3}
    return sorted(
        todo_items,
        key=lambda item: (type_order[item["type"]], item["due_at"] or datetime.max.replace(tzinfo=timezone.utc)),
    )[:8]
