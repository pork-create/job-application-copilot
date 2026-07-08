# Job Application Copilot v0.1 Design

## 1. Goal and Scope

This design defines the first implementable backend slice for `Job Application Copilot` based on the PRD dated July 9, 2026.

The v0.1 target is a single backend service that can run locally, expose stable APIs, and support a production-oriented architecture for the following closed loop:

1. Import a job description.
2. Parse the JD into structured fields.
3. Apply hard filters.
4. Produce a fit score and recommendation.
5. Store the result in a candidate pool.
6. Confirm a candidate into the main application table.
7. Update application status.
8. Generate interview questions.
9. Save interview reviews.

Out of scope for v0.1:

- Full web crawling across job platforms.
- Platform login automation.
- CAPTCHA bypass.
- Auto-apply actions.
- Messaging recruiters automatically.
- Complex frontend UI.
- Multi-user auth and permissions.
- Mobile app support.

## 2. Product Decision

The implementation strategy is `production skeleton with local fallback`.

This means:

- The codebase is structured as if it will later connect to real providers.
- The default local runtime remains usable without external credentials.
- External integrations are hidden behind interfaces so the application layer does not depend on provider details.

This is preferred over a pure demo implementation because the PRD explicitly requires the backend to be runnable, debuggable, and extensible.

## 3. Architecture

The service is a modular monolith with clear internal boundaries.

### 3.1 Layers

- `api`: FastAPI routers, request validation, response serialization.
- `application`: use-case orchestration and transaction boundaries.
- `domain`: enums, schemas, decision rules, scoring logic, error types.
- `infrastructure`: persistence, provider clients, configuration loading, sync adapters.

### 3.2 Runtime Choices

- API framework: `FastAPI`
- Validation and settings: `Pydantic`
- ORM and persistence: `SQLAlchemy` with `SQLite` for v0.1
- Migrations: `Alembic`
- Test stack: `pytest`

### 3.3 Provider Interfaces

The following provider boundaries must exist from day one:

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

Concrete implementations for v0.1:

- `MockLLMProvider`
- `OpenAILLMProvider`
- `LocalSpreadsheetSink`
- `FeishuSpreadsheetSink`
- `SqlAlchemy*Store`

The default local environment uses `MockLLMProvider` and `LocalSpreadsheetSink`.

## 4. Core Domain Model

### 4.1 Profile

Stores job-seeking preferences and scoring thresholds.

Key fields:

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

Represents the buffer table before a job is promoted into the main job table.

Key fields:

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

Represents the formal application record after candidate confirmation.

Key fields:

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

Stores generated questions by round and interviewer type.

Key fields:

- `id`
- `job_application_id`
- `round`
- `interviewer_type`
- `questions_json`
- `created_at`

### 4.5 InterviewReview

Stores the user’s post-interview inputs and generated review summary.

Key fields:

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

Stores sync attempts for auditability and debugging.

Key fields:

- `id`
- `entity_type`
- `entity_id`
- `sink_type`
- `action`
- `success`
- `error_message`
- `payload_json`
- `created_at`

## 5. Structured Outputs

All AI-facing outputs must be validated through Pydantic schemas before application use.

### 5.1 ParsedJob

Required structure:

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

Fallback rules:

- Unknown company becomes `"未知公司"`.
- Unknown city becomes `["未知"]`.
- Unknown deadline becomes `null`.
- `jd_summary` must stay within 150 Chinese characters or a comparable concise length.

### 5.2 FilterResult

Required structure:

- `passed`
- `excluded_reason`
- `filter_notes`

### 5.3 ScoreResult

Required structure:

- `fit_score`
- `priority`
- `resume_version`
- `recommendation`
- `strengths`
- `risks`
- `next_action`

### 5.4 InterviewQuestionResult

Required structure:

- `job_record_id`
- `round`
- `interviewer_type`
- `questions`
- `follow_ups`
- `evaluation_dimensions`

### 5.5 InterviewReviewResult

Required structure:

- `summary`
- `exposed_issues`
- `improvement_actions`

## 6. Application Flows

### 6.1 Import Candidate Job

Input:

- `job_text`
- `job_url`
- `source`

Flow:

1. Load active profile.
2. Parse JD through `LLMProvider`.
3. Run hard-filter rules.
4. If parsing succeeds, score fit through `LLMProvider`.
5. Derive recommendation from filter result and score threshold.
6. Persist `CandidateJob`.
7. Sync to `SpreadsheetSink` candidate table.
8. Return parsed, filter, and score output.

### 6.2 Confirm Candidate to Main Table

Input:

- candidate job identifier

Flow:

1. Load candidate record.
2. Validate candidate is not already confirmed.
3. Create `JobApplication`.
4. Mark candidate as confirmed and synced.
5. Sync main job record to `SpreadsheetSink`.
6. Return created main job record.

### 6.3 Update Application Status

Input:

- job id
- new status

Flow:

1. Load main job record.
2. Validate status transition.
3. Persist new status.
4. Optionally regenerate `next_action`.
5. Sync status change to `SpreadsheetSink`.

### 6.4 Generate Interview Questions

Input:

- job id
- round
- interviewer type

Flow:

1. Load job record and background context.
2. Generate structured interview question set through `LLMProvider`.
3. Persist `InterviewQuestionSet`.
4. Return generated artifacts.

### 6.5 Save Interview Review

Input:

- job id
- round
- interviewer type
- raw questions
- raw answers

Flow:

1. Load job record.
2. Generate structured review through `LLMProvider`.
3. Persist `InterviewReview`.
4. Sync review to `SpreadsheetSink`.
5. Return review result.

## 7. Hard Filter Rules

Hard filters are domain logic and must not depend on provider-specific code.

The job should be marked as not recommended when any of the following conditions is true:

- Indicates social hiring instead of campus hiring.
- Indicates internship instead of full-time campus target.
- Job nature is sales-heavy.
- Job nature is customer-service-heavy.
- Job nature is pure operations.
- Appears to be outsourced.
- Cities are outside both target and acceptable cities.
- JD information is severely incomplete.
- Education or graduation requirements clearly conflict with the user profile.

The filter output remains stored even for excluded jobs so the user can inspect why a job was rejected.

## 8. Scoring Rules

The score formula mirrors the PRD:

- direction match: 25
- internship or project match: 25
- product capability match: 20
- AI or data capability match: 20
- application ROI: 10

Priority mapping:

- `90-100` => `S`
- `75-89` => `A`
- `60-74` => `B`
- `0-59` => `C`

Admission recommendation:

- If `filter_result.passed` is `false`, recommendation is `不建议`.
- If `filter_result.passed` is `true` and `fit_score >= min_fit_score`, recommendation is `建议入库`.
- If `filter_result.passed` is `true` and `fit_score < min_fit_score`, recommendation is `暂缓`.

## 9. API Surface

### 9.1 Profile

- `GET /profile`
- `PUT /profile`

### 9.2 Candidate Jobs

- `POST /candidate-jobs/import`
- `GET /candidate-jobs`
- `GET /candidate-jobs/{id}`
- `POST /candidate-jobs/{id}/confirm`

### 9.3 Main Jobs

- `GET /jobs`
- `GET /jobs/{id}`
- `PATCH /jobs/{id}/status`

### 9.4 Interview Preparation

- `POST /jobs/{id}/interview-questions`

### 9.5 Interview Review

- `POST /jobs/{id}/interview-reviews`

### 9.6 Health and Configuration

- `GET /health`
- `GET /system/providers`

## 10. Directory Structure

Recommended initial structure:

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

Important file responsibilities:

- `app/main.py`: FastAPI bootstrap and router registration.
- `app/infrastructure/config/settings.py`: settings and provider selection.
- `app/application/services/import_job.py`: orchestration for candidate import.
- `app/domain/rules/filtering.py`: hard filter rules.
- `app/domain/rules/scoring.py`: score normalization and mapping.
- `app/infrastructure/llm/mock.py`: deterministic local fallback behavior.
- `app/infrastructure/sinks/local.py`: local table sink used in development.
- `app/infrastructure/sinks/feishu.py`: real sink adapter, initially stubbed or partial.

## 11. Error Handling

The service must fail in structured ways instead of crashing.

Rules:

- LLM parse failure returns a typed application error and does not crash the request handler.
- Schema validation failure returns a structured error payload with provider context.
- Sink sync failures do not roll back core local persistence by default; instead they create a `SyncEvent` failure log.
- Duplicate confirm requests return an idempotency-safe error response.
- Missing records return `404`.
- Illegal status transitions return `409`.

Response pattern:

- `code`
- `message`
- `details`

## 12. Testing Strategy

Testing focuses on the parts most likely to regress:

- unit tests for hard filter rules
- unit tests for score mapping
- unit tests for structured schema validation
- service tests for import flow
- service tests for confirm flow
- API tests for status updates
- provider contract tests for `MockLLMProvider`

v0.1 does not require end-to-end browser tests.

## 13. Delivery Sequence

Implementation should proceed in this order:

1. Scaffold FastAPI app, settings, and health endpoints.
2. Add domain enums and Pydantic schemas.
3. Add SQLite models and repositories.
4. Implement hard filter and deterministic score logic.
5. Implement `MockLLMProvider`.
6. Implement candidate import flow.
7. Implement candidate confirmation flow.
8. Implement status update flow.
9. Implement interview question and review flows.
10. Add local sink and sync event logging.
11. Add OpenAI provider skeleton.
12. Add Feishu sink skeleton.

## 14. Open Decisions Resolved for v0.1

The following ambiguities are fixed explicitly for implementation:

- Persistence is `SQLite`, not JSON files.
- Candidate pool and main job table are separate tables, not a shared table with one status field.
- External sync is best-effort and logged, not a hard dependency for success.
- Local development defaults to `mock` provider mode.
- A single-user model is assumed for v0.1.

## 15. Immediate Next Step

After spec approval, the first implementation plan should focus on:

- application scaffold
- domain schema and enums
- repository layer
- candidate import flow

That slice is enough to establish the service backbone and validate the most critical PRD path.
