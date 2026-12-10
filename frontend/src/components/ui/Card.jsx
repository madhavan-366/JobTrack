export function Card({ children, className = '', hover = false }) {
  return (
    <div
      className={`rounded-xl border border-cream-200 bg-white shadow-[0_1px_2px_rgba(36,22,14,0.04)] ${
        hover
          ? 'transition-all duration-200 hover:-translate-y-0.5 hover:border-cream-300 hover:shadow-[0_6px_18px_rgba(36,22,14,0.06)]'
          : ''
      } ${className}`}
    >
      {children}
    </div>
  );
}
