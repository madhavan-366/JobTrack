# JobTrack Production Deployment Guide

JobTrack targets free-tier-friendly managed infrastructure across **Supabase**, **Render**, **Vercel**, **Google Gemini**, and optional **Upstash Redis**.

## 1. Supabase (Database, Auth & Private Storage)

1. Create a Supabase project and apply migrations in order:
   - [supabase/migrations/20261209000001_initial_schema.sql](../supabase/migrations/20261209000001_initial_schema.sql)
   - [supabase/migrations/20261209000002_phase2_updates.sql](../supabase/migrations/20261209000002_phase2_updates.sql)
2. Under **Authentication → URL Configuration**:
   - Set **Site URL** to your Vercel production URL (e.g., `https://jobtrack.vercel.app`).
   - Add redirect URLs for both production (`https://jobtrack.vercel.app/**`) and local dev (`http://localhost:5173/**`).
3. Confirm the `resumes` Storage bucket exists with `public = false`.

## 2. Upstash Redis (Optional Distributed Rate Limiting)

1. Create a free Redis database in [Upstash](https://upstash.com).
2. Copy the TLS connection string (`rediss://default:<password>@<endpoint>.upstash.io:6379`) into `REDIS_URL` on Render.
3. If `REDIS_URL` is omitted, the backend automatically falls back to per-process in-memory sliding-window rate limiting.

## 3. Backend Deployment (Render)

Blueprint file: [backend/render.yaml](../backend/render.yaml).

1. Connect the repository in Render (**Web Service** with **Root Directory** `backend`, or copy/use `backend/render.yaml` if deploying via Render Blueprint).
2. Build Command: `pip install -r requirements.txt`
3. Start Command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
4. Health Check Path: `/health`
5. Configure required Render environment variables (never commit these values):
   - `APP_ENV=production`, `DEBUG=false`, `LOG_LEVEL=INFO`
   - `CORS_ORIGINS=https://<your-vercel-domain>`
   - `DATABASE_URL` (Supabase Transaction Pooler URI recommended for Render)
   - `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_JWT_SECRET`, `SUPABASE_RESUME_BUCKET=resumes`
   - `GEMINI_API_KEY`, `GEMINI_MODEL=gemini-3.5-flash-lite`
   - Optional: `REDIS_URL`, `ATS_SYNC_BOARDS=greenhouse:stripe,lever:figma`, `CRON_SECRET`
   - Optional Email Digests: `EMAIL_PROVIDER=resend` (or `smtp`), `EMAIL_VERIFIED=true`, `EMAIL_FROM_ADDRESS=digest@yourdomain.com`, `RESEND_API_KEY`
6. Optional Scheduled Triggers (Render Cron Job or external scheduler):
   - ATS Sync: `POST https://<render-host>/api/v1/internal/cron/sync-ats` with header `X-Cron-Secret: <CRON_SECRET>`
   - Digests: `POST https://<render-host>/api/v1/internal/cron/send-digests?frequency=daily` with header `X-Cron-Secret: <CRON_SECRET>`

## 4. Frontend Deployment (Vercel)

Config file: [frontend/vercel.json](../frontend/vercel.json).

1. Import the repository in Vercel and set **Root Directory** to `frontend`.
2. Framework Preset: `Vite` (`npm run build`, output `dist`).
3. Set Vercel environment variables (public client keys ONLY):
   - `VITE_API_BASE_URL=https://<your-render-api-domain>`
   - `VITE_SUPABASE_URL=https://<project-ref>.supabase.co`
   - `VITE_SUPABASE_ANON_KEY=<your-publishable-or-anon-key>`

## 5. MCP Server Usage

- **Stdio Transport** (local AI assistants):
  ```powershell
  Push-Location backend
  $env:JOBTRACK_MCP_TOKEN = "<user-supabase-jwt>"
  .\.venv\Scripts\python.exe -m app.mcp_server.server --transport stdio
  ```
- **Streamable HTTP Transport** (mounted in FastAPI):
  - Endpoint: `POST /mcp`
  - Required Header: `Authorization: Bearer <user-supabase-jwt>`
  - Service-role keys are strictly server-side and never exposed to MCP clients.
