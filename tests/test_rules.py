import unittest

from app.domain.enums import AdmissionRecommendation, Priority
from app.domain.rules.filtering import evaluate_job_filter
from app.domain.rules.scoring import derive_recommendation, score_to_priority
from app.domain.schemas.jobs import ParsedJob
from app.domain.schemas.profile import Profile


class RulesTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.profile = Profile(
            target_roles=["AI产品经理"],
            keywords=["AI产品", "大模型", "Agent", "数据分析"],
            exclude_keywords=["社招", "实习"],
            target_companies=["字节"],
            blacklist_companies=[],
            target_cities=["上海"],
            acceptable_cities=["北京"],
            min_fit_score=70,
            candidate_confirm_required=True,
            search_mode="conservative",
            search_frequency="manual",
        )

    def test_filter_rejects_city_out_of_scope(self) -> None:
        parsed = ParsedJob(
            company="字节",
            job_title="AI产品经理",
            job_direction=["AI产品"],
            city=["杭州"],
            job_type="2026秋招",
            responsibilities=["负责 AI 产品规划"],
            requirements=["理解大模型应用"],
            keywords=["AI产品", "大模型"],
            deadline=None,
            jd_summary="AI 产品岗位",
        )
        result = evaluate_job_filter(self.profile, parsed)
        self.assertFalse(result.passed)
        self.assertEqual(result.excluded_reason, "岗位城市不在目标范围内")

    def test_score_to_priority(self) -> None:
        self.assertEqual(score_to_priority(95), Priority.S)
        self.assertEqual(score_to_priority(80), Priority.A)
        self.assertEqual(score_to_priority(65), Priority.B)
        self.assertEqual(score_to_priority(20), Priority.C)

    def test_recommendation_mapping(self) -> None:
        class Filter:
            passed = True

        result = derive_recommendation(Filter(), 75, 70)
        self.assertEqual(result, AdmissionRecommendation.RECOMMEND)


if __name__ == "__main__":
    unittest.main()
