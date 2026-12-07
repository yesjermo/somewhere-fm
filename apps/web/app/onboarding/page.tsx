"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useId, useState, type ReactNode } from "react";
import type { Me, NodeColor, RecommendationItem } from "@shared/api";
import { useHydrated } from "@/hooks/useSessionTools";
import { api, ApiError } from "@/lib/api";
import { COLOR_NAMES, NODE_COLORS } from "@/lib/format";
import { useSession, type OnboardingDraft } from "@/stores/session";

const STEPS = ["you", "artists", "songs & genres", "how you listen", "what you're after", "your circle"];
const GENRES = ["japanese indie", "city pop", "shoegaze", "dream pop", "korean indie", "indie rock", "bedroom pop", "indie pop", "hip hop", "jazz rap", "r&b", "neo soul", "jazz", "ambient", "modern classical", "latin", "afrobeats", "metal", "electronic", "house", "folk", "singer-songwriter", "mandopop", "taiwanese indie"];
const TIMES = ["early morning", "afternoon", "evening", "after midnight", "throughout the day"];
const TYPES = ["i repeat the same songs", "i constantly discover new artists", "i listen based on my mood", "i listen to complete albums", "a little bit of everything"];
const LOOKING = ["someone with similar taste", "someone completely unexpected", "new friends", "concert buddies", "people at my university", "just curious"];
const ILLUSTRATIONS = ["headphones", "cassette", "moon", "wave", "vinyl", "star"];
const ZODIAC = ["", "aries", "taurus", "gemini", "cancer", "leo", "virgo", "libra", "scorpio", "sagittarius", "capricorn", "aquarius", "pisces"];

function toggle<T>(list: T[], v: T, max = 99) {
  return list.includes(v) ? list.filter((x) => x !== v) : list.length >= max ? list : [...list, v];
}

function Field({ label, hint, children }: { label: string; hint?: string; children: (id: string) => ReactNode }) {
  const id = useId();
  return (
    <div>
      <label htmlFor={id} className="block text-[14px] mb-1.5">{label}</label>
      {children(id)}
      {hint && <p className="meta mt-1">{hint}</p>}
    </div>
  );
}

function Chips({ options, value, onToggle, label }: { options: string[]; value: string[]; onToggle: (v: string) => void; label: string }) {
  return (
    <div role="group" aria-label={label} className="flex flex-wrap gap-2">
      {options.map((o) => (
        <button key={o} type="button" className="chip" aria-pressed={value.includes(o)} onClick={() => onToggle(o)}>{o}</button>
      ))}
    </div>
  );
}

function ArtistPicker({ value, onChange }: { value: string[]; onChange: (v: string[]) => void }) {
  const [q, setQ] = useState("");
  const [hits, setHits] = useState<{ id: string; name: string }[]>([]);
  useEffect(() => {
    const term = q.trim();
    if (!term) return;
    const t = setTimeout(() => {
      api<{ items: { id: string; name: string }[] }>(`/api/v1/catalog/artists?q=${encodeURIComponent(term)}`)
        .then((r) => setHits(r.items))
        .catch(() => setHits([]));
    }, 160);
    return () => clearTimeout(t);
  }, [q]);
  const add = (name: string) => {
    const n = name.trim().toLowerCase();
    if (!n || value.includes(n) || value.length >= 10) return;
    onChange([...value, n]);
    setQ("");
    setHits([]);
  };
  return (
    <div>
      <Field label="type an artist and press enter" hint={`${value.length}/10 · artists we don't know yet are still saved; they just can't match anyone until someone else adds them too`}>
        {(id) => (
          <input id={id} className="field" value={q} placeholder="e.g. ichiko aoba" autoComplete="off"
            onChange={(e) => setQ(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter") {
                e.preventDefault();
                add(hits[0]?.name && hits[0].name.startsWith(q.trim().toLowerCase()) ? hits[0].name : q);
              }
            }}
          />
        )}
      </Field>
      {q.trim() && hits.length > 0 && (
        <ul className="mt-2 paper p-1" aria-label="suggestions">
          {hits.slice(0, 6).map((h) => (
            <li key={h.id}><button type="button" className="w-full text-left px-3 py-2 rounded-lg hover:bg-black/[0.04] text-[14px]" onClick={() => add(h.name)}>{h.name}</button></li>
          ))}
        </ul>
      )}
      <ul className="mt-3 flex flex-wrap gap-2" aria-label="your artists">
        {value.map((a) => (
          <li key={a}><button type="button" className="chip" aria-pressed="true" onClick={() => onChange(value.filter((x) => x !== a))} aria-label={`remove ${a}`}>{a} ×</button></li>
        ))}
      </ul>
    </div>
  );
}

function validate(step: number, d: OnboardingDraft): string | null {
  if (step === 0) {
    if (!d.alias.trim()) return "pick an alias, any alias.";
    if (/@|http/i.test(d.alias)) return "keep your alias anonymous: no emails or links.";
    if (!d.adult) return "stranger discovery is for adults (18+) only.";
    if (d.age && (Number(d.age) < 18 || Number(d.age) > 120)) return "age must be 18 or over.";
  }
  if (step === 1 && d.artists.length === 0) return "add at least one artist.";
  return null;
}

const H1 = ({ children }: { children: ReactNode }) => <h1 className="text-[32px] leading-tight tracking-[-0.04em] font-medium">{children}</h1>;

export default function Onboarding() {
  const router = useRouter();
  const hydrated = useHydrated();
  const draft = useSession((s) => s.draft);
  const patch = useSession((s) => s.patchDraft);
  const resetDraft = useSession((s) => s.resetDraft);
  const setAuth = useSession((s) => s.setAuth);
  const setReveal = useSession((s) => s.setReveal);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [trackArtist, setTrackArtist] = useState("");
  const [trackTitle, setTrackTitle] = useState("");
  const step = draft.step;

  const go = (n: number) => {
    if (n > step) {
      const e = validate(step, draft);
      if (e) return setErr(e);
    }
    setErr(null);
    patch({ step: Math.max(0, Math.min(STEPS.length - 1, n)) });
  };

  const submit = async () => {
    for (let s = 0; s < STEPS.length; s++) {
      const e = validate(s, draft);
      if (e) {
        patch({ step: s });
        return setErr(e);
      }
    }
    setBusy(true);
    setErr(null);
    try {
      const res = await api<{ token: string; user: Me; reveal: RecommendationItem[] }>("/api/v1/onboarding", {
        method: "POST",
        json: {
          alias: draft.alias,
          adult_confirmed: draft.adult,
          age: draft.age ? Number(draft.age) : null,
          show_age: draft.showAge,
          country: draft.country || null,
          city: draft.city || null,
          tz_offset_min: -new Date().getTimezoneOffset(),
          university: draft.university || null,
          zodiac: draft.zodiac || null,
          languages: draft.languages,
          artists: draft.artists,
          tracks: draft.tracks,
          genres: draft.genres,
          listen_times: draft.listenTimes,
          listener_type: draft.listenerType,
          looking_for: draft.lookingFor,
          color: draft.color,
          illustration: draft.illustration,
          bio: draft.bio || null,
          accepts_postcards: draft.acceptsPostcards,
          discovery_consent: draft.discoveryConsent,
        },
      });
      setAuth(res.token, res.user);
      setReveal(res.reveal);
      resetDraft();
      router.push("/");
    } catch (e) {
      const a = e as ApiError;
      setErr(a.fields?.length ? a.fields.map((f) => `${f.field}: ${f.message}`).join(" · ") : a.message);
    } finally {
      setBusy(false);
    }
  };

  if (!hydrated) return <main className="pt-28 px-6 meta">loading your draft…</main>;

  return (
    <main className="mx-auto max-w-xl px-4 md:px-6 pt-24 md:pt-28 pb-16">
      {step === 0 && (
        <Link href="/connect/spotify" className="mb-6 flex items-center justify-between rounded-xl border border-black/10 px-4 py-3 text-[14px] hover:bg-black/[.03]">
          <span>skip the typing: <strong className="font-medium">sign in with spotify</strong></span><span aria-hidden>→</span>
        </Link>
      )}
      <p className="meta">step {step + 1} of {STEPS.length} · {STEPS[step]}</p>
      <div className="mt-2 flex gap-1" aria-hidden>
        {STEPS.map((s, i) => (
          <span key={s} className={`h-[3px] flex-1 rounded-full transition-colors ${i <= step ? "bg-violet" : "bg-black/10"}`} />
        ))}
      </div>

      <form
        key={step}
        className="mt-8 space-y-6 fade-up"
        onSubmit={(e) => {
          e.preventDefault();
          if (step === STEPS.length - 1) submit();
          else go(step + 1);
        }}
      >
        {step === 0 && (
          <>
            <H1>who&apos;s listening?</H1>
            <p className="muted -mt-3">no real names. strangers will see an alias, a colour and the city you choose to share.</p>
            <Field label="alias" hint="lowercase, anonymous, up to 24 characters">
              {(id) => <input id={id} className="field" maxLength={24} value={draft.alias} onChange={(e) => patch({ alias: e.target.value })} placeholder="e.g. quiet tape" autoComplete="off" />}
            </Field>
            <label className="flex items-start gap-3 text-[14px]">
              <input type="checkbox" className="mt-1 h-4 w-4 accent-[var(--connection)]" checked={draft.adult} onChange={(e) => patch({ adult: e.target.checked })} />
              <span>i&apos;m 18 or older. <span className="muted">stranger discovery is adults-only.</span></span>
            </label>
            <div className="grid grid-cols-2 gap-3">
              <Field label="age (optional)">
                {(id) => <input id={id} className="field" inputMode="numeric" value={draft.age} onChange={(e) => patch({ age: e.target.value.replace(/\D/g, "").slice(0, 3) })} />}
              </Field>
              <Field label="zodiac (optional)">
                {(id) => (
                  <select id={id} className="field" value={draft.zodiac} onChange={(e) => patch({ zodiac: e.target.value })}>
                    {ZODIAC.map((z) => <option key={z} value={z}>{z || "—"}</option>)}
                  </select>
                )}
              </Field>
            </div>
            <label className="flex items-center gap-3 text-[14px]">
              <input type="checkbox" className="h-4 w-4 accent-[var(--connection)]" checked={draft.showAge} onChange={(e) => patch({ showAge: e.target.checked })} />
              show my age next to my alias
            </label>
            <div className="grid grid-cols-2 gap-3">
              <Field label="city">{(id) => <input id={id} className="field" value={draft.city} onChange={(e) => patch({ city: e.target.value })} placeholder="san francisco" />}</Field>
              <Field label="country">{(id) => <input id={id} className="field" value={draft.country} onChange={(e) => patch({ country: e.target.value })} placeholder="united states" />}</Field>
            </div>
            <Field label="university (optional)" hint="shown as unverified. campus verification isn't built yet.">
              {(id) => <input id={id} className="field" value={draft.university} onChange={(e) => patch({ university: e.target.value })} />}
            </Field>
            <Field label="languages you listen in">
              {() => <Chips label="languages" options={["english", "japanese", "korean", "mandarin", "spanish", "portuguese", "french", "yoruba"]} value={draft.languages} onToggle={(v) => patch({ languages: toggle(draft.languages, v, 8) })} />}
            </Field>
          </>
        )}

        {step === 1 && (
          <>
            <H1>who do you keep coming back to?</H1>
            <p className="muted -mt-3">up to ten artists. rarer ones count for more: two people loving the same small band says more than two people loving the biggest one.</p>
            <ArtistPicker value={draft.artists} onChange={(artists) => patch({ artists })} />
          </>
        )}

        {step === 2 && (
          <>
            <H1>a few songs, a few genres.</H1>
            <div>
              <p className="text-[14px] mb-1.5">favourite songs (optional)</p>
              <div className="flex gap-2">
                <input aria-label="song artist" className="field" placeholder="artist" value={trackArtist} onChange={(e) => setTrackArtist(e.target.value)} />
                <input aria-label="song title" className="field" placeholder="title" value={trackTitle} onChange={(e) => setTrackTitle(e.target.value)} />
                <button type="button" className="btn btn-ghost" disabled={!trackArtist.trim() || !trackTitle.trim() || draft.tracks.length >= 10}
                  onClick={() => {
                    patch({ tracks: [...draft.tracks, { artist: trackArtist.trim().toLowerCase(), title: trackTitle.trim().toLowerCase() }] });
                    setTrackArtist("");
                    setTrackTitle("");
                  }}>add</button>
              </div>
              <ul className="mt-2 space-y-1 text-[14px]">
                {draft.tracks.map((t, i) => (
                  <li key={`${t.artist}-${t.title}`} className="flex justify-between">
                    <span>{t.title} <span className="muted">· {t.artist}</span></span>
                    <button type="button" className="muted text-[13px]" onClick={() => patch({ tracks: draft.tracks.filter((_, j) => j !== i) })}>remove</button>
                  </li>
                ))}
              </ul>
            </div>
            <Field label="genres you'd call home (up to 10)">
              {() => <Chips label="genres" options={GENRES} value={draft.genres} onToggle={(v) => patch({ genres: toggle(draft.genres, v, 10) })} />}
            </Field>
          </>
        )}

        {step === 3 && (
          <>
            <H1>when, and how?</H1>
            <Field label="when do you usually listen?">
              {() => <Chips label="listening times" options={TIMES} value={draft.listenTimes} onToggle={(v) => patch({ listenTimes: toggle(draft.listenTimes, v) })} />}
            </Field>
            <Field label="which sounds most like you?">
              {() => <Chips label="listener type" options={TYPES} value={draft.listenerType ? [draft.listenerType] : []} onToggle={(v) => patch({ listenerType: draft.listenerType === v ? null : v })} />}
            </Field>
          </>
        )}

        {step === 4 && (
          <>
            <H1>what are you hoping to find?</H1>
            <Chips label="looking for" options={LOOKING} value={draft.lookingFor} onToggle={(v) => patch({ lookingFor: toggle(draft.lookingFor, v) })} />
            <p className="meta">concert buddies is saved as a preference; matching on upcoming shows isn&apos;t built yet.</p>
          </>
        )}

        {step === 5 && (
          <>
            <H1>your circle on the map.</H1>
            <Field label="colour">
              {() => (
                <div role="radiogroup" aria-label="node colour" className="flex gap-3">
                  {COLOR_NAMES.map((c: NodeColor) => (
                    <button key={c} type="button" role="radio" aria-checked={draft.color === c} aria-label={c} onClick={() => patch({ color: c })}
                      className={`h-9 w-9 rounded-full transition-transform ${draft.color === c ? "ring-2 ring-offset-2 ring-[var(--text)] scale-110" : ""}`}
                      style={{ background: NODE_COLORS[c] }} />
                  ))}
                </div>
              )}
            </Field>
            <Field label="postcard stamp">
              {() => <Chips label="illustration" options={ILLUSTRATIONS} value={[draft.illustration]} onToggle={(v) => patch({ illustration: v })} />}
            </Field>
            <Field label="one line about you (optional)" hint={`${draft.bio.length}/280`}>
              {(id) => <textarea id={id} className="field min-h-[80px]" maxLength={280} value={draft.bio} onChange={(e) => patch({ bio: e.target.value })} placeholder="the song i'd play at 2am on a night bus" />}
            </Field>
            <label className="flex items-start gap-3 text-[14px]">
              <input type="checkbox" className="mt-1 h-4 w-4 accent-[var(--connection)]" checked={draft.acceptsPostcards} onChange={(e) => patch({ acceptsPostcards: e.target.checked })} />
              <span>accept postcards from people who resonate with me</span>
            </label>
            <label className="flex items-start gap-3 text-[14px]">
              <input type="checkbox" className="mt-1 h-4 w-4 accent-[var(--connection)]" checked={draft.discoveryConsent} onChange={(e) => patch({ discoveryConsent: e.target.checked })} />
              <span>let other people discover me. <span className="muted">leave this off to look around privately; you can change it any time in settings.</span></span>
            </label>
          </>
        )}

        {err && <p role="alert" className="text-[14px] text-[#b4235a]">{err}</p>}

        <div className="flex items-center justify-between gap-3 pt-2">
          <button type="button" className="btn btn-ghost" disabled={step === 0} onClick={() => go(step - 1)}>back</button>
          <span className="meta hidden sm:inline">saved on this device as you go</span>
          <button type="submit" className="btn btn-dark" disabled={busy}>
            {step === STEPS.length - 1 ? (busy ? "finding…" : "find my twin") : "next"}
          </button>
        </div>
      </form>
    </main>
  );
}
