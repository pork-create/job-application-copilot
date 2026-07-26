from __future__ import annotations

import argparse
import json
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


DEMO_SOURCE = "demo-seed-2026-autumn"

DEMO_JOBS = [
    {
        "job_text": """阿里 2026秋招 AI产品经理 杭州
岗位职责：负责大模型 Agent 产品规划、需求分析和产品落地；结合数据分析持续优化用户体验。
任职要求：有 AI产品、AIGC 或 B端项目经验，具备产品规划、跨团队协作和数据分析能力。""",
        "job_url": "https://example.com/jobs/alibaba-ai-pm",
        "status_path": ["待投递", "已投递", "一面", "二面", "业务终面", "HR面", "Offer"],
    },
    {
        "job_text": """腾讯 2026校招 AI产品经理 深圳
岗位职责：负责企业服务场景下的大模型产品和 Agent 平台，完成需求分析、产品规划与迭代。
任职要求：理解 AIGC、B端和数据分析，能够推动研发、算法及业务团队协作。""",
        "job_url": "https://example.com/jobs/tencent-agent-pm",
        "status_path": ["待投递", "已投递", "一面", "二面", "业务终面", "HR面"],
    },
    {
        "job_text": """字节 2026秋招 数据产品经理 北京
岗位职责：负责数据产品规划、指标体系和数据分析平台建设，支持业务决策。
任职要求：具备需求分析、数据分析、产品规划经验，理解 AI产品和大模型应用。""",
        "job_url": "https://example.com/jobs/bytedance-data-pm",
        "status_path": ["待投递", "已投递", "一面", "二面"],
    },
    {
        "job_text": """美团 2026秋招 B端产品经理 上海
岗位职责：负责商家 B端 产品规划、需求分析及平台产品迭代，提升业务效率。
任职要求：具备 B端 产品经验、数据分析能力和跨团队推进能力。""",
        "job_url": "https://example.com/jobs/meituan-b-pm",
        "status_path": ["待投递", "已投递", "一面"],
    },
    {
        "job_text": """百度 2026校招 AI产品经理 北京
岗位职责：参与大模型搜索产品、AIGC 功能和用户增长工具的产品规划。
任职要求：有 AI产品 项目经验，熟悉需求分析、数据分析和产品规划。""",
        "job_url": "https://example.com/jobs/baidu-ai-pm",
        "status_path": ["待投递", "已投递", "笔试/测评"],
    },
    {
        "job_text": """小红书 2026秋招 产品经理 上海
岗位职责：负责社区产品需求分析、产品规划和内容体验优化。
任职要求：用户洞察敏锐，能够使用数据分析验证产品方案并推动落地。""",
        "job_url": "https://example.com/jobs/xhs-community-pm",
        "status_path": ["待投递", "已投递"],
    },
    {
        "job_text": """京东 2026秋招 商业产品经理 北京
岗位职责：负责商业化平台产品规划、需求分析和 B端 系统建设。
任职要求：具备数据分析能力，能协同业务和研发推进复杂项目。""",
        "job_url": "https://example.com/jobs/jd-commercial-pm",
        "status_path": ["待投递", "已投递", "一面", "拒绝"],
    },
    {
        "job_text": """网易 2026秋招 产品经理 杭州
岗位职责：负责平台产品需求分析、版本规划和跨团队项目推进。
任职要求：逻辑清晰，具备产品规划、用户研究和数据分析基础。""",
        "job_url": "https://example.com/jobs/netease-platform-pm",
        "status_path": ["待投递"],
    },
    {
        "job_text": """快手 2026校招 策略产品经理 北京
岗位职责：负责推荐策略产品、实验设计和数据分析，持续提升核心指标。
任职要求：熟悉需求分析、产品规划和搜索推荐业务，有较强数据敏感度。""",
        "job_url": "https://example.com/jobs/kuaishou-strategy-pm",
        "status_path": None,
    },
    {
        "job_text": """某外包公司 社招 销售运营 成都
岗位职责：负责客户销售、电话拓展和日常运营工作。
任职要求：接受外包安排，有客服或纯运营经验优先，本岗位不是校招。""",
        "job_url": "https://example.com/jobs/outsourcing-sales",
        "status_path": None,
    },
]


def api_request(base_url: str, method: str, path: str, payload: dict[str, Any] | None = None) -> Any:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
    request = Request(
        f"{base_url.rstrip('/')}{path}",
        data=body,
        method=method,
        headers={"Content-Type": "application/json; charset=utf-8"},
    )
    try:
        with urlopen(request, timeout=10) as response:
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"{method} {path} 返回 {exc.code}: {detail}") from exc
    except URLError as exc:
        raise RuntimeError(f"无法连接 {base_url}，请先启动本地服务") from exc


def seed(base_url: str) -> dict[str, Any]:
    existing_candidates = api_request(base_url, "GET", "/candidate-jobs")
    if any(item["source"] == DEMO_SOURCE for item in existing_candidates):
        created_events = ensure_demo_interview_events(base_url)
        return {
            "skipped": True,
            "message": "演示数据已存在，本次未重复导入。",
            "created_interview_events": created_events,
            "overview": api_request(base_url, "GET", "/dashboard/overview"),
        }

    created_jobs: list[dict[str, Any]] = []
    for index, demo_job in enumerate(DEMO_JOBS, start=1):
        imported = api_request(
            base_url,
            "POST",
            "/candidate-jobs/import",
            {
                "job_text": demo_job["job_text"],
                "job_url": demo_job["job_url"],
                "source": DEMO_SOURCE,
                "search_batch": "2026秋招演示批次",
            },
        )
        candidate = imported["candidate_job"]
        status_path = demo_job["status_path"]
        if status_path is None:
            continue

        confirmed = api_request(base_url, "POST", f"/jobs/from-candidate/{candidate['id']}")
        job = confirmed["job"]
        for status in status_path:
            updated = api_request(
                base_url,
                "PATCH",
                f"/jobs/{job['id']}/status",
                {"current_status": status},
            )
            job = updated["job"]
        created_jobs.append(job)

        if index in {2, 3, 4}:
            api_request(
                base_url,
                "POST",
                f"/jobs/{job['id']}/interview-questions",
                {"round": job["current_status"], "interviewer_type": "业务面试官"},
            )
        if index in {3, 4}:
            api_request(
                base_url,
                "POST",
                f"/jobs/{job['id']}/interview-reviews",
                {
                    "round": "一面",
                    "interviewer_type": "业务面试官",
                    "raw_questions": [
                        "请介绍一个最有代表性的产品项目。",
                        "你如何定义产品成功指标？",
                    ],
                    "raw_answers": [
                        "介绍了项目背景、个人职责和上线结果，但量化指标不够完整。",
                        "从用户价值、业务价值和过程指标三个层次进行了拆解。",
                    ],
                },
            )

    created_events = ensure_demo_interview_events(base_url)
    overview = api_request(base_url, "GET", "/dashboard/overview")
    return {
        "skipped": False,
        "candidate_count": len(DEMO_JOBS),
        "formal_job_count": len(created_jobs),
        "created_interview_events": created_events,
        "overview": overview,
    }


def ensure_demo_interview_events(base_url: str) -> int:
    existing_events = api_request(base_url, "GET", "/workspace/interviews")
    if existing_events:
        return 0
    jobs = api_request(base_url, "GET", "/jobs")
    events_by_company = {
        "腾讯": {
            "round": "HR面",
            "scheduled_at": "2026-07-19T15:00:00+08:00",
            "interviewer_type": "HR",
            "result": "待进行",
            "notes": "准备薪资、工作地点、到岗时间和稳定性表达",
        },
        "字节": {
            "round": "二面",
            "scheduled_at": "2026-07-18T19:30:00+08:00",
            "interviewer_type": "业务负责人",
            "result": "待进行",
            "notes": "重点准备指标拆解、方案取舍和 AI 项目落地",
        },
        "美团": {
            "round": "一面",
            "scheduled_at": "2026-07-16T10:00:00+08:00",
            "interviewer_type": "业务面试官",
            "result": "通过",
            "notes": "已完成复盘，需要补充项目量化结果",
        },
    }
    created = 0
    for job in jobs:
        payload = events_by_company.get(job["company"])
        if payload is None:
            continue
        api_request(base_url, "POST", f"/jobs/{job['id']}/interview-events", payload)
        created += 1
    return created


def main() -> None:
    parser = argparse.ArgumentParser(description="为 Job Application Copilot 导入中文演示数据")
    parser.add_argument("--base-url", default="http://127.0.0.1:8001")
    args = parser.parse_args()
    result = seed(args.base_url)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
