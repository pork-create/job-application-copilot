from dataclasses import dataclass

from app.infrastructure.config.settings import Settings


class AuthenticationError(Exception):
    pass


@dataclass(frozen=True)
class CurrentUser:
    id: str
    email: str | None


class SupabaseAuthService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def get_user(self, access_token: str) -> CurrentUser:
        if not self.settings.is_auth_configured():
            raise AuthenticationError("Supabase authentication is not configured")
        try:
            from supabase import create_client

            client = create_client(self.settings.supabase_url, self.settings.supabase_service_key)
            response = client.auth.get_user(access_token)
            user = response.user
        except Exception as exc:  # pragma: no cover - requires live Supabase
            raise AuthenticationError("Invalid or expired access token") from exc
        if user is None:
            raise AuthenticationError("Invalid or expired access token")
        return CurrentUser(id=str(user.id), email=user.email)
