from enum import Enum


class Priority(str, Enum):
    S = "S"
    A = "A"
    B = "B"
    C = "C"


class AdmissionRecommendation(str, Enum):
    RECOMMEND = "建议入库"
    HOLD = "暂缓"
    REJECT = "不建议"


class JobStatus(str, Enum):
    TO_EVALUATE = "待评估"
    TO_APPLY = "待投递"
    APPLIED = "已投递"
    ASSESSMENT = "笔试/测评"
    FIRST_ROUND = "一面"
    SECOND_ROUND = "二面"
    FINAL_BUSINESS = "业务终面"
    HR_ROUND = "HR面"
    OFFER = "Offer"
    REJECTED = "拒绝"
    ABANDONED = "放弃"
    NO_FEEDBACK = "无反馈"


class InterviewEventResult(str, Enum):
    SCHEDULED = "待进行"
    PASSED = "通过"
    FAILED = "未通过"
    CANCELLED = "取消"


class SyncAction(str, Enum):
    UPSERT_CANDIDATE = "upsert_candidate"
    INSERT_MAIN_JOB = "insert_main_job"
    UPDATE_MAIN_JOB_STATUS = "update_main_job_status"
    INSERT_INTERVIEW_REVIEW = "insert_interview_review"
