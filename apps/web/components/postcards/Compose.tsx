"use client";

import { useState } from "react";
import type { Postcard } from "@shared/api";
import { ErrorNote } from "@/components/shell/ui";
import { useEnsureSession } from "@/hooks/useSessionTools";
import { api } from "@/lib/api";

export const STAMPS: Postcard["stamp"][] = ["moon", "cassette", "wave", "star", "headphones", "flower"];
export const STAMP_GLYPH: Record<Postcard["stamp"], string> = { moon: "☾", cassette: "▭", wave: "∿", star: "✦", headphones: "◠", flower: "✿" };

const PROMPTS = [
  "the song that reminds me of where i grew up is…",
  "i found this artist because…",
  "if you like that, you should hear…",
  "the album i'd hand a stranger is…",
];

export function Compose({ recipientId, recipientName, suggestedArtist, onSent }: { recipientId: string; recipientName: string; suggestedArtist?: string; onSent?: (p: Postcard) => void }) {
  const ensure = useEnsureSession();
  const [prompt, setPrompt] = useState<string | null>(null);
  const [body, setBody] = useState("");
  const [stamp, setStamp] = useState<Postcard["stamp"]>("moon");
  const [artist, setArtist] = useState(suggestedArtist ?? "");
  const [link, setLink] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<unknown>(null);
  const [done, setDone] = useState<Postcard | null>(null);

  const send = async (draft: boolean) => {
    setBusy(true);
    setErr(null);
    try {
      await ensure();
      const p = await api<Postcard>("/api/v1/postcards", {
        method: "POST",
        json: { recipient_id: recipientId, body, prompt, stamp, artist_ref: artist || null, link: link || null, draft },
      });
      setDone(p);
      onSent?.(p);
    } catch (e) {
      setErr(e);
    } finally {
      setBusy(false);
    }
  };

  if (done) {
    return (
      <div className="paper p-5 unfold" role="status">
        <p className="text-[16px]">{done.status === "draft" ? "saved to your drafts." : `postcard on its way to ${recipientName}.`}</p>
        {done.recipient_is_simulated && <p className="meta mt-1">{recipientName} is a simulated listener, so no one will read it. in the demo, two simulated postcards wait in your inbox.</p>}
      </div>
    );
  }

  return (
    <form className="paper p-5 space-y-4" onSubmit={(e) => { e.preventDefault(); send(false); }}>
      <div className="flex items-center justify-between">
        <p className="text-[15px]">a postcard to {recipientName}</p>
        <span className="text-[26px] leading-none" aria-hidden>{STAMP_GLYPH[stamp]}</span>
      </div>
      <div role="group" aria-label="prompt" className="flex flex-wrap gap-2">
        {PROMPTS.map((p) => (
          <button key={p} type="button" className="chip" aria-pressed={prompt === p} onClick={() => setPrompt(prompt === p ? null : p)}>{p}</button>
        ))}
      </div>
      <label className="block">
        <span className="sr-only">message</span>
        <textarea className="field min-h-[110px]" maxLength={600} required value={body} onChange={(e) => setBody(e.target.value)} placeholder={prompt ?? "say something about a song. contact details stay hidden until you both accept."} />
        <span className="meta">{body.length}/600</span>
      </label>
      <div className="grid sm:grid-cols-2 gap-3">
        <label className="block text-[14px]">artist to share (optional)
          <input className="field mt-1" value={artist} onChange={(e) => setArtist(e.target.value)} maxLength={200} />
        </label>
        <label className="block text-[14px]">link (optional)
          <input className="field mt-1" value={link} onChange={(e) => setLink(e.target.value)} placeholder="https://open.spotify.com/…" maxLength={500} />
        </label>
      </div>
      <p className="meta -mt-2">links can point to spotify, apple music, last.fm, bandcamp, youtube music or soundcloud.</p>
      <div role="radiogroup" aria-label="stamp" className="flex gap-2">
        {STAMPS.map((s) => (
          <button key={s} type="button" role="radio" aria-checked={stamp === s} aria-label={s} onClick={() => setStamp(s)}
            className={`h-10 w-10 rounded-lg border rule text-[18px] ${stamp === s ? "bg-[var(--text)] text-[var(--surface)]" : ""}`}>{STAMP_GLYPH[s]}</button>
        ))}
      </div>
      <ErrorNote error={err} />
      <div className="flex gap-2">
        <button className="btn btn-dark" disabled={busy || !body.trim()}>{busy ? "sending…" : "send postcard"}</button>
        <button type="button" className="btn btn-ghost" disabled={busy || !body.trim()} onClick={() => send(true)}>save draft</button>
      </div>
    </form>
  );
}
