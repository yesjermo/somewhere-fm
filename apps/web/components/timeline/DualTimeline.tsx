"use client";

import { useMemo, useState } from "react";
import type { Milestone, TimelineResponse } from "@shared/api";
import { monthShort } from "@/lib/format";

const COL = 64;
const TOP = 120;
const BOT = 252;

/**
 * Two listening lives side by side. Dots are first listens; violet curves join the same artist
 * discovered by both of you (solid = same month, dashed = months apart).
 */
export function DualTimeline({ data, theirName }: { data: TimelineResponse; theirName: string }) {
  const [hover, setHover] = useState<string | null>(null);
  const { months } = data;
  const x = useMemo(() => {
    const idx = new Map(months.map((m, i) => [m, i]));
    return (m: string) => 40 + (idx.get(m) ?? 0) * COL + COL / 2;
  }, [months]);
  const width = 80 + months.length * COL;

  const top = (ms: Milestone[]) => {
    const by = new Map<string, Milestone[]>();
    for (const m of ms) by.set(m.month, [...(by.get(m.month) ?? []), m]);
    return [...by.values()].flatMap((g) => g.sort((a, b) => Number(b.shared) - Number(a.shared) || b.strength - a.strength).slice(0, 2).map((m, k) => ({ m, k })));
  };
  const a = top(data.a.milestones);
  const b = top(data.b.milestones);

  if (!data.has_history) {
    return <p className="muted text-[14px]">one of you hasn&apos;t imported a listening history yet, so there&apos;s no timeline to compare. matches are based on favourites until then.</p>;
  }

  return (
    <figure>
      <div className="overflow-x-auto scrollbar-none -mx-4 px-4" tabIndex={0} aria-label="scrollable timeline">
        <svg width={width} height={372} role="img" aria-label={`timeline: ${data.links.length} artists you both found`} className="block">
          {months.map((m, i) => (
            <g key={m}>
              {(i % 3 === 0 || i === months.length - 1) && (
                <text x={x(m)} y={(TOP + BOT) / 2 + 4} textAnchor="middle" className="fill-current" opacity={0.5} fontSize={10} fontFamily="var(--font-mono)">{monthShort(m)}</text>
              )}
              <line x1={x(m)} x2={x(m)} y1={TOP - 4} y2={TOP + 4} stroke="currentColor" opacity={0.15} />
              <line x1={x(m)} x2={x(m)} y1={BOT - 4} y2={BOT + 4} stroke="currentColor" opacity={0.15} />
            </g>
          ))}
          <line x1={40} x2={width - 40} y1={TOP} y2={TOP} stroke="currentColor" opacity={0.2} />
          <line x1={40} x2={width - 40} y1={BOT} y2={BOT} stroke="currentColor" opacity={0.2} />
          <text x={4} y={TOP + 4} fontSize={11} className="fill-current">you</text>
          <text x={4} y={BOT + 4} fontSize={11} className="fill-current">{theirName.slice(0, 5)}</text>

          {data.links.map((l) => {
            const x1 = x(l.a_month);
            const x2 = x(l.b_month);
            const on = hover === l.artist_id;
            return (
              <path key={l.artist_id} d={`M${x1},${TOP} C${x1},${TOP + 70} ${x2},${BOT - 70} ${x2},${BOT}`} fill="none"
                stroke="var(--connection)" strokeWidth={on ? 2.2 : 1.2} strokeDasharray={l.exact ? undefined : "3 4"} opacity={hover && !on ? 0.2 : 0.75}
                onMouseEnter={() => setHover(l.artist_id)} onMouseLeave={() => setHover(null)}>
                <title>{`${l.name}: you ${monthShort(l.a_month)}, them ${monthShort(l.b_month)}`}</title>
              </path>
            );
          })}

          {[...a.map((z) => ({ ...z, y: TOP, up: true })), ...b.map((z) => ({ ...z, y: BOT, up: false }))].map(({ m, k, y, up }) => {
            const on = hover === m.artist_id;
            const lx = x(m.month) + k * 11;
            const ly = up ? y - 9 : y + 13;
            return (
              <g key={`${up}-${m.month}-${m.artist_id}`} onMouseEnter={() => setHover(m.artist_id)} onMouseLeave={() => setHover(null)}>
                <circle cx={x(m.month)} cy={y} r={m.shared ? 4.5 : 3} fill={m.shared ? "var(--connection)" : "currentColor"} opacity={m.shared ? 1 : 0.35} />
                {(m.shared || on) && (
                  <text x={lx} y={ly} transform={`rotate(${up ? -38 : 38} ${lx} ${ly})`} fontSize={10.5} className="fill-current" opacity={hover && !on ? 0.3 : 0.9}>
                    {m.name.length > 20 ? `${m.name.slice(0, 19)}…` : m.name}
                  </text>
                )}
              </g>
            );
          })}
        </svg>
      </div>
      <figcaption className="meta mt-2">dots are first listens. violet lines join an artist you both found: solid in the same month, dashed when months apart. scroll sideways.</figcaption>
    </figure>
  );
}
