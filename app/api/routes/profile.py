from fastapi import APIRouter, Depends

from app.api.dependencies import get_profile_service
from app.application.services.profile import ProfileService
from app.domain.schemas.profile import Profile

router = APIRouter(prefix="/profile", tags=["profile"])


@router.get("", response_model=Profile)
def get_profile(service: ProfileService = Depends(get_profile_service)) -> Profile:
    return service.get_profile()


@router.put("", response_model=Profile)
def update_profile(payload: Profile, service: ProfileService = Depends(get_profile_service)) -> Profile:
    return service.update_profile(payload)
