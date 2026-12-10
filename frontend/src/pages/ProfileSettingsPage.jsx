import { useEffect, useState } from 'react';
import { AlertCircle, Bell, CheckCircle2, User } from 'lucide-react';
import { apiClient } from '../services/apiClient';
import { useWorkspace } from '../context/useWorkspace';
import { AuthRequiredNotice } from '../components/ui/AuthRequiredNotice';
import { Card } from '../components/ui/Card';
import { PageHeader } from '../components/ui/PageHeader';
import { StatusBadge } from '../components/ui/StatusBadge';
import { TagInput } from '../components/ui/TagInput';

const EMPTY_PROFILE = {
  full_name: '',
  email: '',
  headline: '',
  phone: '',
  current_location: '',
  years_of_experience: '',
};

const EMPTY_PREFS = {
  preferred_roles: [],
  preferred_locations: [],
  work_modes: [],
  experience_levels: [],
  employment_types: [],
  skills: [],
  preferred_industries: [],
  salary_min: '',
  salary_max: '',
  salary_currency: 'INR',
};

const EMPTY_NOTIFS = {
  email_digest_enabled: true,
  digest_frequency: 'daily',
  min_match_score_alert: 75,
  follow_up_reminders_enabled: true,
};

export function ProfileSettingsPage() {
  const { isAuthenticated, authLoading, refreshCounts } = useWorkspace();

  const [profile, setProfile] = useState(EMPTY_PROFILE);
  const [prefs, setPrefs] = useState(EMPTY_PREFS);
  const [notifications, setNotifications] = useState(EMPTY_NOTIFS);

  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [digestPreview, setDigestPreview] = useState(null);
  const [loadingDigest, setLoadingDigest] = useState(false);
  const [error, setError] = useState('');
  const [savedBanner, setSavedBanner] = useState(false);

  useEffect(() => {
    if (!isAuthenticated) return undefined;
    let active = true;
    (async () => {
      setLoading(true);
      setError('');
      try {
        const [profData, prefData, notifData] = await Promise.all([
          apiClient.getProfile(),
          apiClient.getPreferences(),
          apiClient.getNotificationPreferences(),
        ]);
        if (!active) return;
        setProfile({
          full_name: profData.full_name || '',
          email: profData.email || '',
          headline: profData.headline || '',
          phone: profData.phone || '',
          current_location: profData.current_location || '',
          years_of_experience:
            profData.years_of_experience !== null && profData.years_of_experience !== undefined
              ? String(profData.years_of_experience)
              : '',
        });
        setPrefs({
          preferred_roles: prefData.preferred_roles || [],
          preferred_locations: prefData.preferred_locations || [],
          work_modes: prefData.work_modes || [],
          experience_levels: prefData.experience_levels || [],
          employment_types: prefData.employment_types || [],
          skills: prefData.skills || [],
          preferred_industries: prefData.preferred_industries || [],
          salary_min:
            prefData.salary_min !== null && prefData.salary_min !== undefined
              ? String(prefData.salary_min)
              : '',
          salary_max:
            prefData.salary_max !== null && prefData.salary_max !== undefined
              ? String(prefData.salary_max)
              : '',
          salary_currency: prefData.salary_currency || 'INR',
        });
        setNotifications({
          email_digest_enabled: Boolean(notifData.email_digest_enabled),
          digest_frequency: notifData.digest_frequency || 'daily',
          min_match_score_alert: notifData.min_match_score_alert ?? 75,
          follow_up_reminders_enabled: Boolean(notifData.follow_up_reminders_enabled),
        });
      } catch (err) {
        if (active) setError(err.message || 'Failed to load profile settings.');
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => {
      active = false;
    };
  }, [isAuthenticated]);

  const toggleChoice = (field, value) => {
    setPrefs((prev) => {
      const current = prev[field] || [];
      const next = current.includes(value)
        ? current.filter((item) => item !== value)
        : [...current, value];
      return { ...prev, [field]: next };
    });
  };

  const handleSave = async (event) => {
    event.preventDefault();
    setError('');
    setSavedBanner(false);

    const minVal = prefs.salary_min === '' ? null : Number(prefs.salary_min);
    const maxVal = prefs.salary_max === '' ? null : Number(prefs.salary_max);
    if (minVal !== null && maxVal !== null && maxVal < minVal) {
      setError('Maximum salary expectation must be greater than or equal to minimum salary.');
      return;
    }

    setSaving(true);
    try {
      await Promise.all([
        apiClient.updateProfile({
          full_name: profile.full_name.trim() || null,
          headline: profile.headline.trim() || null,
          phone: profile.phone.trim() || null,
          current_location: profile.current_location.trim() || null,
          years_of_experience:
            profile.years_of_experience === '' ? null : Number(profile.years_of_experience),
          onboarding_completed: true,
        }),
        apiClient.updatePreferences({
          preferred_roles: prefs.preferred_roles,
          preferred_locations: prefs.preferred_locations,
          work_modes: prefs.work_modes,
          experience_levels: prefs.experience_levels,
          employment_types: prefs.employment_types,
          skills: prefs.skills,
          preferred_industries: prefs.preferred_industries,
          salary_min: minVal,
          salary_max: maxVal,
          salary_currency: prefs.salary_currency,
        }),
        apiClient.updateNotificationPreferences(notifications),
      ]);
      await refreshCounts();
      setSavedBanner(true);
    } catch (err) {
      setError(err.message || 'Failed to save settings.');
    } finally {
      setSaving(false);
    }
  };

  const handlePreviewDigest = async () => {
    setError('');
    setLoadingDigest(true);
    try {
      const data = await apiClient.previewDigest();
      setDigestPreview(data);
    } catch (err) {
      setError(err.message || 'Could not generate digest preview.');
    } finally {
      setLoadingDigest(false);
    }
  };

  return (
    <div>
      <PageHeader
        eyebrow="Account & Preferences"
        title="Profile & Settings"
        description="Configure your candidate profile, preferred job roles, locations, skills, salary expectations, and notification cadence."
        action={<StatusBadge tone="neutral">PostgreSQL RLS Isolated</StatusBadge>}
      />

      {!authLoading && !isAuthenticated ? (
        <AuthRequiredNotice featureName="Profile & Settings" />
      ) : (
        <>
          {error && (
            <div
              role="alert"
              className="mb-6 flex items-center gap-2 rounded-xl border border-terracotta-200 bg-terracotta-50 p-4 text-xs text-terracotta-800"
            >
              <AlertCircle className="h-4 w-4 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          {savedBanner && (
            <div
              role="status"
              className="mb-6 flex items-center gap-2 rounded-xl border border-sage-200 bg-sage-50 p-4 text-xs text-sage-800"
            >
              <CheckCircle2 className="h-4 w-4 shrink-0" />
              <span>Profile, preferences, and notification settings saved to PostgreSQL.</span>
            </div>
          )}

          {loading ? (
            <Card className="p-8 text-center text-sm text-espresso-600">
              Loading your profile and preferences...
            </Card>
          ) : (
            <form onSubmit={handleSave} className="space-y-6">
              <Card className="p-6">
                <div className="flex items-center gap-2 border-b border-cream-200 pb-4">
                  <User className="h-4 w-4 text-espresso-700" />
                  <h2 className="text-base font-semibold text-espresso-900">Candidate Profile</h2>
                </div>

                <div className="mt-5 grid gap-4 sm:grid-cols-2">
                  <div>
                    <label
                      htmlFor="prof-name"
                      className="mb-1.5 block text-xs font-medium text-espresso-700"
                    >
                      Full Name
                    </label>
                    <input
                      id="prof-name"
                      type="text"
                      value={profile.full_name}
                      onChange={(e) => setProfile({ ...profile, full_name: e.target.value })}
                      placeholder="e.g., Priya Nair"
                      className="w-full rounded-lg border border-cream-300 bg-cream-50/40 px-3 py-2 text-sm focus:border-espresso-600 focus:bg-white focus:outline-none"
                    />
                  </div>

                  <div>
                    <label
                      htmlFor="prof-email"
                      className="mb-1.5 block text-xs font-medium text-espresso-700"
                    >
                      Account Email
                    </label>
                    <input
                      id="prof-email"
                      type="email"
                      value={profile.email}
                      disabled
                      className="w-full rounded-lg border border-cream-200 bg-cream-100/70 px-3 py-2 text-sm text-espresso-600 cursor-not-allowed"
                    />
                  </div>

                  <div>
                    <label
                      htmlFor="prof-headline"
                      className="mb-1.5 block text-xs font-medium text-espresso-700"
                    >
                      Professional Headline
                    </label>
                    <input
                      id="prof-headline"
                      type="text"
                      value={profile.headline}
                      onChange={(e) => setProfile({ ...profile, headline: e.target.value })}
                      placeholder="e.g., Full-Stack Developer (Python & React)"
                      className="w-full rounded-lg border border-cream-300 bg-cream-50/40 px-3 py-2 text-sm focus:border-espresso-600 focus:bg-white focus:outline-none"
                    />
                  </div>

                  <div className="grid grid-cols-2 gap-3">
                    <div>
                      <label
                        htmlFor="prof-loc"
                        className="mb-1.5 block text-xs font-medium text-espresso-700"
                      >
                        Current Location
                      </label>
                      <input
                        id="prof-loc"
                        type="text"
                        value={profile.current_location}
                        onChange={(e) =>
                          setProfile({ ...profile, current_location: e.target.value })
                        }
                        placeholder="Bengaluru"
                        className="w-full rounded-lg border border-cream-300 bg-cream-50/40 px-3 py-2 text-sm focus:border-espresso-600 focus:bg-white focus:outline-none"
                      />
                    </div>

                    <div>
                      <label
                        htmlFor="prof-yoe"
                        className="mb-1.5 block text-xs font-medium text-espresso-700"
                      >
                        Years of Experience
                      </label>
                      <input
                        id="prof-yoe"
                        type="number"
                        min={0}
                        max={60}
                        value={profile.years_of_experience}
                        onChange={(e) =>
                          setProfile({ ...profile, years_of_experience: e.target.value })
                        }
                        placeholder="0"
                        className="w-full rounded-lg border border-cream-300 bg-cream-50/40 px-3 py-2 text-sm focus:border-espresso-600 focus:bg-white focus:outline-none"
                      />
                    </div>
                  </div>
                </div>
              </Card>

              <Card className="p-6">
                <div className="border-b border-cream-200 pb-4">
                  <h2 className="text-base font-semibold text-espresso-900">
                    Job Search Preferences
                  </h2>
                  <p className="mt-0.5 text-xs text-espresso-600">
                    Press Enter or click Add to build personalized role, location, skill, and
                    industry tags.
                  </p>
                </div>

                <div className="mt-5 grid gap-5 sm:grid-cols-2">
                  <TagInput
                    id="pref-roles"
                    label="Preferred Job Roles"
                    values={prefs.preferred_roles}
                    onChange={(preferred_roles) => setPrefs({ ...prefs, preferred_roles })}
                    placeholder="e.g., Backend Engineer, Frontend Developer"
                  />

                  <TagInput
                    id="pref-locations"
                    label="Preferred Locations"
                    values={prefs.preferred_locations}
                    onChange={(preferred_locations) =>
                      setPrefs({ ...prefs, preferred_locations })
                    }
                    placeholder="e.g., Bengaluru, Pune, Remote"
                  />

                  <TagInput
                    id="pref-skills"
                    label="Skills"
                    values={prefs.skills}
                    onChange={(skills) => setPrefs({ ...prefs, skills })}
                    placeholder="e.g., Python, FastAPI, React, PostgreSQL"
                  />

                  <TagInput
                    id="pref-industries"
                    label="Preferred Industries"
                    values={prefs.preferred_industries}
                    onChange={(preferred_industries) =>
                      setPrefs({ ...prefs, preferred_industries })
                    }
                    placeholder="e.g., SaaS, FinTech, Developer Tools"
                  />
                </div>

                <div className="mt-6 grid gap-5 border-t border-cream-200 pt-5 sm:grid-cols-3">
                  <div>
                    <p className="mb-2 text-xs font-medium text-espresso-700">Work Mode</p>
                    <div className="flex flex-wrap gap-2">
                      {['remote', 'hybrid', 'onsite'].map((mode) => {
                        const active = prefs.work_modes.includes(mode);
                        return (
                          <button
                            key={mode}
                            type="button"
                            aria-pressed={active}
                            onClick={() => toggleChoice('work_modes', mode)}
                            className={`rounded-lg border px-3 py-1.5 text-xs font-medium capitalize transition-colors ${
                              active
                                ? 'border-espresso-800 bg-espresso-800 text-cream-50'
                                : 'border-cream-300 bg-cream-50 text-espresso-700 hover:bg-cream-100'
                            }`}
                          >
                            {mode}
                          </button>
                        );
                      })}
                    </div>
                  </div>

                  <div>
                    <p className="mb-2 text-xs font-medium text-espresso-700">Experience Track</p>
                    <div className="flex flex-wrap gap-2">
                      {['fresher', 'internship', 'experienced'].map((level) => {
                        const active = prefs.experience_levels.includes(level);
                        return (
                          <button
                            key={level}
                            type="button"
                            aria-pressed={active}
                            onClick={() => toggleChoice('experience_levels', level)}
                            className={`rounded-lg border px-3 py-1.5 text-xs font-medium capitalize transition-colors ${
                              active
                                ? 'border-espresso-800 bg-espresso-800 text-cream-50'
                                : 'border-cream-300 bg-cream-50 text-espresso-700 hover:bg-cream-100'
                            }`}
                          >
                            {level}
                          </button>
                        );
                      })}
                    </div>
                  </div>

                  <div>
                    <p className="mb-2 text-xs font-medium text-espresso-700">Employment Type</p>
                    <div className="flex flex-wrap gap-2">
                      {[
                        { key: 'full_time', label: 'Full-time' },
                        { key: 'internship', label: 'Internship' },
                      ].map(({ key, label }) => {
                        const active = prefs.employment_types.includes(key);
                        return (
                          <button
                            key={key}
                            type="button"
                            aria-pressed={active}
                            onClick={() => toggleChoice('employment_types', key)}
                            className={`rounded-lg border px-3 py-1.5 text-xs font-medium transition-colors ${
                              active
                                ? 'border-espresso-800 bg-espresso-800 text-cream-50'
                                : 'border-cream-300 bg-cream-50 text-espresso-700 hover:bg-cream-100'
                            }`}
                          >
                            {label}
                          </button>
                        );
                      })}
                    </div>
                  </div>
                </div>

                <div className="mt-6 grid gap-4 border-t border-cream-200 pt-5 sm:grid-cols-3">
                  <div>
                    <label
                      htmlFor="sal-currency"
                      className="mb-1.5 block text-xs font-medium text-espresso-700"
                    >
                      Salary Currency
                    </label>
                    <select
                      id="sal-currency"
                      value={prefs.salary_currency}
                      onChange={(e) => setPrefs({ ...prefs, salary_currency: e.target.value })}
                      className="w-full rounded-lg border border-cream-300 bg-cream-50/40 px-3 py-2 text-sm focus:border-espresso-600 focus:bg-white focus:outline-none"
                    >
                      <option value="INR">INR</option>
                      <option value="USD">USD</option>
                      <option value="EUR">EUR</option>
                    </select>
                  </div>

                  <div>
                    <label
                      htmlFor="sal-min"
                      className="mb-1.5 block text-xs font-medium text-espresso-700"
                    >
                      Minimum Expected Salary
                    </label>
                    <input
                      id="sal-min"
                      type="number"
                      min={0}
                      value={prefs.salary_min}
                      onChange={(e) => setPrefs({ ...prefs, salary_min: e.target.value })}
                      placeholder="e.g., 800000"
                      className="w-full rounded-lg border border-cream-300 bg-cream-50/40 px-3 py-2 text-sm focus:border-espresso-600 focus:bg-white focus:outline-none"
                    />
                  </div>

                  <div>
                    <label
                      htmlFor="sal-max"
                      className="mb-1.5 block text-xs font-medium text-espresso-700"
                    >
                      Maximum Expected Salary
                    </label>
                    <input
                      id="sal-max"
                      type="number"
                      min={0}
                      value={prefs.salary_max}
                      onChange={(e) => setPrefs({ ...prefs, salary_max: e.target.value })}
                      placeholder="e.g., 1600000"
                      className="w-full rounded-lg border border-cream-300 bg-cream-50/40 px-3 py-2 text-sm focus:border-espresso-600 focus:bg-white focus:outline-none"
                    />
                  </div>
                </div>
              </Card>

              <Card className="p-6">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-cream-200 pb-4">
                  <div className="flex items-center gap-2">
                    <Bell className="h-4 w-4 text-espresso-700" />
                    <h2 className="text-base font-semibold text-espresso-900">
                      Notification Preferences
                    </h2>
                  </div>
                  <button
                    type="button"
                    disabled={loadingDigest}
                    onClick={handlePreviewDigest}
                    className="rounded-lg border border-cream-300 bg-white px-3 py-1.5 text-xs font-medium text-espresso-800 hover:bg-cream-100 disabled:opacity-60"
                  >
                    {loadingDigest ? 'Loading...' : 'Preview Digest'}
                  </button>
                </div>

                <div className="mt-5 grid gap-5 sm:grid-cols-3">
                  <label className="flex items-start gap-2.5 text-xs text-espresso-700">
                    <input
                      type="checkbox"
                      checked={notifications.email_digest_enabled}
                      onChange={(e) =>
                        setNotifications({
                          ...notifications,
                          email_digest_enabled: e.target.checked,
                        })
                      }
                      className="mt-0.5 h-4 w-4 rounded border-cream-300 accent-espresso-800"
                    />
                    <span>
                      <strong className="block text-espresso-900">Email Job Digest</strong>
                      Receive summary alerts for new high-compatibility opportunities.
                    </span>
                  </label>

                  <div>
                    <label
                      htmlFor="notif-freq"
                      className="mb-1.5 block text-xs font-medium text-espresso-700"
                    >
                      Digest Frequency
                    </label>
                    <select
                      id="notif-freq"
                      value={notifications.digest_frequency}
                      onChange={(e) =>
                        setNotifications({ ...notifications, digest_frequency: e.target.value })
                      }
                      className="w-full rounded-lg border border-cream-300 bg-cream-50/40 px-3 py-2 text-sm focus:border-espresso-600 focus:bg-white focus:outline-none"
                    >
                      <option value="instant">Instant</option>
                      <option value="daily">Daily</option>
                      <option value="weekly">Weekly</option>
                      <option value="off">Off</option>
                    </select>
                  </div>

                  <div>
                    <label
                      htmlFor="notif-score"
                      className="mb-1.5 block text-xs font-medium text-espresso-700"
                    >
                      Minimum Match Score Alert ({notifications.min_match_score_alert}%)
                    </label>
                    <input
                      id="notif-score"
                      type="range"
                      min={0}
                      max={100}
                      step={5}
                      value={notifications.min_match_score_alert}
                      onChange={(e) =>
                        setNotifications({
                          ...notifications,
                          min_match_score_alert: Number(e.target.value),
                        })
                      }
                      className="mt-2 w-full accent-espresso-800"
                    />
                  </div>
                </div>

                {digestPreview && (
                  <div className="mt-5 rounded-lg border border-cream-200 bg-cream-50/70 p-4 text-xs text-espresso-800">
                    {digestPreview.enabled ? (
                      <>
                        <p className="font-semibold text-espresso-900">{digestPreview.subject}</p>
                        <p className="mt-1 text-espresso-600">
                          {digestPreview.top_matches?.length || 0} matches &ge;{' '}
                          {digestPreview.min_match_score}% ·{' '}
                          {digestPreview.upcoming_follow_ups?.length || 0} upcoming follow-ups
                        </p>
                      </>
                    ) : (
                      <p className="text-espresso-600">{digestPreview.reason}</p>
                    )}
                  </div>
                )}
              </Card>

              <div className="flex flex-wrap items-center justify-between gap-3">
                <p className="text-xs text-espresso-500">
                  Saved securely to your authenticated Supabase PostgreSQL account.
                </p>
                <button
                  type="submit"
                  disabled={saving}
                  className="rounded-lg bg-espresso-800 px-5 py-2.5 text-sm font-medium text-cream-50 transition-colors hover:bg-espresso-700 disabled:opacity-60"
                >
                  {saving ? 'Saving...' : 'Save Profile & Preferences'}
                </button>
              </div>
            </form>
          )}
        </>
      )}
    </div>
  );
}
