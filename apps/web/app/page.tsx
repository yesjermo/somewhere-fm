"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { NetworkResponse } from "@shared/api";
import { MatchReveal } from "@/components/matching/MatchReveal";
import { InfoPanel } from "@/components/network/InfoPanel";
import { NetworkCanvas, type NetworkHandle } from "@/components/network/NetworkCanvas";
import { NetworkControls, type Filter } from "@/components/network/NetworkControls";
import { useHydrated, useReducedMotion } from "@/hooks/useSessionTools";
import { api } from "@/lib/api";
import { NODE_COLORS, label, pct, place } from "@/lib/format";
import { useSession } from "@/stores/session";

export default function Home() {
  const hydrated = useHydrated();
  const token = useSession((s) => s.token);
  const kind = useSession((s) => s.kind);
  const paused = useSession((s) => s.paused);
  const setPaused = useSession((s) => s.setPaused);
  const reveal = useSession((s) => s.reveal);
  const setReveal = useSession((s) => s.setReveal);
  const reduced = useReducedMotion();
  const net = useRef<NetworkHandle>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const [filter, setFilter] = useState<Filter>("all");
  const [listView, setListView] = useState(false);

  const { data, error, isLoading, refetch } = useQuery({
    queryKey: ["network", token],
    queryFn: () => api<NetworkResponse>("/api/v1/network?limit=60"),
    enabled: hydrated,
  });

  const viewer = data?.nodes.find((n) => n.is_viewer) ?? null;
  const nodes = useMemo(
    () =>
      (data?.nodes ?? []).map((n) => ({
        id: n.id,
        label: n.is_viewer ? "you" : label(n),
        color: NODE_COLORS[n.color] ?? NODE_COLORS.green,
        isViewer: n.is_viewer,
        similarity: n.similarity,
        rank: n.rank,
      })),
    [data],
  );
  const links = useMemo(() => data?.edges ?? [], [data]);

  const filterFn = useMemo(() => {
    if (!data || filter === "all") return null;
    const byId = new Map(data.nodes.map((n) => [n.id, n]));
    return (id: string) => {
      const n = byId.get(id);
      if (!n) return false;
      if (filter === "closest") return n.rank != null && n.rank <= 12;
      if (filter === "region") return !!viewer?.region && n.region === viewer.region;
      return !!viewer?.university && n.university === viewer.university;
    };
  }, [data, filter, viewer]);

  const selectedNode = data?.nodes.find((n) => n.id === selected) ?? null;
  const onSelect = useCallback((id: string | null) => setSelected(id), []);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setSelected(null);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const ranked = useMemo(() => (data?.nodes ?? []).filter((n) => !n.is_viewer).sort((a, b) => (b.similarity ?? 0) - (a.similarity ?? 0)), [data]);

  return (
    <main className="fixed inset-0 overflow-hidden" data-testid="home" data-canvas>
      <h1 className="sr-only">somewhere.fm: your listener network</h1>
      <NetworkCanvas
        ref={net}
        nodes={nodes}
        links={links}
        viewerId={data?.viewer ?? null}
        selectedId={selected}
        onSelect={onSelect}
        paused={paused}
        reducedMotion={reduced}
        filter={filterFn}
      />

      {isLoading && <p className="meta fixed left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2">drawing the network…</p>}
      {error && (
        <div className="paper fixed left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2 p-5 w-[min(92vw,380px)] text-center z-30">
          <p className="text-[15px]">{(error as Error).message}</p>
          <p className="meta mt-2">start it with: uv run uvicorn somewhere_api.main:app --port 8000</p>
          <button className="btn btn-ghost mt-3" onClick={() => refetch()}>try again</button>
        </div>
      )}

      {hydrated && kind !== "member" && data && (
        <p className="meta fixed left-4 md:left-6 top-[62px] md:top-[74px] z-20 max-w-[280px]">
          {kind === "anon" ? "viewing the demo listener in san francisco. " : "demo mode. "}
          everyone here is simulated.{" "}
          <Link href="/onboarding" className="link-underline">add your own taste</Link>
        </p>
      )}

      {listView && data && (
        <section className="paper fixed z-30 left-3 right-3 top-24 bottom-[150px] md:left-auto md:right-6 md:top-24 md:bottom-28 md:w-[340px] overflow-auto p-2 fade-up" aria-label="listeners as a list">
          <h2 className="meta px-2 py-1">{ranked.length} listeners, most alike first</h2>
          <ul>
            {ranked.map((n) => (
              <li key={n.id}>
                <button type="button" onClick={() => setSelected(n.id)} aria-pressed={selected === n.id}
                  className={`w-full flex items-center gap-3 px-2 py-2 rounded-lg text-left hover:bg-black/[0.03] ${selected === n.id ? "bg-black/[0.05]" : ""}`}>
                  <span className="h-3 w-3 rounded-full shrink-0" style={{ background: NODE_COLORS[n.color] }} aria-hidden />
                  <span className="flex-1 min-w-0">
                    <span className="block text-[14px] truncate">{label(n)}</span>
                    <span className="block meta truncate">{place(n)}</span>
                  </span>
                  <span className="font-mono text-[12px]">{pct(n.similarity)}</span>
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}

      <InfoPanel node={selectedNode} isViewer={!!selectedNode?.is_viewer} onClose={() => setSelected(null)} />

      <NetworkControls
        onZoomIn={() => net.current?.zoomBy(1.25)}
        onZoomOut={() => net.current?.zoomBy(0.8)}
        onReset={() => net.current?.reset()}
        onCenter={() => data && net.current?.centerOn(data.viewer)}
        onShuffle={() => net.current?.reheat()}
        paused={paused}
        onPause={() => setPaused(!paused)}
        listView={listView}
        onListView={() => setListView((v) => !v)}
        filter={filter}
        onFilter={setFilter}
      />

      {reveal && data && (
        <MatchReveal
          items={reveal}
          reducedMotion={reduced}
          onStart={() => {
            const ids = reveal.map((r) => r.user.id).filter((id) => data.nodes.some((n) => n.id === id));
            net.current?.reveal(ids[0] ?? null, ids.slice(0, 6));
          }}
          onDone={(bestId) => {
            setReveal(null);
            if (bestId) setSelected(bestId);
          }}
        />
      )}
    </main>
  );
}
