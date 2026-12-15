export const inr = (n) =>
  n == null ? '—' : '₹' + Number(n).toLocaleString('en-IN', { maximumFractionDigits: 2 });

const TONES = {
  green: 'text-[var(--green)] bg-[var(--green-dim)] border-[color:rgba(34,197,94,0.38)]',
  red: 'text-[var(--red)] bg-[var(--red-dim)] border-[color:rgba(239,68,68,0.38)]',
  amber: 'text-[var(--amber)] bg-[var(--amber-dim)] border-[color:rgba(245,158,11,0.38)]',
  blue: 'text-[var(--blue)] bg-[var(--blue-dim)] border-[color:rgba(56,189,248,0.38)]',
  neutral: 'text-[var(--fg)] bg-[var(--muted)] border-[var(--border)]',
};

export function Pill({ tone = 'neutral', dot = false, className = '', children }) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold border ${TONES[tone] || TONES.neutral} ${className}`}
    >
      {dot && <span className="w-1.5 h-1.5 rounded-full bg-current inline-block" />}
      {children}
    </span>
  );
}

export function Card({ title, right, className = '', children }) {
  return (
    <section
      className={`bg-[var(--card)] border border-[var(--border)] hover:border-[var(--border-hi)] rounded-[14px] p-4 shadow-sm transition-colors ${className}`}
    >
      {(title || right) && (
        <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
          {title && <h2 className="text-[15px] font-bold tracking-tight m-0">{title}</h2>}
          {right}
        </div>
      )}
      {children}
    </section>
  );
}

export function Btn({ variant = 'default', className = '', children, ...props }) {
  const base =
    variant === 'primary'
      ? 'bg-[var(--green)] text-[#020617] border-[var(--green)] hover:brightness-95'
      : variant === 'ghost'
        ? 'bg-transparent text-[var(--muted-fg)] border-transparent hover:text-[var(--fg)] hover:bg-[var(--muted)] hover:border-[var(--border)]'
        : 'bg-[var(--muted)] text-[var(--fg)] border-[var(--border)] hover:border-[var(--border-hi)]';
  return (
    <button
      {...props}
      className={`cursor-pointer inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-[13px] font-semibold border transition disabled:opacity-50 disabled:cursor-not-allowed ${base} ${className}`}
    >
      {children}
    </button>
  );
}
