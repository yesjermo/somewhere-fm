"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import type { UserCard } from "@shared/api";
import { Page, PageTitle } from "@/components/shell/AppShell";
import { Dot, Empty, ErrorNote, Loading, RequireSession, SimTag } from "@/components/shell/ui";
import { api } from "@/lib/api";
import { label, pct, place } from "@/lib/format";
import { useSession } from "@/stores/session";

interface Archive {
  connections: { user: UserCard; status: string; similarity_at_connect: number | null; created_at: string }[];
  daily_history: { user: UserCard; date: string; similarity: number }[];
}

function Row({ u, right, sub }: { u: UserCard; right: string; sub: string }) {
  return (
    <li>
      <Link href={u.kind === "gone" ? "#" : `/connection/${u.id}`} className="flex items-center gap-3 py-3 border-b rule hover:opacity-80">
        <Dot color={u.color} />
        <span className="flex-1 min-w-0">
          <span className="block text-[15px] truncate">{u.kind === "gone" ? "someone who left" : label(u)} <SimTag on={u.simulated} /></span>
          <span className="block meta truncate">{sub}</span>
        </span>
        <span className="font-mono text-[12px]">{right}</span>
      </Link>
    </li>
  );
}

function List() {
  const token = useSession((s) => s.token);
  const { data, error, isLoading } = useQuery({ queryKey: ["archive", token], queryFn: () => api<Archive>("/api/v1/archive") });
  if (isLoading) return <Loading />;
  if (error) return <ErrorNote error={error} />;
  if (!data) return null;
  return (
    <div className="grid md:grid-cols-2 gap-10">
      <section>
        <h2 className="meta mb-2">saved & connected</h2>
        {data.connections.length === 0 ? <Empty title="nothing saved yet.">save someone from their parallel lives page.</Empty> : (
          <ul>{data.connections.map((c) => <Row key={c.user.id} u={c.user} right={pct(c.similarity_at_connect)} sub={`${c.status} · ${c.created_at.slice(0, 10)} · ${place(c.user)}`} />)}</ul>
        )}
      </section>
      <section>
        <h2 className="meta mb-2">every daily stranger</h2>
        {data.daily_history.length === 0 ? <Empty title="no daily strangers yet.">open parallel lives once a day to meet one.</Empty> : (
          <ul>{data.daily_history.map((d) => <Row key={d.date + d.user.id} u={d.user} right={pct(d.similarity)} sub={`${d.date} · ${place(d.user)}`} />)}</ul>
        )}
      </section>
    </div>
  );
}

export default function ArchivePage() {
  return (
    <Page wide>
      <PageTitle eyebrow="archive" title="the people you&apos;ve passed.">everyone you saved, connected with, or met as a daily stranger, with the resonance you had at the time.</PageTitle>
      <RequireSession why="your archive lives with your profile.">
        <List />
      </RequireSession>
    </Page>
  );
}
