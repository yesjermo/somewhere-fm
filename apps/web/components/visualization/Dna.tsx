"use client";

import type { DnaResponse } from "@shared/api";
import { NODE_COLORS, hash01 } from "@/lib/format";

const PALETTE = Object.values(NODE_COLORS);
export const genreColor = (g: string) => PALETTE[Math.floor(hash01(g, 7) * PALETTE.length)];

/** Genre fingerprint: one petal per genre, length = share of listening. */
export function Fingerprint({ dna, size = 320 }: { dna: DnaResponse; size?: number }) {
  const entries = Object.entries(dna.genres).sort((a, b) => b[1] - a[1]).slice(0, 12);
  const max = entries[0]?.[1] ?? 1;
  const c = size / 2;
  const n = Math.max(entries.length, 3);
  return (
    <svg viewBox={`0 0 ${size} ${size}`} width="100%" style={{ maxWidth: size }} role="img" aria-label={`genre fingerprint: ${entries.slice(0, 4).map(([g]) => g).join(", ")}`}>
      {[0.33, 0.66, 1].map((r) => <circle key={r} cx={c} cy={c} r={r * (c - 30)} fill="none" stroke="currentColor" opacity={0.08} />)}
      {entries.map(([g, v], i) => {
        const a = (i / n) * Math.PI * 2 - Math.PI / 2;
        const len = 34 + Math.sqrt(v / max) * (c - 80);
        const w = (Math.PI * 2) / n / 2.4;
        const p = (ang: number, r: number) => `${c + Math.cos(ang) * r},${c + Math.sin(ang) * r}`;
        return (
          <g key={g} className="fade-up" style={{ animationDelay: `${i * 60}ms` }}>
            <path d={`M${c},${c} Q${p(a - w, len * 0.7)} ${p(a, len)} Q${p(a + w, len * 0.7)} ${c},${c}`} fill={genreColor(g)} opacity={0.85} />
            <text x={c + Math.cos(a) * (len + 10)} y={c + Math.sin(a) * (len + 10) + 3} textAnchor={Math.cos(a) > 0.2 ? "start" : Math.cos(a) < -0.2 ? "end" : "middle"} fontSize={10} className="fill-current">{g}</text>
          </g>
        );
      })}
      <circle cx={c} cy={c} r={5} fill="var(--connection)" />
    </svg>
  );
}

/** Listening clock: 24 bars around a dial. */
export function Clock({ hours, size = 320 }: { hours: number[] | null; size?: number }) {
  if (!hours) return <p className="muted text-[14px]">no timestamps yet. import your history to see your listening clock.</p>;
  const max = Math.max(...hours, 0.0001);
  const c = size / 2;
  const r0 = 52;
  return (
    <svg viewBox={`0 0 ${size} ${size}`} width="100%" style={{ maxWidth: size }} role="img" aria-label="listening clock by hour of day">
      <circle cx={c} cy={c} r={r0 - 6} fill="none" stroke="currentColor" opacity={0.1} />
      {hours.map((v, h) => {
        const a = (h / 24) * Math.PI * 2 - Math.PI / 2;
        const len = Math.max((v / max) * (c - r0 - 24), 1.5);
        const night = h >= 22 || h < 5;
        return (
          <line key={h} x1={c + Math.cos(a) * r0} y1={c + Math.sin(a) * r0} x2={c + Math.cos(a) * (r0 + len)} y2={c + Math.sin(a) * (r0 + len)}
            stroke={night ? "var(--connection)" : "currentColor"} strokeOpacity={night ? 1 : 0.45} strokeWidth={7} strokeLinecap="round">
            <title>{`${String(h).padStart(2, "0")}:00 · ${Math.round(v * 100)}%`}</title>
          </line>
        );
      })}
      {[0, 6, 12, 18].map((h) => {
        const a = (h / 24) * Math.PI * 2 - Math.PI / 2;
        return <text key={h} x={c + Math.cos(a) * (c - 10)} y={c + Math.sin(a) * (c - 10) + 3} textAnchor="middle" fontSize={10} fontFamily="var(--font-mono)" className="fill-current" opacity={0.6}>{String(h).padStart(2, "0")}</text>;
      })}
    </svg>
  );
}

/** Evolution: stacked bands of genre share per quarter. */
export function Evolution({ dna, height = 220 }: { dna: DnaResponse; height?: number }) {
  const ev = dna.evolution;
  if (ev.length < 2) return <p className="muted text-[14px]">not enough history to show change over time yet.</p>;
  const totals = new Map<string, number>();
  for (const p of ev) for (const [g, v] of Object.entries(p.genres)) totals.set(g, (totals.get(g) ?? 0) + v);
  const genres = [...totals.entries()].sort((a, b) => b[1] - a[1]).slice(0, 7).map(([g]) => g);
  const W = 640;
  const step = W / (ev.length - 1);
  const stacks = ev.map((p) => {
    let acc = 0;
    const sum = genres.reduce((s, g) => s + (p.genres[g] ?? 0), 0) || 1;
    return genres.map((g) => {
      const y0 = acc;
      acc += (p.genres[g] ?? 0) / sum;
      return [y0, acc] as const;
    });
  });
  return (
    <figure>
      <svg viewBox={`0 0 ${W} ${height + 24}`} width="100%" role="img" aria-label="genre evolution by quarter">
        {genres.map((g, gi) => {
          const top = ev.map((_, i) => `${i * step},${stacks[i][gi][0] * height}`).join(" L");
          const bot = ev.map((_, i) => `${(ev.length - 1 - i) * step},${stacks[ev.length - 1 - i][gi][1] * height}`).join(" L");
          return <path key={g} d={`M${top} L${bot} Z`} fill={genreColor(g)} opacity={0.85} stroke="var(--bg)" strokeWidth={1}><title>{g}</title></path>;
        })}
        {ev.map((p, i) => (i % 2 === 0 || i === ev.length - 1) && (
          <text key={p.period} x={Math.min(W - 24, Math.max(18, i * step))} y={height + 16} textAnchor="middle" fontSize={10} fontFamily="var(--font-mono)" className="fill-current" opacity={0.6}>{p.period}</text>
        ))}
      </svg>
      <figcaption className="mt-2 flex flex-wrap gap-3 text-[12px]">
        {genres.map((g) => <span key={g} className="flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-full" style={{ background: genreColor(g) }} />{g}</span>)}
      </figcaption>
    </figure>
  );
}

/** Artist constellation: circles sized by weight, laid out on a golden-angle spiral. */
export function Constellation({ dna, size = 360 }: { dna: DnaResponse; size?: number }) {
  const arts = dna.artists.slice(0, 18);
  const max = arts[0]?.weight ?? 1;
  const c = size / 2;
  return (
    <svg viewBox={`0 0 ${size} ${size}`} width="100%" style={{ maxWidth: size }} role="img" aria-label={`top artists: ${arts.slice(0, 5).map((a) => a.name).join(", ")}`}>
      {arts.map((a, i) => {
        const ang = i * 2.399963;
        const rad = 14 + Math.sqrt(i) * 36;
        const x = c + Math.cos(ang) * rad;
        const y = c + Math.sin(ang) * rad;
        const r = 4 + Math.sqrt(a.weight / max) * 18;
        return (
          <g key={a.artist_id}>
            {i > 0 && <line x1={c} y1={c} x2={x} y2={y} stroke="var(--connection)" strokeOpacity={0.18} />}
            <circle cx={x} cy={y} r={r} fill={genreColor(a.genres[0] ?? a.name)} opacity={0.9} />
            {i < 10 && <text x={x} y={y + r + 11} textAnchor="middle" fontSize={10} className="fill-current">{a.name}</text>}
          </g>
        );
      })}
    </svg>
  );
}

const METRIC_LABELS: Record<string, [string, string]> = {
  genre_diversity: ["genre diversity", "normalized entropy of your genre mix"],
  artist_diversity: ["artist diversity", "normalized entropy over artists"],
  top5_concentration: ["top-5 concentration", "share of plays from your five most-played artists"],
  discoveries_per_month: ["discoveries / month", "new artists per month, last year"],
  consistency: ["consistency", "how similar each month is to the one before"],
  repeat_ratio: ["repeat ratio", "share of plays that are songs you've played before"],
  niche: ["niche score", "average rarity of who you listen to"],
  seasonal_variation: ["seasonal variation", "how much your taste shifts across the year"],
};

export function Metrics({ dna }: { dna: DnaResponse }) {
  return (
    <dl className="grid grid-cols-2 md:grid-cols-4 gap-3">
      {Object.entries(dna.metrics).map(([k, v]) => (
        <div key={k} className="paper p-4">
          <dt className="meta">{METRIC_LABELS[k]?.[0] ?? k}</dt>
          <dd className="text-[28px] leading-none tracking-[-0.04em] font-medium mt-2">{v == null ? "—" : k === "discoveries_per_month" ? v.toFixed(1) : `${Math.round(v * 100)}%`}</dd>
          <p className="meta mt-2 text-[11px] leading-snug">{METRIC_LABELS[k]?.[1]}</p>
        </div>
      ))}
    </dl>
  );
}

/** Draw a shareable poster to a canvas at the requested size. Pure canvas, no network. */
export function drawPoster(canvas: HTMLCanvasElement, dna: DnaResponse, w: number, h: number) {
  canvas.width = w;
  canvas.height = h;
  const ctx = canvas.getContext("2d")!;
  const font = getComputedStyle(document.body).fontFamily;
  ctx.fillStyle = "#F8F8F4";
  ctx.fillRect(0, 0, w, h);
  const s = w / 1080;
  const pad = 80 * s;
  ctx.fillStyle = "#222";
  ctx.font = `500 ${42 * s}px ${font}`;
  ctx.fillText("somewhere.fm", pad, pad + 30 * s);
  ctx.fillStyle = "#666";
  ctx.font = `${26 * s}px ${font}`;
  ctx.fillText("my music dna", pad, pad + 74 * s);

  const entries = Object.entries(dna.genres).sort((a, b) => b[1] - a[1]).slice(0, 10);
  const max = entries[0]?.[1] ?? 1;
  const cx = w / 2;
  const cy = h * (h > w * 1.5 ? 0.4 : h > w ? 0.4 : 0.38);
  const R = Math.min(w, h) * (h > w ? 0.3 : 0.24);
  const n = Math.max(entries.length, 3);
  entries.forEach(([g, v], i) => {
    const a = (i / n) * Math.PI * 2 - Math.PI / 2;
    const len = R * 0.15 + (v / max) * R * 0.85;
    const wd = (Math.PI * 2) / n / 2.4;
    ctx.beginPath();
    ctx.moveTo(cx, cy);
    ctx.quadraticCurveTo(cx + Math.cos(a - wd) * len * 0.7, cy + Math.sin(a - wd) * len * 0.7, cx + Math.cos(a) * len, cy + Math.sin(a) * len);
    ctx.quadraticCurveTo(cx + Math.cos(a + wd) * len * 0.7, cy + Math.sin(a + wd) * len * 0.7, cx, cy);
    ctx.fillStyle = genreColor(g);
    ctx.globalAlpha = 0.88;
    ctx.fill();
    ctx.globalAlpha = 1;
  });
  ctx.fillStyle = "#7954EC";
  ctx.beginPath();
  ctx.arc(cx, cy, 10 * s, 0, Math.PI * 2);
  ctx.fill();

  const y = Math.min(cy + R + 120 * s, h - 330 * s);
  ctx.fillStyle = "#222";
  ctx.font = `500 ${58 * s}px ${font}`;
  ctx.fillText(dna.archetype.label, pad, y, w - pad * 2);
  ctx.fillStyle = "#555";
  ctx.font = `${28 * s}px ${font}`;
  ctx.fillText(dna.archetype.reason, pad, y + 50 * s, w - pad * 2);
  ctx.font = `${26 * s}px ${font}`;
  ctx.fillStyle = "#222";
  ctx.fillText(dna.artists.slice(0, 5).map((a) => a.name).join(" · "), pad, y + 112 * s, w - pad * 2);
  ctx.fillStyle = "#666";
  ctx.fillText(entries.slice(0, 4).map(([g]) => g).join(" / "), pad, y + 154 * s, w - pad * 2);
  ctx.font = `${22 * s}px ${font}`;
  ctx.fillStyle = "#999";
  ctx.fillText("someone, somewhere, listens like you.", pad, h - pad + 10 * s);
}
