"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useState } from "react";
import type { Me } from "@shared/api";
import { Page, PageTitle } from "@/components/shell/AppShell";
import { Dot, ErrorNote, Loading, RequireSession } from "@/components/shell/ui";
import { api } from "@/lib/api";
import { parseOcrLines } from "@/lib/ocr";
import { useSession } from "@/stores/session";

interface ImportResult {
  status: string;
  stats: Record<string, unknown>;
  preview: { artist: string; track: string; played_at: string; duration_s: number | null }[];
  id?: string;
}
interface Capsule { id: string; created_at: string; added: string[]; dropped: string[]; genre_shifts: Record<string, number> }

function Importer() {
  const me = useSession((s) => s.me);
  const qc = useQueryClient();
  const [file, setFile] = useState<File | null>(null);
  const [res, setRes] = useState<ImportResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<unknown>(null);
  const send = async (commit: boolean) => {
    if (!file) return;
    setBusy(true);
    setErr(null);
    try {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("commit", String(commit));
      const r = await api<ImportResult>("/api/v1/imports", { method: "POST", body: fd });
      setRes(r);
      if (commit) qc.invalidateQueries();
    } catch (e) {
      setErr(e);
    } finally {
      setBusy(false);
    }
  };
  return (
    <section className="paper p-5">
      <h2 className="text-[18px] font-medium">import your listening history</h2>
      <p className="muted text-[14px] mt-1">csv or json, up to 25 mb: a spotify extended-history export, a last.fm scrobble csv, or any file with artist, track and timestamp columns. we preview before saving anything.</p>
      {me?.kind === "demo" && <p className="meta mt-2">imports need your own profile; the demo persona already has a synthetic history. <Link href="/onboarding" className="link-underline">create one</Link>.</p>}
      <input type="file" accept=".csv,.json,.tsv,text/csv,application/json" className="mt-3 block text-[14px]" onChange={(e) => { setFile(e.target.files?.[0] ?? null); setRes(null); }} />
      <div className="mt-3 flex gap-2">
        <button className="btn btn-ghost" disabled={!file || busy} onClick={() => send(false)}>preview</button>
        <button className="btn btn-dark" disabled={!file || busy || !res || res.status !== "previewed"} onClick={() => send(true)}>save {res?.stats?.valid_rows != null ? `${res.stats.valid_rows} plays` : ""}</button>
      </div>
      <ErrorNote error={err} />
      {res && (
        <div className="mt-4 text-[13px]">
          <p className="meta">{res.status}</p>
          <dl className="grid grid-cols-2 sm:grid-cols-3 gap-x-4 gap-y-1 mt-2">
            {Object.entries(res.stats).filter(([, v]) => typeof v !== "object").map(([k, v]) => (
              <div key={k} className="flex justify-between gap-2"><dt className="muted">{k.replaceAll("_", " ")}</dt><dd className="font-mono">{String(v)}</dd></div>
            ))}
          </dl>
          <ul className="mt-3 space-y-0.5">
            {res.preview.slice(0, 6).map((p) => <li key={p.played_at + p.track} className="truncate">{p.track} <span className="muted">· {p.artist} · {p.played_at.slice(0, 16).replace("T", " ")}</span></li>)}
          </ul>
        </div>
      )}
    </section>
  );
}

function ScreenshotReader() {
  const me = useSession((s) => s.me);
  const setMe = useSession((s) => s.setMe);
  const [progress, setProgress] = useState<string | null>(null);
  const [found, setFound] = useState<{ artist: string; title: string }[]>([]);
  const [picked, setPicked] = useState<Set<number>>(new Set());
  const [err, setErr] = useState<unknown>(null);
  const [saved, setSaved] = useState<string | null>(null);

  const read = async (f: File) => {
    setErr(null);
    setFound([]);
    setSaved(null);
    setProgress("loading the text reader…");
    try {
      const { createWorker } = await import("tesseract.js");
      const worker = await createWorker("eng", 1, { logger: (m: { status: string; progress: number }) => setProgress(`${m.status} ${Math.round(m.progress * 100)}%`) });
      const { data } = await worker.recognize(f);
      await worker.terminate();
      const rows = parseOcrLines(data.text);
      setFound(rows);
      setPicked(new Set(rows.map((_, i) => i)));
      setProgress(rows.length ? null : "couldn't find any \"artist - song\" lines in that image.");
    } catch (e) {
      setErr(e);
      setProgress(null);
    }
  };

  const save = async () => {
    const chosen = found.filter((_, i) => picked.has(i));
    const artists = [...new Set([...(me?.preferences.artists ?? []), ...chosen.map((c) => c.artist)])].slice(0, 10);
    const tracks = [...(me?.preferences.tracks ?? []), ...chosen].slice(0, 10);
    try {
      await api("/api/v1/preferences", { method: "PATCH", json: { artists, tracks } });
      setMe(await api<Me>("/api/v1/me"));
      setSaved(`added ${chosen.length} songs to your favourites.`);
    } catch (e) {
      setErr(e);
    }
  };

  return (
    <section className="paper p-5">
      <h2 className="text-[18px] font-medium">read a screenshot</h2>
      <p className="muted text-[14px] mt-1">a screenshot of a playlist or recently-played list. the text is read in your browser; the image is never uploaded or kept.</p>
      <input type="file" accept="image/*" className="mt-3 block text-[14px]" onChange={(e) => e.target.files?.[0] && read(e.target.files[0])} />
      {progress && <p className="meta mt-2" role="status">{progress}</p>}
      <ErrorNote error={err} />
      {found.length > 0 && (
        <>
          <ul className="mt-3 space-y-1 text-[14px]">
            {found.map((r, i) => (
              <li key={`${r.artist}-${r.title}-${i}`}>
                <label className="flex items-center gap-2">
                  <input type="checkbox" checked={picked.has(i)} onChange={() => setPicked((s) => { const n = new Set(s); if (n.has(i)) n.delete(i); else n.add(i); return n; })} className="accent-[var(--connection)]" />
                  {r.title} <span className="muted">· {r.artist}</span>
                </label>
              </li>
            ))}
          </ul>
          <button className="btn btn-dark mt-3" disabled={me?.kind === "demo"} onClick={save}>add to my favourites</button>
          {me?.kind === "demo" && <p className="meta mt-1">the demo persona can&apos;t change its favourites.</p>}
        </>
      )}
      {saved && <p className="meta mt-2" role="status">{saved}</p>}
    </section>
  );
}

function Profile() {
  const token = useSession((s) => s.token);
  const setMe = useSession((s) => s.setMe);
  const me = useQuery({ queryKey: ["me", token], queryFn: async () => { const m = await api<Me>("/api/v1/me"); setMe(m); return m; } });
  const caps = useQuery({ queryKey: ["capsules", token], queryFn: () => api<{ capsules: Capsule[] }>("/api/v1/dna/capsules") });
  const providers = ["apple music", "last.fm", "youtube music"];
  if (me.isLoading) return <Loading />;
  if (me.error) return <ErrorNote error={me.error} />;
  const m = me.data!;
  const p = m.profile;
  return (
    <div className="space-y-6">
      <div className="flex items-center gap-4">
        <Dot color={p.color} size={28} />
        <div>
          <p className="text-[22px] tracking-[-0.03em] font-medium">{p.alias}{p.show_age && p.age ? `, ${p.age}` : ""}</p>
          <p className="meta">{[p.city, p.country].filter(Boolean).join(", ") || "somewhere"}{p.university ? ` · ${p.university} (unverified)` : ""} · {m.kind === "demo" ? "demo copy" : p.discoverable ? "discoverable" : "private"}</p>
        </div>
        <Link href="/settings" className="btn btn-ghost ml-auto">edit</Link>
      </div>
      {p.bio && <p className="text-[15px]">“{p.bio}”</p>}
      {p.handle && (
        <p className="text-[14px]"><span className="meta">your page</span> <Link href={`/u/${p.handle}`} className="link-underline">/u/{p.handle}</Link>{p.discoverable ? " · share it anywhere" : " · private until you turn on discovery"}</p>
      )}
      <div className="grid sm:grid-cols-2 gap-4 text-[14px]">
        <div className="paper p-4"><p className="meta mb-1">favourite artists</p>{m.preferences.artists.join(", ") || "—"}</div>
        <div className="paper p-4"><p className="meta mb-1">favourite songs</p>{m.preferences.tracks.map((t) => `${t.title} (${t.artist})`).join(", ") || "—"}</div>
      </div>

      <Importer />
      <ScreenshotReader />

      <section className="paper p-5">
        <h2 className="text-[18px] font-medium">connect a music service</h2>
        <p className="muted text-[14px] mt-1">spotify reads your top artists and recent plays once. the others need developer credentials and review from each service; until then, use a file export above.</p>
        <div className="mt-3 flex flex-wrap gap-2"><Link href="/connect/spotify" className="chip" style={{ background: "#1ed760", color: "#121212" }}>spotify · connect</Link>{providers.map((x) => <button key={x} className="chip" disabled aria-disabled="true" title="not available yet">{x} · coming later</button>)}</div>
      </section>

      <section className="paper p-5">
        <h2 className="text-[18px] font-medium">time capsules</h2>
        {caps.data?.capsules.length ? (
          <ul className="mt-2 space-y-3 text-[14px]">
            {caps.data.capsules.map((c) => (
              <li key={c.id} className="border-b rule pb-3">
                <p className="meta">sealed {c.created_at.slice(0, 10)}</p>
                <p>new since then: {c.added.slice(0, 5).join(", ") || "nothing yet"}</p>
                <p className="muted">drifted away from: {c.dropped.slice(0, 5).join(", ") || "nothing yet"}</p>
              </li>
            ))}
          </ul>
        ) : <p className="muted text-[14px] mt-1">none yet. seal one from <Link href="/dna" className="link-underline">my music dna</Link>.</p>}
      </section>
    </div>
  );
}

export default function ProfilePage() {
  return (
    <Page>
      <PageTitle eyebrow="profile" title="you, as strangers see you." />
      <RequireSession why="your profile appears once you start the demo or add your own taste.">
        <Profile />
      </RequireSession>
    </Page>
  );
}
