import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  ArrowRight,
  Bookmark,
  Briefcase,
  ClipboardCheck,
  Clock,
  FileSearch,
  Server,
  Sparkles,
} from 'lucide-react';
import { apiClient } from '../services/apiClient';
import { useWorkspace } from '../context/useWorkspace';
import { AuthRequiredNotice } from '../components/ui/AuthRequiredNotice';
import { Card } from '../components/ui/Card';
import { MatchMeter } from '../components/ui/MatchMeter';
import { PageHeader } from '../components/ui/PageHeader';
import { StatusBadge } from '../components/ui/StatusBadge';

export function DashboardPage() {
  const { isAuthenticated, authLoading, profileSummary } = useWorkspace();
  const [health, setHealth] = useState(null);
  const [healthLoading, setHealthLoading] = useState(true);
  const [healthError, setHealthError] = useState('');

  const [dataLoading, setDataLoading] = useState(false);
  const [dataError, setDataError] = useState('');
  const [summary, setSummary] = useState({
    jobsTotal: 0,
    matches: [],
    saved: [],
    applications: [],
    resumes: [],
    preferences: null,
  });

  useEffect(() => {
    let active = true;
    apiClient
      .getHealth()
      .then((data) => {
        if (active) {
          setHealth(data);
          setHealthError('');
        }
      })
      .catch((err) => {
        if (active) setHealthError(err.message);
      })
      .finally(() => {
        if (active) setHealthLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (!isAuthenticated) return undefined;
    let active = true;
    (async () => {
      setDataLoading(true);
      setDataError('');
      try {
        const [jobsPage, matches, saved, applications, resumes, preferences] = await Promise.all([
          apiClient.listJobs({ page: 1, page_size: 20 }),
          apiClient.listMatches(),
          apiClient.listSavedJobs(),
          apiClient.listApplications(),
          apiClient.listResumes(),
          apiClient.getPreferences(),
        ]);
        if (!active) return;
        setSummary({
          jobsTotal: jobsPage?.pagination?.total_items || 0,
          matches: Array.isArray(matches) ? matches : [],
          saved: Array.isArray(saved) ? saved : [],
          applications: Array.isArray(applications) ? applications : [],
          resumes: Array.isArray(resumes) ? resumes : [],
          preferences,
        });
      } catch (err) {
        if (active) setDataError(err.message || 'Failed to load workspace summary.');
      } finally {
        if (active) setDataLoading(false);
      }
    })();
    return () => {
      active = false;
    };
  }, [isAuthenticated]);

  const strongMatches = summary.matches.filter((m) => m.overall_score >= 45);
  const avgScore =
    summary.matches.length > 0
      ? Math.round(
          summary.matches.reduce((acc, m) => acc + Number(m.overall_score || 0), 0) /
            summary.matches.length
        )
      : 0;

  const primaryResume =
    summary.resumes.find((r) => r.is_primary) || summary.resumes[0] || null;
  const activeSkillsCount = new Set([
    ...(summary.preferences?.skills || []),
    ...(primaryResume?.extracted_skills || []),
  ]).size;

  const kpis = [
    {
      label: 'Total Matching Jobs',
      value: strongMatches.length,
      detail: `${summary.matches.length} total scored roles`,
      icon: Sparkles,
      to: '/matches',
    },
    {
      label: 'Job Opportunities',
      value: summary.jobsTotal,
      detail: 'Imported & ATS synced',
      icon: Briefcase,
      to: '/jobs',
    },
    {
      label: 'Saved Jobs',
      value: summary.saved.length,
      detail: 'Shortlisted opportunities',
      icon: Bookmark,
      to: '/saved',
    },
    {
      label: 'Applications Tracked',
      value: summary.applications.length,
      detail: 'Across all pipeline stages',
      icon: ClipboardCheck,
      to: '/tracker',
    },
  ];

  const recentApps = summary.applications.slice(0, 5);

  return (
    <div>
      <PageHeader
        eyebrow="Workspace Overview"
        title={
          profileSummary?.full_name
            ? `Welcome back, ${profileSummary.full_name.split(' ')[0]}`
            : 'Dashboard'
        }
        description="Monitor live resume readiness, job matches, tracked applications, and service health."
        action={
          <div className="flex flex-wrap gap-2">
            <Link
              to="/resume-analyzer"
              className="inline-flex items-center gap-1.5 rounded-lg border border-cream-300 bg-white px-3.5 py-2 text-sm font-medium text-espresso-800 transition-colors hover:bg-cream-100"
            >
              <FileSearch className="h-4 w-4" />
              Resume Analyzer
            </Link>
            <Link
              to="/jobs"
              className="inline-flex items-center gap-1.5 rounded-lg bg-espresso-800 px-4 py-2 text-sm font-medium text-cream-50 transition-colors hover:bg-espresso-700"
            >
              Find Jobs
              <ArrowRight className="h-4 w-4" />
            </Link>
          </div>
        }
      />

      {authLoading ? (
        <Card className="p-8 text-center text-sm text-espresso-600">
          Verifying your session...
        </Card>
      ) : !isAuthenticated ? (
        <AuthRequiredNotice featureName="your live job dashboard" />
      ) : (
        <>
          {dataError && (
            <div
              role="alert"
              className="mb-6 rounded-xl border border-terracotta-200 bg-terracotta-50 p-4 text-xs text-terracotta-800"
            >
              {dataError}
            </div>
          )}

          {/* KPI Grid */}
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {kpis.map(({ label, value, detail, icon: Icon, to }) => (
              <Link key={label} to={to} className="block group">
                <Card hover className="h-full p-5">
                  <div className="flex items-center justify-between text-espresso-600">
                    <span className="text-xs font-medium uppercase tracking-wide">{label}</span>
                    <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-cream-100 text-espresso-700 transition-colors group-hover:bg-espresso-800 group-hover:text-cream-50">
                      <Icon className="h-4 w-4" />
                    </span>
                  </div>
                  <p className="mt-3 text-3xl font-semibold tabular-nums text-espresso-900">
                    {dataLoading ? '—' : value}
                  </p>
                  <p className="mt-1 text-xs text-espresso-500">{detail}</p>
                </Card>
              </Link>
            ))}
          </div>

          {/* Match Overview + Recent Activity */}
          <div className="mt-8 grid gap-6 lg:grid-cols-12">
            <Card className="p-6 lg:col-span-7">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-cream-200 pb-4">
                <div>
                  <h2 className="text-base font-semibold text-espresso-900">Job Match Overview</h2>
                  <p className="text-xs text-espresso-600">
                    Computed from your PostgreSQL resume profile and saved preferences
                  </p>
                </div>
                <Link
                  to="/matches"
                  className="text-xs font-medium text-espresso-700 hover:text-espresso-900 hover:underline"
                >
                  View AI Matches →
                </Link>
              </div>

              <div className="mt-5 grid gap-4 sm:grid-cols-2">
                <div className="rounded-lg border border-cream-200 bg-cream-50/70 p-4">
                  <MatchMeter score={avgScore} label="Average Compatibility" />
                  <p className="mt-2 text-xs text-espresso-600">
                    {summary.matches.length > 0
                      ? `Averaged across ${summary.matches.length} matched roles.`
                      : 'Compute matches in AI Job Matches to rank opportunities.'}
                  </p>
                </div>

                <div className="rounded-lg border border-cream-200 bg-cream-50/70 p-4">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-medium text-espresso-600">Candidate Readiness</span>
                    <span className="font-semibold tabular-nums text-espresso-900">
                      {activeSkillsCount} skills
                    </span>
                  </div>
                  <p className="mt-2 text-xs leading-relaxed text-espresso-600">
                    {primaryResume
                      ? `Primary resume: "${primaryResume.title}" (${primaryResume.parse_status}).`
                      : 'No resume uploaded yet. Upload one in Resume Analyzer.'}
                  </p>
                  <Link
                    to="/settings"
                    className="mt-2 inline-block text-xs font-medium text-espresso-800 underline"
                  >
                    Update skills &amp; preferences
                  </Link>
                </div>
              </div>

              {summary.matches.length > 0 && (
                <div className="mt-5 space-y-2.5">
                  <p className="text-xs font-semibold uppercase tracking-wide text-espresso-600">
                    Top Ranked Matches
                  </p>
                  {summary.matches.slice(0, 3).map((match) => (
                    <div
                      key={match.id}
                      className="flex items-center justify-between gap-3 rounded-lg border border-cream-200 px-3.5 py-2.5"
                    >
                      <div className="min-w-0">
                        <p className="truncate text-sm font-medium text-espresso-900">
                          {match.job?.title}
                        </p>
                        <p className="truncate text-xs text-espresso-500">
                          {match.job?.company_name} · {match.job?.source_name}
                        </p>
                      </div>
                      <MatchMeter score={match.overall_score} compact />
                    </div>
                  ))}
                </div>
              )}
            </Card>

            <Card className="p-6 lg:col-span-5">
              <div className="flex items-center justify-between border-b border-cream-200 pb-4">
                <div className="flex items-center gap-2">
                  <Clock className="h-4 w-4 text-espresso-600" />
                  <h2 className="text-base font-semibold text-espresso-900">Recent Applications</h2>
                </div>
                <Link to="/tracker" className="text-xs font-medium text-espresso-700 hover:underline">
                  Open Tracker
                </Link>
              </div>

              {recentApps.length === 0 ? (
                <div className="py-10 text-center">
                  <p className="text-sm font-medium text-espresso-800">No tracked applications yet</p>
                  <p className="mt-1 text-xs text-espresso-500">
                    Track roles from Find Jobs or log an application directly in the Tracker.
                  </p>
                </div>
              ) : (
                <ul className="mt-4 space-y-3">
                  {recentApps.map((app) => (
                    <li
                      key={app.id}
                      className="flex items-start justify-between gap-3 border-b border-cream-100 pb-2.5 last:border-b-0 last:pb-0"
                    >
                      <div className="min-w-0">
                        <p className="truncate text-xs font-semibold text-espresso-900">
                          {app.job_title}
                        </p>
                        <p className="truncate text-[11px] text-espresso-500">{app.company_name}</p>
                      </div>
                      <StatusBadge tone="neutral" className="capitalize shrink-0">
                        {app.status}
                      </StatusBadge>
                    </li>
                  ))}
                </ul>
              )}
            </Card>
          </div>
        </>
      )}

      {/* Backend Service Status */}
      <Card className="mt-6 p-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <Server className="h-5 w-5 text-espresso-700" />
            <div>
              <h2 className="text-sm font-semibold text-espresso-900">
                API &amp; Integration Health
              </h2>
              <p className="text-xs text-espresso-500">
                Live readiness across FastAPI, Supabase PostgreSQL, Storage, Auth, and Gemini AI
              </p>
            </div>
          </div>

          {healthLoading ? (
            <StatusBadge tone="muted">Checking API...</StatusBadge>
          ) : health ? (
            <StatusBadge tone="success">
              <Activity className="h-3 w-3" />
              API Online ({health.version})
            </StatusBadge>
          ) : (
            <StatusBadge tone="warning">Backend Offline</StatusBadge>
          )}
        </div>

        {health ? (
          <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {Object.entries(health.dependencies || {}).map(([name, info]) => (
              <div key={name} className="rounded-lg border border-cream-200 bg-cream-50/70 p-3.5">
                <p className="text-[11px] font-semibold uppercase tracking-wide text-espresso-600">
                  {name.replace('_', ' ')}
                </p>
                <p className="mt-1 text-sm font-medium text-espresso-900">
                  {info.configured ? 'Configured' : 'Not configured'}
                </p>
                <p className="mt-0.5 text-xs text-espresso-500">Status: {info.status}</p>
              </div>
            ))}
          </div>
        ) : (
          !healthLoading &&
          healthError && (
            <p className="mt-3 text-xs text-espresso-600">
              Could not reach FastAPI backend ({healthError}). Start Uvicorn on port 8000 to sync
              live workspace data.
            </p>
          )
        )}
      </Card>
    </div>
  );
}
