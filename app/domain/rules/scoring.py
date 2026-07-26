from app.domain.enums import AdmissionRecommendation, Priority
from app.domain.schemas.jobs import FilterResult


def score_to_priority(score: int) -> Priority:
    if score >= 90:
        return Priority.S
    if score >= 75:
        return Priority.A
    if score >= 60:
        return Priority.B
    return Priority.C


def derive_recommendation(filter_result: FilterResult, fit_score: int, min_fit_score: int) -> AdmissionRecommendation:
    if not filter_result.passed:
        return AdmissionRecommendation.REJECT
    if fit_score >= min_fit_score:
        return AdmissionRecommendation.RECOMMEND
    return AdmissionRecommendation.HOLD
