import { LETTERING, LETTER_BOX, LETTER_STROKE, MASCOT, MASCOT_SMALL, paints, type Part } from "@/lib/brand";

// In the DOM the ink follows the text colour and the line follows --brand-line, so midnight just works.
const CSS_PAINT = { ...paints("day"), ink: "currentColor", line: "var(--brand-line)" };

function Parts({ parts }: { parts: Part[] }) {
  return parts.map((p, i) => (
    <path
      key={i}
      d={p.d}
      fill={p.fill ? CSS_PAINT[p.fill] : "none"}
      stroke={p.stroke ? CSS_PAINT[p.stroke] : undefined}
      strokeWidth={p.stroke ? (p.width ?? 6) : undefined}
      strokeLinecap="round"
      strokeLinejoin="round"
      opacity={p.opacity}
    />
  ));
}

/** The mascot: two doodle listeners sharing earbuds. `small` uses the heavier cut for tiny sizes. */
export function Mark({ size = 24, title, className, small }: { size?: number; title?: string; className?: string; small?: boolean }) {
  return (
    <svg viewBox="0 0 256 256" width={size} height={size} className={className} role={title ? "img" : undefined} aria-hidden={title ? undefined : true}>
      {title && <title>{title}</title>}
      <Parts parts={small ? MASCOT_SMALL : MASCOT} />
    </svg>
  );
}

/** The hand-lettered "somewhere.fm". Height is set from `size` (roughly the x-height in px × 1.8). */
export function Lettering({ size = 17, mono, className }: { size?: number; mono?: boolean; className?: string }) {
  const h = size * 1.6;
  const { letters, dot, width } = LETTERING;
  return (
    <svg viewBox={`-4 ${LETTER_BOX.top} ${width + 8} ${LETTER_BOX.height}`} height={h} width={(h * (width + 8)) / LETTER_BOX.height} className={className} aria-hidden>
      {letters.map((l, i) => (
        <g key={i} transform={`translate(${l.x} ${l.dy}) rotate(${l.rot} ${l.cx} 52)`}>
          <path d={l.d} fill="none" stroke={mono ? "currentColor" : l.colour} strokeWidth={LETTER_STROKE} strokeLinecap="round" strokeLinejoin="round" />
        </g>
      ))}
      <circle cx={dot.cx} cy={dot.cy} r={dot.r} fill={mono ? "currentColor" : "var(--brand-line)"} />
    </svg>
  );
}

/** Mascot + lettering; below ~72px the mascot switches to the small cut. Screen readers hear "somewhere.fm". */
export function Wordmark({ size = 17, className = "" }: { size?: number; className?: string }) {
  return (
    <span className={`inline-flex items-center gap-[0.15em] leading-none ${className}`} style={{ fontSize: size }}>
      <Mark size={Math.round(size * 2.3)} small={size * 2.3 < 72} className="-ml-[0.25em] -my-[0.5em] shrink-0" />
      <span className="sr-only">somewhere.fm</span>
      <Lettering size={size} />
    </span>
  );
}
