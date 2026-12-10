import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  AlertCircle,
  CheckCircle2,
  ExternalLink,
  Filter,
  MapPin,
  Plus,
  RefreshCw,
  RotateCcw,
  Search,
} from 'lucide-react';
import { PLATFORM_CATALOG } from '../data/platformCatalog';
import { apiClient } from '../services/apiClient';
import { useWorkspace } from '../context/useWorkspace';
import { AuthRequiredNotice } from '../components/ui/AuthRequiredNotice';
import { Card } from '../components/ui/Card';
import { EmptyState } from '../components/ui/EmptyState';
import { JobCard } from '../components/ui/JobCard';
import { Modal } from '../components/ui/Modal';
import { PageHeader } from '../components/ui/PageHeader';
import { StatusBadge } from '../components/ui/StatusBadge';

const EMPTY_IMPORT_FORM = {
  title: '',
  company_name: '',
  location: '',
  work_mode: 'hybrid',
  employment_type: 'full_time',
  experience_level: 'fresher',
  source_slug: 'manual_import',
  apply_url: '',
  skills_text: '',
  description: '',
};

export function FindJobsPage() {
  const { isAuthenticated, authLoading, refreshCounts } = useWorkspace();
  const navigate = useNavigate();

  const [sources, setSources] = useState(PLATFORM_CATALOG);
  const [sourcesStatus, setSourcesStatus] = useState('loading');

  // Search & Filter states
  const [query, setQuery] = useState('');
  const [locationFilter, setLocationFilter] = useState('');
  const [jobTypeFilter, setJobTypeFilter] = useState('all');
  const [experienceFilter, setExperienceFilter] = useState('all');
  const [workModeFilter, setWorkModeFilter] = useState('all');
  const [sourceFilter, setSourceFilter] = useState('all');
  const [page, setPage] = useState(1);

  const [jobsData, setJobsData] = useState({
    items: [],
    pagination: { page: 1, page_size: 20, total_items: 0, total_pages: 0 },
  });
  const [loadingJobs, setLoadingJobs] = useState(false);
  const [error, setError] = useState('');
  const [statusMessage, setStatusMessage] = useState('');

  // Import Job Modal
  const [isImportOpen, setIsImportOpen] = useState(false);
  const [importForm, setImportForm] = useState(EMPTY_IMPORT_FORM);
  const [importing, setImporting] = useState(false);
  const [importError, setImportError] = useState('');

  // Sync ATS Board Modal
  const [isAtsOpen, setIsAtsOpen] = useState(false);
  const [atsProvider, setAtsProvider] = useState('greenhouse');
  const [atsToken, setAtsToken] = useState('');
  const [syncingAts, setSyncingAts] = useState(false);
  const [atsError, setAtsError] = useState('');

  useEffect(() => {
    let active = true;
    apiClient
      .getJobSources()
      .then((data) => {
        if (active && Array.isArray(data) && data.length > 0) {
          setSources(data);
          setSourcesStatus('live');
        }
      })
      .catch(() => {
        if (active) setSourcesStatus('offline');
      });
    return () => {
      active = false;
    };
  }, []);

  const loadJobs = useCallback(async () => {
    if (!isAuthenticated) return;
    setLoadingJobs(true);
    setError('');
    try {
      const result = await apiClient.listJobs({
        query: query.trim() || undefined,
        location: locationFilter.trim() ? [locationFilter.trim()] : undefined,
        work_mode: workModeFilter !== 'all' ? [workModeFilter] : undefined,
        employment_type: jobTypeFilter !== 'all' ? [jobTypeFilter] : undefined,
        experience_level: experienceFilter !== 'all' ? [experienceFilter] : undefined,
        source: sourceFilter !== 'all' ? [sourceFilter] : undefined,
        page,
        page_size: 20,
      });
      setJobsData(result);
    } catch (err) {
      setError(err.message || 'Failed to load jobs.');
    } finally {
      setLoadingJobs(false);
    }
  }, [
    isAuthenticated,
    query,
    locationFilter,
    workModeFilter,
    jobTypeFilter,
    experienceFilter,
    sourceFilter,
    page,
  ]);

  useEffect(() => {
    let active = true;
    Promise.resolve().then(() => {
      if (active) loadJobs();
    });
    return () => {
      active = false;
    };
  }, [loadJobs]);

  const hasActiveFilters =
    Boolean(query.trim()) ||
    Boolean(locationFilter.trim()) ||
    jobTypeFilter !== 'all' ||
    experienceFilter !== 'all' ||
    workModeFilter !== 'all' ||
    sourceFilter !== 'all';

  const resetFilters = () => {
    setQuery('');
    setLocationFilter('');
    setJobTypeFilter('all');
    setExperienceFilter('all');
    setWorkModeFilter('all');
    setSourceFilter('all');
    setPage(1);
  };

  const handleImportSubmit = async (event) => {
    event.preventDefault();
    setImportError('');
    if (!importForm.apply_url.trim() && (!importForm.title.trim() || !importForm.company_name.trim())) {
      setImportError('Provide a job title and company name (or a public job URL).');
      return;
    }

    setImporting(true);
    try {
      const skills = importForm.skills_text
        .split(',')
        .map((s) => s.trim())
        .filter(Boolean);

      const created = await apiClient.importJob({
        title: importForm.title.trim() || null,
        company_name: importForm.company_name.trim() || null,
        location: importForm.location.trim() || null,
        work_mode: importForm.work_mode || null,
        employment_type: importForm.employment_type || null,
        experience_level: importForm.experience_level || null,
        source_slug: importForm.source_slug,
        apply_url: importForm.apply_url.trim() || null,
        skills_required: skills,
        description: importForm.description.trim() || null,
      });
      setStatusMessage(
        created.canonical_job_id
          ? `Imported "${created.title}" (linked as duplicate of existing role).`
          : `Imported "${created.title}" at ${created.company_name}.`
      );
      setImportForm(EMPTY_IMPORT_FORM);
      setIsImportOpen(false);
      await loadJobs();
    } catch (err) {
      setImportError(err.message || 'Failed to import job.');
    } finally {
      setImporting(false);
    }
  };

  const handleSyncAtsSubmit = async (event) => {
    event.preventDefault();
    setAtsError('');
    if (!atsToken.trim()) {
      setAtsError('Enter a public Greenhouse board token or Lever company slug.');
      return;
    }
    setSyncingAts(true);
    try {
      const res = await apiClient.syncAtsBoard({
        provider: atsProvider,
        board_token: atsToken.trim(),
        limit: 25,
      });
      setStatusMessage(
        `Synced ${res.fetched_count} roles from ${res.provider} (${res.inserted_count} new, ${res.updated_count} updated, ${res.duplicates_linked} duplicates linked).`
      );
      setAtsToken('');
      setIsAtsOpen(false);
      await loadJobs();
    } catch (err) {
      setAtsError(err.message || 'ATS sync failed.');
    } finally {
      setSyncingAts(false);
    }
  };

  const handleToggleSave = async (job) => {
    setError('');
    try {
      if (job.is_saved) {
        await apiClient.removeSavedJob(job.id);
      } else {
        await apiClient.saveJob(job.id);
      }
      await Promise.all([loadJobs(), refreshCounts()]);
    } catch (err) {
      setError(err.message || 'Could not update saved state.');
    }
  };

  const handleTrack = async (job) => {
    setError('');
    try {
      await apiClient.createApplication({
        job_id: job.id,
        job_title: job.title,
        company_name: job.company_name,
        source_name: job.source_name,
        job_url: job.apply_url,
        status: job.application_status || 'interested',
      });
      setStatusMessage(`Added "${job.title}" to Application Tracker.`);
      await Promise.all([loadJobs(), refreshCounts()]);
    } catch (err) {
      setError(err.message || 'Could not track application.');
    }
  };

  const handleDeleteJob = async (jobId) => {
    setError('');
    try {
      await apiClient.deleteJob(jobId);
      await Promise.all([loadJobs(), refreshCounts()]);
    } catch (err) {
      setError(err.message || 'Could not delete job.');
    }
  };

  return (
    <div>
      <PageHeader
        eyebrow="Discovery"
        title="Find Jobs"
        description="Search and filter normalized opportunities from permitted public ATS boards (Greenhouse & Lever) or manually imported postings."
        action={
          isAuthenticated && (
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={() => setIsAtsOpen(true)}
                className="inline-flex items-center gap-1.5 rounded-lg border border-cream-300 bg-white px-3.5 py-2 text-xs font-medium text-espresso-800 transition-colors hover:bg-cream-100"
              >
                <RefreshCw className="h-3.5 w-3.5" />
                Sync Greenhouse / Lever
              </button>
              <button
                type="button"
                onClick={() => setIsImportOpen(true)}
                className="inline-flex items-center gap-1.5 rounded-lg bg-espresso-800 px-4 py-2 text-sm font-medium text-cream-50 transition-colors hover:bg-espresso-700"
              >
                <Plus className="h-4 w-4" />
                Import Job URL / JD
              </button>
            </div>
          )
        }
      />

      {!authLoading && !isAuthenticated ? (
        <AuthRequiredNotice featureName="Job Discovery & Imports" />
      ) : (
        <>
          {error && (
            <div
              role="alert"
              className="mb-5 flex items-center gap-2 rounded-xl border border-terracotta-200 bg-terracotta-50 p-4 text-xs text-terracotta-800"
            >
              <AlertCircle className="h-4 w-4 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          {statusMessage && (
            <div
              role="status"
              className="mb-5 flex items-center gap-2 rounded-xl border border-sage-200 bg-sage-50 p-4 text-xs text-sage-800"
            >
              <CheckCircle2 className="h-4 w-4 shrink-0" />
              <span>{statusMessage}</span>
            </div>
          )}

          {/* Search & Filters */}
          <Card className="p-4 sm:p-5">
            <div className="grid gap-3 md:grid-cols-12">
              <div className="relative md:col-span-5">
                <label htmlFor="job-search" className="sr-only">
                  Search by role, company, or description
                </label>
                <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-espresso-500" />
                <input
                  id="job-search"
                  type="search"
                  value={query}
                  onChange={(e) => {
                    setQuery(e.target.value);
                    setPage(1);
                  }}
                  placeholder="Search role, company, or keyword..."
                  className="w-full rounded-lg border border-cream-300 bg-cream-50/50 py-2 pl-9 pr-3 text-sm text-espresso-900 placeholder:text-espresso-500/70 focus:border-espresso-600 focus:bg-white focus:outline-none"
                />
              </div>

              <div className="relative md:col-span-4">
                <label htmlFor="location-filter" className="sr-only">
                  Filter by location
                </label>
                <MapPin className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-espresso-500" />
                <input
                  id="location-filter"
                  type="text"
                  value={locationFilter}
                  onChange={(e) => {
                    setLocationFilter(e.target.value);
                    setPage(1);
                  }}
                  placeholder="Location (e.g., Bengaluru, Remote)"
                  className="w-full rounded-lg border border-cream-300 bg-cream-50/50 py-2 pl-9 pr-3 text-sm text-espresso-900 placeholder:text-espresso-500/70 focus:border-espresso-600 focus:bg-white focus:outline-none"
                />
              </div>

              <div className="md:col-span-3">
                <label htmlFor="source-filter" className="sr-only">
                  Filter by source
                </label>
                <select
                  id="source-filter"
                  value={sourceFilter}
                  onChange={(e) => {
                    setSourceFilter(e.target.value);
                    setPage(1);
                  }}
                  className="w-full rounded-lg border border-cream-300 bg-cream-50/50 px-3 py-2 text-sm text-espresso-900 focus:border-espresso-600 focus:bg-white focus:outline-none"
                >
                  <option value="all">All Sources</option>
                  {sources.map((src) => (
                    <option key={src.slug} value={src.slug}>
                      {src.name}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-cream-200 pt-4">
              <div className="flex flex-wrap items-center gap-2">
                <span className="inline-flex items-center gap-1 text-xs font-medium text-espresso-600">
                  <Filter className="h-3.5 w-3.5" />
                  Filters:
                </span>

                <select
                  aria-label="Filter by work mode"
                  value={workModeFilter}
                  onChange={(e) => {
                    setWorkModeFilter(e.target.value);
                    setPage(1);
                  }}
                  className="rounded-lg border border-cream-300 bg-white px-2.5 py-1.5 text-xs font-medium text-espresso-800 focus:border-espresso-600 focus:outline-none"
                >
                  <option value="all">Work Mode: All</option>
                  <option value="remote">Remote</option>
                  <option value="hybrid">Hybrid</option>
                  <option value="onsite">Onsite</option>
                </select>

                <select
                  aria-label="Filter by job type"
                  value={jobTypeFilter}
                  onChange={(e) => {
                    setJobTypeFilter(e.target.value);
                    setPage(1);
                  }}
                  className="rounded-lg border border-cream-300 bg-white px-2.5 py-1.5 text-xs font-medium text-espresso-800 focus:border-espresso-600 focus:outline-none"
                >
                  <option value="all">Job Type: All</option>
                  <option value="full_time">Full-time</option>
                  <option value="internship">Internship</option>
                </select>

                <select
                  aria-label="Filter by experience level"
                  value={experienceFilter}
                  onChange={(e) => {
                    setExperienceFilter(e.target.value);
                    setPage(1);
                  }}
                  className="rounded-lg border border-cream-300 bg-white px-2.5 py-1.5 text-xs font-medium text-espresso-800 focus:border-espresso-600 focus:outline-none"
                >
                  <option value="all">Experience: All</option>
                  <option value="fresher">Fresher</option>
                  <option value="internship">Internship</option>
                  <option value="experienced">Experienced</option>
                </select>
              </div>

              {hasActiveFilters && (
                <button
                  type="button"
                  onClick={resetFilters}
                  className="inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1 text-xs font-medium text-espresso-700 hover:bg-cream-100"
                >
                  <RotateCcw className="h-3.5 w-3.5" />
                  Reset filters
                </button>
              )}
            </div>
          </Card>

          {/* Job Results */}
          <section className="mt-6">
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-sm font-semibold text-espresso-900">
                Normalized Jobs ({jobsData.pagination.total_items})
              </h2>
              {loadingJobs && <span className="text-xs text-espresso-500">Searching...</span>}
            </div>

            {!loadingJobs && jobsData.items.length === 0 ? (
              <EmptyState
                icon={Search}
                title={
                  hasActiveFilters
                    ? 'No jobs match these filters'
                    : 'No jobs ingested yet'
                }
                description={
                  hasActiveFilters
                    ? 'Clear or widen your search filters to view all ingested jobs.'
                    : 'Sync a public Greenhouse or Lever ATS company board, or import a job URL / description manually to start matching against your resume.'
                }
                action={
                  hasActiveFilters ? (
                    <button
                      type="button"
                      onClick={resetFilters}
                      className="inline-flex items-center gap-1.5 rounded-lg bg-espresso-800 px-4 py-2 text-sm font-medium text-cream-50 hover:bg-espresso-700"
                    >
                      <RotateCcw className="h-4 w-4" />
                      Clear Filters
                    </button>
                  ) : (
                    <button
                      type="button"
                      onClick={() => setIsAtsOpen(true)}
                      className="inline-flex items-center gap-1.5 rounded-lg bg-espresso-800 px-4 py-2 text-sm font-medium text-cream-50 hover:bg-espresso-700"
                    >
                      <RefreshCw className="h-4 w-4" />
                      Sync Public ATS Board
                    </button>
                  )
                }
                secondaryAction={
                  !hasActiveFilters && (
                    <button
                      type="button"
                      onClick={() => setIsImportOpen(true)}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-cream-300 bg-white px-4 py-2 text-sm font-medium text-espresso-800 hover:bg-cream-100"
                    >
                      <Plus className="h-4 w-4" />
                      Import Job Manually
                    </button>
                  )
                }
              />
            ) : (
              <div className="space-y-4">
                {jobsData.items.map((job) => (
                  <JobCard
                    key={job.id}
                    job={job}
                    onToggleSave={handleToggleSave}
                    onTrackApplication={handleTrack}
                    onInspectMatch={() => navigate('/matches')}
                    onRemove={handleDeleteJob}
                  />
                ))}

                {jobsData.pagination.total_pages > 1 && (
                  <div className="flex items-center justify-between pt-4">
                    <button
                      type="button"
                      disabled={page <= 1}
                      onClick={() => setPage((p) => Math.max(1, p - 1))}
                      className="rounded-lg border border-cream-300 bg-white px-3.5 py-1.5 text-xs font-medium text-espresso-800 disabled:opacity-50"
                    >
                      Previous
                    </button>
                    <span className="text-xs text-espresso-600">
                      Page {jobsData.pagination.page} of {jobsData.pagination.total_pages}
                    </span>
                    <button
                      type="button"
                      disabled={page >= jobsData.pagination.total_pages}
                      onClick={() => setPage((p) => p + 1)}
                      className="rounded-lg border border-cream-300 bg-white px-3.5 py-1.5 text-xs font-medium text-espresso-800 disabled:opacity-50"
                    >
                      Next
                    </button>
                  </div>
                )}
              </div>
            )}
          </section>
        </>
      )}

      {/* Platform Adapter Registry */}
      <section className="mt-10 border-t border-cream-200 pt-8">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-base font-semibold text-espresso-900">
              Platform Adapter Status
            </h2>
            <p className="mt-1 text-xs text-espresso-600">
              Public ATS boards (Greenhouse, Lever) are active; restricted job boards remain
              disabled until official partner approval.
            </p>
          </div>
          {sourcesStatus === 'live' && <StatusBadge tone="success">Synced with Backend</StatusBadge>}
        </div>

        <div className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {sources.map((src) => (
            <Card key={src.slug} className="p-4">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <h3 className="text-sm font-semibold text-espresso-900">{src.name}</h3>
                  <p className="text-[11px] text-espresso-500">{src.integration_type}</p>
                </div>
                <StatusBadge tone={src.is_enabled ? 'success' : 'muted'}>
                  {src.is_enabled ? 'Active' : 'Partner Required'}
                </StatusBadge>
              </div>
              <p className="mt-2.5 text-xs leading-relaxed text-espresso-600">{src.notes}</p>
              {src.official_docs_url && (
                <a
                  href={src.official_docs_url}
                  target="_blank"
                  rel="noreferrer"
                  className="mt-3 inline-flex items-center gap-1 text-xs font-medium text-espresso-800 hover:underline"
                >
                  Official Docs
                  <ExternalLink className="h-3 w-3" />
                </a>
              )}
            </Card>
          ))}
        </div>
      </section>

      {/* Import Job Modal */}
      <Modal
        isOpen={isImportOpen}
        onClose={() => setIsImportOpen(false)}
        title="Import Job URL or Description"
        subtitle="Saved privately to your user account in PostgreSQL with cross-platform duplicate detection."
      >
        <form onSubmit={handleImportSubmit} className="space-y-4">
          {importError && (
            <div
              role="alert"
              className="flex items-center gap-2 rounded-lg border border-terracotta-200 bg-terracotta-50 p-3 text-xs text-terracotta-800"
            >
              <AlertCircle className="h-4 w-4 shrink-0" />
              <span>{importError}</span>
            </div>
          )}

          <div>
            <label htmlFor="imp-url" className="mb-1 block text-xs font-medium text-espresso-700">
              Job Posting URL (optional)
            </label>
            <input
              id="imp-url"
              type="url"
              value={importForm.apply_url}
              onChange={(e) => setImportForm({ ...importForm, apply_url: e.target.value })}
              placeholder="https://..."
              className="w-full rounded-lg border border-cream-300 px-3 py-2 text-sm focus:border-espresso-600 focus:outline-none"
            />
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label htmlFor="imp-title" className="mb-1 block text-xs font-medium text-espresso-700">
                Job Title *
              </label>
              <input
                id="imp-title"
                type="text"
                value={importForm.title}
                onChange={(e) => setImportForm({ ...importForm, title: e.target.value })}
                placeholder="e.g., Backend Engineer"
                className="w-full rounded-lg border border-cream-300 px-3 py-2 text-sm focus:border-espresso-600 focus:outline-none"
              />
            </div>

            <div>
              <label htmlFor="imp-company" className="mb-1 block text-xs font-medium text-espresso-700">
                Company Name *
              </label>
              <input
                id="imp-company"
                type="text"
                value={importForm.company_name}
                onChange={(e) => setImportForm({ ...importForm, company_name: e.target.value })}
                placeholder="e.g., Razorpay"
                className="w-full rounded-lg border border-cream-300 px-3 py-2 text-sm focus:border-espresso-600 focus:outline-none"
              />
            </div>

            <div>
              <label htmlFor="imp-location" className="mb-1 block text-xs font-medium text-espresso-700">
                Location
              </label>
              <input
                id="imp-location"
                type="text"
                value={importForm.location}
                onChange={(e) => setImportForm({ ...importForm, location: e.target.value })}
                placeholder="e.g., Bengaluru / Remote"
                className="w-full rounded-lg border border-cream-300 px-3 py-2 text-sm focus:border-espresso-600 focus:outline-none"
              />
            </div>

            <div>
              <label htmlFor="imp-source" className="mb-1 block text-xs font-medium text-espresso-700">
                Original Platform
              </label>
              <select
                id="imp-source"
                value={importForm.source_slug}
                onChange={(e) => setImportForm({ ...importForm, source_slug: e.target.value })}
                className="w-full rounded-lg border border-cream-300 px-3 py-2 text-sm focus:border-espresso-600 focus:outline-none"
              >
                <option value="manual_import">Manual Import</option>
                {sources.map((s) => (
                  <option key={s.slug} value={s.slug}>
                    {s.name}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label htmlFor="imp-workmode" className="mb-1 block text-xs font-medium text-espresso-700">
                Work Mode
              </label>
              <select
                id="imp-workmode"
                value={importForm.work_mode}
                onChange={(e) => setImportForm({ ...importForm, work_mode: e.target.value })}
                className="w-full rounded-lg border border-cream-300 px-3 py-2 text-sm focus:border-espresso-600 focus:outline-none"
              >
                <option value="remote">Remote</option>
                <option value="hybrid">Hybrid</option>
                <option value="onsite">Onsite</option>
              </select>
            </div>

            <div>
              <label htmlFor="imp-emptype" className="mb-1 block text-xs font-medium text-espresso-700">
                Job Type
              </label>
              <select
                id="imp-emptype"
                value={importForm.employment_type}
                onChange={(e) => setImportForm({ ...importForm, employment_type: e.target.value })}
                className="w-full rounded-lg border border-cream-300 px-3 py-2 text-sm focus:border-espresso-600 focus:outline-none"
              >
                <option value="full_time">Full-time</option>
                <option value="internship">Internship</option>
              </select>
            </div>
          </div>

          <div>
            <label htmlFor="imp-skills" className="mb-1 block text-xs font-medium text-espresso-700">
              Required Skills (comma-separated, optional)
            </label>
            <input
              id="imp-skills"
              type="text"
              value={importForm.skills_text}
              onChange={(e) => setImportForm({ ...importForm, skills_text: e.target.value })}
              placeholder="Python, FastAPI, PostgreSQL"
              className="w-full rounded-lg border border-cream-300 px-3 py-2 text-sm focus:border-espresso-600 focus:outline-none"
            />
          </div>

          <div>
            <label htmlFor="imp-desc" className="mb-1 block text-xs font-medium text-espresso-700">
              Job Description
            </label>
            <textarea
              id="imp-desc"
              rows={4}
              value={importForm.description}
              onChange={(e) => setImportForm({ ...importForm, description: e.target.value })}
              placeholder="Paste the job description for AI matching..."
              className="w-full rounded-lg border border-cream-300 px-3 py-2 text-sm focus:border-espresso-600 focus:outline-none"
            />
          </div>

          <div className="flex justify-end gap-2 border-t border-cream-200 pt-4">
            <button
              type="button"
              onClick={() => setIsImportOpen(false)}
              className="rounded-lg border border-cream-300 bg-white px-4 py-2 text-sm font-medium text-espresso-800 hover:bg-cream-100"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={importing}
              className="rounded-lg bg-espresso-800 px-4 py-2 text-sm font-medium text-cream-50 hover:bg-espresso-700 disabled:opacity-60"
            >
              {importing ? 'Importing...' : 'Import Job'}
            </button>
          </div>
        </form>
      </Modal>

      {/* Sync Public ATS Modal */}
      <Modal
        isOpen={isAtsOpen}
        onClose={() => setIsAtsOpen(false)}
        title="Sync Public ATS Board"
        subtitle="Ingest official public job postings from participating Greenhouse or Lever company boards."
      >
        <form onSubmit={handleSyncAtsSubmit} className="space-y-4">
          {atsError && (
            <div
              role="alert"
              className="flex items-center gap-2 rounded-lg border border-terracotta-200 bg-terracotta-50 p-3 text-xs text-terracotta-800"
            >
              <AlertCircle className="h-4 w-4 shrink-0" />
              <span>{atsError}</span>
            </div>
          )}

          <div>
            <label htmlFor="ats-provider" className="mb-1 block text-xs font-medium text-espresso-700">
              ATS Provider
            </label>
            <select
              id="ats-provider"
              value={atsProvider}
              onChange={(e) => setAtsProvider(e.target.value)}
              className="w-full rounded-lg border border-cream-300 px-3 py-2 text-sm focus:border-espresso-600 focus:outline-none"
            >
              <option value="greenhouse">Greenhouse (boards-api.greenhouse.io)</option>
              <option value="lever">Lever (api.lever.co/v0/postings)</option>
            </select>
          </div>

          <div>
            <label htmlFor="ats-token" className="mb-1 block text-xs font-medium text-espresso-700">
              Company Board Token / Slug *
            </label>
            <input
              id="ats-token"
              type="text"
              value={atsToken}
              onChange={(e) => setAtsToken(e.target.value)}
              placeholder="e.g., stripe, figma, vercel"
              className="w-full rounded-lg border border-cream-300 px-3 py-2 text-sm focus:border-espresso-600 focus:outline-none"
            />
          </div>

          <div className="flex justify-end gap-2 border-t border-cream-200 pt-4">
            <button
              type="button"
              onClick={() => setIsAtsOpen(false)}
              className="rounded-lg border border-cream-300 bg-white px-4 py-2 text-sm font-medium text-espresso-800 hover:bg-cream-100"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={syncingAts}
              className="rounded-lg bg-espresso-800 px-4 py-2 text-sm font-medium text-cream-50 hover:bg-espresso-700 disabled:opacity-60"
            >
              {syncingAts ? 'Syncing...' : 'Sync Jobs'}
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
