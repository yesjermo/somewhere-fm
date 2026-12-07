"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import type { Me } from "@shared/api";
import { Mark } from "@/components/brand/Logo";
import { api, ApiError } from "@/lib/api";
import { useSession } from "@/stores/session";

const ERRORS: Record<string, string> = {
  denied: "you said no on spotify's page, so nothing was read. that's fine.",
  expired: "that sign-in took too long or was already used. start again below.",
  spotify: "spotify didn't answer properly. try again in a minute.",
  taken: "that spotify account is already linked to a different somewhere.fm profile.",
};

export function SpotifyConnect() {
  const params = useSearchParams();
  const router = useRouter();
  const token = useSession((s) => s.token);
  const kind = useSession((s) => s.kind);
  const setAuth = useSession((s) => s.setAuth);
  const [adult, setAdult] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const claimed = useRef(false);
  const status = useQuery({ queryKey: ["spotify-status", token], queryFn: () => api<{ configured: boolean; connected: boolean }>("/api/v1/spotify/status") });

  const code = params.get("code");
  const connected = params.get("connected");
  const error = params.get("error");
  const member = kind === "member";

  // back from spotify with a one-time code: trade it for this device's token
  useEffect(() => {
    if (!code || claimed.current) return;
    claimed.current = true;
    api<{ token: string; user: Me; new: boolean }>("/api/v1/spotify/claim", { method: "POST", json: { code } })
      .then((res) => {
        setAuth(res.token, res.user);
        router.replace(res.new ? "/settings?welcome=spotify" : "/profile");
      })
      .catch((e) => setErr(e instanceof ApiError ? e.message : "couldn't finish signing in"));
  }, [code, router, setAuth]);

  const go = async () => {
    setBusy(true);
    setErr(null);
    try {
      const { url } = await api<{ url: string }>("/api/v1/spotify/start", { method: "POST", json: { adult_confirmed: adult } });
      window.location.assign(url);
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "couldn't reach spotify");
      setBusy(false);
    }
  };

  return (
    <main className="mx-auto max-w-lg px-4 md:px-6 pt-24 md:pt-28 pb-16">
      <div className="paper p-6 md:p-8 fade-up">
        <div className="flex items-center gap-3">
          <Mark size={56} small />
          <svg viewBox="0 0 24 24" width={30} height={30} aria-hidden className="shrink-0"><circle cx="12" cy="12" r="12" fill="#1ed760" /><path d="M6.5 9.3c3.7-1.1 7.9-.8 11 1M7.2 12.5c3-.8 6.3-.5 8.9.9M7.8 15.5c2.4-.6 4.8-.4 6.8.7" fill="none" stroke="#121212" strokeWidth="1.6" strokeLinecap="round" /></svg>
        </div>

        {code && !err ? (
          <p className="mt-6 text-[18px]">signing you in…</p>
        ) : connected ? (
          <>
            <h1 className="mt-5 text-[28px] leading-tight tracking-[-0.03em] font-medium">spotify connected.</h1>
            <p className="muted mt-2">your top artists, top songs and recent plays are in. your matches will move as resonance takes them in.</p>
            <Link href="/profile" className="btn mt-6 inline-block">see your profile</Link>
          </>
        ) : (
          <>
            <h1 className="mt-5 text-[28px] leading-tight tracking-[-0.03em] font-medium">{member ? "connect spotify" : "sign in with spotify"}</h1>
            <p className="muted mt-2">
              {member
                ? "bring your spotify taste into this profile instead of typing it."
                : "skip the typing: we read what you actually listen to and find people who listen like you."}
            </p>

            <ul className="mt-5 space-y-2 text-[14px]">
              <li><span className="meta">we read</span> your top artists, top songs and last 50 plays.</li>
              <li><span className="meta">we don&apos;t</span> keep your spotify login, post anything, see your email, or play audio.</li>
              <li><span className="meta">you stay</span> private until you finish your profile and choose to be discoverable.</li>
            </ul>

            {(error || err) && <p role="alert" className="mt-5 text-[14px] text-[#b4235a]">{err ?? ERRORS[error!] ?? "something went wrong."}</p>}

            {status.data && !status.data.configured ? (
              <div className="mt-6 rounded-xl border border-black/10 p-4 text-[14px]">
                <p>spotify sign-in isn&apos;t switched on for this server yet.</p>
                <p className="muted mt-1">meanwhile you can <Link href="/onboarding" className="underline">pick your artists by hand</Link> or upload a spotify export on your <Link href="/profile" className="underline">profile</Link>.</p>
              </div>
            ) : (
              <>
                {!member && (
                  <label className="mt-6 flex items-start gap-2 text-[14px]">
                    <input type="checkbox" className="mt-1" checked={adult} onChange={(e) => setAdult(e.target.checked)} />
                    <span>i&apos;m 18 or older. somewhere.fm introduces strangers, so it&apos;s adults only.</span>
                  </label>
                )}
                <button type="button" className="btn mt-5 w-full" style={{ background: "#1ed760", color: "#121212" }} disabled={busy || (!member && !adult) || status.isLoading} onClick={go}>
                  {busy ? "opening spotify…" : member ? "connect spotify" : "continue with spotify"}
                </button>
              </>
            )}
            {status.data?.connected && <p className="meta mt-3">this profile is already linked to spotify. connecting again refreshes your taste.</p>}
            {!member && <p className="meta mt-5">rather not? <Link href="/onboarding" className="underline">set up by hand</Link> instead.</p>}
          </>
        )}
      </div>
    </main>
  );
}
