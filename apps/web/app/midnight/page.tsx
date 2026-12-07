"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import type { LivePoint, NearbyResponse, NearbyScope } from "@shared/api";
import { NetworkCanvas } from "@/components/network/NetworkCanvas";
import { Dot, ErrorNote, SimTag } from "@/components/shell/ui";
import { useEnsureSession, useHydrated, useReducedMotion } from "@/hooks/useSessionTools";
import { api, wsUrl } from "@/lib/api";
import { COMPONENT_LABELS, NODE_COLORS, hourLabel, pct } from "@/lib/format";
import { useSession } from "@/stores/session";

const MOODS = ["calm", "euphoric", "nostalgic", "restless", "heartbroken", "focused", "sleepy"];
const MODES = [
  { value: "same_frequency", label: "same frequency" },
  { value: "same_song", label: "same song" },
  { value: "same_artist", label: "same artist" },
  { value: "same_mood", label: "same mood" },
  { value: "after_midnight", label: "after midnight" },
  { value: "somewhere_else", label: "somewhere else" },
  { value: "surprise", label: "surprise me" },
];

const SCOPES: { value: NearbyScope; label: string }[] = [
  { value: "city", label: "your city" },
  { value: "elsewhere", label: "other cities" },
  { value: "taste", label: "same taste" },
];

// the closest listeners by taste, near you or anywhere; each one opens their shareable page
function Nearby({ token }: { token: string | null }) {
  const [scope, setScope] = useState<NearbyScope>("city");
  const q = useQuery({ queryKey: ["nearby", scope, token], queryFn: () => api<NearbyResponse>(`/api/v1/nearby?scope=${scope}&k=6`), enabled: !!token });
  return (
    <section className="mt-4 pt-3 border-t border-white/10" aria-label="people near you">
      <p className="meta">people near you{q.data?.city && scope === "city" ? ` · ${q.data.city}` : ""}</p>
      <div role="tablist" aria-label="nearby scope" className="mt-2 flex flex-wrap gap-1.5">
        {SCOPES.map((s) => <button key={s.value} type="button" role="tab" aria-selected={scope === s.value} className="chip" onClick={() => setScope(s.value)}>{s.label}</button>)}
      </div>
      {!token && <p className="muted text-[14px] mt-2">tune in or <Link href="/onboarding" className="underline">make a profile</Link> to see who listens like you.</p>}
      <ErrorNote error={q.error} />
      {q.data && q.data.items.length === 0 && <p className="muted text-[14px] mt-2">{scope === "city" ? "no one else in your city yet. add your city in settings, or look further out." : "no one yet."}</p>}
      <ul className="mt-2 space-y-1">
        {q.data?.items.map((r) => (
          <li key={r.user.id}>
            <Link href={`/u/${r.user.handle}`} className="flex items-center gap-3 px-2 py-2 rounded-lg hover:bg-white/5">
              <Dot color={r.user.color} size={10} />
              <span className="flex-1 min-w-0">
                <span className="block text-[14px] truncate">{r.user.alias}</span>
                <span className="block meta truncate">{r.user.city ?? "somewhere"}{r.user.simulated ? " · simulated" : ""}</span>
              </span>
              <span className="font-mono text-[12px]">{pct(r.similarity)}</span>
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}

interface Live { points: LivePoint[]; regions: { region: string; listeners: number }[]; count: number; simulated: number }

export default function Midnight() {
  const hydrated = useHydrated();
  const token = useSession((s) => s.token);
  const ensure = useEnsureSession();
  const reduced = useReducedMotion();
  const qc = useQueryClient();
  const [artist, setArtist] = useState("");
  const [title, setTitle] = useState("");
  const [mood, setMood] = useState<string | null>(null);
  const [mine, setMine] = useState<LivePoint | null>(null);
  const [mode, setMode] = useState("same_frequency");
  const [selected, setSelected] = useState<string | null>(null);
  const [liveCount, setLiveCount] = useState<number | null>(null);
  const [err, setErr] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  const live = useQuery({ queryKey: ["live"], queryFn: () => api<Live>("/api/v1/sessions/live"), refetchInterval: 20_000, enabled: hydrated });
  const matches = useQuery({
    queryKey: ["live-matches", mine?.session_id, mode],
    queryFn: () => api<{ items: LivePoint[] }>(`/api/v1/sessions/matches?session_id=${mine!.session_id}&mode=${mode}&k=12`),
    enabled: !!mine && !!token,
    retry: false,
  });

  // presence: heartbeat over a websocket, with live counts coming back
  useEffect(() => {
    if (!mine || !token) return;
    let ws: WebSocket | null = null;
    let beat = 0;
    try {
      ws = new WebSocket(wsUrl("/ws/presence", { token }));
      ws.onmessage = (ev) => {
        const m = JSON.parse(ev.data);
        if (m.type === "count") setLiveCount(m.listeners);
        if (m.type === "heartbeat" && !m.alive) setMine(null);
      };
      ws.onopen = () => {
        const send = () => ws?.readyState === 1 && ws.send(JSON.stringify({ type: "heartbeat", session_id: mine.session_id }));
        send();
        beat = window.setInterval(send, 45_000);
      };
    } catch {
      /* the REST heartbeat below still keeps the session alive */
    }
    const rest = window.setInterval(() => api(`/api/v1/sessions/${mine.session_id}/heartbeat`, { method: "POST" }).catch(() => setMine(null)), 90_000);
    return () => {
      clearInterval(beat);
      clearInterval(rest);
      ws?.close();
    };
  }, [mine, token]);

  // discovery: the server pushes refreshed matches; we refetch the detailed list
  useEffect(() => {
    if (!mine || !token) return;
    let ws: WebSocket | null = null;
    try {
      ws = new WebSocket(wsUrl("/ws/discovery", { token, session_id: mine.session_id, mode }));
      ws.onmessage = (ev) => {
        const m = JSON.parse(ev.data);
        if (m.type === "matches") qc.invalidateQueries({ queryKey: ["live-matches", mine.session_id, mode] });
        if (m.type === "ended") setMine(null);
      };
    } catch {
      /* polling via react-query still works */
    }
    return () => ws?.close();
  }, [mine, mode, token, qc]);

  const checkIn = async () => {
    setBusy(true);
    setErr(null);
    try {
      await ensure();
      const r = await api<{ session: LivePoint }>("/api/v1/sessions", { method: "POST", json: { artist, title, mood } });
      setMine(r.session);
      qc.invalidateQueries({ queryKey: ["live"] });
    } catch (e) {
      setErr(e);
    } finally {
      setBusy(false);
    }
  };

  const end = async () => {
    if (!mine) return;
    await api(`/api/v1/sessions/${mine.session_id}`, { method: "DELETE" }).catch(() => undefined);
    setMine(null);
    setSelected(null);
    qc.invalidateQueries({ queryKey: ["live"] });
  };

  const points = useMemo(() => {
    const pts = live.data?.points ?? [];
    return mine && !pts.some((p) => p.session_id === mine.session_id) ? [...pts, mine] : pts;
  }, [live.data, mine]);
  const matchScore = useMemo(() => new Map((matches.data?.items ?? []).map((m) => [m.session_id, m.score ?? 0])), [matches.data]);

  const nodes = useMemo(
    () =>
      points.map((p) => ({
        id: p.session_id,
        label: p.session_id === mine?.session_id ? "you" : (p.user.alias ?? "someone"),
        color: NODE_COLORS[p.user.color ?? "blue"],
        isViewer: p.session_id === mine?.session_id,
        similarity: matchScore.get(p.session_id) ?? null,
        rank: null,
        radius: p.session_id === mine?.session_id ? 11 : matchScore.has(p.session_id) ? 8 : 4.5,
      })),
    [points, mine, matchScore],
  );

  const links = useMemo(() => {
    const out: { source: string; target: string; similarity: number }[] = [];
    if (mine) for (const [sid, sc] of matchScore) out.push({ source: mine.session_id, target: sid, similarity: sc });
    // faint threads between strangers on the same artist right now
    const byArtist = new Map<string, string[]>();
    for (const p of points) byArtist.set(p.artist_name, [...(byArtist.get(p.artist_name) ?? []), p.session_id]);
    for (const ids of byArtist.values()) for (let i = 1; i < ids.length && i < 4; i++) out.push({ source: ids[0], target: ids[i], similarity: 0.5 });
    return out;
  }, [points, mine, matchScore]);

  const onSelect = useCallback((id: string | null) => setSelected(id), []);
  const sel = (matches.data?.items ?? []).find((m) => m.session_id === selected) ?? points.find((p) => p.session_id === selected) ?? null;

  return (
    <main className="fixed inset-0 overflow-hidden" data-testid="midnight" data-canvas>
      <h1 className="sr-only">midnight radio</h1>
      <NetworkCanvas nodes={nodes} links={links} viewerId={mine?.session_id ?? null} selectedId={selected} onSelect={onSelect} theme="midnight" reducedMotion={reduced} label="people listening right now" labelMinRadius={7} />

      <div className="fixed left-4 md:left-6 top-[64px] md:top-[88px] z-20 max-w-[300px] pointer-events-none">
        <p className="meta">midnight radio · right now</p>
        <p className="text-[22px] leading-tight tracking-[-0.03em] mt-1">{liveCount ?? live.data?.count ?? "…"} people are listening</p>
        {live.data && <p className="meta mt-1">{live.data.simulated} of them are simulated sessions from the demo world.</p>}
        <ul className="mt-2 meta space-y-0.5 hidden md:block">
          {live.data?.regions.slice(0, 5).map((r) => <li key={r.region}>{r.region} · {r.listeners}</li>)}
        </ul>
      </div>

      <aside className="paper fixed z-30 left-3 right-3 bottom-[76px] md:bottom-6 md:left-6 md:right-auto md:w-[360px] p-4 max-h-[56vh] overflow-auto">
        {!mine ? (
          <form onSubmit={(e) => { e.preventDefault(); checkIn(); }} className="space-y-3">
            <p className="text-[15px]">what are you listening to right now?</p>
            <p className="meta -mt-2">nothing plays here. you tell us the song; we find who else is up.</p>
            <div className="grid grid-cols-2 gap-2">
              <input aria-label="artist" className="field" placeholder="artist" required value={artist} onChange={(e) => setArtist(e.target.value)} maxLength={200} />
              <input aria-label="song" className="field" placeholder="song" required value={title} onChange={(e) => setTitle(e.target.value)} maxLength={300} />
            </div>
            <div role="group" aria-label="mood" className="flex flex-wrap gap-1.5">
              {MOODS.map((m) => <button key={m} type="button" className="chip" aria-pressed={mood === m} onClick={() => setMood(mood === m ? null : m)}>{m}</button>)}
            </div>
            <ErrorNote error={err} />
            <button className="btn btn-dark w-full" disabled={busy}>{busy ? "tuning in…" : "tune in"}</button>
            <p className="meta">your session disappears three minutes after your last heartbeat.</p>
          </form>
        ) : (
          <div>
            <div className="flex items-start justify-between gap-2">
              <div>
                <p className="meta">you&apos;re on</p>
                <p className="text-[15px]">{mine.track_title} <span className="muted">· {mine.artist_name}</span></p>
              </div>
              <button className="btn btn-ghost" onClick={end}>end session</button>
            </div>
            <div role="tablist" aria-label="match mode" className="mt-3 flex flex-wrap gap-1.5">
              {MODES.map((m) => <button key={m.value} role="tab" aria-selected={mode === m.value} className="chip" onClick={() => setMode(m.value)}>{m.label}</button>)}
            </div>
            <ErrorNote error={matches.error} />
            {matches.data && matches.data.items.length === 0 && <p className="muted text-[14px] mt-3">no one on this frequency right now. try another mode, or stay a while.</p>}
            <ul className="mt-3 space-y-1">
              {matches.data?.items.slice(0, 8).map((m) => (
                <li key={m.session_id}>
                  <button className={`w-full text-left flex items-center gap-3 px-2 py-2 rounded-lg ${selected === m.session_id ? "bg-white/10" : "hover:bg-white/5"}`} onClick={() => setSelected(m.session_id)}>
                    <Dot color={m.user.color ?? "blue"} size={10} />
                    <span className="flex-1 min-w-0">
                      <span className="block text-[14px] truncate">{m.user.alias ?? "someone"} <span className="muted">· {m.track_title}</span></span>
                      <span className="block meta truncate">{m.region} · {hourLabel(m.local_hour)} there</span>
                    </span>
                    <span className="font-mono text-[12px]">{pct(m.score)}</span>
                  </button>
                </li>
              ))}
            </ul>
          </div>
        )}
        <Nearby token={token} />
      </aside>

      {sel && (
        <aside className="paper fade-up fixed z-30 right-3 left-3 md:left-auto md:right-6 top-24 md:w-[320px] p-4" aria-live="polite">
          <div className="flex justify-between items-start gap-2">
            <p className="text-[16px] flex items-center gap-2"><Dot color={sel.user.color ?? "blue"} /> {sel.session_id === mine?.session_id ? "you" : (sel.user.alias ?? "someone")}</p>
            <button className="muted text-[13px]" onClick={() => setSelected(null)}>close</button>
          </div>
          <p className="mt-2 text-[15px]">{sel.track_title} <span className="muted">· {sel.artist_name}</span></p>
          <p className="meta mt-1">{sel.region ?? "somewhere"} · {hourLabel(sel.local_hour)} local{sel.mood ? ` · feeling ${sel.mood}` : ""}</p>
          <div className="mt-2"><SimTag on={sel.simulated} /></div>
          {sel.reasons && sel.reasons.length > 0 && <ul className="mt-3 text-[14px] space-y-1">{sel.reasons.map((r) => <li key={r}>{r}</li>)}</ul>}
          {sel.components && (
            <dl className="mt-3 grid grid-cols-2 gap-x-4 gap-y-1 text-[12px]">
              {Object.entries(sel.components).map(([k, v]) => (
                <div key={k} className="flex justify-between"><dt className="muted">{COMPONENT_LABELS[k] ?? k}</dt><dd className="font-mono">{v == null ? "—" : pct(v)}</dd></div>
              ))}
            </dl>
          )}
          {sel.user_id && sel.session_id !== mine?.session_id && <Link href={`/connection/${sel.user_id}`} className="btn btn-ghost mt-4 w-full">see their parallel life</Link>}
        </aside>
      )}
    </main>
  );
}
