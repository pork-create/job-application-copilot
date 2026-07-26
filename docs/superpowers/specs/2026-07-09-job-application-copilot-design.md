# Job Application Copilot v0.1 设计稿

## 1. 目标与范围

本文档基于 2026 年 7 月 9 日的 PRD，定义 `Job Application Copilot` 第一版可实施的后端范围。

v0.1 的目标是构建一个可以本地运行、接口稳定、架构可扩展的单体后端服务，跑通以下闭环：

1. 导入岗位 JD。
2. 将 JD 解析为结构化字段。
3. 执行硬性过滤。
4. 生成匹配度评分与建议。
5. 写入候选岗位池。
6. 将候选岗位确认进入正式岗位主表。
7. 更新投递状态。
8. 生成定制化面试题。
9. 保存面试复盘。

v0.1 明确不做的内容：

- 全网自动爬取招聘平台岗位。
- 自动登录招聘平台。
- 验证码绕过。
- 自动投递简历。
- 自动联系 HR。
- 复杂前端页面。
- 多用户权限系统。
- 移动端 App。

## 2. 产品实现决策

本次实现策略定为 `生产骨架 + 本地可降级运行`。

含义如下：

- 代码结构按未来接入真实外部服务的方式组织。
- 默认本地环境在没有外部密钥时也能跑通核心流程。
- 所有外部依赖都收敛到接口后面，业务层不直接依赖具体供应商。

相比纯演示版实现，这个方案更符合 PRD 对“可运行、可调试、可扩展”的要求。

## 3. 整体架构

系统采用“模块化单体”架构，在单个后端进程内保持清晰分层。

### 3.1 分层设计

- `api`：FastAPI 路由、请求校验、响应序列化。
- `application`：用例编排、事务边界、跨模块流程组织。
- `domain`：领域枚举、领域模型、规则、评分逻辑、错误类型。
- `infrastructure`：持久化、外部服务适配器、配置加载、同步实现。

### 3.2 运行时技术选型

- API 框架：`FastAPI`
- 配置与数据校验：`Pydantic`
- ORM 与持久化：`SQLAlchemy + SQLite`
- 迁移工具：`Alembic`
- 测试框架：`pytest`

### 3.3 外部能力接口边界

以下接口从第一天就必须存在：

- `LLMProvider`
  - `parse_job_description`
  - `score_job_fit`
  - `generate_interview_questions`
  - `generate_interview_review`
- `SpreadsheetSink`
  - `upsert_candidate_job`
  - `insert_main_job`
  - `update_main_job_status`
  - `insert_interview_review`
- `ProfileStore`
- `CandidateJobStore`
- `JobApplicationStore`
- `InterviewArtifactStore`

v0.1 的具体实现包括：

- `MockLLMProvider`
- `OpenAILLMProvider`
- `LocalSpreadsheetSink`
- `FeishuSpreadsheetSink`
- `SqlAlchemy*Store`

本地默认环境使用 `MockLLMProvider` 和 `LocalSpreadsheetSink`。

## 4. 核心领域模型

### 4.1 Profile

用于保存求职偏好、筛选条件和评分阈值。

关键字段：

- `target_roles`
- `keywords`
- `exclude_keywords`
- `target_companies`
- `blacklist_companies`
- `target_cities`
- `acceptable_cities`
- `min_fit_score`
- `candidate_confirm_required`
- `search_mode`
- `search_frequency`

### 4.2 CandidateJob

表示“候选岗位池”中的记录，在进入正式岗位主表前作为缓冲层存在。

关键字段：

- `id`
- `search_batch`
- `source`
- `job_url`
- `job_text`
- `parsed_job_json`
- `filter_result_json`
- `score_result_json`
- `company`
- `job_title`
- `job_directions`
- `cities`
- `jd_summary`
- `fit_score`
- `priority`
- `admission_recommendation`
- `excluded_reason`
- `is_confirmed`
- `is_synced_to_main`
- `external_candidate_record_id`
- `created_at`
- `updated_at`

### 4.3 JobApplication

表示进入正式岗位主表后的投递记录。

关键字段：

- `id`
- `candidate_job_id`
- `company`
- `job_title`
- `job_directions`
- `cities`
- `job_url`
- `job_text`
- `jd_summary`
- `deadline`
- `fit_score`
- `priority`
- `recommended_resume_version`
- `current_status`
- `next_action`
- `final_result`
- `referral_notes`
- `notes`
- `external_main_record_id`
- `created_at`
- `updated_at`

### 4.4 InterviewQuestionSet

用于保存某个岗位在特定轮次和面试官类型下生成的一组面试题。

关键字段：

- `id`
- `job_application_id`
- `round`
- `interviewer_type`
- `questions_json`
- `created_at`

### 4.5 InterviewReview

用于保存用户录入的真实面试内容，以及 AI 生成的复盘结果。

关键字段：

- `id`
- `job_application_id`
- `round`
- `interviewer_type`
- `raw_questions`
- `raw_answers`
- `review_summary`
- `exposed_issues`
- `improvement_actions`
- `created_at`

### 4.6 SyncEvent

用于记录与外部系统同步时的行为和结果，便于排查问题。

关键字段：

- `id`
- `entity_type`
- `entity_id`
- `sink_type`
- `action`
- `success`
- `error_message`
- `payload_json`
- `created_at`

## 5. 结构化输出约束

所有 AI 输出在进入业务逻辑前，都必须通过 Pydantic Schema 校验。

### 5.1 ParsedJob

必需结构：

- `company`
- `job_title`
- `job_direction`
- `city`
- `job_type`
- `responsibilities`
- `requirements`
- `keywords`
- `deadline`
- `jd_summary`

兜底规则：

- 无法识别公司时，使用 `"未知公司"`。
- 无法识别城市时，使用 `["未知"]`。
- 无法识别截止时间时，使用 `null`。
- `jd_summary` 应控制在 150 字以内，至少保持简洁。

### 5.2 FilterResult

必需结构：

- `passed`
- `excluded_reason`
- `filter_notes`

### 5.3 ScoreResult

必需结构：

- `fit_score`
- `priority`
- `resume_version`
- `recommendation`
- `strengths`
- `risks`
- `next_action`

### 5.4 InterviewQuestionResult

必需结构：

- `job_record_id`
- `round`
- `interviewer_type`
- `questions`
- `follow_ups`
- `evaluation_dimensions`

### 5.5 InterviewReviewResult

必需结构：

- `summary`
- `exposed_issues`
- `improvement_actions`

## 6. 应用流程

### 6.1 导入候选岗位

输入：

- `job_text`
- `job_url`
- `source`

流程：

1. 读取当前生效的求职配置。
2. 通过 `LLMProvider` 解析 JD。
3. 执行硬性过滤规则。
4. 若解析成功，则继续调用 `LLMProvider` 生成匹配度评分。
5. 结合过滤结果与分数阈值，生成入库建议。
6. 持久化保存 `CandidateJob`。
7. 同步到 `SpreadsheetSink` 的候选岗位表。
8. 返回解析、过滤和评分结果。

### 6.2 确认候选岗位进入主表

输入：

- 候选岗位标识

流程：

1. 读取候选岗位记录。
2. 校验该岗位尚未被确认。
3. 创建 `JobApplication`。
4. 更新候选岗位为已确认、已同步主表。
5. 同步正式岗位记录到 `SpreadsheetSink`。
6. 返回创建后的主表记录。

### 6.3 更新投递状态

输入：

- 岗位 ID
- 新状态

流程：

1. 读取正式岗位记录。
2. 校验状态迁移是否合法。
3. 持久化新状态。
4. 按需重新生成 `next_action`。
5. 将状态变更同步到 `SpreadsheetSink`。

### 6.4 生成面试题

输入：

- 岗位 ID
- 面试轮次
- 面试官类型

流程：

1. 读取岗位记录和背景信息。
2. 通过 `LLMProvider` 生成结构化面试题集合。
3. 保存 `InterviewQuestionSet`。
4. 返回生成结果。

### 6.5 保存面试复盘

输入：

- 岗位 ID
- 面试轮次
- 面试官类型
- 真实问题
- 真实回答

流程：

1. 读取岗位记录。
2. 通过 `LLMProvider` 生成结构化复盘结果。
3. 保存 `InterviewReview`。
4. 同步复盘结果到 `SpreadsheetSink`。
5. 返回复盘结果。

## 7. 硬性过滤规则

硬性过滤属于领域规则，不能写在 provider 适配器中。

满足以下任意条件时，应标记为“不建议入库”：

- 明确是社招而非校招。
- 明确是实习岗而非全职秋招目标。
- 岗位明显偏销售。
- 岗位明显偏客服。
- 岗位明显偏纯运营。
- 岗位疑似外包。
- 城市不在目标城市和可接受城市范围内。
- JD 信息缺失严重。
- 学历或毕业时间要求明确不符合用户条件。

即使岗位被排除，也要保存过滤结果，方便用户回看原因。

## 8. 评分规则

评分公式与 PRD 保持一致：

- 岗位方向匹配：25
- 实习或项目经历匹配：25
- 产品能力匹配：20
- AI 或数据能力匹配：20
- 投递性价比：10

优先级映射：

- `90-100` => `S`
- `75-89` => `A`
- `60-74` => `B`
- `0-59` => `C`

入库建议规则：

- 当 `filter_result.passed` 为 `false` 时，建议为 `不建议`。
- 当 `filter_result.passed` 为 `true` 且 `fit_score >= min_fit_score` 时，建议为 `建议入库`。
- 当 `filter_result.passed` 为 `true` 且 `fit_score < min_fit_score` 时，建议为 `暂缓`。

## 9. API 范围

### 9.1 求职配置

- `GET /profile`
- `PUT /profile`

### 9.2 候选岗位

- `POST /candidate-jobs/import`
- `GET /candidate-jobs`
- `GET /candidate-jobs/{id}`
- `POST /candidate-jobs/{id}/confirm`

### 9.3 正式岗位

- `GET /jobs`
- `GET /jobs/{id}`
- `PATCH /jobs/{id}/status`

### 9.4 面试准备

- `POST /jobs/{id}/interview-questions`

### 9.5 面试复盘

- `POST /jobs/{id}/interview-reviews`

### 9.6 健康检查与系统信息

- `GET /health`
- `GET /system/providers`

## 10. 目录结构

建议的初始目录如下：

```text
app/
  api/
    routes/
    dependencies.py
  application/
    services/
    dto/
  domain/
    enums.py
    errors.py
    rules/
    schemas/
  infrastructure/
    config/
    db/
    llm/
    sinks/
    repositories/
  main.py
tests/
  api/
  application/
  domain/
docs/
  superpowers/
    specs/
```

关键文件职责：

- `app/main.py`：FastAPI 入口与路由注册。
- `app/infrastructure/config/settings.py`：配置加载与 provider 选择。
- `app/application/services/import_job.py`：候选岗位导入流程编排。
- `app/domain/rules/filtering.py`：硬性过滤规则。
- `app/domain/rules/scoring.py`：评分归一化与优先级映射。
- `app/infrastructure/llm/mock.py`：本地可复现的 mock LLM 实现。
- `app/infrastructure/sinks/local.py`：本地开发用表格落地实现。
- `app/infrastructure/sinks/feishu.py`：飞书适配器，初期允许是骨架或部分实现。

## 11. 错误处理

系统必须以结构化方式失败，而不是直接崩溃。

规则如下：

- LLM 解析失败时，返回类型明确的应用层错误，不得导致接口崩溃。
- Schema 校验失败时，返回带 provider 上下文的结构化错误。
- 外部同步失败时，默认不回滚本地核心数据，而是写入 `SyncEvent` 失败日志。
- 重复确认候选岗位时，返回具备幂等语义的错误响应。
- 记录不存在时返回 `404`。
- 非法状态迁移时返回 `409`。

统一错误响应字段：

- `code`
- `message`
- `details`

## 12. 测试策略

测试重点放在最容易回归的部分：

- 硬性过滤规则单元测试
- 评分映射单元测试
- 结构化 Schema 校验测试
- 候选岗位导入流程服务测试
- 候选岗位确认流程服务测试
- 状态更新 API 测试
- `MockLLMProvider` 接口契约测试

v0.1 暂不要求端到端浏览器测试。

## 13. 开发顺序

建议按以下顺序实施：

1. 搭建 FastAPI 应用骨架、配置系统和健康检查接口。
2. 增加领域枚举和 Pydantic Schema。
3. 增加 SQLite 数据模型和仓储层。
4. 实现硬性过滤与确定性评分逻辑。
5. 实现 `MockLLMProvider`。
6. 实现候选岗位导入流程。
7. 实现候选岗位确认进入主表流程。
8. 实现投递状态更新流程。
9. 实现面试题生成和复盘流程。
10. 增加本地 sink 和同步事件日志。
11. 增加 OpenAI provider 骨架。
12. 增加飞书 sink 骨架。

## 14. 已明确的实现决策

以下歧义在 v0.1 中直接定死：

- 持久化使用 `SQLite`，不使用 JSON 文件。
- 候选池和岗位主表是两张独立表，不共享一张表加状态字段。
- 外部同步采用 best-effort 模式，失败记录日志，但不阻断核心流程成功。
- 本地开发默认使用 `mock` provider。
- v0.1 默认为单用户模型。

## 15. 下一步

设计稿确认后，第一阶段的实现重点应放在：

- 应用骨架
- 领域 Schema 与枚举
- 仓储层
- 候选岗位导入主链路

这一阶段足以搭起整个后端骨架，并验证 PRD 中最关键的一条主路径。
