from app.domain.schemas.jobs import CandidateJobDetail, InterviewReviewDetail, JobApplicationDetail


class LocalSpreadsheetSink:
    sink_type = "local"

    def upsert_candidate_job(self, candidate_job: CandidateJobDetail) -> str:
        return f"local-candidate-{candidate_job.id}"

    def insert_main_job(self, job: JobApplicationDetail) -> str:
        return f"local-job-{job.id}"

    def update_main_job_status(self, job: JobApplicationDetail) -> str:
        return f"local-job-status-{job.id}"

    def insert_interview_review(self, review: InterviewReviewDetail) -> str:
        return f"local-review-{review.id}"
