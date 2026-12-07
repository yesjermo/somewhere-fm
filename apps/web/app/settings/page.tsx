"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import type { Me, NodeColor } from "@shared/api";
import { Page, PageTitle } from "@/components/shell/AppShell";
import { ErrorNote, RequireSession, download } from "@/components/shell/ui";
import { api } from "@/lib/api";
import { COLOR_NAMES, NODE_COLORS } from "@/lib/format";
import { useSession } from "@/stores/session";

function Toggle({ label, hint, checked, onChange, disabled }: { label: string; hint?: string; checked: boolean; onChange: (v: boolean) => void; disabled?: boolean }) {
  return (
    <label className="flex items-start justify-between gap-4 py-3 border-b rule">
      <span>
        <span className="block text-[15px]">{label}</span>
        {hint && <span className="block meta mt-0.5">{hint}</span>}
      </span>
      <input type="checkbox" role="switch" className="mt-1 h-5 w-5 accent-[var(--connection)]" checked={checked} disabled={disabled} onChange={(e) => onChange(e.target.checked)} />
    </label>
  );
}

function Settings() {
  const router = useRouter();
  const me = useSession((s) => s.me);
  const setMe = useSession((s) => s.setMe);
  const signOut = useSession((s) => s.signOut);
  const reduced = useSession((s) => s.reducedMotion);
  const setReduced = useSession((s) => s.setReducedMotion);
  const [err, setErr] = useState<unknown>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [form, setForm] = useState({ alias: "", city: "", country: "", university: "", bio: "" });
  const [handle, setHandle] = useState("");

  useEffect(() => {
    api<Me>("/api/v1/me").then((m) => {
      setMe(m);
      setHandle(m.profile.handle ?? "");
      setForm({ alias: m.profile.alias, city: m.profile.city ?? "", country: m.profile.country ?? "", university: m.profile.university ?? "", bio: m.profile.bio ?? "" });
    }).catch(setErr);
  }, [setMe]);

  const patch = async (json: Record<string, unknown>, done = "saved.") => {
    setErr(null);
    setMsg(null);
    try {
      setMe(await api<Me>("/api/v1/me", { method: "PATCH", json }));
      setMsg(done);
    } catch (e) {
      setErr(e);
    }
  };

  if (!me) return <ErrorNote error={err} />;
  const p = me.profile;
  const demo = me.kind === "demo";

  return (
    <div className="space-y-10">
      <section>
        <h2 className="meta mb-2">privacy</h2>
        <Toggle label="let other people discover me" hint={demo ? "demo copies always stay private." : "when off, you can still browse; no one sees you."} checked={p.discoverable} disabled={demo} onChange={(v) => patch({ discoverable: v })} />
        <Toggle label="accept postcards" checked={p.accepts_postcards} onChange={(v) => patch({ accepts_postcards: v })} />
        <Toggle label="show my age" checked={p.show_age} onChange={(v) => patch({ show_age: v })} />
        <label className="flex items-center justify-between gap-4 py-3 border-b rule">
          <span className="text-[15px]">who sees my university</span>
          <select className="field max-w-[160px]" value={p.visibility.university ?? "matches"} onChange={(e) => patch({ visibility: { ...p.visibility, university: e.target.value } })}>
            <option value="public">everyone</option><option value="matches">matches</option><option value="hidden">no one</option>
          </select>
        </label>
      </section>

      <section>
        <h2 className="meta mb-2">motion</h2>
        <div className="flex flex-wrap gap-2" role="radiogroup" aria-label="motion">
          {([[null, "follow my system"], [false, "full motion"], [true, "reduced motion"]] as const).map(([v, l]) => (
            <button key={l} role="radio" aria-checked={reduced === v} className="chip" onClick={() => setReduced(v)}>{l}</button>
          ))}
        </div>
      </section>

      {!demo && (
        <section>
          <h2 className="meta mb-2">your link</h2>
          <form className="flex gap-2 items-end" onSubmit={(e) => { e.preventDefault(); patch({ handle: handle.toLowerCase() }, "link saved."); }}>
            <label className="block text-[14px] flex-1">somewhere.fm/u/
              <input className="field mt-1" value={handle} minLength={3} maxLength={24} pattern="[a-zA-Z0-9][a-zA-Z0-9_.\-]{2,23}" onChange={(e) => setHandle(e.target.value)} />
            </label>
            <button className="btn btn-ghost">save</button>
          </form>
          <p className="meta mt-1">3–24 letters, numbers, dots, dashes or underscores. {p.discoverable ? "anyone with the link can see your page." : "your page stays private until you turn on discovery."}</p>
        </section>
      )}

      <section>
        <h2 className="meta mb-2">profile</h2>
        <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); patch({ alias: form.alias, city: form.city || null, country: form.country || null, university: form.university || null, bio: form.bio || null }); }}>
          {(["alias", "city", "country", "university"] as const).map((k) => (
            <label key={k} className="block text-[14px]">{k}
              <input className="field mt-1" value={form[k]} maxLength={k === "alias" ? 24 : 128} onChange={(e) => setForm({ ...form, [k]: e.target.value })} />
            </label>
          ))}
          <label className="block text-[14px]">bio
            <textarea className="field mt-1" maxLength={280} value={form.bio} onChange={(e) => setForm({ ...form, bio: e.target.value })} />
          </label>
          <div role="radiogroup" aria-label="colour" className="flex gap-3">
            {COLOR_NAMES.map((c: NodeColor) => (
              <button type="button" key={c} role="radio" aria-checked={p.color === c} aria-label={c} onClick={() => patch({ color: c })}
                className={`h-8 w-8 rounded-full ${p.color === c ? "ring-2 ring-offset-2 ring-[var(--text)]" : ""}`} style={{ background: NODE_COLORS[c] }} />
            ))}
          </div>
          <button className="btn btn-dark">save profile</button>
        </form>
      </section>

      {msg && <p className="meta" role="status">{msg}</p>}
      <ErrorNote error={err} />

      <section>
        <h2 className="meta mb-2">your data</h2>
        <div className="flex flex-wrap gap-2">
          <button className="btn btn-ghost" onClick={async () => {
            try {
              const data = await api<unknown>("/api/v1/me/export");
              download("somewhere-fm-export.json", new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }));
            } catch (e) { setErr(e); }
          }}>download everything (json)</button>
          <button className="btn btn-ghost" onClick={() => { signOut(); router.push("/"); }}>sign out of this device</button>
          <button className="btn btn-ghost text-[#b4235a]" onClick={async () => {
            if (!confirm("delete your profile, history, postcards and matches? this can't be undone.")) return;
            try {
              await api("/api/v1/me", { method: "DELETE" });
              signOut();
              router.push("/");
            } catch (e) { setErr(e); }
          }}>delete my account</button>
        </div>
        <p className="meta mt-2">sign-in is tied to this device. if you sign out without an export, a new device can&apos;t recover the profile.</p>
      </section>
    </div>
  );
}

function SpotifyWelcome() {
  if (useSearchParams().get("welcome") !== "spotify") return null;
  return (
    <p className="paper p-4 mb-6 text-[14px]">
      you&apos;re in, and your spotify taste is imported. you&apos;re private for now: pick a name and city below, then turn on discovery when you want to be found.
    </p>
  );
}

export default function SettingsPage() {
  return (
    <Page>
      <PageTitle eyebrow="settings" title="privacy, motion, data." />
      <Suspense fallback={null}>
        <SpotifyWelcome />
      </Suspense>
      <RequireSession why="settings belong to a profile.">
        <Settings />
      </RequireSession>
    </Page>
  );
}
