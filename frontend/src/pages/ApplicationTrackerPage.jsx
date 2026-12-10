import { useCallback, useEffect, useMemo, useState } from 'react';
import { AlertCircle, Building2, ClipboardCheck, Plus, Trash2 } from 'lucide-react';
import { apiClient } from '../services/apiClient';
import { useWorkspace } from '../context/useWorkspace';
import { AuthRequiredNotice } from '../components/ui/AuthRequiredNotice';
import { Card } from '../components/ui/Card';
import { Modal } from '../components/ui/Modal';
import { PageHeader } from '../components/ui/PageHeader';
import { StatusBadge } from '../components/ui/StatusBadge';

const PIPELINE_STAGES = [
  { key: 'interested', label: 'Interested', tone: 'muted' },
  { key: 'applied', label: 'Applied', tone: 'neutral' },
  { key: 'assessment', label: 'Assessment', tone: 'warning' },
  { key: 'interview', label: 'Interview', tone: 'espresso' },
  { key: 'offer', label: 'Offer', tone: 'success' },
  { key: 'rejected', label: 'Rejected', tone: 'danger' },
];

export function ApplicationTrackerPage() {
  const { isAuthenticated, authLoading, refreshCounts } = useWorkspace();
  const [applications, setApplications] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const [selectedStageFilter, setSelectedStageFilter] = useState('all');
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [form, setForm] = useState({
    job_title: '',
    company_name: '',
    source_name: 'LinkedIn',
    job_url: '',
    status: 'interested',
    notes: '',
  });
  const [formError, setFormError] = useState('');

  const loadApplications = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const list = await apiClient.listApplications();
      setApplications(Array.isArray(list) ? list : []);
    } catch (err) {
      setError(err.message || 'Failed to load applications.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!isAuthenticated) return undefined;
    let active = true;
    Promise.resolve().then(() => {
      if (active) loadApplications();
    });
    return () => {
      active = false;
    };
  }, [isAuthenticated, loadApplications]);

  const groupedByStage = useMemo(() => {
    const groups = Object.fromEntries(PIPELINE_STAGES.map((stage) => [stage.key, []]));
    for (const app of applications) {
      const key = groups[app.status] ? app.status : 'interested';
      groups[key].push(app);
    }
    return groups;
  }, [applications]);

  const visibleStages = useMemo(() => {
    if (selectedStageFilter === 'all') return PIPELINE_STAGES;
    return PIPELINE_STAGES.filter((s) => s.key === selectedStageFilter);
  }, [selectedStageFilter]);

  const handleAddApplication = async (event) => {
    event.preventDefault();
    setFormError('');
    if (!form.job_title.trim() || !form.company_name.trim()) {
      setFormError('Job title and company name are required.');
      return;
    }

    setSubmitting(true);
    try {
      await apiClient.createApplication({
        job_title: form.job_title.trim(),
        company_name: form.company_name.trim(),
        source_name: form.source_name.trim() || 'Manual Entry',
        job_url: form.job_url.trim() || null,
        status: form.status,
        notes: form.notes.trim() || null,
      });
      setForm({
        job_title: '',
        company_name: '',
        source_name: 'LinkedIn',
        job_url: '',
        status: 'interested',
        notes: '',
      });
      setIsModalOpen(false);
      await Promise.all([loadApplications(), refreshCounts()]);
    } catch (err) {
      setFormError(err.message || 'Could not create application.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleStageChange = async (appId, newStatus) => {
    setError('');
    try {
      await apiClient.updateApplication(appId, { status: newStatus });
      await loadApplications();
    } catch (err) {
      setError(err.message || 'Could not update application status.');
    }
  };

  const handleDelete = async (appId) => {
    setError('');
    try {
      await apiClient.deleteApplication(appId);
      await Promise.all([loadApplications(), refreshCounts()]);
    } catch (err) {
      setError(err.message || 'Could not delete application.');
    }
  };

  return (
    <div>
      <PageHeader
        eyebrow="Application Pipeline"
        title="Application Tracker"
        description="Track every opportunity across Interested, Applied, Assessment, Interview, Offer, and Rejected stages with full history."
        action={
          isAuthenticated && (
            <button
              type="button"
              onClick={() => setIsModalOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-lg bg-espresso-800 px-4 py-2 text-sm font-medium text-cream-50 transition-colors hover:bg-espresso-700"
            >
              <Plus className="h-4 w-4" />
              Log Application
            </button>
          )
        }
      />

      {!authLoading && !isAuthenticated ? (
        <AuthRequiredNotice featureName="the Application Tracker" />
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

          {/* Stage Filter Strip */}
          <div className="mb-6 flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => setSelectedStageFilter('all')}
              className={`rounded-lg border px-3 py-1.5 text-xs font-medium transition-colors ${
                selectedStageFilter === 'all'
                  ? 'border-espresso-800 bg-espresso-800 text-cream-50'
                  : 'border-cream-300 bg-white text-espresso-700 hover:bg-cream-100'
              }`}
            >
              All Stages ({applications.length})
            </button>

            {PIPELINE_STAGES.map((stage) => (
              <button
                key={stage.key}
                type="button"
                onClick={() => setSelectedStageFilter(stage.key)}
                className={`rounded-lg border px-3 py-1.5 text-xs font-medium transition-colors ${
                  selectedStageFilter === stage.key
                    ? 'border-espresso-800 bg-espresso-800 text-cream-50'
                    : 'border-cream-300 bg-white text-espresso-700 hover:bg-cream-100'
                }`}
              >
                {stage.label} ({groupedByStage[stage.key].length})
              </button>
            ))}
          </div>

          {loading ? (
            <p className="text-sm text-espresso-600">Loading applications...</p>
          ) : (
            <div
              className={`grid gap-4 ${
                selectedStageFilter === 'all'
                  ? 'sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6'
                  : 'max-w-xl grid-cols-1'
              }`}
            >
              {visibleStages.map((stage) => {
                const items = groupedByStage[stage.key];
                return (
                  <Card key={stage.key} className="flex flex-col bg-cream-100/40 p-3.5">
                    <div className="flex items-center justify-between border-b border-cream-200 pb-3">
                      <StatusBadge tone={stage.tone}>{stage.label}</StatusBadge>
                      <span className="text-xs font-semibold tabular-nums text-espresso-700">
                        {items.length}
                      </span>
                    </div>

                    {items.length === 0 ? (
                      <div className="flex flex-1 flex-col items-center justify-center py-10 text-center">
                        <ClipboardCheck className="h-5 w-5 text-espresso-400" />
                        <p className="mt-2 text-xs text-espresso-500">
                          No items in {stage.label}
                        </p>
                      </div>
                    ) : (
                      <div className="mt-3 space-y-3">
                        {items.map((app) => (
                          <div
                            key={app.id}
                            className="rounded-lg border border-cream-200 bg-white p-3 shadow-xs"
                          >
                            <div className="flex items-start justify-between gap-2">
                              <h3 className="text-xs font-semibold text-espresso-900">
                                {app.job_title}
                              </h3>
                              <button
                                type="button"
                                onClick={() => handleDelete(app.id)}
                                aria-label={`Remove ${app.job_title} from tracker`}
                                className="rounded p-1 text-espresso-400 hover:bg-terracotta-50 hover:text-terracotta-800"
                              >
                                <Trash2 className="h-3.5 w-3.5" />
                              </button>
                            </div>

                            <p className="mt-1 flex items-center gap-1 text-[11px] text-espresso-600">
                              <Building2 className="h-3 w-3 text-espresso-400" />
                              {app.company_name}
                            </p>

                            {app.source_name && (
                              <p className="mt-0.5 text-[11px] text-espresso-500">
                                Source: {app.source_name}
                              </p>
                            )}

                            {app.notes && (
                              <p className="mt-2 rounded bg-cream-50 p-2 text-[11px] text-espresso-700">
                                {app.notes}
                              </p>
                            )}

                            {app.status_history?.length > 0 && (
                              <p className="mt-2 text-[10px] text-espresso-400">
                                Updates: {app.status_history.length}
                              </p>
                            )}

                            <div className="mt-2.5">
                              <label
                                htmlFor={`stage-${app.id}`}
                                className="mb-1 block text-[10px] font-medium text-espresso-500"
                              >
                                Move stage
                              </label>
                              <select
                                id={`stage-${app.id}`}
                                value={app.status}
                                onChange={(e) => handleStageChange(app.id, e.target.value)}
                                className="w-full rounded-md border border-cream-300 bg-cream-50/60 px-2 py-1 text-xs font-medium text-espresso-800 focus:border-espresso-600 focus:outline-none"
                              >
                                {PIPELINE_STAGES.map((opt) => (
                                  <option key={opt.key} value={opt.key}>
                                    {opt.label}
                                  </option>
                                ))}
                              </select>
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                  </Card>
                );
              })}
            </div>
          )}

          {/* Log Application Modal */}
          <Modal
            isOpen={isModalOpen}
            onClose={() => setIsModalOpen(false)}
            title="Log Job Application"
            subtitle="Persist a new job application directly in your Supabase PostgreSQL pipeline."
          >
            <form onSubmit={handleAddApplication} className="space-y-4">
              {formError && (
                <div
                  role="alert"
                  className="flex items-center gap-2 rounded-lg border border-terracotta-200 bg-terracotta-50 p-3 text-xs text-terracotta-800"
                >
                  <AlertCircle className="h-4 w-4 shrink-0" />
                  <span>{formError}</span>
                </div>
              )}

              <div>
                <label htmlFor="app-title" className="mb-1 block text-xs font-medium text-espresso-700">
                  Role Title *
                </label>
                <input
                  id="app-title"
                  type="text"
                  value={form.job_title}
                  onChange={(e) => setForm({ ...form, job_title: e.target.value })}
                  placeholder="e.g., Junior Software Engineer"
                  className="w-full rounded-lg border border-cream-300 px-3 py-2 text-sm focus:border-espresso-600 focus:outline-none"
                />
              </div>

              <div className="grid gap-3 sm:grid-cols-2">
                <div>
                  <label
                    htmlFor="app-company"
                    className="mb-1 block text-xs font-medium text-espresso-700"
                  >
                    Company *
                  </label>
                  <input
                    id="app-company"
                    type="text"
                    value={form.company_name}
                    onChange={(e) => setForm({ ...form, company_name: e.target.value })}
                    placeholder="e.g., Zerodha"
                    className="w-full rounded-lg border border-cream-300 px-3 py-2 text-sm focus:border-espresso-600 focus:outline-none"
                  />
                </div>

                <div>
                  <label
                    htmlFor="app-stage"
                    className="mb-1 block text-xs font-medium text-espresso-700"
                  >
                    Stage
                  </label>
                  <select
                    id="app-stage"
                    value={form.status}
                    onChange={(e) => setForm({ ...form, status: e.target.value })}
                    className="w-full rounded-lg border border-cream-300 px-3 py-2 text-sm focus:border-espresso-600 focus:outline-none"
                  >
                    {PIPELINE_STAGES.map((stage) => (
                      <option key={stage.key} value={stage.key}>
                        {stage.label}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div>
                <label htmlFor="app-source" className="mb-1 block text-xs font-medium text-espresso-700">
                  Platform / Source
                </label>
                <input
                  id="app-source"
                  type="text"
                  value={form.source_name}
                  onChange={(e) => setForm({ ...form, source_name: e.target.value })}
                  placeholder="e.g., Naukri, LinkedIn, Greenhouse"
                  className="w-full rounded-lg border border-cream-300 px-3 py-2 text-sm focus:border-espresso-600 focus:outline-none"
                />
              </div>

              <div>
                <label htmlFor="app-url" className="mb-1 block text-xs font-medium text-espresso-700">
                  Job URL (optional)
                </label>
                <input
                  id="app-url"
                  type="url"
                  value={form.job_url}
                  onChange={(e) => setForm({ ...form, job_url: e.target.value })}
                  placeholder="https://..."
                  className="w-full rounded-lg border border-cream-300 px-3 py-2 text-sm focus:border-espresso-600 focus:outline-none"
                />
              </div>

              <div>
                <label htmlFor="app-notes" className="mb-1 block text-xs font-medium text-espresso-700">
                  Notes (optional)
                </label>
                <textarea
                  id="app-notes"
                  rows={2}
                  value={form.notes}
                  onChange={(e) => setForm({ ...form, notes: e.target.value })}
                  placeholder="Recruiter contact, assessment deadline, or follow-up"
                  className="w-full rounded-lg border border-cream-300 px-3 py-2 text-sm focus:border-espresso-600 focus:outline-none"
                />
              </div>

              <div className="flex justify-end gap-2 border-t border-cream-200 pt-4">
                <button
                  type="button"
                  onClick={() => setIsModalOpen(false)}
                  className="rounded-lg border border-cream-300 bg-white px-4 py-2 text-sm font-medium text-espresso-800 hover:bg-cream-100"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={submitting}
                  className="rounded-lg bg-espresso-800 px-4 py-2 text-sm font-medium text-cream-50 hover:bg-espresso-700 disabled:opacity-60"
                >
                  {submitting ? 'Saving...' : 'Add to Pipeline'}
                </button>
              </div>
            </form>
          </Modal>
        </>
      )}
    </div>
  );
}
