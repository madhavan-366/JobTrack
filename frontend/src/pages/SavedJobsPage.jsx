import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { AlertCircle, Bookmark, PlusCircle, Search } from 'lucide-react';
import { apiClient } from '../services/apiClient';
import { useWorkspace } from '../context/useWorkspace';
import { AuthRequiredNotice } from '../components/ui/AuthRequiredNotice';
import { EmptyState } from '../components/ui/EmptyState';
import { JobCard } from '../components/ui/JobCard';
import { PageHeader } from '../components/ui/PageHeader';

export function SavedJobsPage() {
  const { isAuthenticated, authLoading, refreshCounts } = useWorkspace();
  const [savedItems, setSavedItems] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [filterText, setFilterText] = useState('');

  const loadSaved = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const rows = await apiClient.listSavedJobs();
      setSavedItems(Array.isArray(rows) ? rows : []);
    } catch (err) {
      setError(err.message || 'Failed to load saved jobs.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!isAuthenticated) return undefined;
    let active = true;
    Promise.resolve().then(() => {
      if (active) loadSaved();
    });
    return () => {
      active = false;
    };
  }, [isAuthenticated, loadSaved]);

  const filtered = useMemo(() => {
    const q = filterText.trim().toLowerCase();
    if (!q) return savedItems;
    return savedItems.filter(
      (item) =>
        (item.job_title || '').toLowerCase().includes(q) ||
        (item.company_name || '').toLowerCase().includes(q) ||
        (item.location || '').toLowerCase().includes(q)
    );
  }, [savedItems, filterText]);

  const handleUnsave = async (jobObj) => {
    try {
      await apiClient.removeSavedJob(jobObj.id);
      await loadSaved();
      await refreshCounts();
    } catch (err) {
      setError(err.message || 'Failed to remove saved job.');
    }
  };

  const handleTrack = async (jobObj) => {
    try {
      await apiClient.createApplication({
        job_id: jobObj.id,
        job_title: jobObj.title,
        company_name: jobObj.company_name,
        source_name: jobObj.source_name,
        job_url: jobObj.apply_url,
        status: jobObj.application_status || 'interested',
      });
      await loadSaved();
      await refreshCounts();
    } catch (err) {
      setError(err.message || 'Failed to add job to Application Tracker.');
    }
  };

  return (
    <div>
      <PageHeader
        eyebrow="Shortlist"
        title="Saved Jobs"
        description="Review bookmarked opportunities, track application status, or remove items from your shortlist."
        action={
          <Link
            to="/jobs"
            className="inline-flex items-center gap-1.5 rounded-lg bg-espresso-800 px-4 py-2 text-sm font-medium text-cream-50 hover:bg-espresso-700"
          >
            <PlusCircle className="h-4 w-4" />
            Find More Jobs
          </Link>
        }
      />

      {!authLoading && !isAuthenticated ? (
        <AuthRequiredNotice featureName="Saved Jobs" />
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

          {savedItems.length > 0 && (
            <div className="mb-5 relative max-w-md">
              <label htmlFor="saved-filter" className="sr-only">
                Filter saved jobs
              </label>
              <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-espresso-500" />
              <input
                id="saved-filter"
                type="search"
                value={filterText}
                onChange={(e) => setFilterText(e.target.value)}
                placeholder="Filter saved roles or companies..."
                className="w-full rounded-lg border border-cream-300 bg-white py-2 pl-9 pr-3 text-sm text-espresso-900 focus:border-espresso-600 focus:outline-none"
              />
            </div>
          )}

          {loading ? (
            <p className="text-sm text-espresso-600">Loading saved jobs...</p>
          ) : filtered.length === 0 ? (
            <EmptyState
              icon={Bookmark}
              title={
                savedItems.length === 0 ? 'No saved jobs yet' : 'No saved jobs match your search'
              }
              description={
                savedItems.length === 0
                  ? 'Bookmark opportunities in Find Jobs or AI Job Matches to compare roles and move them into your Application Tracker.'
                  : 'Try clearing your search filter to view all bookmarked jobs.'
              }
              action={
                <Link
                  to="/jobs"
                  className="inline-flex items-center gap-1.5 rounded-lg bg-espresso-800 px-4 py-2 text-sm font-medium text-cream-50 hover:bg-espresso-700"
                >
                  Browse Find Jobs
                </Link>
              }
            />
          ) : (
            <div className="space-y-4">
              {filtered.map((item) => {
                const jobView = {
                  id: item.job_id,
                  title: item.job_title,
                  company_name: item.company_name,
                  location: item.location,
                  work_mode: item.work_mode,
                  employment_type: item.employment_type,
                  source_slug: item.source_slug,
                  source_name: item.source_name,
                  apply_url: item.apply_url,
                  skills_required: item.skills_required || [],
                  is_saved: true,
                  application_status: item.application_status,
                };
                return (
                  <JobCard
                    key={item.id}
                    job={jobView}
                    onToggleSave={handleUnsave}
                    onTrackApplication={handleTrack}
                  />
                );
              })}
            </div>
          )}
        </>
      )}
    </div>
  );
}
