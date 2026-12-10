import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  FileSearch,
  PlusCircle,
  Sparkles,
} from 'lucide-react';
import { apiClient } from '../services/apiClient';
import { useWorkspace } from '../context/useWorkspace';
import { AuthRequiredNotice } from '../components/ui/AuthRequiredNotice';
import { Card } from '../components/ui/Card';
import { EmptyState } from '../components/ui/EmptyState';
import { MatchMeter } from '../components/ui/MatchMeter';
import { PageHeader } from '../components/ui/PageHeader';
import { StatusBadge } from '../components/ui/StatusBadge';

export function AIMatchesPage() {
  const { isAuthenticated, authLoading, refreshCounts } = useWorkspace();
  const [matches, setMatches] = useState([]);
  const [resumes, setResumes] = useState([]);
  const [selectedResumeId, setSelectedResumeId] = useState('');
  const [useGemini, setUseGemini] = useState(true);
  const [eligibilityFilter, setEligibilityFilter] = useState('all');

  const [loading, setLoading] = useState(false);
  const [computing, setComputing] = useState(false);
  const [error, setError] = useState('');

  const loadData = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const [matchList, resumeList] = await Promise.all([
        apiClient.listMatches(),
        apiClient.listResumes(),
      ]);
      setMatches(Array.isArray(matchList) ? matchList : []);
      const safeResumes = Array.isArray(resumeList) ? resumeList : [];
      setResumes(safeResumes);
      const primary = safeResumes.find((r) => r.is_primary) || safeResumes[0];
      if (primary) {
        setSelectedResumeId((prev) => prev || primary.id);
      }
    } catch (err) {
      setError(err.message || 'Failed to load AI matches.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!isAuthenticated) return undefined;
    let active = true;
    Promise.resolve().then(() => {
      if (active) loadData();
    });
    return () => {
      active = false;
    };
  }, [isAuthenticated, loadData]);

  const handleComputeMatches = async () => {
    setError('');
    setComputing(true);
    try {
      const updated = await apiClient.computeMatches({
        resume_id: selectedResumeId || null,
        use_gemini: useGemini,
        max_jobs: 20,
      });
      setMatches(Array.isArray(updated) ? updated : []);
    } catch (err) {
      setError(err.message || 'Could not compute job matches.');
    } finally {
      setComputing(false);
    }
  };

  const handleToggleSave = async (job) => {
    try {
      if (job.is_saved) {
        await apiClient.removeSavedJob(job.id);
      } else {
        await apiClient.saveJob(job.id);
      }
      await Promise.all([loadData(), refreshCounts()]);
    } catch (err) {
      setError(err.message || 'Could not update saved status.');
    }
  };

  const handleTrack = async (job) => {
    try {
      await apiClient.createApplication({
        job_id: job.id,
        resume_id: selectedResumeId || null,
        job_title: job.title,
        company_name: job.company_name,
        source_name: job.source_name,
        job_url: job.apply_url,
        status: job.application_status || 'interested',
      });
      await Promise.all([loadData(), refreshCounts()]);
    } catch (err) {
      setError(err.message || 'Could not add job to tracker.');
    }
  };

  const filteredMatches = useMemo(() => {
    if (eligibilityFilter === 'all') return matches;
    return matches.filter((m) => m.eligibility === eligibilityFilter);
  }, [matches, eligibilityFilter]);

  const eligibilityTone = (label) => {
    if (label === 'Strong Fit') return 'success';
    if (label === 'Partial Fit') return 'warning';
    return 'muted';
  };

  return (
    <div>
      <PageHeader
        eyebrow="Gemini Compatibility Engine"
        title="AI Job Matches"
        description="Match your uploaded resume and preferences against normalized jobs with transparent scores, skill gaps, and Gemini explanations."
        action={
          isAuthenticated && (
            <div className="flex flex-wrap gap-2">
              <Link
                to="/resume-analyzer"
                className="inline-flex items-center gap-1.5 rounded-lg border border-cream-300 bg-white px-3.5 py-2 text-sm font-medium text-espresso-800 hover:bg-cream-100"
              >
                <FileSearch className="h-4 w-4" />
                Manage Resume
              </Link>
              <button
                type="button"
                disabled={computing}
                onClick={handleComputeMatches}
                className="inline-flex items-center gap-1.5 rounded-lg bg-espresso-800 px-4 py-2 text-sm font-medium text-cream-50 hover:bg-espresso-700 disabled:opacity-60"
              >
                <Sparkles className="h-4 w-4" />
                {computing ? 'Matching...' : 'Run AI Job Matching'}
              </button>
            </div>
          )
        }
      />

      {!authLoading && !isAuthenticated ? (
        <AuthRequiredNotice featureName="AI Job Matches" />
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

          {/* Controls Bar */}
          <Card className="mb-6 p-5">
            <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
              <div className="flex flex-wrap items-center gap-3">
                <div>
                  <label
                    htmlFor="match-resume-select"
                    className="mb-1 block text-[11px] font-medium text-espresso-600"
                  >
                    Match Resume Profile
                  </label>
                  <select
                    id="match-resume-select"
                    value={selectedResumeId}
                    onChange={(e) => setSelectedResumeId(e.target.value)}
                    className="rounded-lg border border-cream-300 bg-white px-3 py-1.5 text-xs font-medium text-espresso-900 focus:border-espresso-600 focus:outline-none"
                  >
                    {resumes.length === 0 ? (
                      <option value="">Preferences Only (No Resume)</option>
                    ) : (
                      resumes.map((r) => (
                        <option key={r.id} value={r.id}>
                          {r.title} {r.is_primary ? '(Primary)' : ''}
                        </option>
                      ))
                    )}
                  </select>
                </div>

                <label className="mt-4 flex items-center gap-2 text-xs text-espresso-700">
                  <input
                    type="checkbox"
                    checked={useGemini}
                    onChange={(e) => setUseGemini(e.target.checked)}
                    className="h-4 w-4 rounded border-cream-300 accent-espresso-800"
                  />
                  <span>Use Google Gemini semantic explanation</span>
                </label>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                {['all', 'Strong Fit', 'Partial Fit', 'Needs Review'].map((tier) => (
                  <button
                    key={tier}
                    type="button"
                    onClick={() => setEligibilityFilter(tier)}
                    className={`rounded-lg border px-3 py-1.5 text-xs font-medium transition-colors ${
                      eligibilityFilter === tier
                        ? 'border-espresso-800 bg-espresso-800 text-cream-50'
                        : 'border-cream-300 bg-white text-espresso-700 hover:bg-cream-100'
                    }`}
                  >
                    {tier === 'all' ? 'All Tiers' : tier}
                  </button>
                ))}
              </div>
            </div>
          </Card>

          {loading ? (
            <p className="text-sm text-espresso-600">Loading job matches...</p>
          ) : filteredMatches.length === 0 ? (
            <EmptyState
              icon={Sparkles}
              title={
                matches.length === 0
                  ? 'No job matches computed yet'
                  : `No matches in "${eligibilityFilter}"`
              }
              description={
                matches.length === 0
                  ? 'Upload a resume or add skills in Profile & Settings, import or sync jobs in Find Jobs, then click "Run AI Job Matching".'
                  : 'Select another eligibility tier above to inspect remaining matches.'
              }
              action={
                <Link
                  to="/jobs"
                  className="inline-flex items-center gap-1.5 rounded-lg bg-espresso-800 px-4 py-2 text-sm font-medium text-cream-50 hover:bg-espresso-700"
                >
                  <PlusCircle className="h-4 w-4" />
                  Go to Find Jobs
                </Link>
              }
            />
          ) : (
            <div className="space-y-4">
              {filteredMatches.map((match) => {
                const job = match.job;
                return (
                  <Card key={match.id} hover className="p-6">
                    <div className="flex flex-col gap-5 lg:flex-row lg:items-start lg:justify-between">
                      <div className="min-w-0 flex-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <StatusBadge tone={eligibilityTone(match.eligibility)}>
                            {match.eligibility}
                          </StatusBadge>
                          <StatusBadge tone="neutral">{job.source_name}</StatusBadge>
                          {match.ai_model_used && (
                            <StatusBadge tone="muted">{match.ai_model_used}</StatusBadge>
                          )}
                          {job.location && (
                            <span className="text-xs text-espresso-500">{job.location}</span>
                          )}
                        </div>

                        <h3 className="mt-2.5 text-lg font-semibold text-espresso-900">
                          {job.title}
                        </h3>
                        <p className="text-sm text-espresso-600">{job.company_name}</p>

                        {match.explanation && (
                          <p className="mt-3 rounded-lg border border-cream-200 bg-cream-50/70 p-3 text-xs leading-relaxed text-espresso-800">
                            {match.explanation}
                          </p>
                        )}

                        <div className="mt-4 grid gap-4 sm:grid-cols-2">
                          <div className="rounded-lg border border-sage-200 bg-sage-50/70 p-3.5">
                            <p className="flex items-center gap-1.5 text-xs font-semibold text-sage-800">
                              <CheckCircle2 className="h-3.5 w-3.5" />
                              Matched Skills ({match.matched_skills.length})
                            </p>
                            {match.matched_skills.length > 0 ? (
                              <div className="mt-2 flex flex-wrap gap-1.5">
                                {match.matched_skills.map((skill) => (
                                  <span
                                    key={skill}
                                    className="rounded-md border border-sage-200 bg-white px-2 py-0.5 text-xs font-medium text-sage-800"
                                  >
                                    {skill}
                                  </span>
                                ))}
                              </div>
                            ) : (
                              <p className="mt-1.5 text-xs text-espresso-600">
                                No direct skill overlaps detected.
                              </p>
                            )}
                          </div>

                          <div className="rounded-lg border border-amber-200 bg-amber-50/60 p-3.5">
                            <p className="flex items-center gap-1.5 text-xs font-semibold text-amber-900">
                              <AlertTriangle className="h-3.5 w-3.5" />
                              Missing Skills ({match.missing_skills.length})
                            </p>
                            {match.missing_skills.length > 0 ? (
                              <div className="mt-2 flex flex-wrap gap-1.5">
                                {match.missing_skills.map((skill) => (
                                  <span
                                    key={skill}
                                    className="rounded-md border border-amber-200 bg-white px-2 py-0.5 text-xs font-medium text-amber-900"
                                  >
                                    {skill}
                                  </span>
                                ))}
                              </div>
                            ) : (
                              <p className="mt-1.5 text-xs text-espresso-600">
                                All listed requirements covered.
                              </p>
                            )}
                          </div>
                        </div>
                      </div>

                      <div className="w-full shrink-0 space-y-3 rounded-xl border border-cream-200 bg-cream-50/70 p-4 lg:w-64">
                        <MatchMeter score={match.overall_score} label="Overall Match" />
                        {match.skill_match_score !== null && (
                          <MatchMeter score={match.skill_match_score} label="Skill Compatibility" />
                        )}
                        {match.preference_match_score !== null && (
                          <MatchMeter
                            score={match.preference_match_score}
                            label="Preference Alignment"
                          />
                        )}

                        <div className="flex gap-2 pt-2">
                          <button
                            type="button"
                            onClick={() => handleToggleSave(job)}
                            className="flex-1 rounded-lg border border-cream-300 bg-white py-1.5 text-xs font-medium text-espresso-800 hover:bg-cream-100"
                          >
                            {job.is_saved ? 'Saved' : 'Save Job'}
                          </button>
                          <button
                            type="button"
                            onClick={() => handleTrack(job)}
                            className="flex-1 rounded-lg bg-espresso-800 py-1.5 text-xs font-medium text-cream-50 hover:bg-espresso-700"
                          >
                            {job.application_status ? 'Tracked' : 'Track'}
                          </button>
                        </div>
                      </div>
                    </div>
                  </Card>
                );
              })}
            </div>
          )}
        </>
      )}
    </div>
  );
}
