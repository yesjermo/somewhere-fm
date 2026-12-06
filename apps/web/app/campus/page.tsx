"use client";

import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import type { RecommendationItem } from "@shared/api";
import { Page, PageTitle } from "@/components/shell/AppShell";
import { Empty, ErrorNote, Loading, PersonCard } from "@/components/shell/ui";
import { useHydrated } from "@/hooks/useSessionTools";
import { api } from "@/lib/api";
import { useSession } from "@/stores/session";

interface Campus { mine: string | null; verified: boolean; universities: { name: string; listeners: number }[] }

export default function CampusPage() {
  const hydrated = useHydrated();
  const token = useSession((s) => s.token);
  const [picked, setPicked] = useState<string | null>(null);
  const campus = useQuery({ queryKey: ["campus", token], queryFn: () => api<Campus>("/api/v1/campus"), enabled: hydrated });
  const uni = picked ?? campus.data?.mine ?? campus.data?.universities[0]?.name ?? null;
  const members = useQuery({
    queryKey: ["campus-members", uni, token],
    queryFn: () => api<{ university: string; listeners: number; items: RecommendationItem[] }>(`/api/v1/campus/members?university=${encodeURIComponent(uni!)}&k=10`),
    enabled: !!uni,
    retry: false,
  });

  return (
    <Page>
      <PageTitle eyebrow="campus" title="someone across the quad listens like you.">
        listeners who said they study at the same university, ranked by resonance. universities are self-reported and shown as unverified: campus email verification isn&apos;t built yet.
      </PageTitle>
      {campus.isLoading && <Loading />}
      <ErrorNote error={campus.error} />
      {campus.data && (
        <div className="flex flex-wrap gap-2 mb-8" role="radiogroup" aria-label="university">
          {campus.data.universities.slice(0, 14).map((u) => (
            <button key={u.name} role="radio" aria-checked={uni === u.name} className="chip" onClick={() => setPicked(u.name)}>
              {u.name} <span className="meta">{u.listeners}</span>
            </button>
          ))}
        </div>
      )}
      {uni && <p className="meta mb-4">{uni} · unverified{campus.data?.mine === uni ? " · your university" : ""}</p>}
      {members.isLoading && <Loading />}
      <ErrorNote error={members.error} />
      {members.data && members.data.items.length === 0 && <Empty title="no one close enough here yet." />}
      <div className="space-y-4">{members.data?.items.map((it) => <PersonCard key={it.user.id} item={it} />)}</div>
    </Page>
  );
}
