from app.domain.schemas.profile import Profile
from app.infrastructure.repositories.base import ProfileRepository


class ProfileService:
    def __init__(self, repository: ProfileRepository, default_profile: Profile) -> None:
        self.repository = repository
        self.default_profile = default_profile

    def get_profile(self) -> Profile:
        profile = self.repository.get()
        if profile is None:
            self.repository.save(self.default_profile)
            return self.default_profile
        return profile

    def update_profile(self, profile: Profile) -> Profile:
        self.repository.save(profile)
        return profile
