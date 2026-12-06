/*
 * Network engine: d3-force simulation + canvas renderer, independent of React.
 *
 * Preferred distance between two listeners follows their similarity:
 *   d_ij = d_min + (1 - S_ij)(d_max - d_min)
 * d3's link force applies a spring toward d_ij, many-body adds inverse-square-style
 * repulsion, collide prevents overlap, and velocity decay damps the integration.
 */
import {
  forceCollide,
  forceLink,
  forceManyBody,
  forceSimulation,
  forceX,
  forceY,
  type Simulation,
  type SimulationLinkDatum,
  type SimulationNodeDatum,
} from "d3-force";

export interface EngineNodeInput {
  id: string;
  label: string;
  color: string;
  isViewer?: boolean;
  similarity?: number | null;
  rank?: number | null;
  radius?: number;
}

export interface EngineLinkInput {
  source: string;
  target: string;
  similarity: number;
}

interface Node extends SimulationNodeDatum {
  id: string;
  label: string;
  color: string;
  isViewer: boolean;
  similarity: number;
  rank: number | null;
  r: number;
  phase: number;
  scale: number;
  alpha: number;
  hidden: boolean;
  pull: { x: number; y: number } | null;
}

interface Link extends SimulationLinkDatum<Node> {
  similarity: number;
  kind: "edge" | "viewer";
  visible: boolean;
}

export type Theme = "day" | "midnight";

interface Callbacks {
  onHover?: (id: string | null) => void;
  onSelect?: (id: string | null) => void;
}

const D_MIN = 70;
const D_MAX = 340;

function hash01(s: string, salt = 0) {
  let h = 2166136261 ^ salt;
  for (let i = 0; i < s.length; i++) {
    h ^= s.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  return ((h >>> 0) % 100000) / 100000;
}

export function preferredDistance(s: number, dMin = D_MIN, dMax = D_MAX) {
  const c = Math.max(0, Math.min(1, s));
  return dMin + (1 - c) * (dMax - dMin);
}

export class NetworkEngine {
  private canvas: HTMLCanvasElement;
  private ctx: CanvasRenderingContext2D;
  private dpr = 1;
  private width = 0;
  private height = 0;
  private sim: Simulation<Node, Link>;
  private nodes: Node[] = [];
  private links: Link[] = [];
  private byId = new Map<string, Node>();
  private viewerId: string | null = null;
  private transform = { k: 1, x: 0, y: 0 };
  private target = { k: 1, x: 0, y: 0 };
  private hoverId: string | null = null;
  private selectedId: string | null = null;
  private lineStart = 0;
  private cursor = { x: 0, y: 0, active: false };
  private pointers = new Map<number, { x: number; y: number }>();
  private drag: { node: Node | null; startX: number; startY: number; moved: boolean; lastX: number; lastY: number } | null = null;
  private pinchDist = 0;
  private theme: Theme = "day";
  private themeMix = 0;
  private paused = false;
  private reducedMotion = false;
  private raf = 0;
  private grain: CanvasPattern | null = null;
  private revealAt = -1;
  private revealIds = new Set<string>();
  private dimOthers = false;
  private cb: Callbacks;
  private maxEdges = 140;
  private labelMinR = 0;
  private t0 = performance.now();
  private ro: ResizeObserver | null = null;
  private timers: number[] = [];
  private fontFamily = "Helvetica Neue, Arial, sans-serif";

  constructor(canvas: HTMLCanvasElement, cb: Callbacks = {}, opts: { reducedMotion?: boolean } = {}) {
    this.canvas = canvas;
    const ctx = canvas.getContext("2d");
    if (!ctx) throw new Error("canvas 2d unavailable");
    this.ctx = ctx;
    this.cb = cb;
    this.reducedMotion = !!opts.reducedMotion;
    this.fontFamily = getComputedStyle(canvas).fontFamily || this.fontFamily;
    this.sim = forceSimulation<Node, Link>([])
      .velocityDecay(0.32)
      .alphaDecay(0.02)
      .force("charge", forceManyBody<Node>().strength(-70).distanceMax(420))
      .force("collide", forceCollide<Node>().radius((n) => n.r + 16).strength(0.8))
      .force("x", forceX<Node>(0).strength(0.012))
      .force("y", forceY<Node>(0).strength(0.016))
      .force("organic", (alpha: number) => this.organicForce(alpha))
      .stop();
    this.makeGrain();
    this.bind();
    this.resize();
    this.loop();
  }

  // ------------------------------------------------------------------ data
  setData(nodes: EngineNodeInput[], links: EngineLinkInput[], requestedViewer: string | null) {
    const old = this.byId;
    // a viewer that isn't among the nodes (e.g. a session not yet in the live list) is ignored
    const viewerId = requestedViewer && nodes.some((n) => n.id === requestedViewer) ? requestedViewer : null;
    this.viewerId = viewerId;
    this.nodes = nodes.map((n): Node => {
      const prev = old.get(n.id);
      const angle = hash01(n.id, 1) * Math.PI * 2;
      const dist = preferredDistance(n.similarity ?? 0.2) * (0.8 + hash01(n.id, 2) * 0.5);
      const isViewer = !!n.isViewer;
      return {
        id: n.id,
        label: n.label,
        color: n.color,
        isViewer,
        similarity: n.similarity ?? 0,
        rank: n.rank ?? null,
        r: n.radius ?? (isViewer ? 13 : n.rank && n.rank <= 6 ? 10 : 6 + hash01(n.id, 3) * 3),
        phase: hash01(n.id, 4) * Math.PI * 2,
        scale: prev?.scale ?? (this.reducedMotion ? 1 : 0.2),
        alpha: prev?.alpha ?? (this.reducedMotion ? 1 : 0),
        hidden: false,
        x: prev?.x ?? (isViewer ? 0 : Math.cos(angle) * dist),
        y: prev?.y ?? (isViewer ? 0 : Math.sin(angle) * dist),
        vx: prev?.vx ?? 0,
        vy: prev?.vy ?? 0,
        pull: null,
      };
    });
    this.byId = new Map(this.nodes.map((n) => [n.id, n]));
    const edges = links
      .filter((l) => this.byId.has(l.source) && this.byId.has(l.target))
      .map((l) => ({
        source: l.source,
        target: l.target,
        similarity: l.similarity,
        kind: l.source === viewerId || l.target === viewerId ? "viewer" : "edge",
        visible: true,
      })) as unknown as Link[];
    // invisible springs from the viewer to everyone: similar listeners settle closer
    if (viewerId) {
      const linked = new Set<string>();
      for (const e of edges) if (e.kind === "viewer") linked.add(String(e.source) === viewerId ? String(e.target) : String(e.source));
      for (const n of this.nodes) {
        if (n.isViewer || linked.has(n.id)) continue;
        edges.push({ source: viewerId, target: n.id, similarity: n.similarity, kind: "viewer", visible: false } as unknown as Link);
      }
    }
    this.links = edges;
    this.sim.nodes(this.nodes);
    this.sim.force(
      "link",
      forceLink<Node, Link>(this.links)
        .id((n) => n.id)
        .distance((l) => preferredDistance(l.similarity))
        .strength((l) => (l.kind === "viewer" ? (l.visible ? 0.22 : 0.06) : 0.03 + 0.2 * l.similarity)),
    );
    if (this.hoverId && !this.byId.has(this.hoverId)) this.hoverId = null;
    if (this.selectedId && !this.byId.has(this.selectedId)) this.selectedId = null;
    this.sim.alpha(old.size ? 0.5 : 1);
    if (this.reducedMotion) for (let i = 0; i < 300; i++) this.sim.tick();
  }

  // ------------------------------------------------------------- controls
  select(id: string | null, opts: { pan?: boolean; silent?: boolean } = {}) {
    for (const n of this.nodes) n.pull = null;
    this.selectedId = id;
    this.lineStart = performance.now();
    const n = id ? this.byId.get(id) : undefined;
    const v = this.viewerId ? this.byId.get(this.viewerId) : undefined;
    if (n && v && !n.isViewer) {
      // the chosen listener drifts toward a comfortable spot beside you
      const ang = Math.atan2((n.y ?? 0) - (v.y ?? 0), (n.x ?? 0) - (v.x ?? 0));
      n.pull = { x: (v.x ?? 0) + Math.cos(ang) * 150, y: (v.y ?? 0) + Math.sin(ang) * 150 };
      this.sim.alpha(Math.max(this.sim.alpha(), 0.3));
      if (opts.pan !== false) this.focusPoint(((v.x ?? 0) + n.pull.x) / 2, ((v.y ?? 0) + n.pull.y) / 2);
    }
    if (!opts.silent) this.cb.onSelect?.(id);
  }

  hover(id: string | null) {
    if (id === this.hoverId) return;
    this.hoverId = id;
    this.cb.onHover?.(id);
  }

  zoomBy(f: number) {
    this.zoomAround(this.width / 2, this.height / 2, f);
  }

  reset() {
    this.target = { k: this.fitScale(), x: this.width / 2, y: this.height / 2 };
  }

  centerOn(id: string) {
    const n = this.byId.get(id);
    if (n) this.focusPoint(n.x ?? 0, n.y ?? 0);
  }

  /** Only label nodes at least this big (the viewer, focus and selection are always labelled). */
  setLabelMinRadius(r: number) {
    this.labelMinR = r;
  }

  setPaused(p: boolean) {
    this.paused = p;
  }

  setReducedMotion(r: boolean) {
    this.reducedMotion = r;
    if (r)
      for (const n of this.nodes) {
        n.scale = 1;
        n.alpha = 1;
      }
  }

  setTheme(t: Theme) {
    this.theme = t;
    if (this.reducedMotion) this.themeMix = t === "midnight" ? 1 : 0;
  }

  setFilter(f: ((id: string) => boolean) | null) {
    for (const n of this.nodes) n.hidden = f ? !n.isViewer && !f(n.id) : false;
  }

  reheat() {
    for (const n of this.nodes) {
      if (n.isViewer) continue;
      const a = hash01(n.id, Math.floor(performance.now())) * Math.PI * 2;
      n.vx = Math.cos(a) * 6;
      n.vy = Math.sin(a) * 6;
    }
    this.sim.alpha(0.9);
  }

  /** Match reveal: muted network, your circle appears, lines extend, the best match approaches. */
  reveal(bestId: string | null, topIds: string[]) {
    this.timers.forEach(clearTimeout);
    this.revealAt = performance.now();
    this.revealIds = new Set(topIds);
    this.dimOthers = false;
    this.selectedId = null;
    for (const n of this.nodes) if (n.isViewer) n.scale = 0;
    this.sim.alpha(0.9);
    const later = (ms: number, fn: () => void) => this.timers.push(window.setTimeout(fn, this.reducedMotion ? 0 : ms));
    later(1000, () => bestId && this.select(bestId, { silent: true }));
    later(1250, () => (this.dimOthers = true));
    later(1500, () => {
      this.revealAt = -1;
      if (bestId) this.cb.onSelect?.(bestId);
    });
  }

  clearReveal() {
    this.revealAt = -1;
    this.dimOthers = false;
    this.revealIds.clear();
  }

  screenPosition(id: string) {
    const n = this.byId.get(id);
    if (!n) return null;
    return { x: (n.x ?? 0) * this.transform.k + this.transform.x, y: (n.y ?? 0) * this.transform.k + this.transform.y };
  }

  destroy() {
    cancelAnimationFrame(this.raf);
    this.timers.forEach(clearTimeout);
    this.sim.stop();
    this.unbind();
  }

  resize() {
    const rect = this.canvas.getBoundingClientRect();
    if (rect.width === 0 || rect.height === 0) return;
    this.dpr = Math.min(window.devicePixelRatio || 1, 2);
    const firstFit = this.width === 0;
    const dx = rect.width / 2 - this.width / 2;
    const dy = rect.height / 2 - this.height / 2;
    this.width = rect.width;
    this.height = rect.height;
    this.canvas.width = Math.round(rect.width * this.dpr);
    this.canvas.height = Math.round(rect.height * this.dpr);
    if (firstFit) {
      this.transform = { k: this.fitScale(), x: rect.width / 2, y: rect.height / 2 };
      this.target = { ...this.transform };
    } else {
      this.target.x += dx;
      this.target.y += dy;
      this.transform.x += dx;
      this.transform.y += dy;
    }
  }

  // --------------------------------------------------------------- forces
  private organicForce(alpha: number) {
    const t = (performance.now() - this.t0) / 1000;
    const motion = this.reducedMotion || this.paused ? 0 : 1;
    for (const n of this.nodes) {
      if (n.isViewer && n.fx == null) {
        n.vx = (n.vx ?? 0) - (n.x ?? 0) * 0.08 * Math.max(alpha, 0.05);
        n.vy = (n.vy ?? 0) - (n.y ?? 0) * 0.08 * Math.max(alpha, 0.05);
        continue;
      }
      if (n.pull) {
        n.vx = (n.vx ?? 0) + (n.pull.x - (n.x ?? 0)) * 0.05;
        n.vy = (n.vy ?? 0) + (n.pull.y - (n.y ?? 0)) * 0.05;
      }
      if (motion) {
        n.vx = (n.vx ?? 0) + Math.sin(t * 0.45 + n.phase) * 0.018;
        n.vy = (n.vy ?? 0) + Math.cos(t * 0.38 + n.phase * 1.3) * 0.018;
      }
    }
    if (motion && this.cursor.active && !this.drag?.node) {
      // cursor displacement: nearby circles lean away, springs bring them back
      const cx = (this.cursor.x - this.transform.x) / this.transform.k;
      const cy = (this.cursor.y - this.transform.y) / this.transform.k;
      const R = 90 / this.transform.k;
      for (const n of this.nodes) {
        if (n.isViewer || n.id === this.hoverId) continue;
        const dx = (n.x ?? 0) - cx;
        const dy = (n.y ?? 0) - cy;
        const d = Math.hypot(dx, dy);
        if (d > 0.01 && d < R) {
          const f = (1 - d / R) * 0.35;
          n.vx = (n.vx ?? 0) + (dx / d) * f;
          n.vy = (n.vy ?? 0) + (dy / d) * f;
        }
      }
    }
    for (const n of this.nodes) {
      const sp = Math.hypot(n.vx ?? 0, n.vy ?? 0);
      if (sp > 14) {
        n.vx = ((n.vx ?? 0) / sp) * 14;
        n.vy = ((n.vy ?? 0) / sp) * 14;
      }
    }
  }

  // --------------------------------------------------------------- render
  private loop = () => {
    this.raf = requestAnimationFrame(this.loop);
    if (!this.paused) {
      this.sim.alphaTarget(this.reducedMotion ? 0 : 0.012);
      if (this.sim.alpha() > 0.001) this.sim.tick();
    }
    const ease = this.reducedMotion ? 1 : 0.14;
    this.transform.k += (this.target.k - this.transform.k) * ease;
    this.transform.x += (this.target.x - this.transform.x) * ease;
    this.transform.y += (this.target.y - this.transform.y) * ease;
    const tm = this.theme === "midnight" ? 1 : 0;
    this.themeMix += (tm - this.themeMix) * (this.reducedMotion ? 1 : 0.06);
    this.draw();
  };

  private related(): Set<string> {
    const focus = this.hoverId ?? this.selectedId;
    const s = new Set<string>();
    if (!focus) return s;
    s.add(focus);
    if (this.viewerId) s.add(this.viewerId);
    for (const l of this.links) {
      if (!l.visible) continue;
      const a = (l.source as Node).id;
      const b = (l.target as Node).id;
      if (a === focus) s.add(b);
      if (b === focus) s.add(a);
    }
    return s;
  }

  private draw() {
    const { ctx, dpr, transform: tr } = this;
    const now = performance.now();
    const mid = this.themeMix;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, this.width, this.height);
    ctx.save();
    ctx.translate(tr.x, tr.y);
    ctx.scale(tr.k, tr.k);

    const focus = this.hoverId ?? this.selectedId;
    const rel = this.related();
    const revealing = this.revealAt >= 0;
    const revealT = revealing ? Math.min(1, (now - this.revealAt) / 1500) : 1;

    // ---- edges
    let drawn = 0;
    ctx.lineCap = "round";
    const visible = this.links.filter((l) => l.visible).sort((a, b) => b.similarity - a.similarity);
    for (const l of visible) {
      if (drawn >= this.maxEdges) break;
      const a = l.source as Node;
      const b = l.target as Node;
      if (a.hidden || b.hidden) continue;
      const active = focus != null && (a.id === focus || b.id === focus);
      const isSelectedLine = this.selectedId != null && l.kind === "viewer" && (a.id === this.selectedId || b.id === this.selectedId);
      if (isSelectedLine) continue; // drawn below with its own animation
      if (revealing && l.kind === "viewer") {
        const k = this.revealIds.has(a.id) || this.revealIds.has(b.id) ? Math.max(0, (revealT - 0.45) / 0.35) : 0;
        if (k > 0) {
          this.segment(a, b, Math.min(1, k), 1, `rgba(121,84,236,${0.55 * Math.min(1, k)})`, mid);
          drawn++;
        }
        continue;
      }
      let alpha = active ? 0.85 : 0.1 + l.similarity * 0.25;
      if (focus && !active) alpha *= 0.4;
      const color =
        active || l.kind === "viewer"
          ? `rgba(121,84,236,${alpha})`
          : mid > 0.5
            ? `rgba(242,242,238,${alpha * 0.6})`
            : `rgba(34,34,34,${alpha * 0.55})`;
      this.segment(a, b, 1, active ? 2 : 1, color, mid);
      drawn++;
    }
    // selected connection: animated draw, then a gentle travelling pulse
    if (this.selectedId && this.viewerId) {
      const a = this.byId.get(this.viewerId);
      const b = this.byId.get(this.selectedId);
      if (a && b && !b.isViewer) {
        const p = this.reducedMotion ? 1 : Math.min(1, (now - this.lineStart) / 600);
        const e = 1 - Math.pow(1 - p, 3);
        this.segment(a, b, e, 2, "rgba(121,84,236,0.95)", mid);
        if (p >= 1 && !this.reducedMotion) {
          const q = ((now - this.lineStart - 600) / 1800) % 1;
          const x = (a.x ?? 0) + ((b.x ?? 0) - (a.x ?? 0)) * q;
          const y = (a.y ?? 0) + ((b.y ?? 0) - (a.y ?? 0)) * q;
          ctx.fillStyle = `rgba(121,84,236,${0.9 * Math.sin(q * Math.PI)})`;
          ctx.beginPath();
          ctx.arc(x, y, 2.6 / Math.sqrt(tr.k), 0, Math.PI * 2);
          ctx.fill();
        }
      }
    }

    // ---- nodes
    for (const n of this.nodes) {
      let ta = n.hidden ? 0 : 1;
      if ((focus || this.dimOthers) && !rel.has(n.id)) ta = n.hidden ? 0 : 0.3;
      if (revealing && !n.isViewer && !this.revealIds.has(n.id)) ta = Math.min(ta, 0.3);
      let ts = 1;
      if (n.id === this.hoverId) ts = 1.15;
      if (n.isViewer && revealing) ts = Math.min(1, revealT / 0.25);
      const k = this.reducedMotion ? 1 : 0.2;
      n.alpha += (ta - n.alpha) * k;
      n.scale += (ts - n.scale) * k;
      if (n.alpha < 0.02) continue;
      const r = n.r * n.scale * (1 - mid * 0.45);
      ctx.globalAlpha = n.alpha;
      if (mid > 0.05) {
        ctx.shadowColor = n.color;
        ctx.shadowBlur = 16 * mid;
      }
      ctx.fillStyle = n.color;
      ctx.beginPath();
      ctx.arc(n.x ?? 0, n.y ?? 0, Math.max(0.1, r), 0, Math.PI * 2);
      ctx.fill();
      ctx.shadowBlur = 0;
      if (n.isViewer || n.id === this.selectedId) {
        ctx.strokeStyle = mid > 0.5 ? "rgba(242,242,238,0.9)" : "rgba(34,34,34,0.85)";
        ctx.lineWidth = 1.2 / tr.k;
        ctx.beginPath();
        ctx.arc(n.x ?? 0, n.y ?? 0, Math.max(0.1, r) + 4, 0, Math.PI * 2);
        ctx.stroke();
      }
    }
    ctx.globalAlpha = 1;
    ctx.restore();

    // ---- grain on everything drawn so far (paper print feel)
    if (this.grain && mid < 0.5) {
      ctx.save();
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.globalCompositeOperation = "source-atop";
      ctx.globalAlpha = 0.22;
      ctx.fillStyle = this.grain;
      ctx.fillRect(0, 0, this.width, this.height);
      ctx.restore();
    }

    this.drawLabels(rel, focus);
  }

  private segment(a: Node, b: Node, progress: number, width: number, color: string, mid: number) {
    const { ctx } = this;
    const ax = a.x ?? 0;
    const ay = a.y ?? 0;
    const bx = ax + ((b.x ?? 0) - ax) * progress;
    const by = ay + ((b.y ?? 0) - ay) * progress;
    ctx.strokeStyle = color;
    ctx.lineWidth = width / this.transform.k;
    if (mid > 0.5) ctx.globalCompositeOperation = "lighter";
    ctx.beginPath();
    ctx.moveTo(ax, ay);
    ctx.lineTo(bx, by);
    ctx.stroke();
    ctx.globalCompositeOperation = "source-over";
  }

  private drawLabels(rel: Set<string>, focus: string | null) {
    const { ctx, dpr, transform: tr } = this;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.font = `12px ${this.fontFamily}`;
    ctx.textBaseline = "middle";
    const placed: { x: number; y: number; w: number; h: number }[] = [];
    const priority = (n: Node) =>
      (n.id === focus ? 1000 : 0) + (n.id === this.selectedId ? 900 : 0) + (n.isViewer ? 800 : 0) + (n.rank ? 100 - n.rank : 0) + n.r;
    const order = this.nodes.filter((n) => n.alpha > 0.25 && !n.hidden).sort((a, b) => priority(b) - priority(a));
    const mid = this.themeMix > 0.5;
    for (const n of order) {
      const sx = (n.x ?? 0) * tr.k + tr.x;
      const sy = (n.y ?? 0) * tr.k + tr.y;
      if (sx < -40 || sy < -20 || sx > this.width + 40 || sy > this.height + 20) continue;
      const text = n.isViewer ? "you" : n.label;
      const w = ctx.measureText(text).width;
      const h = 14;
      const r = n.r * n.scale * tr.k + 6;
      const tries = [
        { x: sx + r, y: sy - h / 2 },
        { x: sx - r - w, y: sy - h / 2 },
        { x: sx - w / 2, y: sy + r - 2 },
        { x: sx - w / 2, y: sy - r - h + 2 },
      ];
      const important = n.id === focus || n.id === this.selectedId || n.isViewer;
      if (!important && n.r < this.labelMinR) continue;
      let spot = tries.find((p) => !placed.some((q) => p.x < q.x + q.w + 4 && p.x + w + 4 > q.x && p.y < q.y + q.h && p.y + h > q.y));
      if (!spot && important) spot = tries[0];
      if (!spot) continue; // label collision avoidance: skip, hover still reveals it
      placed.push({ x: spot.x, y: spot.y, w, h });
      const dim = focus && !rel.has(n.id) ? 0.35 : 1;
      ctx.globalAlpha = Math.min(1, n.alpha) * dim;
      ctx.fillStyle = mid ? "#F2F2EE" : n.id === focus || n.isViewer ? "#222222" : "#656565";
      ctx.fillText(text, spot.x, spot.y + h / 2);
    }
    ctx.globalAlpha = 1;
  }

  private makeGrain() {
    const c = document.createElement("canvas");
    c.width = c.height = 96;
    const g = c.getContext("2d");
    if (!g) return;
    const img = g.createImageData(96, 96);
    let seed = 7;
    for (let i = 0; i < img.data.length; i += 4) {
      seed = (seed * 16807) % 2147483647;
      const v = seed % 255;
      img.data[i] = img.data[i + 1] = img.data[i + 2] = v;
      img.data[i + 3] = 40;
    }
    g.putImageData(img, 0, 0);
    this.grain = this.ctx.createPattern(c, "repeat");
  }

  // ----------------------------------------------------------- interaction
  private fitScale() {
    const short = Math.min(this.width, this.height);
    return Math.max(0.45, Math.min(1.15, short / 820));
  }

  private focusPoint(wx: number, wy: number) {
    const mobile = this.width < 768;
    const anchorX = mobile ? this.width / 2 : this.width * 0.58;
    const anchorY = mobile ? this.height * 0.36 : this.height * 0.48;
    this.target.x = anchorX - wx * this.target.k;
    this.target.y = anchorY - wy * this.target.k;
  }

  private zoomAround(sx: number, sy: number, f: number) {
    const k = Math.max(0.35, Math.min(3.2, this.target.k * f));
    const wx = (sx - this.target.x) / this.target.k;
    const wy = (sy - this.target.y) / this.target.k;
    this.target = { k, x: sx - wx * k, y: sy - wy * k };
  }

  private local(e: PointerEvent | WheelEvent) {
    const r = this.canvas.getBoundingClientRect();
    return { x: e.clientX - r.left, y: e.clientY - r.top };
  }

  private hit(sx: number, sy: number): Node | null {
    const wx = (sx - this.transform.x) / this.transform.k;
    const wy = (sy - this.transform.y) / this.transform.k;
    let best: Node | null = null;
    let bestD = Infinity;
    for (const n of this.nodes) {
      if (n.hidden || n.alpha < 0.1) continue;
      const d = Math.hypot((n.x ?? 0) - wx, (n.y ?? 0) - wy);
      const reach = n.r * n.scale + Math.max(8, 14 / this.transform.k);
      if (d < reach && d < bestD) {
        best = n;
        bestD = d;
      }
    }
    return best;
  }

  private onDown = (e: PointerEvent) => {
    this.canvas.setPointerCapture(e.pointerId);
    const p = this.local(e);
    this.pointers.set(e.pointerId, p);
    if (this.pointers.size === 2) {
      const [a, b] = [...this.pointers.values()];
      this.pinchDist = Math.hypot(a.x - b.x, a.y - b.y);
      if (this.drag?.node) {
        this.drag.node.fx = null;
        this.drag.node.fy = null;
      }
      this.drag = null;
      return;
    }
    const node = this.hit(p.x, p.y);
    this.drag = { node, startX: p.x, startY: p.y, lastX: p.x, lastY: p.y, moved: false };
    if (node) {
      node.fx = node.x;
      node.fy = node.y;
    }
  };

  private onMove = (e: PointerEvent) => {
    const p = this.local(e);
    this.cursor = { x: p.x, y: p.y, active: e.pointerType === "mouse" };
    if (this.pointers.has(e.pointerId)) this.pointers.set(e.pointerId, p);
    if (this.pointers.size === 2) {
      const [a, b] = [...this.pointers.values()];
      const d = Math.hypot(a.x - b.x, a.y - b.y);
      if (this.pinchDist > 0) this.zoomAround((a.x + b.x) / 2, (a.y + b.y) / 2, d / this.pinchDist);
      this.pinchDist = d;
      return;
    }
    if (this.drag) {
      const dx = p.x - this.drag.lastX;
      const dy = p.y - this.drag.lastY;
      if (Math.hypot(p.x - this.drag.startX, p.y - this.drag.startY) > 4) this.drag.moved = true;
      this.drag.lastX = p.x;
      this.drag.lastY = p.y;
      if (this.drag.node && this.drag.moved) {
        this.drag.node.fx = (p.x - this.transform.x) / this.transform.k;
        this.drag.node.fy = (p.y - this.transform.y) / this.transform.k;
        this.sim.alpha(Math.max(this.sim.alpha(), 0.25));
      } else if (!this.drag.node && this.drag.moved) {
        this.target.x += dx;
        this.target.y += dy;
        this.transform.x += dx;
        this.transform.y += dy;
      }
      if (this.drag.moved) this.canvas.style.cursor = "grabbing";
      return;
    }
    const n = this.hit(p.x, p.y);
    this.canvas.style.cursor = n ? "pointer" : "grab";
    this.hover(n ? n.id : null);
  };

  private onUp = (e: PointerEvent) => {
    this.pointers.delete(e.pointerId);
    if (this.pointers.size < 2) this.pinchDist = 0;
    const d = this.drag;
    this.drag = null;
    this.canvas.style.cursor = "grab";
    if (!d) return;
    if (d.node) {
      d.node.fx = null; // released: springs pull it home
      d.node.fy = null;
      this.sim.alpha(Math.max(this.sim.alpha(), 0.3));
      if (!d.moved) this.select(d.node.isViewer ? null : d.node.id);
    } else if (!d.moved) {
      this.select(null);
    }
  };

  private onLeave = () => {
    this.cursor.active = false;
    if (!this.drag) this.hover(null);
  };

  private onWheel = (e: WheelEvent) => {
    e.preventDefault();
    const p = this.local(e);
    this.zoomAround(p.x, p.y, Math.exp(-e.deltaY * 0.0015));
  };

  private bind() {
    const c = this.canvas;
    c.style.touchAction = "none";
    c.style.cursor = "grab";
    c.addEventListener("pointerdown", this.onDown);
    c.addEventListener("pointermove", this.onMove);
    c.addEventListener("pointerup", this.onUp);
    c.addEventListener("pointercancel", this.onUp);
    c.addEventListener("pointerleave", this.onLeave);
    c.addEventListener("wheel", this.onWheel, { passive: false });
    this.ro = new ResizeObserver(() => this.resize());
    this.ro.observe(c);
  }

  private unbind() {
    const c = this.canvas;
    c.removeEventListener("pointerdown", this.onDown);
    c.removeEventListener("pointermove", this.onMove);
    c.removeEventListener("pointerup", this.onUp);
    c.removeEventListener("pointercancel", this.onUp);
    c.removeEventListener("pointerleave", this.onLeave);
    c.removeEventListener("wheel", this.onWheel);
    this.ro?.disconnect();
  }
}
