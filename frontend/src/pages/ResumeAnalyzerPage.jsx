import { useCallback, useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertCircle,
  CheckCircle2,
  Download,
  FileSearch,
  FileText,
  RefreshCw,
  Sparkles,
  Star,
  Trash2,
  Upload,
} from 'lucide-react';
import { apiClient } from '../services/apiClient';
import { useWorkspace } from '../context/useWorkspace';
import { AuthRequiredNotice } from '../components/ui/AuthRequiredNotice';
import { Card } from '../components/ui/Card';
import { PageHeader } from '../components/ui/PageHeader';
import { StatusBadge } from '../components/ui/StatusBadge';

const ACCEPTED_EXTENSIONS = ['.pdf', '.docx', '.txt'];
const MAX_FILE_SIZE_BYTES = 5 * 1024 * 1024;

export function ResumeAnalyzerPage() {
  const { isAuthenticated, authLoading } = useWorkspace();
  const fileInputRef = useRef(null);

  const [resumes, setResumes] = useState([]);
  const [selectedResume, setSelectedResume] = useState(null);
  const [loading, setLoading] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [analyzingId, setAnalyzingId] = useState(null);
  const [dragActive, setDragActive] = useState(false);
  const [error, setError] = useState('');
  const [statusMessage, setStatusMessage] = useState('');

  const loadResumes = useCallback(async (preferredId = null) => {
    setLoading(true);
    setError('');
    try {
      const list = await apiClient.listResumes();
      setResumes(list);
      const target =
        list.find((r) => r.id === preferredId) ||
        list.find((r) => r.is_primary) ||
        list[0] ||
        null;
      if (target) {
        const detailed = await apiClient.getResume(target.id);
        setSelectedResume(detailed);
      } else {
        setSelectedResume(null);
      }
    } catch (err) {
      setError(err.message || 'Failed to load resumes.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!isAuthenticated) return undefined;
    let active = true;
    Promise.resolve().then(() => {
      if (active) loadResumes();
    });
    return () => {
      active = false;
    };
  }, [isAuthenticated, loadResumes]);

  const handleSelectedFile = async (file) => {
    setError('');
    setStatusMessage('');
    if (!file) return;

    const lowerName = file.name.toLowerCase();
    if (!ACCEPTED_EXTENSIONS.some((ext) => lowerName.endsWith(ext))) {
      setError('Unsupported file format. Upload a PDF, DOCX, or TXT resume.');
      return;
    }
    if (file.size > MAX_FILE_SIZE_BYTES) {
      setError('File exceeds the 5 MB limit.');
      return;
    }

    const formData = new FormData();
    formData.append('file', file);
    formData.append('title', file.name.replace(/\.[^/.]+$/, ''));
    formData.append('is_primary', 'true');
    formData.append('analyze', 'true');

    setUploading(true);
    try {
      const created = await apiClient.uploadResume(formData);
      setStatusMessage(
        created.parse_status === 'completed'
          ? `Uploaded "${created.file_name}" and completed Gemini analysis.`
          : `Uploaded "${created.file_name}" to private storage (analysis status: ${created.parse_status}).`
      );
      await loadResumes(created.id);
    } catch (err) {
      setError(err.message || 'Resume upload failed.');
    } finally {
      setUploading(false);
    }
  };

  const handleSelectResume = async (resumeId) => {
    setError('');
    try {
      const detail = await apiClient.getResume(resumeId);
      setSelectedResume(detail);
    } catch (err) {
      setError(err.message || 'Could not load resume details.');
    }
  };

  const handleReanalyze = async (resumeId) => {
    setError('');
    setStatusMessage('');
    setAnalyzingId(resumeId);
    try {
      const updated = await apiClient.analyzeResume(resumeId);
      setSelectedResume(updated);
      setStatusMessage('Gemini resume analysis refreshed.');
      await loadResumes(resumeId);
    } catch (err) {
      setError(err.message || 'Gemini analysis failed.');
    } finally {
      setAnalyzingId(null);
    }
  };

  const handleSetPrimary = async (resumeId) => {
    setError('');
    try {
      await apiClient.updateResume(resumeId, { is_primary: true });
      await loadResumes(resumeId);
    } catch (err) {
      setError(err.message || 'Could not update primary resume.');
    }
  };

  const handleDelete = async (resumeId) => {
    setError('');
    setStatusMessage('');
    try {
      await apiClient.deleteResume(resumeId);
      setStatusMessage('Resume deleted from private storage and database.');
      await loadResumes();
    } catch (err) {
      setError(err.message || 'Could not delete resume.');
    }
  };

  const formatBytes = (bytes) => {
    if (!bytes) return '0 KB';
    if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
  };

  return (
    <div>
      <PageHeader
        eyebrow="Google Gemini AI"
        title="Resume Analyzer"
        description="Upload PDF or DOCX resumes to private Supabase Storage and extract structured skills, roles, education, and feedback with Gemini."
        action={
          <Link
            to="/matches"
            className="inline-flex items-center gap-1.5 rounded-lg border border-cream-300 bg-white px-4 py-2 text-sm font-medium text-espresso-800 hover:bg-cream-100"
          >
            <Sparkles className="h-4 w-4" />
            View AI Job Matches
          </Link>
        }
      />

      {!authLoading && !isAuthenticated ? (
        <AuthRequiredNotice featureName="the Resume Analyzer" />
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

          <div className="grid gap-6 lg:grid-cols-12">
            {/* Upload & Saved Resumes List */}
            <div className="space-y-5 lg:col-span-5">
              <Card className="p-6">
                <div
                  onDragOver={(e) => {
                    e.preventDefault();
                    setDragActive(true);
                  }}
                  onDragLeave={() => setDragActive(false)}
                  onDrop={(e) => {
                    e.preventDefault();
                    setDragActive(false);
                    handleSelectedFile(e.dataTransfer.files?.[0]);
                  }}
                  className={`rounded-xl border-2 border-dashed p-6 text-center transition-colors ${
                    dragActive
                      ? 'border-espresso-700 bg-cream-100/80'
                      : 'border-cream-300 bg-cream-50/40'
                  }`}
                >
                  <span className="mx-auto flex h-11 w-11 items-center justify-center rounded-xl border border-cream-200 bg-white text-espresso-800">
                    <FileSearch className="h-5 w-5" />
                  </span>

                  <h2 className="mt-3 text-sm font-semibold text-espresso-900">
                    Upload PDF, DOCX, or TXT Resume
                  </h2>
                  <p className="mt-1 text-xs text-espresso-600">
                    Max 5 MB · Stored privately per user &amp; analyzed via Gemini
                  </p>

                  <input
                    ref={fileInputRef}
                    id="resume-file-input"
                    type="file"
                    accept=".pdf,.docx,.txt"
                    onChange={(e) => handleSelectedFile(e.target.files?.[0])}
                    className="sr-only"
                  />

                  <button
                    type="button"
                    disabled={uploading}
                    onClick={() => fileInputRef.current?.click()}
                    className="mt-4 inline-flex items-center gap-2 rounded-lg bg-espresso-800 px-4 py-2 text-xs font-medium text-cream-50 transition-colors hover:bg-espresso-700 disabled:opacity-60"
                  >
                    <Upload className="h-3.5 w-3.5" />
                    {uploading ? 'Uploading & Analyzing...' : 'Select Resume File'}
                  </button>
                </div>
              </Card>

              <Card className="p-5">
                <div className="flex items-center justify-between border-b border-cream-200 pb-3">
                  <h2 className="text-sm font-semibold text-espresso-900">
                    Your Uploaded Resumes ({resumes.length})
                  </h2>
                  {loading && <span className="text-xs text-espresso-500">Loading...</span>}
                </div>

                {resumes.length === 0 ? (
                  <p className="py-6 text-center text-xs text-espresso-500">
                    No resumes uploaded yet.
                  </p>
                ) : (
                  <ul className="mt-3 space-y-2.5">
                    {resumes.map((item) => {
                      const active = selectedResume?.id === item.id;
                      return (
                        <li
                          key={item.id}
                          className={`rounded-lg border p-3 transition-colors ${
                            active
                              ? 'border-espresso-700 bg-cream-100/70'
                              : 'border-cream-200 bg-white'
                          }`}
                        >
                          <div className="flex items-start justify-between gap-2">
                            <button
                              type="button"
                              onClick={() => handleSelectResume(item.id)}
                              className="min-w-0 flex-1 text-left"
                            >
                              <div className="flex items-center gap-1.5">
                                <FileText className="h-4 w-4 shrink-0 text-espresso-700" />
                                <span className="truncate text-xs font-semibold text-espresso-900">
                                  {item.title}
                                </span>
                              </div>
                              <p className="mt-0.5 text-[11px] text-espresso-500">
                                {item.file_name} · {formatBytes(item.file_size_bytes)}
                              </p>
                            </button>

                            <StatusBadge
                              tone={
                                item.parse_status === 'completed'
                                  ? 'success'
                                  : item.parse_status === 'failed'
                                    ? 'danger'
                                    : 'muted'
                              }
                            >
                              {item.parse_status}
                            </StatusBadge>
                          </div>

                          <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2">
                            <div className="flex items-center gap-2">
                              {item.is_primary ? (
                                <StatusBadge tone="espresso">
                                  <Star className="h-3 w-3" />
                                  Primary
                                </StatusBadge>
                              ) : (
                                <button
                                  type="button"
                                  onClick={() => handleSetPrimary(item.id)}
                                  className="text-[11px] font-medium text-espresso-700 hover:underline"
                                >
                                  Set as Primary
                                </button>
                              )}
                            </div>

                            <div className="flex items-center gap-1.5">
                              <button
                                type="button"
                                disabled={analyzingId === item.id}
                                onClick={() => handleReanalyze(item.id)}
                                aria-label={`Re-analyze ${item.title}`}
                                className="inline-flex items-center gap-1 rounded border border-cream-300 bg-white px-2 py-1 text-[11px] font-medium text-espresso-800 hover:bg-cream-100"
                              >
                                <RefreshCw className="h-3 w-3" />
                                {analyzingId === item.id ? 'Running...' : 'Analyze'}
                              </button>
                              <button
                                type="button"
                                onClick={() => handleDelete(item.id)}
                                aria-label={`Delete ${item.title}`}
                                className="rounded border border-terracotta-200 bg-terracotta-50 p-1 text-terracotta-800 hover:bg-terracotta-200/40"
                              >
                                <Trash2 className="h-3.5 w-3.5" />
                              </button>
                            </div>
                          </div>
                        </li>
                      );
                    })}
                  </ul>
                )}
              </Card>
            </div>

            {/* Structured Gemini Analysis View */}
            <div className="space-y-5 lg:col-span-7">
              <Card className="p-6">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-cream-200 pb-4">
                  <div>
                    <h2 className="text-base font-semibold text-espresso-900">
                      {selectedResume ? selectedResume.title : 'Resume Analysis Output'}
                    </h2>
                    <p className="text-xs text-espresso-500">
                      {selectedResume
                        ? `${selectedResume.file_name} · Status: ${selectedResume.parse_status}`
                        : 'Select or upload a resume to view structured extraction.'}
                    </p>
                  </div>

                  {selectedResume?.download_url && (
                    <a
                      href={selectedResume.download_url}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1.5 rounded-lg border border-cream-300 bg-white px-3 py-1.5 text-xs font-medium text-espresso-800 hover:bg-cream-100"
                    >
                      <Download className="h-3.5 w-3.5" />
                      Download Original
                    </a>
                  )}
                </div>

                {!selectedResume ? (
                  <p className="py-12 text-center text-xs text-espresso-500">
                    Upload your first PDF or DOCX resume to inspect Gemini-extracted insights.
                  </p>
                ) : (
                  <div className="mt-5 space-y-5">
                    {selectedResume.ai_analysis ? (
                      <>
                        <div>
                          <h3 className="text-xs font-semibold uppercase tracking-wide text-espresso-600">
                            Executive Summary
                          </h3>
                          <p className="mt-1.5 text-sm leading-relaxed text-espresso-800">
                            {selectedResume.ai_analysis.summary}
                          </p>
                        </div>

                        <div className="grid gap-4 sm:grid-cols-2">
                          <div className="rounded-lg border border-cream-200 bg-cream-50/70 p-3.5">
                            <p className="text-xs font-medium text-espresso-600">
                              Detected Target Roles
                            </p>
                            <div className="mt-2 flex flex-wrap gap-1.5">
                              {(selectedResume.ai_analysis.detected_roles || []).map((role) => (
                                <StatusBadge key={role} tone="neutral">
                                  {role}
                                </StatusBadge>
                              ))}
                            </div>
                          </div>

                          <div className="rounded-lg border border-cream-200 bg-cream-50/70 p-3.5">
                            <p className="text-xs font-medium text-espresso-600">
                              Estimated Experience &amp; Education
                            </p>
                            <p className="mt-1.5 text-sm font-semibold text-espresso-900">
                              {selectedResume.ai_analysis.experience_years !== null &&
                              selectedResume.ai_analysis.experience_years !== undefined
                                ? `${selectedResume.ai_analysis.experience_years} years`
                                : 'Not specified'}
                            </p>
                            {(selectedResume.ai_analysis.education || []).length > 0 && (
                              <ul className="mt-1.5 list-disc pl-4 text-xs text-espresso-700">
                                {selectedResume.ai_analysis.education.map((edu) => (
                                  <li key={edu}>{edu}</li>
                                ))}
                              </ul>
                            )}
                          </div>
                        </div>

                        <div>
                          <h3 className="text-xs font-semibold uppercase tracking-wide text-espresso-600">
                            Extracted Skills ({selectedResume.extracted_skills.length})
                          </h3>
                          <div className="mt-2 flex flex-wrap gap-1.5">
                            {selectedResume.extracted_skills.map((skill) => (
                              <span
                                key={skill}
                                className="rounded-md border border-sage-200 bg-sage-50 px-2.5 py-1 text-xs font-medium text-sage-800"
                              >
                                {skill}
                              </span>
                            ))}
                          </div>
                        </div>

                        <div className="grid gap-4 sm:grid-cols-2">
                          <div className="rounded-lg border border-sage-200 bg-sage-50/60 p-4">
                            <h3 className="text-xs font-semibold text-sage-800">Key Strengths</h3>
                            <ul className="mt-2 list-disc space-y-1 pl-4 text-xs text-espresso-800">
                              {(selectedResume.ai_analysis.strengths || []).map((s) => (
                                <li key={s}>{s}</li>
                              ))}
                            </ul>
                          </div>

                          <div className="rounded-lg border border-amber-200 bg-amber-50/60 p-4">
                            <h3 className="text-xs font-semibold text-amber-900">
                              Improvement Suggestions
                            </h3>
                            <ul className="mt-2 list-disc space-y-1 pl-4 text-xs text-espresso-800">
                              {(selectedResume.ai_analysis.improvement_suggestions || []).map(
                                (tip) => (
                                  <li key={tip}>{tip}</li>
                                )
                              )}
                            </ul>
                          </div>
                        </div>
                      </>
                    ) : (
                      <div className="rounded-lg border border-amber-200 bg-amber-50 p-4 text-xs text-amber-900">
                        Structured Gemini analysis is not yet completed for this file. Click{' '}
                        <strong>Analyze</strong> on the resume card to run Gemini extraction.
                      </div>
                    )}

                    {selectedResume.extracted_text_preview && (
                      <div className="border-t border-cream-200 pt-4">
                        <h3 className="text-xs font-semibold uppercase tracking-wide text-espresso-600">
                          Extracted Text Preview
                        </h3>
                        <pre className="mt-2 max-h-40 overflow-y-auto whitespace-pre-wrap rounded-lg border border-cream-200 bg-cream-50/70 p-3 text-xs text-espresso-700">
                          {selectedResume.extracted_text_preview}
                        </pre>
                      </div>
                    )}
                  </div>
                )}
              </Card>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
