-- Run in the Supabase SQL editor before the first production deployment.
-- Use a non-owner application database role for JAC_DATABASE_URL so RLS applies.

create table if not exists profile (
  user_id uuid primary key default nullif(current_setting('app.user_id', true), '')::uuid,
  profile_json jsonb not null,
  updated_at timestamptz not null
);

create table if not exists candidate_jobs (
  id bigint generated always as identity primary key,
  user_id uuid not null default nullif(current_setting('app.user_id', true), '')::uuid,
  search_batch text, source text not null, job_url text, job_text text not null,
  company text not null, job_title text not null, job_directions_json jsonb not null, cities_json jsonb not null,
  jd_summary text not null, fit_score integer not null, priority text not null, admission_recommendation text not null,
  excluded_reason text, is_confirmed integer not null, is_synced_to_main integer not null, external_candidate_record_id text,
  parsed_job_json jsonb not null, filter_result_json jsonb not null, score_result_json jsonb not null,
  created_at timestamptz not null, updated_at timestamptz not null
);

create table if not exists job_applications (
  id bigint generated always as identity primary key,
  user_id uuid not null default nullif(current_setting('app.user_id', true), '')::uuid,
  candidate_job_id bigint not null references candidate_jobs(id) on delete cascade,
  company text not null, job_title text not null, job_directions_json jsonb not null, cities_json jsonb not null, job_url text,
  job_text text not null, jd_summary text not null, deadline date, fit_score integer not null, priority text not null,
  recommended_resume_version text not null, current_status text not null, next_action text, final_result text, referral_notes text,
  notes text, external_main_record_id text, created_at timestamptz not null, updated_at timestamptz not null
);

create table if not exists interview_question_sets (
  id bigint generated always as identity primary key,
  user_id uuid not null default nullif(current_setting('app.user_id', true), '')::uuid,
  job_application_id bigint not null references job_applications(id) on delete cascade,
  round text not null, interviewer_type text not null, result_json jsonb not null, created_at timestamptz not null
);

create table if not exists interview_reviews (
  id bigint generated always as identity primary key,
  user_id uuid not null default nullif(current_setting('app.user_id', true), '')::uuid,
  job_application_id bigint not null references job_applications(id) on delete cascade,
  round text not null, interviewer_type text not null, raw_questions_json jsonb not null, raw_answers_json jsonb not null,
  raw_notes_json jsonb not null default '[]', result_json jsonb, review_status text not null default 'draft',
  created_at timestamptz not null, updated_at timestamptz not null
);

create table if not exists interview_events (
  id bigint generated always as identity primary key,
  user_id uuid not null default nullif(current_setting('app.user_id', true), '')::uuid,
  job_application_id bigint not null references job_applications(id) on delete cascade,
  round text not null, scheduled_at timestamptz, interviewer_type text not null, result text not null, notes text,
  created_at timestamptz not null, updated_at timestamptz not null
);

create table if not exists resume_versions (
  id bigint generated always as identity primary key,
  user_id uuid not null default nullif(current_setting('app.user_id', true), '')::uuid,
  name text not null, description text, original_filename text not null, file_path text not null, file_size integer not null,
  created_at timestamptz not null
);

create table if not exists application_submissions (
  id bigint generated always as identity primary key,
  user_id uuid not null default nullif(current_setting('app.user_id', true), '')::uuid,
  job_application_id bigint not null references job_applications(id) on delete cascade,
  resume_version_id bigint not null references resume_versions(id) on delete restrict,
  submitted_on date not null, channel text not null, submission_url text, notes text, created_at timestamptz not null
);

create table if not exists sync_events (
  id bigint generated always as identity primary key,
  user_id uuid not null default nullif(current_setting('app.user_id', true), '')::uuid,
  entity_type text not null, entity_id bigint not null, sink_type text not null, action text not null, success integer not null,
  error_message text, payload_json jsonb not null, created_at timestamptz not null
);

create index if not exists idx_candidate_jobs_user on candidate_jobs(user_id);
create index if not exists idx_job_applications_user on job_applications(user_id);
create index if not exists idx_events_user on interview_events(user_id);
create index if not exists idx_resumes_user on resume_versions(user_id);
create index if not exists idx_jobs_candidate on job_applications(candidate_job_id);
create index if not exists idx_events_job on interview_events(job_application_id);
create index if not exists idx_submissions_job on application_submissions(job_application_id);

do $$
declare table_name text;
begin
  foreach table_name in array array[
    'profile', 'candidate_jobs', 'job_applications', 'interview_question_sets',
    'interview_reviews', 'interview_events', 'resume_versions', 'application_submissions', 'sync_events'
  ] loop
    execute format('alter table %I enable row level security', table_name);
    execute format('alter table %I force row level security', table_name);
    execute format('drop policy if exists jac_user_scope on %I', table_name);
    execute format(
      'create policy jac_user_scope on %I for all using (user_id = nullif(current_setting(''app.user_id'', true), '''')::uuid) with check (user_id = nullif(current_setting(''app.user_id'', true), '''')::uuid)',
      table_name
    );
  end loop;
end $$;

insert into storage.buckets (id, name, public) values ('resumes', 'resumes', false) on conflict (id) do nothing;
drop policy if exists jac_private_resume_read on storage.objects;
create policy jac_private_resume_read on storage.objects for select to authenticated using (
  bucket_id = 'resumes' and (storage.foldername(name))[1] = auth.uid()::text
);
drop policy if exists jac_private_resume_write on storage.objects;
create policy jac_private_resume_write on storage.objects for insert to authenticated with check (
  bucket_id = 'resumes' and (storage.foldername(name))[1] = auth.uid()::text
);
drop policy if exists jac_private_resume_delete on storage.objects;
create policy jac_private_resume_delete on storage.objects for delete to authenticated using (
  bucket_id = 'resumes' and (storage.foldername(name))[1] = auth.uid()::text
);

-- Create a login role without BYPASSRLS and use its connection URL in JAC_DATABASE_URL.
-- Example (replace the password before running):
-- create role jac_app login password 'replace-with-a-long-random-password' noinherit;
-- grant usage on schema public to jac_app;
-- grant select, insert, update, delete on all tables in schema public to jac_app;
-- grant usage, select on all sequences in schema public to jac_app;
