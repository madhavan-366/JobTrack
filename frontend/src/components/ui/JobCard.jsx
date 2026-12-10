import {
  Bookmark,
  BookmarkCheck,
  Briefcase,
  Building2,
  ClipboardPlus,
  ExternalLink,
  MapPin,
  Sparkles,
  Trash2,
} from 'lucide-react';
import { Card } from './Card';
import { MatchMeter } from './MatchMeter';
import { StatusBadge } from './StatusBadge';

export function JobCard({
  job,
  matchScore = null,
  matchedSkills = [],
  onToggleSave,
  onTrackApplication,
  onRemove,
  onInspectMatch,
}) {
  const skills = job.skills_required || [];
  const isSaved = Boolean(job.is_saved);
  const applicationStatus = job.application_status || null;

  return (
    <Card hover className="p-5">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <StatusBadge tone="neutral">{job.source_name || job.source_slug}</StatusBadge>
            {job.canonical_job_id && (
              <StatusBadge tone="muted">Duplicate Linked</StatusBadge>
            )}
            {applicationStatus && (
              <StatusBadge tone="success" className="capitalize">
                Status: {applicationStatus}
              </StatusBadge>
            )}
          </div>

          <h3 className="mt-2.5 text-base font-semibold text-espresso-900">{job.title}</h3>

          <div className="mt-1.5 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-espresso-600">
            <span className="inline-flex items-center gap-1.5 font-medium text-espresso-800">
              <Building2 className="h-3.5 w-3.5 text-espresso-500" />
              {job.company_name}
            </span>
            {job.location && (
              <span className="inline-flex items-center gap-1">
                <MapPin className="h-3.5 w-3.5 text-espresso-500" />
                {job.location}
              </span>
            )}
            {(job.work_mode || job.employment_type) && (
              <span className="inline-flex items-center gap-1 capitalize">
                <Briefcase className="h-3.5 w-3.5 text-espresso-500" />
                {job.work_mode || 'flexible'} ·{' '}
                {job.employment_type === 'internship' ? 'Internship' : 'Full-time'}
              </span>
            )}
          </div>

          {job.description && (
            <p className="mt-2.5 line-clamp-2 text-xs leading-relaxed text-espresso-600">
              {job.description}
            </p>
          )}

          {skills.length > 0 && (
            <div className="mt-3 flex flex-wrap gap-1.5">
              {skills.slice(0, 7).map((skill) => {
                const isMatched = matchedSkills.some(
                  (m) => m.toLowerCase() === skill.toLowerCase()
                );
                return (
                  <span
                    key={skill}
                    className={`rounded-md border px-2 py-0.5 text-[11px] font-medium ${
                      isMatched
                        ? 'border-sage-200 bg-sage-50 text-sage-800'
                        : 'border-cream-200 bg-cream-50 text-espresso-700'
                    }`}
                  >
                    {skill}
                  </span>
                );
              })}
            </div>
          )}
        </div>

        <div className="flex shrink-0 flex-col items-stretch gap-3 sm:w-52 sm:items-end">
          {matchScore !== null && matchScore !== undefined && (
            <div className="w-full rounded-lg border border-cream-200 bg-cream-50/70 p-2.5">
              <MatchMeter score={matchScore} label="Match Score" />
            </div>
          )}

          <div className="flex flex-wrap items-center justify-end gap-2">
            {onToggleSave && (
              <button
                type="button"
                onClick={() => onToggleSave(job)}
                aria-label={isSaved ? `Remove ${job.title} from saved jobs` : `Save ${job.title}`}
                className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-medium transition-colors focus-visible:ring-2 ${
                  isSaved
                    ? 'border-espresso-800 bg-espresso-800 text-cream-50'
                    : 'border-cream-300 bg-white text-espresso-800 hover:bg-cream-100'
                }`}
              >
                {isSaved ? (
                  <>
                    <BookmarkCheck className="h-3.5 w-3.5" />
                    Saved
                  </>
                ) : (
                  <>
                    <Bookmark className="h-3.5 w-3.5" />
                    Save
                  </>
                )}
              </button>
            )}

            {onTrackApplication && (
              <button
                type="button"
                onClick={() => onTrackApplication(job)}
                className="inline-flex items-center gap-1.5 rounded-lg border border-cream-300 bg-white px-2.5 py-1.5 text-xs font-medium text-espresso-800 transition-colors hover:bg-cream-100 focus-visible:ring-2"
              >
                <ClipboardPlus className="h-3.5 w-3.5" />
                {applicationStatus ? 'Tracked' : 'Track'}
              </button>
            )}

            {onInspectMatch && (
              <button
                type="button"
                onClick={() => onInspectMatch(job)}
                className="inline-flex items-center gap-1 rounded-lg border border-cream-300 bg-cream-50 px-2.5 py-1.5 text-xs font-medium text-espresso-800 transition-colors hover:bg-cream-100 focus-visible:ring-2"
              >
                <Sparkles className="h-3.5 w-3.5" />
                Match
              </button>
            )}

            {job.apply_url && !job.apply_url.startsWith('https://jobtrack.local') && (
              <a
                href={job.apply_url}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1 rounded-lg bg-espresso-800 px-2.5 py-1.5 text-xs font-medium text-cream-50 transition-colors hover:bg-espresso-700 focus-visible:ring-2"
              >
                View
                <ExternalLink className="h-3 w-3" />
              </a>
            )}

            {onRemove && job.imported_by_user_id && (
              <button
                type="button"
                onClick={() => onRemove(job.id)}
                aria-label={`Delete ${job.title}`}
                className="inline-flex items-center gap-1 rounded-lg border border-terracotta-200 bg-terracotta-50 px-2.5 py-1.5 text-xs font-medium text-terracotta-800 transition-colors hover:bg-terracotta-200/40 focus-visible:ring-2"
              >
                <Trash2 className="h-3.5 w-3.5" />
              </button>
            )}
          </div>
        </div>
      </div>
    </Card>
  );
}
