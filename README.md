# JobTrack

**JobTrack** is a multi-user, AI-powered job discovery, resume analysis, and application tracking platform built with **FastAPI**, **React + Vite + Tailwind CSS**, **Supabase**, **Google Gemini (`google-genai`)**, and the **Official Python MCP SDK (`mcp`)**.

> **Current Stage:** Phase 1 — Project Foundation & Architecture.
> Core scaffolding, database schema + RLS migrations, honest source adapter registry, Gemini AI service interface, MCP server scaffold, and responsive espresso-and-cream UI shell are in place. Live user flows, resume uploads, and permitted feed ingestion will be implemented in Phase 2.

## Tech Stack

- **Backend:** Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.0
- **AI:** Google Gemini API ONLY via the official `google-genai` SDK
- **MCP:** Official Python MCP SDK (`mcp`)
- **Database, Auth & Storage:** Supabase PostgreSQL (with RLS), Supabase Auth, Supabase Storage
- **Frontend:** React, Vite, JavaScript, Tailwind CSS, Lucide React icons
- **Target Hosting (Free-Tier Friendly):** Vercel (Frontend), Render (Backend), Supabase (DB/Auth/Storage), Google Gemini API

## Project Structure

```text
JobTrack/
├── backend/
│   ├── app/
│   │   ├── adapters/        # Independent adapters for all 7 target platforms
│   │   ├── api/v1/          # Versioned FastAPI routes (/health, /sources)
│   │   ├── core/            # Settings, logging, rate limiting, JWT auth, exceptions
│   │   ├── db/              # SQLAlchemy Base, session, ORM models
│   │   ├── mcp_server/      # Official Python MCP SDK reusable tools
│   │   ├── schemas/         # Pydantic contracts (jobs, resumes, users, apps)
│   │   ├── services/        # Gemini AI, normalization, dedup, matching, storage
│   │   └── main.py          # FastAPI entrypoint
│   ├── tests/               # Backend smoke tests
│   ├── pyproject.toml
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── components/      # Responsive layout shell & UI primitives
│   │   ├── config/          # Public Vite environment config
│   │   ├── pages/           # All 9 planned SaaS pages
│   │   └── services/        # API & Supabase clients
│   ├── package.json
│   └── .env.example
├── supabase/
│   └── migrations/          # PostgreSQL schema, triggers, & RLS policies
├── docs/
│   ├── architecture.md
│   ├── database-schema.md
│   └── platform-integrations.md
├── .env.example
└── .gitignore
```

## Prerequisites

- Python 3.12+
- Node.js 20+ (tested on Node v24) and npm
- A Supabase project (optional for Phase 1 local health check; required for Phase 2 DB/Auth)
- A Google Gemini API key (optional for Phase 1; required for Phase 2 AI analysis)

## Local Setup

### 1. Backend Setup (FastAPI)

```powershell
# From repository root (d:\Documents\JobTrack)
python -m venv backend\.venv
.\backend\.venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt

# Configure environment variables
Copy-Item backend\.env.example backend\.env

# Start FastAPI development server
Push-Location backend
uvicorn app.main:app --reload --port 8000
```

Verify backend endpoints:
- Health check: `http://localhost:8000/health` and `http://localhost:8000/api/v1/health`
- Source adapter registry: `http://localhost:8000/api/v1/sources`
- Interactive OpenAPI docs: `http://localhost:8000/docs`

Run backend tests:
```powershell
Push-Location backend
.\.venv\Scripts\pytest.exe
```

### 2. Frontend Setup (React + Vite)

```powershell
Push-Location frontend
Copy-Item .env.example .env
npm install   # On Windows PowerShell with restricted execution policy, use: npm.cmd install
npm run dev   # Or: npm.cmd run dev
```

Frontend runs at `http://localhost:5173`.

### 3. Supabase Schema & RLS Migrations

Apply the SQL migrations in order to your Supabase project using either the **Supabase Dashboard → SQL Editor** or **Supabase CLI** (`supabase db push`):
1. [supabase/migrations/20261209000001_initial_schema.sql](supabase/migrations/20261209000001_initial_schema.sql)
2. [supabase/migrations/20261209000002_phase2_updates.sql](supabase/migrations/20261209000002_phase2_updates.sql)

## Documentation

- [System Architecture](docs/architecture.md)
- [Database Schema & RLS Policies](docs/database-schema.md)
- [Platform Integration Research & Policy](docs/platform-integrations.md)
- [Production Deployment Guide (Render, Vercel, Supabase, Upstash)](docs/deployment.md)
