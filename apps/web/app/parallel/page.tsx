"use client";

import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import type { RecommendationItem } from "@shared/api";
import { Page, PageTitle } from "@/components/shell/AppShell";
import { Empty, ErrorNote, Loading, PersonCard, Tabs } from "@/components/shell/ui";
import { useHydrated } from "@/hooks/useSessionTools";
import { api } from "@/lib/api";
import { useSession } from "@/stores/session";

type Mode = "parallel" | "rare" | "opposites";

const INTRO: Record<Mode, string> = {
  parallel: "people whose listening moved like yours over months and years: the same artists, found around the same time, at the same hours of the night.",
  rare: "people who share your smallest artists. two listeners loving the same tiny band is a stronger signal than two loving the biggest one.",
  opposites: "almost no artists in common, but the same rhythms: when you listen, how you listen, what you're hoping to find.",
};

export default function Parallel() {
  const hydrated = useHydrated();
  const token = useSession((s) => s.token);
  const [mode, setMode] = useState<Mode>("parallel");

  const daily = useQuery({
    queryKey: ["daily", token],
    queryFn: () => api<{ date: string; item: RecommendationItem | null }>("/api/v1/recommendations/daily"),
    enabled: hydrated,
  });
  const list = useQuery({
    queryKey: ["recs", mode, token],
    queryFn: () => api<{ mode: Mode; items: RecommendationItem[] }>(`/api/v1/recommendations?mode=${mode}&k=10`),
    enabled: hydrated,
  });

  return (
    <Page>
      <PageTitle eyebrow="parallel lives" title="people who grew up on the same songs, somewhere else.">
        matches come from your whole history, not this week. the score blends six signals; every card says which ones carried it.
      </PageTitle>

      <section aria-labelledby="daily-h" className="mb-10">
        <h2 id="daily-h" className="meta mb-3">today&apos;s stranger {daily.data?.date ? `· ${daily.data.date}` : ""}</h2>
        {daily.isLoading && <Loading />}
        <ErrorNote error={daily.error} />
        {daily.data?.item && <PersonCard item={daily.data.item} />}
        {daily.data && !daily.data.item && <Empty title="no new stranger today.">you&apos;ve met everyone close enough for now. check back tomorrow.</Empty>}
      </section>

      <Tabs
        label="match type"
        value={mode}
        onChange={setMode}
        options={[
          { value: "parallel", label: "parallel lives" },
          { value: "rare", label: "rare overlaps" },
          { value: "opposites", label: "musical opposites" },
        ]}
      />
      <p className="muted text-[14px] -mt-3 mb-6 max-w-xl">{INTRO[mode]}</p>

      {list.isLoading && <Loading>listening for people like you…</Loading>}
      <ErrorNote error={list.error} />
      {list.data && list.data.items.length === 0 && (
        <Empty title="no one close enough yet.">we only show people when the overlap means something. add more artists or import your history on your profile.</Empty>
      )}
      <div className="space-y-4">
        {list.data?.items.map((it) => (
          <PersonCard key={it.user.id} item={it}>
            {mode === "rare" && it.rare_overlaps && it.rare_overlaps.length > 0 && (
              <ul className="mt-3 flex flex-wrap gap-2">
                {it.rare_overlaps.slice(0, 5).map((r) => (
                  <li key={r.name} className="chip">
                    {r.name} <span className="meta">{(r.listener_share * 100).toFixed(1)}% of listeners</span>
                  </li>
                ))}
              </ul>
            )}
          </PersonCard>
        ))}
      </div>
    </Page>
  );
}
