export function EmptyState({ icon: Icon, title, description, action, secondaryAction }) {
  return (
    <div className="rounded-xl border border-dashed border-cream-300 bg-white/80 px-6 py-12 text-center">
      {Icon && (
        <span className="mx-auto flex h-12 w-12 items-center justify-center rounded-xl border border-cream-200 bg-cream-100 text-espresso-700">
          <Icon className="h-5 w-5" />
        </span>
      )}
      <h3 className="mt-4 text-base font-semibold text-espresso-900">{title}</h3>
      {description && (
        <p className="mx-auto mt-2 max-w-lg text-sm leading-relaxed text-espresso-600">
          {description}
        </p>
      )}
      {(action || secondaryAction) && (
        <div className="mt-6 flex flex-wrap items-center justify-center gap-3">
          {action}
          {secondaryAction}
        </div>
      )}
    </div>
  );
}
