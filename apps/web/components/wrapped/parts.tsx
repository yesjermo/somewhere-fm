"use client";

import Link from "next/link";
import { useState, type ReactNode } from "react";
import type { WrappedCardPayload, WrappedHalf, WrappedMatchItem } from "@shared/api";
import { Compose } from "@/components/postcards/Compose";
import { Dot, ErrorNote, SimTag } from "@/components/shell/ui";
import { api } from "@/lib/api";
import { parseWrappedTwin, type TwinCardGuess } from "@/lib/ocr";

export const SIGNS = ["aries", "taurus", "gemini", "cancer", "leo", "virgo", "libra", "scorpio", "sagittarius", "capricorn", "aquarius", "pisces"];
const MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"];
const FIELD_LABEL: Record<keyof WrappedHalf, string> = { city: "city", country: "country", age: "age", zodiac: "sign", joined: "joined", artists: "artists", genre: "genre" };

export function joinedLabel(j?: string) {
  if (!j) return null;
  const [y, m] = j.split("-");
  return m ? `${MONTHS[Number(m) - 1]} ${y}` : y;
}

/** "helsinki · 24 · gemini · joined oct 2018" */
export function describe(h: WrappedHalf, withArtists = true): string {
  const bits = [h.city, h.city ? null : h.country, h.age ? String(h.age) : null, h.zodiac, h.joined ? `joined ${joinedLabel(h.joined)}` : null, h.genre];
  if (withArtists && h.artists?.length) bits.push(h.artists.join(", "));
  return bits.filter(Boolean).join(" · ") || "nothing yet";
}

// ------------------------------------------------------------------ form

type Draft = { city: string; country: string; age: string; zodiac: string; month: string; year: string; artists: string; genre: string };

function toDraft(h: WrappedHalf | undefined): Draft {
  const [y, m] = (h?.joined ?? "").split("-");
  return { city: h?.city ?? "", country: h?.country ?? "", age: h?.age ? String(h.age) : "", zodiac: h?.zodiac ?? "", month: m ? String(Number(m)) : "",
    year: y ?? "", artists: (h?.artists ?? []).join(", "), genre: h?.genre ?? "" };
}

function fromDraft(d: Draft): WrappedHalf {
  const year = d.year.trim();
  return {
    city: d.city.trim() || undefined, country: d.country.trim() || undefined, age: d.age ? Number(d.age) : undefined, zodiac: d.zodiac || undefined,
    joined: /^\d{4}$/.test(year) ? (d.month ? `${year}-${d.month.padStart(2, "0")}` : year) : undefined,
    artists: d.artists.split(",").map((a) => a.trim()).filter(Boolean).slice(0, 5), genre: d.genre.trim() || undefined,
  };
}

function HalfFields({ legend, hint, value, onChange }: { legend: string; hint: string; value: Draft; onChange: (d: Draft) => void }) {
  const set = (k: keyof Draft) => (e: { target: { value: string } }) => onChange({ ...value, [k]: e.target.value });
  const input = "w-full rounded-[10px] border rule bg-transparent px-3 py-2 text-[15px]";
  return (
    <fieldset className="paper p-5 space-y-3 min-w-0">
      <legend className="float-left w-full text-[16px] font-medium">{legend}</legend>
      <p className="muted text-[13px] clear-both pt-1">{hint}</p>
      <div className="grid grid-cols-2 gap-3">
        <label className="block"><span className="meta">city</span><input className={input} value={value.city} onChange={set("city")} autoComplete="off" /></label>
        <label className="block"><span className="meta">country</span><input className={input} value={value.country} onChange={set("country")} autoComplete="off" /></label>
        <label className="block"><span className="meta">age</span><input className={input} inputMode="numeric" type="number" min={13} max={120} value={value.age} onChange={set("age")} /></label>
        <label className="block"><span className="meta">sign</span>
          <select className={input} value={value.zodiac} onChange={set("zodiac")}><option value="">—</option>{SIGNS.map((s) => <option key={s} value={s}>{s}</option>)}</select>
        </label>
        <label className="block"><span className="meta">joined (month)</span>
          <select className={input} value={value.month} onChange={set("month")}><option value="">—</option>{MONTHS.map((m, i) => <option key={m} value={i + 1}>{m}</option>)}</select>
        </label>
        <label className="block"><span className="meta">joined (year)</span><input className={input} inputMode="numeric" placeholder="2018" maxLength={4} value={value.year} onChange={set("year")} /></label>
      </div>
      <label className="block"><span className="meta">top artists (comma separated, up to 5)</span><input className={input} value={value.artists} onChange={set("artists")} autoComplete="off" /></label>
      <label className="block"><span className="meta">top genre</span><input className={input} value={value.genre} onChange={set("genre")} autoComplete="off" /></label>
    </fieldset>
  );
}

export function CardForm({ initial, suggested, onSaved, onCancel }: { initial: WrappedCardPayload | null; suggested: WrappedHalf; onSaved: () => void; onCancel?: () => void }) {
  const [clues, setClues] = useState(() => toDraft(initial?.clues));
  const [facts, setFacts] = useState(() => toDraft(initial?.facts ?? suggested));
  const [note, setNote] = useState(initial?.note ?? "");
  const [pub, setPub] = useState(initial?.public ?? true);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<unknown>(null);
  const save = async () => {
    setBusy(true);
    setErr(null);
    try {
      await api("/api/v1/wrapped/me", { method: "PUT", json: { clues: fromDraft(clues), facts: fromDraft(facts), note: note || null, public: pub } });
      onSaved();
    } catch (e) {
      setErr(e);
    } finally {
      setBusy(false);
    }
  };
  return (
    <form aria-label="your wrapped twin card" onSubmit={(e) => { e.preventDefault(); save(); }} className="space-y-4">
      <TwinCardReader onApply={(g) => {
        const d = toDraft(g);
        setClues((c) => ({ ...c, ...Object.fromEntries(Object.entries(d).filter(([, v]) => v !== "")) }));
      }} />
      <div className="grid md:grid-cols-2 gap-4">
        <HalfFields legend="what your twin card said" hint="copy whatever your wrapped showed about your twin. two things or more." value={clues} onChange={setClues} />
        <HalfFields legend="about you" hint="what their card would say about you, so they can find you too. use the age on your account." value={facts} onChange={setFacts} />
      </div>
      <label className="block max-w-xl"><span className="meta">a note for your twin (optional)</span>
        <textarea className="w-full rounded-[10px] border rule bg-transparent px-3 py-2 text-[15px]" rows={2} maxLength={200} value={note} onChange={(e) => setNote(e.target.value)} />
      </label>
      <label className="flex items-start gap-2 text-[14px] max-w-xl">
        <input type="checkbox" className="mt-1" checked={pub} onChange={(e) => setPub(e.target.checked)} />
        <span>show my card on the board. <span className="muted">your alias, the facts above and your note are visible to everyone using somewhere.fm. turn this off and you can still search, but others can&apos;t find you.</span></span>
      </label>
      <ErrorNote error={err} />
      <div className="flex gap-2">
        <button type="submit" className="btn btn-dark" disabled={busy}>{busy ? "saving…" : initial ? "update my card" : "post my card"}</button>
        {onCancel && <button type="button" className="btn btn-ghost" onClick={onCancel}>cancel</button>}
      </div>
    </form>
  );
}

// ------------------------------------------------------------------ screenshot

const GUESS_FIELDS: (keyof TwinCardGuess)[] = ["city", "country", "age", "zodiac", "joined", "artists", "genre"];

function guessText(k: keyof TwinCardGuess, v: TwinCardGuess[keyof TwinCardGuess]) {
  if (k === "joined") return joinedLabel(v as string);
  return Array.isArray(v) ? v.join(", ") : String(v);
}

/** Reads a screenshot of the twin card in the browser (tesseract.js). The image never leaves the device. */
export function TwinCardReader({ onApply }: { onApply: (g: TwinCardGuess) => void }) {
  const [status, setStatus] = useState<string | null>(null);
  const [guess, setGuess] = useState<TwinCardGuess | null>(null);
  const [picked, setPicked] = useState<Set<keyof TwinCardGuess>>(new Set());
  const [err, setErr] = useState<unknown>(null);

  const read = async (f: File) => {
    setErr(null);
    setGuess(null);
    setStatus("loading the text reader…");
    try {
      const { createWorker } = await import("tesseract.js");
      const worker = await createWorker("eng", 1, { logger: (m: { status: string; progress: number }) => setStatus(`${m.status} ${Math.round(m.progress * 100)}%`) });
      const { data } = await worker.recognize(f);
      await worker.terminate();
      const g = parseWrappedTwin(data.text);
      const keys = GUESS_FIELDS.filter((k) => g[k] !== undefined);
      setGuess(g);
      setPicked(new Set(keys));
      setStatus(keys.length ? null : "couldn't read any twin details in that image. try a sharper crop of the card, or type them in.");
    } catch (e) {
      setErr(e);
      setStatus(null);
    }
  };

  const keys = guess ? GUESS_FIELDS.filter((k) => guess[k] !== undefined) : [];
  return (
    <div className="paper p-5">
      <p className="text-[16px] font-medium">read it from a screenshot</p>
      <p className="muted text-[13px] mt-1">pick a screenshot of your twin card. the text is read in your browser; the image is never uploaded or kept. check every field: we&apos;re guessing at the layout.</p>
      <label className="btn btn-ghost mt-3 inline-flex cursor-pointer">
        choose screenshot
        <input type="file" accept="image/*" className="sr-only" onChange={(e) => { const f = e.target.files?.[0]; if (f) read(f); e.target.value = ""; }} />
      </label>
      {status && <p className="meta mt-2" role="status">{status}</p>}
      <ErrorNote error={err} />
      {guess && keys.length > 0 && (
        <fieldset className="mt-3">
          <legend className="meta mb-1">what we read</legend>
          <ul className="space-y-1 text-[14px]">
            {keys.map((k) => (
              <li key={k}>
                <label className="flex items-center gap-2">
                  <input type="checkbox" className="accent-[var(--connection)]" checked={picked.has(k)}
                    onChange={() => setPicked((s) => { const n = new Set(s); if (n.has(k)) n.delete(k); else n.add(k); return n; })} />
                  <span className="meta w-16">{FIELD_LABEL[k]}</span> {guessText(k, guess[k])}
                </label>
              </li>
            ))}
          </ul>
          <button type="button" className="btn btn-dark mt-3" disabled={!picked.size}
            onClick={() => { onApply(Object.fromEntries([...picked].map((k) => [k, guess[k]])) as TwinCardGuess); setGuess(null); setStatus("filled in. check the fields below."); }}>
            fill in {picked.size} {picked.size === 1 ? "field" : "fields"}
          </button>
        </fieldset>
      )}
    </div>
  );
}

// ------------------------------------------------------------------ cards

function Who({ card, right }: { card: WrappedCardPayload; right?: ReactNode }) {
  return (
    <div className="flex items-center gap-2 flex-wrap">
      <Dot color={card.user.color} />
      <span className="text-[16px] font-medium">{card.user.alias}</span>
      <SimTag on={card.simulated} />
      <span className="meta ml-auto">{right ?? card.posted}</span>
    </div>
  );
}

export function CardSummary({ card, children }: { card: WrappedCardPayload; children?: ReactNode }) {
  return (
    <div className="paper p-5">
      <Who card={card} right={card.public ? "on the board" : "private"} />
      <dl className="mt-3 grid sm:grid-cols-2 gap-3 text-[14px]">
        <div><dt className="meta">looking for</dt><dd>{describe(card.clues)}</dd></div>
        <div><dt className="meta">about me</dt><dd>{describe(card.facts)}</dd></div>
      </dl>
      {card.note && <p className="mt-3 text-[14px] italic">“{card.note}”</p>}
      {children && <div className="mt-4 flex flex-wrap gap-2">{children}</div>}
    </div>
  );
}

const KIND_LINE: Record<WrappedMatchItem["kind"], string> = {
  mutual: "your cards point at each other",
  yours: "matches what your twin card said",
  theirs: "their twin card sounds like you",
};

function Checks({ title, d }: { title: string; d: WrappedMatchItem["forward"] }) {
  if (!d.matched.length && !d.mismatched.length) return null;
  return (
    <div>
      <p className="meta mb-1">{title}</p>
      <ul className="flex flex-wrap gap-1.5" aria-label={title}>
        {d.matched.map((f) => <li key={f} className="chip">✓ {FIELD_LABEL[f]}</li>)}
        {d.mismatched.map((f) => <li key={f} className="chip opacity-60">✗ {FIELD_LABEL[f]}</li>)}
      </ul>
    </div>
  );
}

export function MatchCard({ item, canWrite }: { item: WrappedMatchItem; canWrite: boolean }) {
  const [writing, setWriting] = useState(false);
  const c = item.card;
  const shared = [...new Set([...item.forward.shared_artists, ...item.backward.shared_artists])];
  return (
    <article className="paper p-5" aria-label={`${c.user.alias}: ${KIND_LINE[item.kind]}`}>
      <Who card={c} right={item.kind === "mutual" ? "mutual" : undefined} />
      <p className="text-[15px] mt-2">{KIND_LINE[item.kind]}.</p>
      <p className="muted text-[14px] mt-1">{describe(c.facts)}</p>
      <div className="mt-3 grid sm:grid-cols-2 gap-3">
        <Checks title="your card vs them" d={item.forward} />
        <Checks title="their card vs you" d={item.backward} />
      </div>
      {shared.length > 0 && <p className="meta mt-3">shared artists: {shared.join(", ")}</p>}
      {c.note && <p className="mt-3 text-[14px] italic">“{c.note}”</p>}
      <div className="mt-4 flex flex-wrap gap-2">
        {canWrite && <button className="btn btn-dark" onClick={() => setWriting((w) => !w)} aria-expanded={writing}>{writing ? "close" : "send a postcard"}</button>}
        <Link className="btn btn-ghost" href={`/connection/${c.user.id}`}>compare our taste</Link>
      </div>
      {writing && <div className="mt-4"><Compose recipientId={c.user.id} recipientName={c.user.alias} suggestedArtist={shared[0]} /></div>}
    </article>
  );
}

export function BoardCard({ card }: { card: WrappedCardPayload }) {
  return (
    <li className="paper p-4">
      <Who card={card} />
      <p className="text-[14px] mt-2"><span className="meta">looking for </span>{describe(card.clues)}</p>
      <p className="muted text-[13px] mt-1"><span className="meta">about them </span>{describe(card.facts, false)}</p>
      {card.note && <p className="mt-2 text-[14px] italic">“{card.note}”</p>}
    </li>
  );
}

// ------------------------------------------------------------------ poster

export function drawWrappedPoster(canvas: HTMLCanvasElement, card: WrappedCardPayload, w = 1080, h = 1920) {
  canvas.width = w;
  canvas.height = h;
  const ctx = canvas.getContext("2d")!;
  const font = getComputedStyle(document.body).fontFamily;
  const s = w / 1080;
  const pad = 90 * s;
  ctx.fillStyle = "#F8F8F4";
  ctx.fillRect(0, 0, w, h);
  ctx.fillStyle = "#222";
  ctx.font = `500 ${40 * s}px ${font}`;
  ctx.fillText("somewhere.fm", pad, pad + 30 * s);
  ctx.fillStyle = "#7954EC";
  ctx.font = `500 ${118 * s}px ${font}`;
  ["looking for", "my wrapped", "twin"].forEach((line, i) => ctx.fillText(line, pad, 430 * s + i * 130 * s));
  const rows: [string, string | undefined][] = [
    ["city", card.clues.city ?? card.clues.country], ["age", card.clues.age ? String(card.clues.age) : undefined], ["sign", card.clues.zodiac],
    ["joined", joinedLabel(card.clues.joined) ?? undefined], ["artists", card.clues.artists?.join(", ")], ["genre", card.clues.genre],
  ];
  let y = 900 * s;
  for (const [k, v] of rows) {
    if (!v) continue;
    ctx.fillStyle = "#777";
    ctx.font = `${30 * s}px ${font}`;
    ctx.fillText(k, pad, y);
    ctx.fillStyle = "#222";
    ctx.font = `500 ${54 * s}px ${font}`;
    ctx.fillText(v.length > 30 ? v.slice(0, 29) + "…" : v, pad, y + 66 * s);
    y += 150 * s;
  }
  ctx.strokeStyle = "#7954EC";
  ctx.lineWidth = 3 * s;
  ctx.beginPath();
  ctx.moveTo(pad, h - 300 * s);
  ctx.bezierCurveTo(w * 0.4, h - 420 * s, w * 0.6, h - 180 * s, w - pad, h - 300 * s);
  ctx.stroke();
  ctx.fillStyle = "#222";
  ctx.font = `${34 * s}px ${font}`;
  ctx.fillText(`about me: ${describe(card.facts, false)}`.slice(0, 56), pad, h - 190 * s);
  ctx.fillStyle = "#777";
  ctx.font = `${28 * s}px ${font}`;
  ctx.fillText(`find me as “${card.user.alias}” on somewhere.fm`, pad, h - 130 * s);
}
