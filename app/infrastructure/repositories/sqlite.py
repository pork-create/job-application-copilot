import json
from datetime import UTC, date, datetime

from app.domain.schemas.jobs import (
    CandidateJobCreate,
    CandidateJobDetail,
    FilterResult,
    InterviewEventCreateRequest,
    InterviewEventDetail,
    InterviewEventUpdateRequest,
    InterviewQuestionSetCreate,
    InterviewQuestionSetDetail,
    InterviewQuestionResult,
    InterviewReviewCreate,
    InterviewReviewDetail,
    InterviewReviewItem,
    InterviewReviewResult,
    JobApplicationCreate,
    JobApplicationDetail,
    ParsedJob,
    ScoreResult,
    SyncEventCreate,
)
from app.domain.schemas.profile import Profile
from app.domain.schemas.resumes import ApplicationSubmissionCreate, ApplicationSubmissionDetail, ResumeVersionDetail
from app.infrastructure.db.database import Database


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _parse_date(value: str | None) -> date | None:
    if not value:
        return None
    return value if isinstance(value, date) else date.fromisoformat(value)


def _json_loads(value):
    return value if isinstance(value, (dict, list)) else json.loads(value)


def _json_text(value) -> str:
    return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)


class SQLiteProfileRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    def get(self) -> Profile | None:
        with self.database.connection() as connection:
            query = "SELECT profile_json FROM profile LIMIT 1" if self.database.is_postgres else "SELECT profile_json FROM profile WHERE id = 1"
            row = connection.execute(query).fetchone()
        if row is None:
            return None
        return Profile.model_validate_json(_json_text(row["profile_json"]))

    def save(self, profile: Profile) -> None:
        with self.database.connection() as connection:
            if self.database.is_postgres:
                connection.execute(
                    """
                    INSERT INTO profile (profile_json, updated_at)
                    VALUES (?, ?)
                    ON CONFLICT(user_id) DO UPDATE SET
                        profile_json = excluded.profile_json,
                        updated_at = excluded.updated_at
                    """,
                    (profile.model_dump_json(), _now()),
                )
                return
            connection.execute(
                """
                INSERT INTO profile (id, profile_json, updated_at)
                VALUES (1, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    profile_json = excluded.profile_json,
                    updated_at = excluded.updated_at
                """,
                (profile.model_dump_json(), _now()),
            )


class SQLiteCandidateJobRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    def create(self, payload: CandidateJobCreate) -> CandidateJobDetail:
        timestamp = _now()
        with self.database.connection() as connection:
            cursor = connection.execute(
                """
                INSERT INTO candidate_jobs (
                    search_batch, source, job_url, job_text, company, job_title,
                    job_directions_json, cities_json, jd_summary, fit_score, priority,
                    admission_recommendation, excluded_reason, is_confirmed, is_synced_to_main,
                    external_candidate_record_id, parsed_job_json, filter_result_json, score_result_json,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    payload.search_batch,
                    payload.source,
                    payload.job_url,
                    payload.job_text,
                    payload.company,
                    payload.job_title,
                    json.dumps(payload.job_directions, ensure_ascii=False),
                    json.dumps(payload.cities, ensure_ascii=False),
                    payload.jd_summary,
                    payload.fit_score,
                    payload.priority.value,
                    payload.admission_recommendation.value,
                    payload.excluded_reason,
                    int(payload.is_confirmed),
                    int(payload.is_synced_to_main),
                    None,
                    payload.parsed_job.model_dump_json(),
                    payload.filter_result.model_dump_json(),
                    payload.score_result.model_dump_json(),
                    timestamp,
                    timestamp,
                ),
            )
            candidate_job_id = cursor.lastrowid
        result = self.get_by_id(candidate_job_id)
        assert result is not None
        return result

    def list_all(self) -> list[CandidateJobDetail]:
        with self.database.connection() as connection:
            rows = connection.execute("SELECT * FROM candidate_jobs ORDER BY id DESC").fetchall()
        return [self._row_to_candidate_job(row) for row in rows]

    def get_by_id(self, candidate_job_id: int) -> CandidateJobDetail | None:
        with self.database.connection() as connection:
            row = connection.execute("SELECT * FROM candidate_jobs WHERE id = ?", (candidate_job_id,)).fetchone()
        return None if row is None else self._row_to_candidate_job(row)

    def mark_confirmed(self, candidate_job_id: int, main_job_id: int) -> None:
        with self.database.connection() as connection:
            connection.execute(
                """
                UPDATE candidate_jobs
                SET is_confirmed = 1, is_synced_to_main = 1, updated_at = ?
                WHERE id = ?
                """,
                (_now(), candidate_job_id),
            )

    def set_external_candidate_record_id(self, candidate_job_id: int, external_id: str) -> None:
        with self.database.connection() as connection:
            connection.execute(
                "UPDATE candidate_jobs SET external_candidate_record_id = ?, updated_at = ? WHERE id = ?",
                (external_id, _now(), candidate_job_id),
            )

    def _row_to_candidate_job(self, row) -> CandidateJobDetail:
        return CandidateJobDetail(
            id=row["id"],
            search_batch=row["search_batch"],
            source=row["source"],
            job_url=row["job_url"],
            job_text=row["job_text"],
            company=row["company"],
            job_title=row["job_title"],
            job_directions=_json_loads(row["job_directions_json"]),
            cities=_json_loads(row["cities_json"]),
            jd_summary=row["jd_summary"],
            fit_score=row["fit_score"],
            priority=row["priority"],
            admission_recommendation=row["admission_recommendation"],
            excluded_reason=row["excluded_reason"],
            is_confirmed=bool(row["is_confirmed"]),
            is_synced_to_main=bool(row["is_synced_to_main"]),
            external_candidate_record_id=row["external_candidate_record_id"],
            parsed_job=ParsedJob.model_validate_json(_json_text(row["parsed_job_json"])),
            filter_result=FilterResult.model_validate_json(_json_text(row["filter_result_json"])),
            score_result=ScoreResult.model_validate_json(_json_text(row["score_result_json"])),
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )


class SQLiteJobApplicationRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    def create(self, payload: JobApplicationCreate) -> JobApplicationDetail:
        timestamp = _now()
        with self.database.connection() as connection:
            cursor = connection.execute(
                """
                INSERT INTO job_applications (
                    candidate_job_id, company, job_title, job_directions_json, cities_json, job_url,
                    job_text, jd_summary, deadline, fit_score, priority, recommended_resume_version,
                    current_status, next_action, final_result, referral_notes, notes, external_main_record_id,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    payload.candidate_job_id,
                    payload.company,
                    payload.job_title,
                    json.dumps(payload.job_directions, ensure_ascii=False),
                    json.dumps(payload.cities, ensure_ascii=False),
                    payload.job_url,
                    payload.job_text,
                    payload.jd_summary,
                    payload.deadline.isoformat() if payload.deadline else None,
                    payload.fit_score,
                    payload.priority.value,
                    payload.recommended_resume_version,
                    payload.current_status.value,
                    payload.next_action,
                    payload.final_result,
                    payload.referral_notes,
                    payload.notes,
                    None,
                    timestamp,
                    timestamp,
                ),
            )
            job_id = cursor.lastrowid
        result = self.get_by_id(job_id)
        assert result is not None
        return result

    def list_all(self) -> list[JobApplicationDetail]:
        with self.database.connection() as connection:
            rows = connection.execute("SELECT * FROM job_applications ORDER BY id DESC").fetchall()
        return [self._row_to_job(row) for row in rows]

    def get_by_id(self, job_id: int) -> JobApplicationDetail | None:
        with self.database.connection() as connection:
            row = connection.execute("SELECT * FROM job_applications WHERE id = ?", (job_id,)).fetchone()
        return None if row is None else self._row_to_job(row)

    def set_external_main_record_id(self, job_id: int, external_id: str) -> None:
        with self.database.connection() as connection:
            connection.execute(
                "UPDATE job_applications SET external_main_record_id = ?, updated_at = ? WHERE id = ?",
                (external_id, _now(), job_id),
            )

    def update_status(self, job_id: int, status: str, next_action: str | None) -> None:
        with self.database.connection() as connection:
            connection.execute(
                """
                UPDATE job_applications
                SET current_status = ?, next_action = ?, updated_at = ?
                WHERE id = ?
                """,
                (status, next_action, _now(), job_id),
            )

    def update_details(self, job_id: int, next_action: str | None, notes: str | None) -> None:
        with self.database.connection() as connection:
            connection.execute(
                "UPDATE job_applications SET next_action = ?, notes = ?, updated_at = ? WHERE id = ?",
                (next_action, notes, _now(), job_id),
            )

    def delete_candidate_job_data(self, candidate_job_id: int) -> None:
        with self.database.connection() as connection:
            job_rows = connection.execute(
                "SELECT id FROM job_applications WHERE candidate_job_id = ?",
                (candidate_job_id,),
            ).fetchall()
            job_ids = [row["id"] for row in job_rows]
            review_rows = []
            if job_ids:
                placeholders = ", ".join("?" for _ in job_ids)
                review_rows = connection.execute(
                    f"SELECT id FROM interview_reviews WHERE job_application_id IN ({placeholders})",
                    job_ids,
                ).fetchall()
                connection.execute(
                    f"DELETE FROM interview_question_sets WHERE job_application_id IN ({placeholders})",
                    job_ids,
                )
                connection.execute(
                    f"DELETE FROM interview_reviews WHERE job_application_id IN ({placeholders})",
                    job_ids,
                )
                connection.execute(
                    f"DELETE FROM interview_events WHERE job_application_id IN ({placeholders})",
                    job_ids,
                )
                connection.execute(
                    f"DELETE FROM application_submissions WHERE job_application_id IN ({placeholders})",
                    job_ids,
                )
                connection.execute(
                    f"DELETE FROM sync_events WHERE entity_type = 'job_application' AND entity_id IN ({placeholders})",
                    job_ids,
                )
                connection.execute(
                    f"DELETE FROM job_applications WHERE id IN ({placeholders})",
                    job_ids,
                )

            review_ids = [row["id"] for row in review_rows]
            if review_ids:
                placeholders = ", ".join("?" for _ in review_ids)
                connection.execute(
                    f"DELETE FROM sync_events WHERE entity_type = 'interview_review' AND entity_id IN ({placeholders})",
                    review_ids,
                )
            connection.execute(
                "DELETE FROM sync_events WHERE entity_type = 'candidate_job' AND entity_id = ?",
                (candidate_job_id,),
            )
            connection.execute("DELETE FROM candidate_jobs WHERE id = ?", (candidate_job_id,))

    def _row_to_job(self, row) -> JobApplicationDetail:
        return JobApplicationDetail(
            id=row["id"],
            candidate_job_id=row["candidate_job_id"],
            company=row["company"],
            job_title=row["job_title"],
            job_directions=_json_loads(row["job_directions_json"]),
            cities=_json_loads(row["cities_json"]),
            job_url=row["job_url"],
            job_text=row["job_text"],
            jd_summary=row["jd_summary"],
            deadline=_parse_date(row["deadline"]),
            fit_score=row["fit_score"],
            priority=row["priority"],
            recommended_resume_version=row["recommended_resume_version"],
            current_status=row["current_status"],
            next_action=row["next_action"],
            final_result=row["final_result"],
            referral_notes=row["referral_notes"],
            notes=row["notes"],
            external_main_record_id=row["external_main_record_id"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )


class SQLiteResumeRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    def create_version(self, name: str, description: str | None, original_filename: str, file_path: str, file_size: int) -> ResumeVersionDetail:
        with self.database.connection() as connection:
            cursor = connection.execute(
                "INSERT INTO resume_versions (name, description, original_filename, file_path, file_size, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (name, description, original_filename, file_path, file_size, _now()),
            )
        return self.get_version(cursor.lastrowid)

    def list_versions(self) -> list[ResumeVersionDetail]:
        with self.database.connection() as connection:
            rows = connection.execute("SELECT * FROM resume_versions ORDER BY created_at DESC").fetchall()
        return [self._resume(row) for row in rows]

    def get_version(self, version_id: int) -> ResumeVersionDetail | None:
        with self.database.connection() as connection:
            row = connection.execute("SELECT * FROM resume_versions WHERE id = ?", (version_id,)).fetchone()
        return None if row is None else self._resume(row)

    def delete_version(self, version_id: int) -> str | None:
        with self.database.connection() as connection:
            row = connection.execute("SELECT file_path FROM resume_versions WHERE id = ?", (version_id,)).fetchone()
            if row is None:
                return None
            if connection.execute("SELECT 1 FROM application_submissions WHERE resume_version_id = ?", (version_id,)).fetchone():
                raise ValueError("resume_version_in_use")
            connection.execute("DELETE FROM resume_versions WHERE id = ?", (version_id,))
        return row["file_path"]

    def list_submissions(self, job_id: int) -> list[ApplicationSubmissionDetail]:
        with self.database.connection() as connection:
            rows = connection.execute("SELECT s.*, r.name AS resume_name FROM application_submissions s JOIN resume_versions r ON r.id = s.resume_version_id WHERE s.job_application_id = ? ORDER BY s.submitted_on DESC, s.id DESC", (job_id,)).fetchall()
        return [self._submission(row) for row in rows]

    def create_submission(self, job_id: int, payload: ApplicationSubmissionCreate) -> ApplicationSubmissionDetail:
        with self.database.connection() as connection:
            cursor = connection.execute("INSERT INTO application_submissions (job_application_id, resume_version_id, submitted_on, channel, submission_url, notes, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)", (job_id, payload.resume_version_id, payload.submitted_on.isoformat(), payload.channel, payload.submission_url, payload.notes, _now()))
            row = connection.execute("SELECT s.*, r.name AS resume_name FROM application_submissions s JOIN resume_versions r ON r.id = s.resume_version_id WHERE s.id = ?", (cursor.lastrowid,)).fetchone()
        return self._submission(row)

    def delete_submission(self, job_id: int, submission_id: int) -> bool:
        with self.database.connection() as connection:
            cursor = connection.execute("DELETE FROM application_submissions WHERE id = ? AND job_application_id = ?", (submission_id, job_id))
        return cursor.rowcount > 0

    def _resume(self, row) -> ResumeVersionDetail:
        return ResumeVersionDetail(id=row["id"], name=row["name"], description=row["description"], original_filename=row["original_filename"], file_path=row["file_path"], file_size=row["file_size"], created_at=row["created_at"])

    def _submission(self, row) -> ApplicationSubmissionDetail:
        return ApplicationSubmissionDetail(id=row["id"], job_application_id=row["job_application_id"], resume_version_id=row["resume_version_id"], resume_name=row["resume_name"], submitted_on=row["submitted_on"], channel=row["channel"], submission_url=row["submission_url"], notes=row["notes"], created_at=row["created_at"])


class SQLiteInterviewArtifactRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    def create_question_set(self, payload: InterviewQuestionSetCreate) -> InterviewQuestionSetDetail:
        timestamp = _now()
        with self.database.connection() as connection:
            cursor = connection.execute(
                """
                INSERT INTO interview_question_sets (
                    job_application_id, round, interviewer_type, result_json, created_at
                ) VALUES (?, ?, ?, ?, ?)
                """,
                (
                    payload.job_application_id,
                    payload.round,
                    payload.interviewer_type,
                    payload.result.model_dump_json(),
                    timestamp,
                ),
            )
            record_id = cursor.lastrowid
        return InterviewQuestionSetDetail(
            id=record_id,
            job_application_id=payload.job_application_id,
            round=payload.round,
            interviewer_type=payload.interviewer_type,
            result=payload.result,
            created_at=timestamp,
        )

    def create_review(self, payload: InterviewReviewCreate) -> InterviewReviewDetail:
        timestamp = _now()
        with self.database.connection() as connection:
            cursor = connection.execute(
                """
                INSERT INTO interview_reviews (
                    job_application_id, round, interviewer_type, raw_questions_json, raw_answers_json,
                    raw_notes_json, result_json, review_status, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    payload.job_application_id,
                    payload.round,
                    payload.interviewer_type,
                    json.dumps([item.question for item in payload.items], ensure_ascii=False),
                    json.dumps([item.answer for item in payload.items], ensure_ascii=False),
                    json.dumps([item.notes for item in payload.items], ensure_ascii=False),
                    payload.result.model_dump_json() if payload.result else "",
                    payload.status,
                    timestamp,
                    timestamp,
                ),
            )
            record_id = cursor.lastrowid
        return InterviewReviewDetail(
            id=record_id,
            job_application_id=payload.job_application_id,
            round=payload.round,
            interviewer_type=payload.interviewer_type,
            items=payload.items,
            result=payload.result,
            status=payload.status,
            created_at=timestamp,
            updated_at=timestamp,
        )

    def get_review(self, review_id: int) -> InterviewReviewDetail | None:
        with self.database.connection() as connection:
            row = connection.execute("SELECT * FROM interview_reviews WHERE id = ?", (review_id,)).fetchone()
        return self._review_from_row(row) if row else None

    def update_review(self, review_id: int, payload: InterviewReviewCreate) -> InterviewReviewDetail:
        timestamp = _now()
        with self.database.connection() as connection:
            connection.execute(
                """
                UPDATE interview_reviews
                SET round = ?, interviewer_type = ?, raw_questions_json = ?, raw_answers_json = ?,
                    raw_notes_json = ?, result_json = ?, review_status = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    payload.round,
                    payload.interviewer_type,
                    json.dumps([item.question for item in payload.items], ensure_ascii=False),
                    json.dumps([item.answer for item in payload.items], ensure_ascii=False),
                    json.dumps([item.notes for item in payload.items], ensure_ascii=False),
                    payload.result.model_dump_json() if payload.result else "",
                    payload.status,
                    timestamp,
                    review_id,
                ),
            )
        review = self.get_review(review_id)
        if review is None:
            raise RuntimeError("interview review was not found after update")
        return review

    def list_question_sets(self, job_id: int) -> list[InterviewQuestionSetDetail]:
        with self.database.connection() as connection:
            rows = connection.execute(
                "SELECT * FROM interview_question_sets WHERE job_application_id = ? ORDER BY id DESC",
                (job_id,),
            ).fetchall()
        return [
            InterviewQuestionSetDetail(
                id=row["id"],
                job_application_id=row["job_application_id"],
                round=row["round"],
                interviewer_type=row["interviewer_type"],
                result=InterviewQuestionResult.model_validate_json(_json_text(row["result_json"])),
                created_at=row["created_at"],
            )
            for row in rows
        ]

    def list_reviews(self, job_id: int) -> list[InterviewReviewDetail]:
        with self.database.connection() as connection:
            rows = connection.execute(
                "SELECT * FROM interview_reviews WHERE job_application_id = ? ORDER BY id DESC",
                (job_id,),
            ).fetchall()
        return [self._review_from_row(row) for row in rows]

    @staticmethod
    def _review_from_row(row) -> InterviewReviewDetail:
        questions = _json_loads(row["raw_questions_json"])
        answers = _json_loads(row["raw_answers_json"])
        notes = _json_loads(row["raw_notes_json"] or "[]")
        items = [
            InterviewReviewItem(
                question=question,
                answer=answers[index] if index < len(answers) else "",
                notes=notes[index] if index < len(notes) else "",
            )
            for index, question in enumerate(questions)
        ]
        result_json = row["result_json"]
        return InterviewReviewDetail(
            id=row["id"],
            job_application_id=row["job_application_id"],
            round=row["round"],
            interviewer_type=row["interviewer_type"],
            items=items,
            result=InterviewReviewResult.model_validate_json(_json_text(result_json)) if result_json else None,
            status=row["review_status"],
            created_at=row["created_at"],
            updated_at=row["updated_at"] or row["created_at"],
        )

    def create_event(self, job_id: int, payload: InterviewEventCreateRequest) -> InterviewEventDetail:
        timestamp = _now()
        with self.database.connection() as connection:
            cursor = connection.execute(
                """
                INSERT INTO interview_events (
                    job_application_id, round, scheduled_at, interviewer_type,
                    result, notes, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    job_id,
                    payload.round,
                    payload.scheduled_at.isoformat() if payload.scheduled_at else None,
                    payload.interviewer_type,
                    payload.result.value,
                    payload.notes,
                    timestamp,
                    timestamp,
                ),
            )
            event_id = cursor.lastrowid
        event = self.get_event(event_id)
        assert event is not None
        return event

    def list_events(self, job_id: int | None = None) -> list[InterviewEventDetail]:
        query = "SELECT * FROM interview_events"
        parameters: tuple = ()
        if job_id is not None:
            query += " WHERE job_application_id = ?"
            parameters = (job_id,)
        query += " ORDER BY scheduled_at IS NULL, scheduled_at, id DESC"
        with self.database.connection() as connection:
            rows = connection.execute(query, parameters).fetchall()
        return [self._row_to_event(row) for row in rows]

    def get_event(self, event_id: int) -> InterviewEventDetail | None:
        with self.database.connection() as connection:
            row = connection.execute("SELECT * FROM interview_events WHERE id = ?", (event_id,)).fetchone()
        return None if row is None else self._row_to_event(row)

    def update_event(self, event_id: int, payload: InterviewEventUpdateRequest) -> InterviewEventDetail:
        values = payload.model_dump(exclude_unset=True)
        assignments: list[str] = []
        parameters: list = []
        for field, value in values.items():
            assignments.append(f"{field} = ?")
            if field == "scheduled_at" and value is not None:
                value = value.isoformat()
            if field == "result" and value is not None:
                value = value.value
            parameters.append(value)
        assignments.append("updated_at = ?")
        parameters.append(_now())
        parameters.append(event_id)
        with self.database.connection() as connection:
            connection.execute(
                f"UPDATE interview_events SET {', '.join(assignments)} WHERE id = ?",
                tuple(parameters),
            )
        event = self.get_event(event_id)
        assert event is not None
        return event

    def _row_to_event(self, row) -> InterviewEventDetail:
        return InterviewEventDetail(
            id=row["id"],
            job_application_id=row["job_application_id"],
            round=row["round"],
            scheduled_at=row["scheduled_at"],
            interviewer_type=row["interviewer_type"],
            result=row["result"],
            notes=row["notes"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )


class SQLiteSyncEventRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    def create(self, payload: SyncEventCreate) -> None:
        with self.database.connection() as connection:
            connection.execute(
                """
                INSERT INTO sync_events (
                    entity_type, entity_id, sink_type, action, success, error_message, payload_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    payload.entity_type,
                    payload.entity_id,
                    payload.sink_type,
                    payload.action.value,
                    int(payload.success),
                    payload.error_message,
                    json.dumps(payload.payload, ensure_ascii=False),
                    _now(),
                ),
            )
