import re
import sqlite3
from contextlib import contextmanager
from contextvars import ContextVar, Token
from pathlib import Path
from typing import Any


class _PostgresCursor:
    def __init__(self, cursor, connection) -> None:
        self._cursor = cursor
        self._connection = connection

    @property
    def lastrowid(self) -> int:
        with self._connection.cursor() as cursor:
            cursor.execute("SELECT LASTVAL() AS id")
            row = cursor.fetchone()
        return int(row["id"])

    @property
    def rowcount(self) -> int:
        return self._cursor.rowcount

    def fetchone(self):
        return self._cursor.fetchone()

    def fetchall(self):
        return self._cursor.fetchall()


class _PostgresConnection:
    def __init__(self, connection) -> None:
        self._connection = connection

    def execute(self, query: str, parameters: tuple | list = ()) -> _PostgresCursor:
        translated_query = re.sub(r"\?", "%s", query)
        cursor = self._connection.cursor()
        cursor.execute(translated_query, tuple(parameters))
        return _PostgresCursor(cursor, self._connection)


class Database:
    """Database connection factory with a per-request RLS user context."""

    def __init__(self, sqlite_path: str, database_url: str | None = None) -> None:
        self.path = Path(sqlite_path)
        self.database_url = database_url
        self._current_user_id: ContextVar[str | None] = ContextVar("current_user_id", default=None)
        if not self.is_postgres:
            self.path.parent.mkdir(parents=True, exist_ok=True)

    @property
    def is_postgres(self) -> bool:
        return bool(self.database_url and self.database_url.startswith(("postgres://", "postgresql://")))

    @property
    def current_user_id(self) -> str | None:
        return self._current_user_id.get()

    def set_current_user(self, user_id: str | None) -> Token:
        return self._current_user_id.set(user_id)

    def reset_current_user(self, token: Token) -> None:
        self._current_user_id.reset(token)

    @contextmanager
    def connection(self):
        if not self.is_postgres:
            connection = sqlite3.connect(self.path)
            connection.row_factory = sqlite3.Row
            try:
                yield connection
                connection.commit()
            finally:
                connection.close()
            return

        try:
            import psycopg
            from psycopg.rows import dict_row
        except ImportError as exc:  # pragma: no cover - exercised in deployed environment
            raise RuntimeError("PostgreSQL mode requires psycopg[binary]") from exc

        connection = psycopg.connect(self.database_url, row_factory=dict_row)
        try:
            user_id = self.current_user_id
            if user_id:
                connection.execute("SELECT set_config('app.user_id', %s, false)", (user_id,))
            yield _PostgresConnection(connection)
            connection.commit()
        finally:
            connection.close()

    def initialize(self) -> None:
        if self.is_postgres:
            return
        with self.connection() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS profile (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    profile_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS candidate_jobs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    search_batch TEXT,
                    source TEXT NOT NULL,
                    job_url TEXT,
                    job_text TEXT NOT NULL,
                    company TEXT NOT NULL,
                    job_title TEXT NOT NULL,
                    job_directions_json TEXT NOT NULL,
                    cities_json TEXT NOT NULL,
                    jd_summary TEXT NOT NULL,
                    fit_score INTEGER NOT NULL,
                    priority TEXT NOT NULL,
                    admission_recommendation TEXT NOT NULL,
                    excluded_reason TEXT,
                    is_confirmed INTEGER NOT NULL,
                    is_synced_to_main INTEGER NOT NULL,
                    external_candidate_record_id TEXT,
                    parsed_job_json TEXT NOT NULL,
                    filter_result_json TEXT NOT NULL,
                    score_result_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS job_applications (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    candidate_job_id INTEGER NOT NULL,
                    company TEXT NOT NULL,
                    job_title TEXT NOT NULL,
                    job_directions_json TEXT NOT NULL,
                    cities_json TEXT NOT NULL,
                    job_url TEXT,
                    job_text TEXT NOT NULL,
                    jd_summary TEXT NOT NULL,
                    deadline TEXT,
                    fit_score INTEGER NOT NULL,
                    priority TEXT NOT NULL,
                    recommended_resume_version TEXT NOT NULL,
                    current_status TEXT NOT NULL,
                    next_action TEXT,
                    final_result TEXT,
                    referral_notes TEXT,
                    notes TEXT,
                    external_main_record_id TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS sync_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    entity_type TEXT NOT NULL,
                    entity_id INTEGER NOT NULL,
                    sink_type TEXT NOT NULL,
                    action TEXT NOT NULL,
                    success INTEGER NOT NULL,
                    error_message TEXT,
                    payload_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS interview_question_sets (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    job_application_id INTEGER NOT NULL,
                    round TEXT NOT NULL,
                    interviewer_type TEXT NOT NULL,
                    result_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS interview_reviews (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    job_application_id INTEGER NOT NULL,
                    round TEXT NOT NULL,
                    interviewer_type TEXT NOT NULL,
                    raw_questions_json TEXT NOT NULL,
                    raw_answers_json TEXT NOT NULL,
                    result_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    raw_notes_json TEXT NOT NULL DEFAULT '[]',
                    review_status TEXT NOT NULL DEFAULT 'draft',
                    updated_at TEXT NOT NULL DEFAULT ''
                );

                CREATE TABLE IF NOT EXISTS interview_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    job_application_id INTEGER NOT NULL,
                    round TEXT NOT NULL,
                    scheduled_at TEXT,
                    interviewer_type TEXT NOT NULL,
                    result TEXT NOT NULL,
                    notes TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS resume_versions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    description TEXT,
                    original_filename TEXT NOT NULL,
                    file_path TEXT NOT NULL,
                    file_size INTEGER NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS application_submissions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    job_application_id INTEGER NOT NULL,
                    resume_version_id INTEGER NOT NULL,
                    submitted_on TEXT NOT NULL,
                    channel TEXT NOT NULL,
                    submission_url TEXT,
                    notes TEXT,
                    created_at TEXT NOT NULL
                );
                """
            )
            review_columns = {row["name"] for row in connection.execute("PRAGMA table_info(interview_reviews)").fetchall()}
            migrations = {
                "raw_notes_json": "ALTER TABLE interview_reviews ADD COLUMN raw_notes_json TEXT NOT NULL DEFAULT '[]'",
                "review_status": "ALTER TABLE interview_reviews ADD COLUMN review_status TEXT NOT NULL DEFAULT 'generated'",
                "updated_at": "ALTER TABLE interview_reviews ADD COLUMN updated_at TEXT NOT NULL DEFAULT ''",
            }
            for column, statement in migrations.items():
                if column not in review_columns:
                    connection.execute(statement)
            connection.execute("UPDATE interview_reviews SET updated_at = created_at WHERE updated_at = ''")
