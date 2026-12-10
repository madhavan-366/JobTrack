-- ==============================================================================
-- JobTrack Phase 1: Initial Supabase PostgreSQL Schema & Row Level Security
-- ==============================================================================
-- Guarantees strict multi-user isolation across profiles, resumes, preferences,
-- job matches, saved jobs, applications, notification settings, and storage.
-- ==============================================================================

CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- ------------------------------------------------------------------------------
-- Utility trigger function to keep updated_at current
-- ------------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION public.handle_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at = timezone('utc', now());
    RETURN NEW;
END;
$$;

-- ------------------------------------------------------------------------------
-- 1. profiles (1:1 with auth.users)
-- ------------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.profiles (
    id UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    email TEXT NOT NULL UNIQUE,
    full_name TEXT,
    headline TEXT,
    phone TEXT,
    current_location TEXT,
    years_of_experience INTEGER CHECK (years_of_experience IS NULL OR years_of_experience >= 0),
    avatar_url TEXT,
    onboarding_completed BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now())
);

CREATE INDEX IF NOT EXISTS ix_profiles_email ON public.profiles(email);

CREATE TRIGGER trg_profiles_updated_at
    BEFORE UPDATE ON public.profiles
    FOR EACH ROW EXECUTE FUNCTION public.handle_updated_at();

-- ------------------------------------------------------------------------------
-- 2. resumes
-- ------------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.resumes (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    file_name TEXT NOT NULL,
    storage_path TEXT NOT NULL,
    mime_type TEXT NOT NULL,
    file_size_bytes INTEGER NOT NULL CHECK (file_size_bytes > 0),
    is_primary BOOLEAN NOT NULL DEFAULT FALSE,
    parse_status TEXT NOT NULL DEFAULT 'pending'
        CHECK (parse_status IN ('pending', 'processing', 'completed', 'failed')),
    extracted_text TEXT,
    ai_analysis JSONB,
    extracted_skills TEXT[] NOT NULL DEFAULT '{}',
    analyzed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now())
);

CREATE INDEX IF NOT EXISTS ix_resumes_user_id ON public.resumes(user_id);
CREATE INDEX IF NOT EXISTS ix_resumes_user_active ON public.resumes(user_id, is_primary);

CREATE TRIGGER trg_resumes_updated_at
    BEFORE UPDATE ON public.resumes
    FOR EACH ROW EXECUTE FUNCTION public.handle_updated_at();

-- ------------------------------------------------------------------------------
-- 3. user_preferences
-- ------------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.user_preferences (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL UNIQUE REFERENCES public.profiles(id) ON DELETE CASCADE,
    preferred_roles TEXT[] NOT NULL DEFAULT '{}',
    preferred_locations TEXT[] NOT NULL DEFAULT '{}',
    work_modes TEXT[] NOT NULL DEFAULT '{}',
    experience_levels TEXT[] NOT NULL DEFAULT '{}',
    employment_types TEXT[] NOT NULL DEFAULT '{}',
    skills TEXT[] NOT NULL DEFAULT '{}',
    preferred_industries TEXT[] NOT NULL DEFAULT '{}',
    salary_min INTEGER CHECK (salary_min IS NULL OR salary_min >= 0),
    salary_max INTEGER CHECK (salary_max IS NULL OR salary_max >= 0),
    salary_currency TEXT NOT NULL DEFAULT 'INR',
    created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
    CONSTRAINT chk_salary_range CHECK (
        salary_min IS NULL OR salary_max IS NULL OR salary_max >= salary_min
    )
);

CREATE INDEX IF NOT EXISTS ix_user_preferences_user_id ON public.user_preferences(user_id);

CREATE TRIGGER trg_user_preferences_updated_at
    BEFORE UPDATE ON public.user_preferences
    FOR EACH ROW EXECUTE FUNCTION public.handle_updated_at();

-- ------------------------------------------------------------------------------
-- 4. job_sources
-- ------------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.job_sources (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    slug TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    integration_type TEXT NOT NULL,
    integration_status TEXT NOT NULL DEFAULT 'partner_approval_required',
    is_enabled BOOLEAN NOT NULL DEFAULT FALSE,
    official_docs_url TEXT,
    notes TEXT,
    last_synced_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now())
);

CREATE INDEX IF NOT EXISTS ix_job_sources_slug ON public.job_sources(slug);

CREATE TRIGGER trg_job_sources_updated_at
    BEFORE UPDATE ON public.job_sources
    FOR EACH ROW EXECUTE FUNCTION public.handle_updated_at();

-- Seed the seven target platforms honestly (disabled pending permitted integration)
INSERT INTO public.job_sources (slug, name, integration_type, integration_status, is_enabled, official_docs_url, notes)
VALUES
    ('naukri', 'Naukri', 'enterprise_partner_api', 'partner_approval_required', FALSE, NULL,
     'No public job search API. Requires official Info Edge / Naukri enterprise or ATS partnership.'),
    ('linkedin', 'LinkedIn', 'partner_oauth_api', 'partner_approval_required', FALSE,
     'https://learn.microsoft.com/en-us/linkedin/talent/job-postings/overview',
     'Public job search API deprecated; requires LinkedIn Talent Solutions Partner approval.'),
    ('foundit', 'Foundit', 'enterprise_partner_api', 'partner_approval_required', FALSE, NULL,
     'No public developer API. Requires commercial ATS/enterprise partner provisioning.'),
    ('indeed_india', 'Indeed India', 'partner_graphql_api', 'partner_approval_required', FALSE,
     'https://docs.indeed.com/job-sync-api/',
     'Legacy Publisher API retired. Current Job Sync API requires approved partner onboarding.'),
    ('apna', 'Apna', 'enterprise_partner_api', 'partner_approval_required', FALSE, NULL,
     'No public self-serve developer API. Requires direct B2B partner authorization.'),
    ('wellfound', 'Wellfound', 'ats_partner_feed', 'partner_approval_required', FALSE, NULL,
     'No public REST job search API. Limited to approved ATS partner feeds.'),
    ('jobright', 'Jobright', 'no_public_api', 'partner_approval_required', FALSE, NULL,
     'Consumer AI job assistant with no public developer API.')
ON CONFLICT (slug) DO NOTHING;

-- ------------------------------------------------------------------------------
-- 5. jobs (normalized across permitted sources)
-- ------------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.jobs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    source_id UUID NOT NULL REFERENCES public.job_sources(id) ON DELETE RESTRICT,
    external_job_id TEXT NOT NULL,
    dedup_fingerprint TEXT NOT NULL,
    canonical_job_id UUID REFERENCES public.jobs(id) ON DELETE SET NULL,
    title TEXT NOT NULL,
    company_name TEXT NOT NULL,
    location TEXT,
    work_mode TEXT CHECK (work_mode IS NULL OR work_mode IN ('remote', 'hybrid', 'onsite')),
    experience_level TEXT CHECK (experience_level IS NULL OR experience_level IN ('fresher', 'internship', 'experienced')),
    employment_type TEXT CHECK (employment_type IS NULL OR employment_type IN ('full_time', 'internship')),
    industry TEXT,
    salary_min INTEGER CHECK (salary_min IS NULL OR salary_min >= 0),
    salary_max INTEGER CHECK (salary_max IS NULL OR salary_max >= 0),
    salary_currency TEXT DEFAULT 'INR',
    skills_required TEXT[] NOT NULL DEFAULT '{}',
    description TEXT NOT NULL,
    apply_url TEXT NOT NULL,
    posted_at TIMESTAMPTZ,
    expires_at TIMESTAMPTZ,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    raw_metadata JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
    CONSTRAINT uq_jobs_source_external_id UNIQUE (source_id, external_job_id)
);

CREATE INDEX IF NOT EXISTS ix_jobs_source_id ON public.jobs(source_id);
CREATE INDEX IF NOT EXISTS ix_jobs_fingerprint ON public.jobs(dedup_fingerprint);
CREATE INDEX IF NOT EXISTS ix_jobs_posted_at ON public.jobs(posted_at DESC);
CREATE INDEX IF NOT EXISTS ix_jobs_work_mode_emp_type ON public.jobs(work_mode, employment_type);
CREATE INDEX IF NOT EXISTS ix_jobs_skills_gin ON public.jobs USING GIN (skills_required);

CREATE TRIGGER trg_jobs_updated_at
    BEFORE UPDATE ON public.jobs
    FOR EACH ROW EXECUTE FUNCTION public.handle_updated_at();

-- ------------------------------------------------------------------------------
-- 6. job_matches (per-user match scores)
-- ------------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.job_matches (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    job_id UUID NOT NULL REFERENCES public.jobs(id) ON DELETE CASCADE,
    resume_id UUID REFERENCES public.resumes(id) ON DELETE SET NULL,
    overall_score NUMERIC(5, 2) NOT NULL CHECK (overall_score >= 0 AND overall_score <= 100),
    skill_match_score NUMERIC(5, 2) CHECK (skill_match_score IS NULL OR (skill_match_score >= 0 AND skill_match_score <= 100)),
    preference_match_score NUMERIC(5, 2) CHECK (preference_match_score IS NULL OR (preference_match_score >= 0 AND preference_match_score <= 100)),
    matched_skills TEXT[] NOT NULL DEFAULT '{}',
    missing_skills TEXT[] NOT NULL DEFAULT '{}',
    explanation TEXT,
    ai_model_used TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
    CONSTRAINT uq_job_matches_user_job_resume UNIQUE (user_id, job_id, resume_id)
);

CREATE INDEX IF NOT EXISTS ix_job_matches_user_id ON public.job_matches(user_id);
CREATE INDEX IF NOT EXISTS ix_job_matches_user_score ON public.job_matches(user_id, overall_score DESC);

CREATE TRIGGER trg_job_matches_updated_at
    BEFORE UPDATE ON public.job_matches
    FOR EACH ROW EXECUTE FUNCTION public.handle_updated_at();

-- ------------------------------------------------------------------------------
-- 7. saved_jobs
-- ------------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.saved_jobs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    job_id UUID NOT NULL REFERENCES public.jobs(id) ON DELETE CASCADE,
    notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
    CONSTRAINT uq_saved_jobs_user_job UNIQUE (user_id, job_id)
);

CREATE INDEX IF NOT EXISTS ix_saved_jobs_user_id ON public.saved_jobs(user_id);

CREATE TRIGGER trg_saved_jobs_updated_at
    BEFORE UPDATE ON public.saved_jobs
    FOR EACH ROW EXECUTE FUNCTION public.handle_updated_at();

-- ------------------------------------------------------------------------------
-- 8. applications
-- ------------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.applications (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    job_id UUID REFERENCES public.jobs(id) ON DELETE SET NULL,
    resume_id UUID REFERENCES public.resumes(id) ON DELETE SET NULL,
    job_title TEXT NOT NULL,
    company_name TEXT NOT NULL,
    source_name TEXT,
    job_url TEXT,
    status TEXT NOT NULL DEFAULT 'saved'
        CHECK (status IN ('saved', 'applied', 'screening', 'interviewing', 'offer', 'rejected', 'withdrawn')),
    applied_at TIMESTAMPTZ,
    next_follow_up_at TIMESTAMPTZ,
    notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now())
);

CREATE INDEX IF NOT EXISTS ix_applications_user_id ON public.applications(user_id);
CREATE INDEX IF NOT EXISTS ix_applications_user_status ON public.applications(user_id, status);

CREATE TRIGGER trg_applications_updated_at
    BEFORE UPDATE ON public.applications
    FOR EACH ROW EXECUTE FUNCTION public.handle_updated_at();

-- ------------------------------------------------------------------------------
-- 9. notification_preferences
-- ------------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.notification_preferences (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL UNIQUE REFERENCES public.profiles(id) ON DELETE CASCADE,
    email_digest_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    digest_frequency TEXT NOT NULL DEFAULT 'daily'
        CHECK (digest_frequency IN ('instant', 'daily', 'weekly', 'off')),
    min_match_score_alert INTEGER NOT NULL DEFAULT 75
        CHECK (min_match_score_alert >= 0 AND min_match_score_alert <= 100),
    follow_up_reminders_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now())
);

CREATE INDEX IF NOT EXISTS ix_notification_preferences_user_id ON public.notification_preferences(user_id);

CREATE TRIGGER trg_notification_preferences_updated_at
    BEFORE UPDATE ON public.notification_preferences
    FOR EACH ROW EXECUTE FUNCTION public.handle_updated_at();

-- ------------------------------------------------------------------------------
-- Auto-create profile, preferences, and notification defaults on auth.users signup
-- ------------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION public.handle_new_user()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
BEGIN
    INSERT INTO public.profiles (id, email, full_name)
    VALUES (
        NEW.id,
        COALESCE(NEW.email, ''),
        COALESCE(NEW.raw_user_meta_data ->> 'full_name', '')
    )
    ON CONFLICT (id) DO NOTHING;

    INSERT INTO public.user_preferences (user_id)
    VALUES (NEW.id)
    ON CONFLICT (user_id) DO NOTHING;

    INSERT INTO public.notification_preferences (user_id)
    VALUES (NEW.id)
    ON CONFLICT (user_id) DO NOTHING;

    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS on_auth_user_created ON auth.users;
CREATE TRIGGER on_auth_user_created
    AFTER INSERT ON auth.users
    FOR EACH ROW EXECUTE FUNCTION public.handle_new_user();

-- ==============================================================================
-- Row Level Security (RLS) Policies — Strict Multi-User Data Isolation
-- ==============================================================================

ALTER TABLE public.profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.resumes ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.user_preferences ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.job_sources ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.jobs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.job_matches ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.saved_jobs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.applications ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.notification_preferences ENABLE ROW LEVEL SECURITY;

-- profiles: users can read, insert, and update ONLY their own profile
CREATE POLICY "profiles_select_own"
    ON public.profiles FOR SELECT
    TO authenticated
    USING (auth.uid() = id);

CREATE POLICY "profiles_insert_own"
    ON public.profiles FOR INSERT
    TO authenticated
    WITH CHECK (auth.uid() = id);

CREATE POLICY "profiles_update_own"
    ON public.profiles FOR UPDATE
    TO authenticated
    USING (auth.uid() = id)
    WITH CHECK (auth.uid() = id);

-- resumes: strict owner-only access
CREATE POLICY "resumes_owner_all"
    ON public.resumes FOR ALL
    TO authenticated
    USING (auth.uid() = user_id)
    WITH CHECK (auth.uid() = user_id);

-- user_preferences: strict owner-only access
CREATE POLICY "user_preferences_owner_all"
    ON public.user_preferences FOR ALL
    TO authenticated
    USING (auth.uid() = user_id)
    WITH CHECK (auth.uid() = user_id);

-- job_matches: strict owner-only access
CREATE POLICY "job_matches_owner_all"
    ON public.job_matches FOR ALL
    TO authenticated
    USING (auth.uid() = user_id)
    WITH CHECK (auth.uid() = user_id);

-- saved_jobs: strict owner-only access
CREATE POLICY "saved_jobs_owner_all"
    ON public.saved_jobs FOR ALL
    TO authenticated
    USING (auth.uid() = user_id)
    WITH CHECK (auth.uid() = user_id);

-- applications: strict owner-only access
CREATE POLICY "applications_owner_all"
    ON public.applications FOR ALL
    TO authenticated
    USING (auth.uid() = user_id)
    WITH CHECK (auth.uid() = user_id);

-- notification_preferences: strict owner-only access
CREATE POLICY "notification_preferences_owner_all"
    ON public.notification_preferences FOR ALL
    TO authenticated
    USING (auth.uid() = user_id)
    WITH CHECK (auth.uid() = user_id);

-- job_sources & jobs: authenticated users may read catalog; writes belong to service_role
CREATE POLICY "job_sources_read_authenticated"
    ON public.job_sources FOR SELECT
    TO authenticated
    USING (TRUE);

CREATE POLICY "jobs_read_authenticated"
    ON public.jobs FOR SELECT
    TO authenticated
    USING (TRUE);

-- ==============================================================================
-- Supabase Private Storage Bucket & RLS for Resumes
-- ==============================================================================
INSERT INTO storage.buckets (id, name, public)
VALUES ('resumes', 'resumes', FALSE)
ON CONFLICT (id) DO NOTHING;

CREATE POLICY "resume_objects_select_own"
    ON storage.objects FOR SELECT
    TO authenticated
    USING (
        bucket_id = 'resumes'
        AND (storage.foldername(name))[1] = auth.uid()::text
    );

CREATE POLICY "resume_objects_insert_own"
    ON storage.objects FOR INSERT
    TO authenticated
    WITH CHECK (
        bucket_id = 'resumes'
        AND (storage.foldername(name))[1] = auth.uid()::text
    );

CREATE POLICY "resume_objects_update_own"
    ON storage.objects FOR UPDATE
    TO authenticated
    USING (
        bucket_id = 'resumes'
        AND (storage.foldername(name))[1] = auth.uid()::text
    )
    WITH CHECK (
        bucket_id = 'resumes'
        AND (storage.foldername(name))[1] = auth.uid()::text
    );

CREATE POLICY "resume_objects_delete_own"
    ON storage.objects FOR DELETE
    TO authenticated
    USING (
        bucket_id = 'resumes'
        AND (storage.foldername(name))[1] = auth.uid()::text
    );
