# JobTrack System Architecture

## 1. Overview

JobTrack is a multi-user, AI-powered job discovery and resume-matching SaaS application designed with strict separation of concerns across six layers:

1. **Frontend (`frontend/`)**: React + Vite + JavaScript + Tailwind CSS + Lucide React icons (deployed to Vercel).
2. **Backend API (`backend/app/api/`, `core/`)**: Python 3.12 + FastAPI + Pydantic v2 + SQLAlchemy 2.0 (deployed to Render).
3. **Database, Auth & Storage (`supabase/`)**: Supabase PostgreSQL with Row Level Security (RLS), Supabase Auth (JWT), and private Supabase Storage (`resumes` bucket).
4. **AI Service Layer (`backend/app/services/ai/`)**: Abstract `AIService` backed exclusively by the official Google Gen AI Python SDK (`google-genai`) and Google Gemini models.
5. **Job Source Adapters & Normalization (`backend/app/adapters/`, `services/normalization/`)**: Pluggable per-platform adapters mapping external payloads into a unified `NormalizedJobSchema` with cross-platform duplicate fingerprinting.
6. **MCP Server (`backend/app/mcp_server/`)**: Official Python MCP SDK (`mcp`) exposing reusable job-search, capability-inspection, and skill-overlap tools.

## 2. Multi-User Security & Data Isolation

- Every user authenticates via Supabase Auth and receives a short-lived JWT (`sub` = `auth.uid()`).
- Backend endpoints verify the JWT using `app.core.security.get_current_user` (Phase 2 enforcement on user-scoped routes).
- Supabase PostgreSQL enforces **Row Level Security (RLS)** on every user-owned table (`profiles`, `resumes`, `user_preferences`, `job_matches`, `saved_jobs`, `applications`, `notification_preferences`), ensuring `auth.uid() = user_id` (or `id` on `profiles`).
- Private resume files in Supabase Storage use path convention `{user_id}/{resume_id}/{filename}` enforced by Storage RLS policies.
- Secrets (`GEMINI_API_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_JWT_SECRET`, `DATABASE_URL`) remain strictly server-side and are never exposed in `frontend/.env` (`VITE_*`).

## 3. Core Application Modules (12-Module Plan)

| # | Module | Phase 1 Status | Phase 2+ Responsibility |
| --- | --- | --- | --- |
| 1 | User Authentication | Supabase Auth client & JWT verifier scaffold | Full signup/login, session refresh, protected routes |
| 2 | User Profile & Preferences | Schema, Pydantic models, Settings UI | CRUD API + onboarding persistence |
| 3 | Resume Upload & Management | Storage path builder, `resumes` table + RLS | PDF/DOCX upload, text extraction, primary resume toggle |
| 4 | Job Source Integrations | 7 isolated adapters + `/api/v1/sources` | Partner OAuth / ATS webhooks / permitted feed sync |
| 5 | Job Collection & Normalization | `NormalizedJobSchema`, SHA-256 deduplicator | Scheduled ingestion workers + canonical job linking |
| 6 | Gemini Resume Analysis | `AIService` + `GeminiAIService` (`google-genai`) | Live structured extraction & resume scoring |
| 7 | Job Matching & Ranking | Deterministic skill & preference baseline | Hybrid score + Gemini match explanations |
| 8 | Job Search & Filtering | `JobSearchQuery` & pagination schemas | Full-text, GIN skill index, filterable `/api/v1/jobs` |
| 9 | Saved Jobs | `saved_jobs` table + RLS + page shell | Bookmark/unbookmark + private notes CRUD |
| 10 | Application Tracker | `applications` table + RLS + Kanban shell | Stage transitions, resume-version link, follow-up dates |
| 11 | Notifications | `notification_preferences` table + RLS | Digest scheduling & high-match email alerts |
| 12 | MCP Tool Server | Official Python MCP SDK server scaffold | Authenticated user-scoped search & match tools |

## 4. Duplicate Job Detection Strategy

Because employers frequently cross-post the same opening to Naukri, LinkedIn, Indeed India, and Wellfound:
1. Every ingested job computes a deterministic SHA-256 `dedup_fingerprint` over normalized `(company_name, title, primary_city)` via `app.services.normalization.deduplicator.compute_job_fingerprint`.
2. `(source_id, external_job_id)` is unique per source to prevent duplicate ingestion from the same platform.
3. `jobs.canonical_job_id` links cross-platform duplicates to a primary canonical record while preserving each platform's `apply_url` so users can choose where to apply.

## 5. Rate Limiting, Pagination, & Error Handling

- **Pagination**: Standardized `PaginationMeta` (`page`, `page_size` capped at 100, `total_items`, `total_pages`) and `PaginatedResponse[T]`.
- **Rate Limiting**: `SlidingWindowRateLimitMiddleware` limits per-client API burst traffic (configurable via `RATE_LIMIT_REQUESTS_PER_MINUTE`), excluding `/health` and `/api/v1/health`.
- **Error Handling**: Structured JSON error envelope (`{"error": {"code": ..., "message": ...}}`) via `JobTrackError` handlers (`AdapterNotConfiguredError`, `PartnerAccessRequiredError`, `AIServiceNotConfiguredError`).
