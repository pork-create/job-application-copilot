from app.domain.schemas.jobs import FilterResult, ParsedJob
from app.domain.schemas.profile import Profile


EXCLUDED_ROLE_KEYWORDS = {
    "社招": "岗位为社招，不符合秋招目标",
    "实习": "岗位为实习，不符合全职秋招目标",
    "销售": "岗位偏销售，不符合目标岗位方向",
    "客服": "岗位偏客服，不符合目标岗位方向",
    "运营": "岗位偏运营，需要人工复核",
    "外包": "岗位疑似外包，不建议投入时间",
}


def evaluate_job_filter(profile: Profile, parsed_job: ParsedJob) -> FilterResult:
    corpus = " ".join(
        [
            parsed_job.job_title,
            parsed_job.job_type,
            parsed_job.jd_summary,
            " ".join(parsed_job.requirements),
            " ".join(parsed_job.responsibilities),
            " ".join(parsed_job.keywords),
        ]
    )

    notes: list[str] = []
    for keyword, reason in EXCLUDED_ROLE_KEYWORDS.items():
        if keyword in corpus:
            return FilterResult(passed=False, excluded_reason=reason, filter_notes=[f"命中排除关键词：{keyword}"])

    city_set = {city for city in parsed_job.city if city != "未知"}
    allowed_cities = set(profile.target_cities + profile.acceptable_cities)
    if city_set and city_set.isdisjoint(allowed_cities):
        return FilterResult(
            passed=False,
            excluded_reason="岗位城市不在目标范围内",
            filter_notes=[f"识别城市：{', '.join(parsed_job.city)}"],
        )
    notes.append("城市符合目标范围或待人工补充")

    missing_signals = 0
    if parsed_job.company == "未知公司":
        missing_signals += 1
    if parsed_job.city == ["未知"]:
        missing_signals += 1
    if not parsed_job.requirements:
        missing_signals += 1
    if missing_signals >= 2:
        return FilterResult(
            passed=False,
            excluded_reason="JD 信息缺失较多，建议人工复核",
            filter_notes=["关键信息缺失超过阈值"],
        )

    notes.append("岗位信息完整度可接受")
    notes.append("未命中硬性排除条件")
    return FilterResult(passed=True, excluded_reason=None, filter_notes=notes)
