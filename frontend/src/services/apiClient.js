import { env } from '../config/env';
import { supabase } from './supabaseClient';

async function request(path, options = {}) {
  if (!env.apiBaseUrl) {
    throw new Error('Backend API URL is not configured (set VITE_API_BASE_URL).');
  }
  const authHeaders = {};
  if (supabase) {
    const { data } = await supabase.auth.getSession();
    const token = data?.session?.access_token;
    if (token) {
      authHeaders.Authorization = `Bearer ${token}`;
    }
  }

  const isFormData = options.body instanceof FormData;
  const headers = {
    ...(isFormData ? {} : { 'Content-Type': 'application/json' }),
    ...authHeaders,
    ...(options.headers || {}),
  };

  const response = await fetch(`${env.apiBaseUrl}${path}`, {
    ...options,
    headers,
  });

  if (response.status === 204) {
    return null;
  }

  if (!response.ok) {
    const errorPayload = await response.json().catch(() => null);
    const message =
      errorPayload?.error?.message ||
      errorPayload?.detail ||
      `Request failed (${response.status})`;
    const error = new Error(message);
    error.status = response.status;
    throw error;
  }

  return response.json();
}

function buildQueryString(params = {}) {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === null || value === '' || value === 'all') continue;
    if (Array.isArray(value)) {
      for (const item of value) {
        if (item !== undefined && item !== null && item !== '' && item !== 'all') {
          search.append(key, String(item));
        }
      }
    } else {
      search.set(key, String(value));
    }
  }
  const qs = search.toString();
  return qs ? `?${qs}` : '';
}

export const apiClient = {
  // Public
  getHealth: () => request('/api/v1/health'),
  getJobSources: () => request('/api/v1/sources'),

  // Auth
  getAuthMe: () => request('/api/v1/auth/me'),

  // Profile, Preferences & Notifications
  getProfile: () => request('/api/v1/profile'),
  updateProfile: (data) =>
    request('/api/v1/profile', { method: 'PUT', body: JSON.stringify(data) }),
  getPreferences: () => request('/api/v1/preferences'),
  updatePreferences: (data) =>
    request('/api/v1/preferences', { method: 'PUT', body: JSON.stringify(data) }),
  getNotificationPreferences: () => request('/api/v1/notifications'),
  updateNotificationPreferences: (data) =>
    request('/api/v1/notifications', { method: 'PUT', body: JSON.stringify(data) }),
  previewDigest: () => request('/api/v1/notifications/digest-preview'),

  // Resumes & Gemini Analyzer
  listResumes: () => request('/api/v1/resumes'),
  getResume: (resumeId) => request(`/api/v1/resumes/${resumeId}`),
  uploadResume: (formData) =>
    request('/api/v1/resumes', { method: 'POST', body: formData }),
  analyzeResume: (resumeId) =>
    request(`/api/v1/resumes/${resumeId}/analyze`, { method: 'POST' }),
  updateResume: (resumeId, data) =>
    request(`/api/v1/resumes/${resumeId}`, { method: 'PATCH', body: JSON.stringify(data) }),
  deleteResume: (resumeId) =>
    request(`/api/v1/resumes/${resumeId}`, { method: 'DELETE' }),

  // Jobs, ATS Sync & Manual Import
  listJobs: (params = {}) => request(`/api/v1/jobs${buildQueryString(params)}`),
  importJob: (data) =>
    request('/api/v1/jobs/import', { method: 'POST', body: JSON.stringify(data) }),
  syncAtsBoard: (data) =>
    request('/api/v1/jobs/sync-ats', { method: 'POST', body: JSON.stringify(data) }),
  deleteJob: (jobId) => request(`/api/v1/jobs/${jobId}`, { method: 'DELETE' }),

  // AI Matches
  listMatches: (minScore) =>
    request(`/api/v1/matches${buildQueryString({ min_score: minScore })}`),
  computeMatches: (data = {}) =>
    request('/api/v1/matches/compute', { method: 'POST', body: JSON.stringify(data) }),

  // Saved Jobs
  listSavedJobs: () => request('/api/v1/saved-jobs'),
  saveJob: (jobId, notes = null) =>
    request('/api/v1/saved-jobs', {
      method: 'POST',
      body: JSON.stringify({ job_id: jobId, notes }),
    }),
  updateSavedJob: (jobId, notes) =>
    request(`/api/v1/saved-jobs/${jobId}`, {
      method: 'PATCH',
      body: JSON.stringify({ notes }),
    }),
  removeSavedJob: (jobId) =>
    request(`/api/v1/saved-jobs/${jobId}`, { method: 'DELETE' }),

  // Application Tracker
  listApplications: (status) =>
    request(`/api/v1/applications${buildQueryString({ status })}`),
  createApplication: (data) =>
    request('/api/v1/applications', { method: 'POST', body: JSON.stringify(data) }),
  updateApplication: (applicationId, data) =>
    request(`/api/v1/applications/${applicationId}`, {
      method: 'PATCH',
      body: JSON.stringify(data),
    }),
  deleteApplication: (applicationId) =>
    request(`/api/v1/applications/${applicationId}`, { method: 'DELETE' }),
};
