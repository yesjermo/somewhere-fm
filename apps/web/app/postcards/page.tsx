"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useState } from "react";
import type { Postcard } from "@shared/api";
import { Compose, STAMP_GLYPH } from "@/components/postcards/Compose";
import { Page, PageTitle } from "@/components/shell/AppShell";
import { Dot, Empty, ErrorNote, Loading, RequireSession, SimTag, Tabs } from "@/components/shell/ui";
import { api } from "@/lib/api";
import { label } from "@/lib/format";
import { useSession } from "@/stores/session";

type Box = "inbox" | "sent" | "drafts";

function Card({ p, onChange }: { p: Postcard; onChange: () => void }) {
  const [err, setErr] = useState<unknown>(null);
  const [replying, setReplying] = useState(false);
  const patch = async (json: object) => {
    setErr(null);
    try {
      await api(`/api/v1/postcards/${p.id}`, { method: "PATCH", json });
      onChange();
    } catch (e) {
      setErr(e);
    }
  };
  return (
    <article className="unfold">
      <div className="paper grain p-5 md:p-6 grid md:grid-cols-[1fr_auto] gap-4" style={{ background: "#FFFDF7" }}>
        <div>
          {p.prompt && <p className="meta mb-2">{p.prompt}</p>}
          <p className="text-[17px] leading-relaxed whitespace-pre-line">{p.body}</p>
          {(p.artist_ref || p.link) && (
            <p className="mt-3 text-[14px]">
              {p.artist_ref && <span className="chip" aria-pressed="false">♪ {p.artist_ref}</span>}{" "}
              {p.link && <a href={p.link} target="_blank" rel="noopener noreferrer nofollow" className="link-underline">listen</a>}
            </p>
          )}
        </div>
        <div className="md:border-l rule md:pl-5 flex md:flex-col justify-between gap-3 min-w-[170px]">
          <div className="h-14 w-12 border-2 border-dashed rule grid place-items-center text-[22px] self-start md:self-end" aria-label={`${p.stamp} stamp`}>{STAMP_GLYPH[p.stamp]}</div>
          <div className="text-[13px]">
            <p className="flex items-center gap-2"><Dot color={p.other.color} size={9} /> {p.direction === "received" ? "from" : "to"} {label(p.other)}</p>
            <p className="meta mt-0.5">{p.from_region ?? "somewhere"} → {p.to_region ?? "somewhere"}</p>
            <p className="meta">{p.created_at.slice(0, 10)} · {p.status}</p>
            <div className="mt-1"><SimTag on={p.simulated || p.other.simulated} /></div>
          </div>
        </div>
      </div>
      <div className="flex flex-wrap gap-2 mt-2">
        {p.direction === "received" && p.status === "sent" && (
          <>
            <button className="btn btn-dark" onClick={() => patch({ status: "accepted" })}>accept</button>
            <button className="btn btn-ghost" onClick={() => patch({ status: "declined" })}>decline</button>
          </>
        )}
        {p.direction === "received" && p.status === "accepted" && <button className="btn btn-ghost" onClick={() => setReplying((v) => !v)}>reply</button>}
        {p.status === "draft" && <button className="btn btn-dark" onClick={() => patch({ status: "sent" })}>send draft</button>}
        {p.other.kind !== "gone" && <Link href={`/connection/${p.other.id}`} className="btn btn-ghost">parallel lives</Link>}
      </div>
      {p.status === "accepted" && <p className="meta mt-2">you&apos;re connected. contact-handle exchange isn&apos;t built yet; keep the conversation in postcards for now.</p>}
      <ErrorNote error={err} />
      {replying && <div className="mt-3"><Compose recipientId={p.other.id} recipientName={p.other.alias} /></div>}
    </article>
  );
}

function Boxes() {
  const token = useSession((s) => s.token);
  const qc = useQueryClient();
  const [box, setBox] = useState<Box>("inbox");
  const { data, error, isLoading } = useQuery({ queryKey: ["postcards", box, token], queryFn: () => api<{ items: Postcard[] }>(`/api/v1/postcards?box=${box}`) });
  return (
    <>
      <Tabs label="mailbox" value={box} onChange={setBox} options={[{ value: "inbox", label: "inbox" }, { value: "sent", label: "sent" }, { value: "drafts", label: "drafts" }]} />
      {isLoading && <Loading />}
      <ErrorNote error={error} />
      {data && data.items.length === 0 && (
        <Empty title={box === "inbox" ? "no postcards yet." : box === "sent" ? "you haven't sent any." : "no drafts."}>
          find someone on <Link href="/parallel" className="link-underline">parallel lives</Link> and send the first one.
        </Empty>
      )}
      <div className="space-y-8">{data?.items.map((p) => <Card key={p.id} p={p} onChange={() => qc.invalidateQueries({ queryKey: ["postcards"] })} />)}</div>
    </>
  );
}

export default function Postcards() {
  return (
    <Page>
      <PageTitle eyebrow="postcards" title="slow mail between strangers.">
        a postcard is a few lines about a song. you can send ten a day, and only one at a time to someone who hasn&apos;t answered yet.
      </PageTitle>
      <RequireSession why="postcards need a mailbox.">
        <Boxes />
      </RequireSession>
    </Page>
  );
}
