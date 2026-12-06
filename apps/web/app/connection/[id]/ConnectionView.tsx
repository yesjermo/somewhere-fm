"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useState } from "react";
import type { CoincidenceResponse, PathResponse, SimilarityResponse, TimelineResponse } from "@shared/api";
import { ComponentBars } from "@/components/network/InfoPanel";
import { Compose } from "@/components/postcards/Compose";
import { Page } from "@/components/shell/AppShell";
import { Dot, ErrorNote, Loading, SimTag } from "@/components/shell/ui";
import { DualTimeline } from "@/components/timeline/DualTimeline";
import { useEnsureSession, useHydrated } from "@/hooks/useSessionTools";
import { api } from "@/lib/api";
import { label, pct, place } from "@/lib/format";
import { useSession } from "@/stores/session";

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="mt-12">
      <h2 className="meta mb-4">{title}</h2>
      {children}
    </section>
  );
}

function useConn<T>(what: string, id: string, token: string | null, enabled: boolean) {
  return useQuery({ queryKey: ["conn", what, id, token], queryFn: () => api<T>(`/api/v1/connections/${id}/${what}`), enabled });
}

export function ConnectionView() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const hydrated = useHydrated();
  const token = useSession((s) => s.token);
  const ensure = useEnsureSession();
  const [composing, setComposing] = useState(false);
  const [status, setStatus] = useState<string | null>(null);
  const [actErr, setActErr] = useState<unknown>(null);
  const [reporting, setReporting] = useState(false);
  const [reason, setReason] = useState("spam");
  const [details, setDetails] = useState("");

  const on = hydrated && !!id;
  const sim = useConn<SimilarityResponse>("similarity", id, token, on);
  const tl = useConn<TimelineResponse>("timeline", id, token, on);
  const co = useConn<CoincidenceResponse>("coincidences", id, token, on);
  const path = useConn<PathResponse>("path", id, token, on);

  const act = async (fn: () => Promise<string>) => {
    setActErr(null);
    try {
      await ensure();
      setStatus(await fn());
    } catch (e) {
      setActErr(e);
    }
  };

  if (sim.isLoading) return <Page><Loading>opening both histories…</Loading></Page>;
  if (sim.error) return <Page><ErrorNote error={sim.error} /><Link href="/parallel" className="link-underline text-[14px]">back to parallel lives</Link></Page>;
  if (!sim.data) return null;
  const s = sim.data;
  const u = s.user;
  const name = u.alias;
  const ex = s.explanation;

  return (
    <Page>
      <p className="meta">parallel lives · you × {name}</p>
      <div className="mt-3 flex items-start gap-4 fade-up">
        <span className="mt-3"><Dot color={u.color} size={18} /></span>
        <div className="flex-1">
          <h1 className="text-[clamp(28px,5vw,44px)] leading-[1.05] tracking-[-0.04em] font-medium">{label(u)}</h1>
          <p className="meta mt-1 flex items-center gap-2 flex-wrap">{place(u)}{u.university ? ` · ${u.university}` : ""} <SimTag on={u.simulated} /></p>
          {u.bio && <p className="mt-3 text-[15px] max-w-lg">“{u.bio}”</p>}
        </div>
        <div className="text-right">
          <p className="text-[48px] leading-none tracking-[-0.05em] font-medium">{pct(s.similarity)}</p>
          <p className="meta mt-1">resonance · {pct(s.coverage)} coverage</p>
        </div>
      </div>
      {s.low_confidence && <p className="meta mt-3">low confidence: you don&apos;t share enough data yet for this number to mean much.</p>}

      <ul className="mt-8 space-y-2 text-[17px] leading-snug max-w-xl">
        {ex.sentences.map((t) => <li key={t}>{t}</li>)}
      </ul>

      <div className="mt-6 flex flex-wrap gap-2">
        <button className="btn btn-dark" onClick={() => setComposing((v) => !v)}>{composing ? "close postcard" : "send a postcard"}</button>
        <button className="btn btn-ghost" onClick={() => act(async () => {
          const r = await api<{ status: string }>(`/api/v1/connections/${id}/save`, { method: "POST" });
          return r.status === "mutual" ? "you're connected." : "saved to your archive.";
        })}>save to archive</button>
        <button className="btn btn-ghost" onClick={() => setReporting((v) => !v)}>report</button>
        <button className="btn btn-ghost" onClick={() => {
          if (!confirm(`block ${name}? they won't appear for you again, and they can't send you postcards.`)) return;
          act(async () => {
            await api("/api/v1/block", { method: "POST", json: { target_id: id } });
            router.push("/parallel");
            return "blocked.";
          });
        }}>block</button>
      </div>
      {status && <p className="meta mt-2" role="status">{status}</p>}
      <ErrorNote error={actErr} />

      {reporting && (
        <form className="paper p-4 mt-4 space-y-3 max-w-md" onSubmit={(e) => {
          e.preventDefault();
          act(async () => {
            await api("/api/v1/report", { method: "POST", json: { target_id: id, reason, details: details || null } });
            setReporting(false);
            return "report sent. thank you. we review every one.";
          });
        }}>
          <label className="block text-[14px]">reason
            <select className="field mt-1" value={reason} onChange={(e) => setReason(e.target.value)}>
              {["spam", "harassment", "inappropriate", "underage", "impersonation", "other"].map((r) => <option key={r}>{r}</option>)}
            </select>
          </label>
          <label className="block text-[14px]">details (optional)
            <textarea className="field mt-1" maxLength={1000} value={details} onChange={(e) => setDetails(e.target.value)} />
          </label>
          <button className="btn btn-dark">send report</button>
        </form>
      )}

      {composing && (
        <div className="mt-4">
          <Compose recipientId={id} recipientName={name} suggestedArtist={ex.shared_artists[0]?.name} />
        </div>
      )}

      <Section title="why you resonate">
        <div className="grid md:grid-cols-2 gap-8">
          <ComponentBars components={s.components} weights={s.weights} />
          <div className="text-[14px] space-y-3">
            <p><span className="meta">you → them</span> {pct(s.directional.viewer_to_them)} · <span className="meta">them → you</span> {pct(s.directional.them_to_viewer)}</p>
            <p className="muted">the match is shown only when it works both ways: the final score is the harmonic mean of the two directions ({pct(s.mutual)}).</p>
            {ex.rare_overlaps.length > 0 && (
              <div>
                <p className="meta mb-1">rare artists you share</p>
                <ul className="flex flex-wrap gap-2">
                  {ex.rare_overlaps.slice(0, 6).map((a) => (
                    <li key={a.artist_id} className="chip">{a.name} <span className="meta">{(a.listener_share * 100).toFixed(1)}%</span></li>
                  ))}
                </ul>
              </div>
            )}
            {ex.shared_genres.length > 0 && <p><span className="meta">genres · </span>{ex.shared_genres.slice(0, 6).join(", ")}</p>}
            {(ex.peak.a || ex.peak.b) && <p><span className="meta">peak hours · </span>you: {ex.peak.a ?? "—"}, them: {ex.peak.b ?? "—"}</p>}
          </div>
        </div>
        <p className="meta mt-4">{s.disclaimer}</p>
      </Section>

      <Section title="two timelines">
        {tl.isLoading && <Loading />}
        {tl.data && <DualTimeline data={tl.data} theirName={name} />}
      </Section>

      {ex.discovery_coincidences.length > 0 && (
        <Section title="discovered around the same time">
          <ul className="grid sm:grid-cols-2 gap-2">
            {ex.discovery_coincidences.slice(0, 8).map((c) => (
              <li key={c.artist_id} className="paper px-4 py-3 text-[14px]">
                <span className="font-medium">{c.name}</span>
                <span className="block meta mt-0.5">{c.label}</span>
              </li>
            ))}
          </ul>
        </Section>
      )}

      <Section title="same song, same moment">
        {co.isLoading && <Loading />}
        {co.data && !co.data.available && <p className="muted text-[14px]">{co.data.reason}</p>}
        {co.data?.available && (
          <>
            <p className="text-[15px] max-w-xl">
              {co.data.observed === 0
                ? "you've never played the same song within ten minutes of each other."
                : `${co.data.observed} times you played the same song within ${co.data.window_minutes} minutes of each other. by chance we'd expect about ${co.data.expected_by_chance}.`}
            </p>
            {co.data.observed! > 0 && (
              <p className="meta mt-1">
                permutation test, {co.data.permutations} circular day-shifts: p ≈ {co.data.p_value}. {co.data.unusual ? "that's unusual." : "that could easily be chance."}
              </p>
            )}
            {co.data.note && <p className="meta mt-1">{co.data.note}</p>}
            <ul className="mt-4 space-y-2">
              {co.data.items.slice(0, 6).map((it) => (
                <li key={it.viewer_at} className="flex justify-between gap-4 text-[14px] border-b rule pb-2">
                  <span>{it.track} <span className="muted">· {it.artist}</span></span>
                  <span className="meta whitespace-nowrap">{it.viewer_at.slice(0, 10)} · {it.minutes_apart} min apart</span>
                </li>
              ))}
            </ul>
          </>
        )}
      </Section>

      <Section title="six degrees">
        {path.data?.hops ? (
          <ol className="flex flex-wrap items-center gap-2 text-[14px]">
            {path.data.path.map((p, i) => (
              <li key={`${p.label}-${i}`} className="flex items-center gap-2">
                <span className={`px-3 py-1.5 rounded-full border rule ${p.kind === "artist" ? "bg-[color-mix(in_srgb,var(--connection)_10%,transparent)]" : ""}`}>{p.label}</span>
                {i < path.data!.path.length - 1 && <span aria-hidden className="text-violet">—</span>}
              </li>
            ))}
          </ol>
        ) : (
          path.data && <p className="muted text-[14px]">no path through shared artists yet.</p>
        )}
      </Section>

      <p className="meta mt-12">model {s.model}. contact details are never shown here; they unlock only after you both accept a postcard.</p>
    </Page>
  );
}
