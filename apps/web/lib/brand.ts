/** The somewhere.fm logo: a doodle mascot and hand-lettered wordmark.
 * This file is the single source for the artwork. React (components/brand/Logo.tsx), the canvas
 * posters and scripts/brand-icons.mjs (which writes the masters in packages/design-system/brand/)
 * all draw from the data below. Mascot geometry is in a 256×256 box; lettering sits on baseline y=70. */

export const BRAND = {
  violet: "#7954EC",
  violetSoft: "#9B80F2",
  ink: "#222222",
  paper: "#F8F8F4",
  night: "#111218",
  nightInk: "#F2F2EE",
  blue: "#3FA7E8",
  green: "#4CC47A",
  pink: "#FF7FAF",
  orange: "#FF8A4C",
  purple: "#B06BEB",
  faceL: "#8CCBF3",
  faceR: "#FFB3CF",
};

export type Tone = "day" | "midnight";
type Paint = "ink" | "line" | "faceL" | "faceR" | "pink" | "green" | "orange";
export type Part = { d: string; fill?: Paint; stroke?: Paint; width?: number; opacity?: number };

/** Concrete colours for each paint role. React swaps ink/line for CSS variables instead. */
export function paints(tone: Tone): Record<Paint, string> {
  return {
    ink: tone === "day" ? BRAND.ink : BRAND.nightInk,
    line: tone === "day" ? BRAND.violet : BRAND.violetSoft,
    faceL: BRAND.faceL,
    faceR: BRAND.faceR,
    pink: BRAND.pink,
    green: BRAND.green,
    orange: BRAND.orange,
  };
}

const n = (v: number) => Math.round(v * 10) / 10;
const circle = (cx: number, cy: number, r: number) =>
  `M${n(cx - r)} ${n(cy)}a${n(r)} ${n(r)} 0 1 0 ${n(2 * r)} 0a${n(r)} ${n(r)} 0 1 0 ${n(-2 * r)} 0Z`;

/** A hand-drawn head outline: one loop that doesn't quite close, like a marker sketch. */
function head(cx: number, cy: number, r: number) {
  const k = r / 40;
  const p = (dx: number, dy: number) => `${n(cx + dx * k)} ${n(cy + dy * k)}`;
  return `M${p(0, -41)} C ${p(-24, -42)}, ${p(-41, -22)}, ${p(-40, 1)} C ${p(-39, 26)}, ${p(-20, 41)}, ${p(2, 40)} C ${p(25, 39)}, ${p(41, 22)}, ${p(40, -2)} C ${p(39, -25)}, ${p(22, -41)}, ${p(-2, -39)}`;
}

/** Two listeners sharing a pair of earbuds; the cable runs down into a heart. */
export const MASCOT: Part[] = [
  { d: "M100 118 C 104 150, 128 160, 128 186 C 128 160, 152 150, 156 118", stroke: "line", width: 6 },
  { d: "M128 186 C 116 172, 104 176, 106 188 C 108 200, 128 210, 128 214 C 128 210, 148 200, 150 188 C 152 176, 140 172, 128 186Z", fill: "pink", stroke: "ink", width: 5 },
  // left listener (the fill sits a little off the line, like a printed doodle)
  { d: circle(78, 106, 40), fill: "faceL" },
  { d: head(74, 102, 40), stroke: "ink", width: 6 },
  { d: circle(62, 100, 5), fill: "ink" },
  { d: circle(86, 98, 5), fill: "ink" },
  { d: "M64 116 C 70 122, 80 122, 85 115", stroke: "ink", width: 5 },
  { d: circle(52, 113, 6), fill: "pink", opacity: 0.7 },
  { d: circle(104, 114, 7), fill: "ink" },
  // right listener
  { d: circle(186, 106, 40), fill: "faceR" },
  { d: head(182, 102, 40), stroke: "ink", width: 6 },
  { d: circle(170, 98, 5), fill: "ink" },
  { d: circle(194, 100, 5), fill: "ink" },
  { d: "M171 115 C 176 122, 186 122, 192 116", stroke: "ink", width: 5 },
  { d: circle(204, 113, 6), fill: "pink", opacity: 0.7 },
  { d: circle(152, 114, 7), fill: "ink" },
  // a note and two sparkles
  { d: "M122 30 L122 56 M122 30 L140 26 L140 50", stroke: "ink", width: 5 },
  { d: circle(117, 56, 6.5), fill: "ink" },
  { d: circle(135, 50, 6.5), fill: "ink" },
  { d: "M30 40 L30 56 M22 48 L38 48", stroke: "green", width: 5 },
  { d: "M226 36 L226 50 M219 43 L233 43", stroke: "orange", width: 5 },
];

/** Small-size cut for favicons and app icons: bigger faces, heavier lines, no note or sparkles. */
export const MASCOT_SMALL: Part[] = [
  { d: "M112 142 C 114 164, 128 170, 128 186 C 128 170, 142 164, 144 142", stroke: "line", width: 10 },
  { d: "M128 186 C 113 167, 94 174, 97 191 C 100 206, 128 219, 128 226 C 128 219, 156 206, 159 191 C 162 174, 143 167, 128 186Z", fill: "pink", stroke: "ink", width: 10 },
  { d: circle(82, 112, 52), fill: "faceL" },
  { d: head(74, 104, 52), stroke: "ink", width: 13 },
  { d: circle(58, 100, 9), fill: "ink" },
  { d: circle(90, 98, 9), fill: "ink" },
  { d: circle(182, 112, 52), fill: "faceR" },
  { d: head(174, 104, 52), stroke: "ink", width: 13 },
  { d: circle(158, 98, 9), fill: "ink" },
  { d: circle(190, 100, 9), fill: "ink" },
  { d: circle(112, 136, 10), fill: "ink" },
  { d: circle(144, 136, 10), fill: "ink" },
];

// ------------------------------------------------------------------ lettering

/** Hand-lettered glyphs: path and advance width. Baseline y=70, x-height top ≈32. */
const GLYPHS: Record<string, [string, number]> = {
  s: ["M24 39 C 20 31, 6 31, 5 40 C 4 49, 23 47, 23 58 C 23 70, 6 71, 2 63", 28],
  o: ["M15 32 C 3 32, 1 50, 3 58 C 6 71, 25 72, 28 57 C 30 45, 26 31, 13 33", 32],
  m: ["M3 71 L3 34 M3 47 C 6 33, 20 30, 21 44 L21 71 M21 47 C 24 33, 39 30, 40 45 L40 71", 44],
  e: ["M4 52 L26 50 C 27 38, 18 31, 12 33 C 3 36, 1 52, 4 61 C 8 71, 21 72, 26 63", 30],
  w: ["M2 34 L11 70 L22 42 L33 70 L44 33", 47],
  h: ["M4 5 L4 71 M4 47 C 8 33, 25 30, 26 45 L26 71", 31],
  r: ["M4 71 L4 34 M4 49 C 8 36, 14 32, 21 34", 24],
  f: ["M19 9 C 12 3, 6 8, 7 20 L7 71 M0 36 L18 35", 22],
};
const LETTER_COLOURS = [BRAND.violet, BRAND.blue, BRAND.green, BRAND.pink, BRAND.orange, BRAND.purple];
const TILT = [-4, 3, -2, 4, -3, 2, -4, 3, -2, 3, -3, 2];
const BOUNCE = [0, -2, 1, -1, 2, 0, -2, 1, 0, -1, 1, 0];

export const LETTER_STROKE = 7;
/** Vertical extent of the lettering box (ascender to below the baseline). */
export const LETTER_BOX = { top: 0, height: 80 };

export type Letter = { d: string; x: number; dy: number; rot: number; cx: number; colour: string };
export type Lettering = { letters: Letter[]; dot: { cx: number; cy: number; r: number }; width: number };

/** Lay out "somewhere.fm" (or any text built from the glyph set; "." is the violet dot). */
export function layoutLettering(text = "somewhere.fm"): Lettering {
  const letters: Letter[] = [];
  let dot = { cx: 0, cy: 65, r: 6.5 };
  let x = 2;
  let ci = 0;
  [...text].forEach((ch, i) => {
    if (ch === ".") {
      dot = { cx: x + 7, cy: 65, r: 6.5 };
      x += 16;
      return;
    }
    const [d, w] = GLYPHS[ch];
    letters.push({ d, x, dy: BOUNCE[i % 12], rot: TILT[i % 12], cx: w / 2, colour: LETTER_COLOURS[ci++ % LETTER_COLOURS.length] });
    x += w + 5;
  });
  return { letters, dot, width: x - 3 };
}

export const LETTERING = layoutLettering();

// ------------------------------------------------------------------ svg strings (masters, icons)

export function partsSvg(parts: Part[], tone: Tone) {
  const c = paints(tone);
  return parts
    .map((p) => {
      const attrs = [`d="${p.d}"`, `fill="${p.fill ? c[p.fill] : "none"}"`];
      if (p.stroke) attrs.push(`stroke="${c[p.stroke]}"`, `stroke-width="${p.width ?? 6}"`, `stroke-linecap="round"`, `stroke-linejoin="round"`);
      if (p.opacity != null) attrs.push(`opacity="${p.opacity}"`);
      return `<path ${attrs.join(" ")}/>`;
    })
    .join("\n  ");
}

export function letteringSvg(tone: Tone, mono = false) {
  const ink = paints(tone).ink;
  const { letters, dot } = LETTERING;
  const body = letters.map(
    (l) =>
      `<g transform="translate(${l.x} ${l.dy}) rotate(${l.rot} ${l.cx} 52)"><path d="${l.d}" fill="none" stroke="${mono ? ink : l.colour}" stroke-width="${LETTER_STROKE}" stroke-linecap="round" stroke-linejoin="round"/></g>`,
  );
  body.push(`<circle cx="${dot.cx}" cy="${dot.cy}" r="${dot.r}" fill="${mono ? ink : paints(tone).line}"/>`);
  return body.join("\n  ");
}

// ------------------------------------------------------------------ canvas

export function drawParts(ctx: CanvasRenderingContext2D, parts: Part[], x: number, y: number, size: number, tone: Tone = "day") {
  const c = paints(tone);
  ctx.save();
  ctx.translate(x, y);
  ctx.scale(size / 256, size / 256);
  ctx.lineCap = "round";
  ctx.lineJoin = "round";
  for (const p of parts) {
    const path = new Path2D(p.d);
    ctx.globalAlpha = p.opacity ?? 1;
    if (p.fill) {
      ctx.fillStyle = c[p.fill];
      ctx.fill(path);
    }
    if (p.stroke) {
      ctx.strokeStyle = c[p.stroke];
      ctx.lineWidth = p.width ?? 6;
      ctx.stroke(path);
    }
  }
  ctx.restore();
}

/** Draw the lettering with its baseline at y and x-height ≈ xHeight px; returns the width used. */
export function drawLettering(ctx: CanvasRenderingContext2D, x: number, y: number, xHeight: number, tone: Tone = "day") {
  const k = xHeight / 36;
  ctx.save();
  ctx.translate(x, y - 70 * k);
  ctx.scale(k, k);
  ctx.lineCap = "round";
  ctx.lineJoin = "round";
  ctx.lineWidth = LETTER_STROKE;
  for (const l of LETTERING.letters) {
    ctx.save();
    ctx.translate(l.x + l.cx, l.dy + 52);
    ctx.rotate((l.rot * Math.PI) / 180);
    ctx.translate(-l.cx, -52);
    ctx.strokeStyle = l.colour;
    ctx.stroke(new Path2D(l.d));
    ctx.restore();
  }
  const { dot } = LETTERING;
  ctx.fillStyle = paints(tone).line;
  ctx.beginPath();
  ctx.arc(dot.cx, dot.cy, dot.r, 0, Math.PI * 2);
  ctx.fill();
  ctx.restore();
  return LETTERING.width * k;
}

/** Draw the lockup (mascot + lettering) with the lettering baseline at y; returns the width used. */
export function drawLockup(ctx: CanvasRenderingContext2D, x: number, y: number, fontSize: number, tone: Tone = "day") {
  const xHeight = fontSize * 0.7;
  const m = fontSize * 2.4;
  drawParts(ctx, MASCOT, x - m * 0.08, y - xHeight * 0.55 - m * 0.48, m, tone);
  const tx = x + m * 0.9;
  return tx + drawLettering(ctx, tx, y, xHeight, tone) - x;
}
