"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Page, PageTitle } from "@/components/shell/AppShell";
import { ErrorNote } from "@/components/shell/ui";
import { useEnsureSession, useHydrated } from "@/hooks/useSessionTools";
import { api } from "@/lib/api";
import { useSession } from "@/stores/session";

interface Stats { listeners: number; simulated_listeners: number; artists: number; tracks: number; listening_events: number; live_sessions_simulated: number; model: string; reference_now: string; seed: number }

const TOUR: [string, string, string][] = [
  ["/", "the network", "you're the circle in the middle. tap mei in tokyo: she's the planted twin."],
  ["/connection/demo-mei", "a parallel life", "two timelines, the artists you both found the same month, and the songs you played minutes apart."],
  ["/parallel", "parallel lives", "today's stranger, rare overlaps and musical opposites."],
  ["/midnight", "midnight radio", "tune in with any song and see who's on the same frequency."],
  ["/dna", "music dna", "five views of the demo listener's history, and a poster."],
  ["/explorer", "the explorer", "move the weights and watch the ranking change."],
];

export default function Demo() {
  const router = useRouter();
  const hydrated = useHydrated();
  const token = useSession((s) => s.token);
  const ensure = useEnsureSession();
  const [err, setErr] = useState<unknown>(null);
  const stats = useQuery({ queryKey: ["stats"], queryFn: () => api<Stats>("/api/v1/stats") });

  return (
    <Page>
      <PageTitle eyebrow="demo" title="a world of simulated listeners, and one of them is you.">
        the demo puts you in the shoes of a listener in san francisco with three years of history. starting it gives you a private copy, so postcards and saves are yours. demo copies older than a week are cleared when the server restarts.
      </PageTitle>
      {stats.data && (
        <dl className="grid grid-cols-2 sm:grid-cols-4 gap-3 mb-8">
          {[["listeners", stats.data.simulated_listeners], ["artists", stats.data.artists], ["plays", stats.data.listening_events], ["live sessions", stats.data.live_sessions_simulated]].map(([k, v]) => (
            <div key={k} className="paper p-4"><dt className="meta">{k}</dt><dd className="text-[24px] tracking-[-0.04em] font-medium mt-1">{Number(v).toLocaleString()}</dd></div>
          ))}
        </dl>
      )}
      {stats.data && <p className="meta -mt-5 mb-8">generated with seed {stats.data.seed}, frozen at {stats.data.reference_now.slice(0, 10)} · model {stats.data.model}</p>}
      <div className="flex flex-wrap gap-2 mb-10">
        <button className="btn btn-dark" disabled={!hydrated} onClick={async () => {
          try { await ensure(); router.push("/"); } catch (e) { setErr(e); }
        }}>{token ? "continue the demo" : "start the demo"}</button>
        <Link href="/onboarding" className="btn btn-ghost">use my own taste instead</Link>
      </div>
      <ErrorNote error={err} />
      <ol className="space-y-2">
        {TOUR.map(([href, t, d], i) => (
          <li key={href}>
            <Link href={href} className="paper flex gap-4 p-4 hover:opacity-90">
              <span className="font-mono text-[12px] muted pt-0.5">{String(i + 1).padStart(2, "0")}</span>
              <span><span className="block text-[15px]">{t}</span><span className="block muted text-[13px]">{d}</span></span>
            </Link>
          </li>
        ))}
      </ol>
    </Page>
  );
}
