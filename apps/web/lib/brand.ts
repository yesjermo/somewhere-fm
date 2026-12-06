/** The somewhere.fm mark, shared by the React logo and the canvas posters.
 * Master artwork: packages/design-system/brand/. Geometry is in a 256×256 box. */

export const MARK = {
  line: "M161.8 79.7 A36 36 0 1 0 128 128 A36 36 0 1 1 94.2 176.3",
  dots: [
    [161.8, 79.7],
    [94.2, 176.3],
  ] as const,
  stroke: 20,
  dotR: 17,
};

export const BRAND = { violet: "#7954EC", violetSoft: "#9B80F2", ink: "#222222", paper: "#F8F8F4", night: "#111218", nightInk: "#F2F2EE" };

/** Draw the mark at (x, y) with the given box size. */
export function drawMark(ctx: CanvasRenderingContext2D, x: number, y: number, size: number, tone: "day" | "midnight" = "day") {
  const s = size / 256;
  ctx.save();
  ctx.translate(x, y);
  ctx.scale(s, s);
  ctx.strokeStyle = tone === "day" ? BRAND.violet : BRAND.violetSoft;
  ctx.lineWidth = MARK.stroke;
  ctx.lineCap = "round";
  ctx.stroke(new Path2D(MARK.line));
  ctx.fillStyle = tone === "day" ? BRAND.ink : BRAND.nightInk;
  for (const [cx, cy] of MARK.dots) {
    ctx.beginPath();
    ctx.arc(cx, cy, MARK.dotR, 0, Math.PI * 2);
    ctx.fill();
  }
  ctx.restore();
}

/** Draw the lockup (mark + "somewhere•fm"), text baseline at y; returns the width used. */
export function drawLockup(ctx: CanvasRenderingContext2D, x: number, y: number, fontSize: number, font: string, tone: "day" | "midnight" = "day") {
  const markSize = fontSize * 2;
  drawMark(ctx, x - markSize * 0.27, y - fontSize * 0.36 - markSize / 2, markSize, tone);
  const ink = tone === "day" ? BRAND.ink : BRAND.nightInk;
  ctx.save();
  ctx.font = `500 ${fontSize}px ${font}`;
  ctx.fillStyle = ink;
  const tx = x + fontSize * 1.25;
  ctx.fillText("somewhere", tx, y);
  const w1 = ctx.measureText("somewhere").width;
  const r = fontSize * 0.1;
  ctx.fillStyle = tone === "day" ? BRAND.violet : BRAND.violetSoft;
  ctx.beginPath();
  ctx.arc(tx + w1 + r * 1.5, y - r, r, 0, Math.PI * 2);
  ctx.fill();
  ctx.fillStyle = ink;
  ctx.fillText("fm", tx + w1 + r * 3, y);
  const end = tx + w1 + r * 3 + ctx.measureText("fm").width;
  ctx.restore();
  return end - x;
}
