"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useDeferredValue, useRef, useState } from "react";
import type { WrappedCardPayload, WrappedMatches, WrappedMe } from "@shared/api";
import { Page, PageTitle } from "@/components/shell/AppShell";
import { Empty, ErrorNote, Loading, download } from "@/components/shell/ui";
import { BoardCard, CardForm, CardSummary, MatchCard, drawWrappedPoster } from "@/components/wrapped/parts";
import { useEnsureSession, useHydrated } from "@/hooks/useSessionTools";
import { api } from "@/lib/api";
import { useSession } from "@/stores/session";

const GROUPS = [
  { kind: "mutual", title: "you found each other" },
  { kind: "yours", title: "could be your twin" },
  { kind: "theirs", title: "looking for someone like you" },
] as const;

function Poster({ card }: { card: WrappedCardPayload }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const draw = () => {
    if (!canvas.current) return;
    drawWrappedPoster(canvas.current, card);
    setPreview(canvas.current.toDataURL("image/png"));
  };
  return (
    <div className="mt-4">
      <canvas ref={canvas} className="hidden" aria-hidden />
      <div className="flex flex-wrap gap-2">
        <button className="btn btn-ghost" onClick={draw}>make a story poster</button>
        {preview && <button className="btn btn-ghost" onClick={() => canvas.current?.toBlob((b) => b && download("looking-for-my-wrapped-twin-1080x1920.png", b))}>save png</button>}
      </div>
      {/* eslint-disable-next-line @next/next/no-img-element */}
      {preview && <img src={preview} alt="story poster: looking for my wrapped twin" className="mt-3 max-h-[480px] w-auto rounded-[12px] border rule" />}
    </div>
  );
}

export default function Wrapped() {
  const hydrated = useHydrated();
  const token = useSession((s) => s.token);
  const ensure = useEnsureSession();
  const qc = useQueryClient();
  const [editing, setEditing] = useState(false);
  const [q, setQ] = useState("");
  const query = useDeferredValue(q);
  const [limit, setLimit] = useState(12);
  const [err, setErr] = useState<unknown>(null);

  const me = useQuery({ queryKey: ["wrapped-me", token], queryFn: () => api<WrappedMe>("/api/v1/wrapped/me"), enabled: hydrated });
  const matches = useQuery({ queryKey: ["wrapped-matches", token], queryFn: () => api<WrappedMatches>("/api/v1/wrapped/matches"), enabled: hydrated });
  const board = useQuery({
    queryKey: ["wrapped-board", token, query, limit],
    queryFn: () => api<{ items: WrappedCardPayload[]; total: number }>(`/api/v1/wrapped/board?limit=${limit}&q=${encodeURIComponent(query)}`),
    enabled: hydrated,
    placeholderData: (prev) => prev,
  });

  const refresh = () => {
    setEditing(false);
    for (const k of ["wrapped-me", "wrapped-matches", "wrapped-board"]) qc.invalidateQueries({ queryKey: [k] });
  };
  const startOwn = async () => {
    setErr(null);
    try {
      await ensure();
      setEditing(true);
    } catch (e) {
      setErr(e);
    }
  };
  const remove = async () => {
    if (!confirm("delete your wrapped card? it disappears from the board straight away.")) return;
    try {
      await api("/api/v1/wrapped/me", { method: "DELETE" });
      refresh();
    } catch (e) {
      setErr(e);
    }
  };

  const data = me.data;
  const card = data?.card ?? null;
  const showForm = Boolean(data?.editable && (editing || !card));

  return (
    <Page>
      <PageTitle eyebrow={`wrapped ${data?.year ?? ""}`} title="find your wrapped twin.">
        your wrapped showed you a twin: someone, somewhere, who listened like you this year. type in what the card said, and what it would say about you. we
        check both directions, because a twin card doesn&apos;t always point back.
      </PageTitle>

      <section aria-labelledby="card-h" className="mb-12">
        <h2 id="card-h" className="meta mb-3">your card</h2>
        {me.isLoading && <Loading />}
        <ErrorNote error={me.error ?? err} />
        {data && showForm && <CardForm key={card?.id ?? "new"} initial={card} suggested={data.suggested} onSaved={refresh} onCancel={card ? () => setEditing(false) : undefined} />}
        {data && card && !showForm && (
          <>
            <CardSummary card={card}>
              {data.editable ? (
                <>
                  <button className="btn btn-dark" onClick={() => setEditing(true)}>edit</button>
                  <button className="btn btn-ghost" onClick={remove}>delete</button>
                </>
              ) : (
                <>
                  <p className="muted text-[14px] w-full">this is the demo listener&apos;s card. make your own to search with what your wrapped said.</p>
                  <button className="btn btn-dark" onClick={startOwn}>make my own card</button>
                </>
              )}
            </CardSummary>
            <Poster card={card} />
          </>
        )}
      </section>

      <section aria-labelledby="matches-h" className="mb-12">
        <h2 id="matches-h" className="meta mb-3">who it could be</h2>
        {matches.isLoading && <Loading>looking for someone like you…</Loading>}
        <ErrorNote error={matches.error} />
        {matches.data && !matches.data.has_card && <Empty title="post your card to see matches.">we compare it with every card on the board, in both directions.</Empty>}
        {matches.data?.has_card && matches.data.items.length === 0 && (
          <Empty title="no one matches yet.">twin cards are one-way, and your twin may not have posted. leave your card up: when someone posts a card that fits, they&apos;ll show here.</Empty>
        )}
        {matches.data && matches.data.items.length > 0 && (
          <div className="space-y-8">
            {GROUPS.map((g) => {
              const items = matches.data.items.filter((i) => i.kind === g.kind);
              if (!items.length) return null;
              return (
                <div key={g.kind}>
                  <h3 className="text-[18px] tracking-[-0.02em] font-medium mb-3">{g.title} <span className="meta">{items.length}</span></h3>
                  <div className="space-y-4">{items.map((i) => <MatchCard key={i.card.id} item={i} canWrite={Boolean(data?.editable)} />)}</div>
                </div>
              );
            })}
            <p className="meta">
              compared with {matches.data.pool_size} cards. {matches.data.simulated_in_pool} of them belong to simulated listeners in this demo world.
            </p>
          </div>
        )}
      </section>

      <section aria-labelledby="board-h">
        <h2 id="board-h" className="meta mb-3">the board {board.data ? `· ${board.data.total}` : ""}</h2>
        <label className="block max-w-md mb-4">
          <span className="sr-only">search the board</span>
          <input className="w-full rounded-[10px] border rule bg-transparent px-3 py-2 text-[15px]" placeholder="search a city, artist or sign" value={q}
            onChange={(e) => { setQ(e.target.value); setLimit(12); }} type="search" />
        </label>
        <ErrorNote error={board.error} />
        {board.data && board.data.items.length === 0 && <Empty title="nothing on the board matches that.">try a city, an artist, or a sign.</Empty>}
        <ul className="grid sm:grid-cols-2 gap-3">{board.data?.items.map((c) => <BoardCard key={c.id} card={c} />)}</ul>
        {board.data && board.data.total > board.data.items.length && (
          <button className="btn btn-ghost mt-4" onClick={() => setLimit((l) => Math.min(l + 12, 60))} disabled={limit >= 60}>show more</button>
        )}
      </section>
    </Page>
  );
}
