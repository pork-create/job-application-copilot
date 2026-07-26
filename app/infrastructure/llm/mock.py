import re

from app.domain.rules.scoring import score_to_priority
from app.domain.schemas.jobs import (
    CreateInterviewReviewRequest,
    FilterResult,
    GenerateInterviewQuestionsRequest,
    ImportJobRequest,
    InterviewQuestion,
    InterviewQuestionResult,
    InterviewReviewResult,
    JobApplicationDetail,
    ParsedJob,
    ScoreResult,
)
from app.domain.schemas.profile import Profile


class MockLLMProvider:
    def parse_job_description(self, payload: ImportJobRequest) -> ParsedJob:
        text = payload.job_text.strip()
        company = _first_match(text, [r"(阿里|腾讯|字节|美团|快手|小红书|百度|网易|京东|拼多多)"], default="未知公司")
        cities = _find_all(text, [r"(杭州|上海|北京|深圳|广州|南京|苏州|成都)"]) or ["未知"]
        title = _first_match(
            text,
            [r"(AI产品经理|产品经理|B端产品经理|数据产品经理|商业产品经理|策略产品经理)"],
            default="产品经理",
        )
        directions = []
        for label in ["AI产品", "B端产品", "数据产品", "商业产品", "策略产品", "搜索推荐", "电商产品", "平台产品"]:
            if label in text:
                directions.append(label)
        if not directions:
            if "AI" in text or "大模型" in text or "Agent" in text:
                directions.append("AI产品")
            else:
                directions.append("通用产品")
        keywords = []
        for keyword in ["大模型", "Agent", "AIGC", "数据分析", "需求分析", "产品规划", "B端", "AI产品"]:
            if keyword in text:
                keywords.append(keyword)
        requirements = _split_sentences(_extract_section(text, ["任职要求", "岗位要求", "职位要求"]))
        responsibilities = _split_sentences(_extract_section(text, ["岗位职责", "工作职责", "你将负责"]))
        summary = _build_summary(company, title, directions, cities, keywords)

        return ParsedJob(
            company=company,
            job_title=title,
            job_direction=directions,
            city=cities,
            job_type="2026秋招" if "秋招" in text or "校招" in text else "未知类型",
            responsibilities=responsibilities[:6],
            requirements=requirements[:6],
            keywords=keywords[:8],
            deadline=None,
            jd_summary=summary[:150],
        )

    def score_job_fit(self, profile: Profile, parsed_job: ParsedJob, filter_result: FilterResult) -> ScoreResult:
        direction_score = 25 if any(direction in profile.keywords or direction in profile.target_roles for direction in parsed_job.job_direction) else 12
        keyword_hits = sum(1 for keyword in parsed_job.keywords if keyword in profile.keywords)
        project_score = min(25, 10 + keyword_hits * 4)
        product_score = 20 if any(item in parsed_job.jd_summary for item in ["产品", "需求", "规划"]) else 10
        ai_data_score = 20 if any(item in parsed_job.jd_summary for item in ["AI", "大模型", "数据"]) else 8
        roi_score = 10 if parsed_job.company in profile.target_companies else 6
        fit_score = max(0, min(100, direction_score + project_score + product_score + ai_data_score + roi_score))
        if not filter_result.passed:
            fit_score = min(fit_score, 59)
        priority = score_to_priority(fit_score)
        recommendation = "建议投递" if fit_score >= profile.min_fit_score and filter_result.passed else "建议谨慎评估"

        strengths = []
        risks = []
        if any(direction == "AI产品" for direction in parsed_job.job_direction):
            strengths.append("岗位方向与 AI 产品目标一致")
        if keyword_hits >= 2:
            strengths.append("JD 关键词与当前求职偏好重合度较高")
        if parsed_job.company in profile.target_companies:
            strengths.append("目标公司命中，投递价值较高")
        if not strengths:
            strengths.append("岗位和目标方向存在一定关联，可作为补充投递选项")

        if "数据分析" not in parsed_job.keywords:
            risks.append("JD 中数据能力信号偏弱，需人工确认真实要求")
        if parsed_job.company == "未知公司":
            risks.append("公司信息未识别，需要补充核验")
        if not filter_result.passed:
            risks.append(filter_result.excluded_reason or "岗位存在硬性风险")

        next_action = "建议补充简历匹配点并准备 3 个相关项目案例"
        return ScoreResult(
            fit_score=fit_score,
            priority=priority,
            resume_version=_pick_resume_version(parsed_job),
            recommendation=recommendation,
            strengths=strengths,
            risks=risks,
            next_action=next_action,
        )

    def generate_interview_questions(
        self,
        job: JobApplicationDetail,
        payload: GenerateInterviewQuestionsRequest,
    ) -> InterviewQuestionResult:
        base_questions = [
            InterviewQuestion(
                question=f"请介绍一个与你申请的{job.job_title}最相关的项目经历。",
                intent="考察项目匹配度与表达结构",
            ),
            InterviewQuestion(
                question="你会如何定义这个岗位核心场景下的成功指标？",
                intent="考察产品指标意识和业务理解",
            ),
            InterviewQuestion(
                question="如果要把大模型能力落地到业务流程，你会如何设计方案？",
                intent="考察 AI 产品理解与落地能力",
            ),
        ]
        follow_ups = [
            "这个方案最难推动的环节是什么？",
            "如果资源受限，你会优先做哪一步？",
            "你如何验证方案确实带来了用户价值？",
        ]
        dimensions = ["业务理解", "产品设计", "数据与指标", "AI 能力认知", "沟通推进"]
        return InterviewQuestionResult(
            job_record_id=job.id,
            round=payload.round,
            interviewer_type=payload.interviewer_type,
            questions=base_questions,
            follow_ups=follow_ups,
            evaluation_dimensions=dimensions,
        )

    def generate_interview_review(
        self,
        job: JobApplicationDetail,
        payload: CreateInterviewReviewRequest,
    ) -> InterviewReviewResult:
        issue_count = min(len(payload.raw_questions), len(payload.raw_answers))
        summary = f"本次{payload.round}围绕{job.job_title}的岗位匹配度、项目拆解与 AI 能力展开，整体回答完成度中等，仍有提升空间。"
        exposed_issues = [
            "回答偏描述经历，缺少指标结果和量化影响。",
            "对方案取舍的表达不够清晰，缺少优先级判断。",
            "AI 相关回答提到概念较多，缺少具体落地细节。",
        ][: max(1, min(3, issue_count or 1))]
        improvement_actions = [
            "为每段项目经历补齐背景、目标、动作、结果四段式表达。",
            "准备 2 个带指标提升的数据化案例。",
            "补充一个 Agent 或大模型能力在业务流程中的具体落地案例。",
        ]
        return InterviewReviewResult(
            summary=summary,
            strengths=[
                "能够结合自身项目经历说明岗位匹配点",
                "对 AI 产品方向有明确的兴趣与基础认知",
            ],
            exposed_issues=exposed_issues,
            improvement_actions=improvement_actions,
            next_actions=improvement_actions[:2],
        )


def _first_match(text: str, patterns: list[str], default: str) -> str:
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            return match.group(1)
    return default


def _find_all(text: str, patterns: list[str]) -> list[str]:
    results: list[str] = []
    for pattern in patterns:
        for item in re.findall(pattern, text):
            value = item if isinstance(item, str) else item[0]
            if value not in results:
                results.append(value)
    return results


def _extract_section(text: str, section_titles: list[str]) -> str:
    for title in section_titles:
        if title in text:
            fragment = text.split(title, 1)[1]
            return fragment[:120]
    return text[:120]


def _split_sentences(text: str) -> list[str]:
    parts = re.split(r"[；;。\n]", text)
    return [part.strip("-• ").strip() for part in parts if len(part.strip()) >= 6][:6]


def _build_summary(company: str, title: str, directions: list[str], cities: list[str], keywords: list[str]) -> str:
    direction_text = "、".join(directions)
    city_text = "、".join(cities)
    keyword_text = "、".join(keywords[:4]) if keywords else "产品规划、跨团队协作"
    return f"{company}{title}岗位，方向偏{direction_text}，工作地点集中在{city_text}，JD 重点提到{keyword_text}。"


def _pick_resume_version(parsed_job: ParsedJob) -> str:
    mapping = {
        "AI产品": "AI产品版",
        "B端产品": "B端产品版",
        "数据产品": "数据产品版",
        "商业产品": "商业产品版",
    }
    for direction in parsed_job.job_direction:
        if direction in mapping:
            return mapping[direction]
    return "通用产品版"
