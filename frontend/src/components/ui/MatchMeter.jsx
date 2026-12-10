export function MatchMeter({ score, label = 'Match', compact = false }) {
  const safeScore = Math.max(0, Math.min(100, Math.round(score || 0)));
  const toneClass =
    safeScore >= 75
      ? 'bg-sage-800 text-sage-800'
      : safeScore >= 45
        ? 'bg-amber-700 text-amber-900'
        : 'bg-espresso-500 text-espresso-700';

  const barBg =
    safeScore >= 75 ? 'bg-sage-800' : safeScore >= 45 ? 'bg-amber-700' : 'bg-espresso-500';

  if (compact) {
    return (
      <div className="flex items-center gap-2">
        <div className="h-1.5 w-16 overflow-hidden rounded-full bg-cream-200" aria-hidden="true">
          <div className={`h-full rounded-full ${barBg}`} style={{ width: `${safeScore}%` }} />
        </div>
        <span className={`text-xs font-semibold tabular-nums ${toneClass.split(' ')[1]}`}>
          {safeScore}%
        </span>
      </div>
    );
  }

  return (
    <div>
      <div className="mb-1 flex items-center justify-between text-xs">
        <span className="font-medium text-espresso-600">{label}</span>
        <span className="font-semibold tabular-nums text-espresso-900">{safeScore}%</span>
      </div>
      <div
        className="h-2 w-full overflow-hidden rounded-full bg-cream-200"
        role="progressbar"
        aria-valuenow={safeScore}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-label={`${label}: ${safeScore}%`}
      >
        <div
          className={`h-full rounded-full transition-all duration-300 ${barBg}`}
          style={{ width: `${safeScore}%` }}
        />
      </div>
    </div>
  );
}
