export function StatusBadge({ tone = 'neutral', className = '', children }) {
  const tones = {
    neutral: 'bg-cream-100 text-espresso-800 border-cream-300',
    espresso: 'bg-espresso-800 text-cream-50 border-espresso-800',
    success: 'bg-sage-50 text-sage-800 border-sage-200',
    warning: 'bg-amber-50 text-amber-900 border-amber-200',
    danger: 'bg-terracotta-50 text-terracotta-800 border-terracotta-200',
    muted: 'bg-cream-50 text-espresso-600 border-cream-200',
  };

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium ${
        tones[tone] || tones.neutral
      } ${className}`}
    >
      {children}
    </span>
  );
}
