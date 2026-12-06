import { MARK } from "@/lib/brand";

/** The mark. Line uses --brand-line (violet, lighter at midnight); dots use currentColor. */
export function Mark({ size = 24, title, className }: { size?: number; title?: string; className?: string }) {
  return (
    <svg viewBox="0 0 256 256" width={size} height={size} className={className} role={title ? "img" : undefined} aria-hidden={title ? undefined : true}>
      {title && <title>{title}</title>}
      <path d={MARK.line} fill="none" stroke="var(--brand-line)" strokeWidth={MARK.stroke} strokeLinecap="round" />
      {MARK.dots.map(([cx, cy]) => <circle key={cx} cx={cx} cy={cy} r={MARK.dotR} fill="currentColor" />)}
    </svg>
  );
}

/** Mark + "somewhere•fm". The violet dot stands in for the period; screen readers hear "somewhere.fm". */
export function Wordmark({ size = 17, className = "" }: { size?: number; className?: string }) {
  return (
    <span className={`inline-flex items-center gap-[0.32em] font-medium tracking-[-0.035em] leading-none ${className}`} style={{ fontSize: size }}>
      <Mark size={Math.round(size * 1.55)} className="-ml-[0.2em] shrink-0" />
      <span className="sr-only">somewhere.fm</span>
      <span aria-hidden className="whitespace-nowrap">
        somewhere
        <span className="inline-block rounded-full align-baseline mx-[0.06em]" style={{ width: "0.2em", height: "0.2em", background: "var(--brand-line)" }} />
        fm
      </span>
    </span>
  );
}
