-- ==============================================================================
-- JobTrack Phase 2: Schema Updates (Application Statuses, History, & ATS Sources)
-- ==============================================================================

-- 1. Update applications status constraint to support Phase 2 pipeline stages
--    (Interested, Applied, Assessment, Interview, Offer, Rejected) while keeping
--    backward compatibility with legacy Phase 1 values.
ALTER TABLE public.applications
    DROP CONSTRAINT IF EXISTS applications_status_check;

ALTER TABLE public.applications
    ALTER COLUMN status SET DEFAULT 'interested';

ALTER TABLE public.applications
    ADD CONSTRAINT applications_status_check CHECK (
        status IN (
            'interested',
            'applied',
            'assessment',
            'interview',
            'offer',
            'rejected',
            'saved',
            'screening',
            'interviewing',
            'withdrawn'
        )
    );

ALTER TABLE public.applications
    ADD COLUMN IF NOT EXISTS status_history JSONB NOT NULL DEFAULT '[]'::jsonb;

-- 2. Isolate user-imported manual jobs from public/ATS jobs
ALTER TABLE public.jobs
    ADD COLUMN IF NOT EXISTS imported_by_user_id UUID REFERENCES public.profiles(id) ON DELETE CASCADE;

CREATE INDEX IF NOT EXISTS ix_jobs_imported_by_user
    ON public.jobs(imported_by_user_id);

DROP POLICY IF EXISTS "jobs_read_authenticated" ON public.jobs;
CREATE POLICY "jobs_read_authenticated"
    ON public.jobs FOR SELECT
    TO authenticated
    USING (imported_by_user_id IS NULL OR auth.uid() = imported_by_user_id);

CREATE POLICY "jobs_insert_own_manual"
    ON public.jobs FOR INSERT
    TO authenticated
    WITH CHECK (auth.uid() = imported_by_user_id);

CREATE POLICY "jobs_delete_own_manual"
    ON public.jobs FOR DELETE
    TO authenticated
    USING (auth.uid() = imported_by_user_id);

-- 3. Register compliant public ATS & manual import sources
INSERT INTO public.job_sources (slug, name, integration_type, integration_status, is_enabled, official_docs_url, notes)
VALUES
    ('greenhouse', 'Greenhouse ATS', 'public_ats_api', 'active', TRUE,
     'https://developers.greenhouse.io/job-board.html',
     'Official public Greenhouse Job Board JSON API for participating company boards.'),
    ('lever', 'Lever ATS', 'public_ats_api', 'active', TRUE,
     'https://hire.lever.co/developer/postings',
     'Official public Lever Postings JSON API for participating company boards.'),
    ('manual_import', 'Manual Import', 'user_submitted', 'active', TRUE, NULL,
     'User-submitted job URLs and descriptions imported directly into their private workspace.')
ON CONFLICT (slug) DO UPDATE SET
    integration_type = EXCLUDED.integration_type,
    integration_status = EXCLUDED.integration_status,
    is_enabled = EXCLUDED.is_enabled,
    official_docs_url = EXCLUDED.official_docs_url,
    notes = EXCLUDED.notes;
