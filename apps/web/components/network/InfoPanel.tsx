"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import type { NetworkNode, SimilarityResponse } from "@shared/api";
import { api } from "@/lib/api";
import { COMPONENT_LABELS, NODE_COLORS, label, pct, place } from "@/lib/format";

export function SimulatedBadge() {
  return <span className="meta rounded-full border rule px-2 py-0.5">simulated profile</span>;
}

export function ComponentBars({ components, weights }: { components: Record<string, number | null | undefined>; weights?: Record<string, number> }) {
  return (
    <dl className="space-y-2">
      {Object.entries(components).map(([k, v]) => (
        <div key={k}>
          <div className="flex justify-between text-[13px]">
            <dt>
              {COMPONENT_LABELS[k] ?? k}
              {weights?.[k] != null && <span className="meta ml-1">×{weights[k].toFixed(2)}</span>}
            </dt>
            <dd className="font-mono text-[12px]">{v == null ? "not enough data" : pct(v)}</dd>
          </div>
          <div className="mt-1 h-[3px] rounded-full bg-black/5 overflow-hidden" aria-hidden>
            <div className="h-full rounded-full bg-violet transition-[width] duration-500" style={{ width: `${Math.round((v ?? 0) * 100)}%`, opacity: v == null ? 0.2 : 1 }} />
          </div>
        </div>
      ))}
    </dl>
  );
}

/** Bottom-left on desktop; a bottom sheet on mobile. */
export function InfoPanel({ node, onClose, isViewer }: { node: NetworkNode | null; onClose: () => void; isViewer: boolean }) {
  const enabled = !!node && !isViewer;
  const { data, isLoading, error } = useQuery({
    queryKey: ["similarity", node?.id],
    queryFn: () => api<SimilarityResponse>(`/api/v1/connections/${node!.id}/similarity`),
    enabled,
  });

  if (!node) {
    return (
      <aside className="paper fade-up fixed z-30 left-3 right-3 bottom-[76px] md:bottom-6 md:left-6 md:right-auto md:w-[340px] p-4" aria-live="polite">
        <p className="text-[15px] leading-snug">every circle is a listener. lines are resonance.</p>
        <p className="muted text-[13px] mt-1.5">tap someone to see why the two of you landed near each other. closer means more alike over time, not just this week.</p>
      </aside>
    );
  }

  return (
    <aside
      className="paper fade-up fixed z-30 left-3 right-3 bottom-[76px] md:bottom-6 md:left-6 md:right-auto md:w-[360px] p-4 max-h-[52vh] md:max-h-[70vh] overflow-auto"
      aria-live="polite"
      aria-label={`about ${node.alias}`}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-start gap-3">
          <span className="mt-1 h-4 w-4 rounded-full shrink-0" style={{ background: NODE_COLORS[node.color] }} aria-hidden />
          <div>
            <h2 className="text-[17px] font-medium leading-tight">{isViewer ? "you" : label(node)}</h2>
            <p className="meta mt-0.5">
              {place(node)}
              {node.university ? ` · ${node.university}` : ""}
            </p>
          </div>
        </div>
        <button type="button" onClick={onClose} className="muted text-[13px] min-h-[32px] px-1" aria-label="close panel">close</button>
      </div>

      {isViewer ? (
        <p className="mt-3 text-[14px] muted">this is you. the people nearest you share the most history, rare artists and listening hours with you.</p>
      ) : (
        <>
          <div className="mt-3 flex items-baseline gap-2">
            <span className="text-[34px] leading-none tracking-[-0.04em] font-medium">{pct(node.similarity)}</span>
            <span className="muted text-[13px]">resonance</span>
            {node.simulated && <span className="ml-auto"><SimulatedBadge /></span>}
          </div>
          {node.low_confidence && <p className="meta mt-1">low confidence: not much shared data yet</p>}
          {isLoading && <p className="meta mt-3">reading both histories…</p>}
          {error && <p className="meta mt-3">{(error as Error).message}</p>}
          {data && (
            <>
              <ul className="mt-3 space-y-1 text-[14px] leading-snug">
                {data.explanation.sentences.slice(0, 3).map((s) => (
                  <li key={s}>{s}</li>
                ))}
              </ul>
              {data.explanation.shared_artists.length > 0 && (
                <p className="mt-3 text-[13px]">
                  <span className="meta">shared · </span>
                  {data.explanation.shared_artists.slice(0, 5).map((a) => a.name).join(", ")}
                </p>
              )}
              <div className="mt-4">
                <ComponentBars components={data.components} />
              </div>
            </>
          )}
          <div className="mt-4 flex gap-2">
            <Link href={`/connection/${node.id}`} className="btn btn-dark flex-1">see our parallel lives</Link>
          </div>
        </>
      )}
    </aside>
  );
}
