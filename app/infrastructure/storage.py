from pathlib import Path
from uuid import uuid4

from app.infrastructure.config.settings import Settings
from app.infrastructure.db.database import Database


class LocalResumeStorage:
    def __init__(self, storage_path: str) -> None:
        self.storage_path = Path(storage_path)

    def upload(self, content: bytes, filename: str) -> str:
        self.storage_path.mkdir(parents=True, exist_ok=True)
        object_name = f"{uuid4().hex}.pdf"
        (self.storage_path / object_name).write_bytes(content)
        return object_name

    def download(self, object_name: str) -> bytes:
        return (self.storage_path / object_name).read_bytes()

    def delete(self, object_name: str) -> None:
        (self.storage_path / object_name).unlink(missing_ok=True)


class SupabaseResumeStorage:
    def __init__(self, settings: Settings, database: Database) -> None:
        self.settings = settings
        self.database = database

    def _client(self):
        from supabase import create_client

        return create_client(self.settings.supabase_url, self.settings.supabase_service_key)

    def upload(self, content: bytes, filename: str) -> str:
        user_id = self.database.current_user_id
        if not user_id:
            raise RuntimeError("A current user is required before uploading a resume")
        object_name = f"{user_id}/{uuid4().hex}-{filename}"
        self._client().storage.from_(self.settings.supabase_resume_bucket).upload(
            object_name,
            content,
            file_options={"content-type": "application/pdf", "upsert": "false"},
        )
        return object_name

    def download(self, object_name: str) -> bytes:
        return self._client().storage.from_(self.settings.supabase_resume_bucket).download(object_name)

    def delete(self, object_name: str) -> None:
        self._client().storage.from_(self.settings.supabase_resume_bucket).remove([object_name])
