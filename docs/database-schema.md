# JobTrack Database Schema & Security Design

The initial schema is defined in [supabase/migrations/20261209000001_initial_schema.sql](../supabase/migrations/20261209000001_initial_schema.sql) (extended in [20261209000002_phase2_updates.sql](../supabase/migrations/20261209000002_phase2_updates.sql)) and mirrored in SQLAlchemy ORM models at [backend/app/db/models.py](../backend/app/db/models.py).

## Entity Relationship Summary

| Table | Primary Key | Foreign Keys | Multi-User Isolation |
| --- | --- | --- | --- |
| `profiles` | `id` (UUID) | `auth.users(id)` CASCADE | RLS: `auth.uid() = id` |
| `resumes` | `id` (UUID) | `user_id -> profiles(id)` CASCADE | RLS: `auth.uid() = user_id` |
| `user_preferences` | `id` (UUID) | `user_id -> profiles(id)` CASCADE (UNIQUE) | RLS: `auth.uid() = user_id` |
| `job_sources` | `id` (UUID) | — | Authenticated `SELECT`; `service_role` writes |
| `jobs` | `id` (UUID) | `source_id -> job_sources(id)`, `canonical_job_id -> jobs(id)` | Authenticated `SELECT`; `service_role` writes |
| `job_matches` | `id` (UUID) | `user_id -> profiles(id)`, `job_id -> jobs(id)`, `resume_id -> resumes(id)` | RLS: `auth.uid() = user_id` |
| `saved_jobs` | `id` (UUID) | `user_id -> profiles(id)`, `job_id -> jobs(id)` | RLS: `auth.uid() = user_id` |
| `applications` | `id` (UUID) | `user_id -> profiles(id)`, `job_id -> jobs(id)`, `resume_id -> resumes(id)` | RLS: `auth.uid() = user_id` |
| `notification_preferences` | `id` (UUID) | `user_id -> profiles(id)` CASCADE (UNIQUE) | RLS: `auth.uid() = user_id` |

## Key Indexes & Constraints

- `jobs`: `UNIQUE (source_id, external_job_id)`, `ix_jobs_fingerprint` on `dedup_fingerprint`, `ix_jobs_posted_at` (`DESC`), composite `ix_jobs_work_mode_emp_type`, and GIN index `ix_jobs_skills_gin` on `skills_required`.
- `job_matches`: `UNIQUE (user_id, job_id, resume_id)` and `ix_job_matches_user_score (user_id, overall_score DESC)` for fast ranked feed retrieval.
- `saved_jobs`: `UNIQUE (user_id, job_id)`.
- `applications`: `ix_applications_user_status (user_id, status)` and `CHECK` constraint enforcing valid pipeline states (`saved`, `applied`, `screening`, `interviewing`, `offer`, `rejected`, `withdrawn`).
- `user_preferences`: `CHECK` constraint ensuring `salary_max >= salary_min` when both are provided.

## Automatic User Provisioning

Trigger `on_auth_user_created` on `auth.users` invokes `public.handle_new_user()` to automatically create empty starter rows in `profiles`, `user_preferences`, and `notification_preferences` without hardcoding any candidate's skills or resume data.

## Private Resume Storage Isolation

Bucket `resumes` is created with `public = FALSE`. Policies on `storage.objects` restrict `SELECT`, `INSERT`, `UPDATE`, and `DELETE` to authenticated users where `(storage.foldername(name))[1] = auth.uid()::text`.
