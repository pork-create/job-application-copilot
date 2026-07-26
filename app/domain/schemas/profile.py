from pydantic import BaseModel, Field


class Profile(BaseModel):
    target_roles: list[str] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)
    exclude_keywords: list[str] = Field(default_factory=list)
    target_companies: list[str] = Field(default_factory=list)
    blacklist_companies: list[str] = Field(default_factory=list)
    target_cities: list[str] = Field(default_factory=list)
    acceptable_cities: list[str] = Field(default_factory=list)
    min_fit_score: int = Field(default=70, ge=0, le=100)
    candidate_confirm_required: bool = True
    search_mode: str = "conservative"
    search_frequency: str = "manual"
