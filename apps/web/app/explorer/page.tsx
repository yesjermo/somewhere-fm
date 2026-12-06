"use client";

import { useQuery } from "@tanstack/react-query";
import katex from "katex";
import Link from "next/link";
import { useDeferredValue, useMemo, useState } from "react";
import type { ExplorerResponse } from "@shared/api";
import { Page, PageTitle } from "@/components/shell/AppShell";
import { Dot, ErrorNote, Loading, SimTag } from "@/components/shell/ui";
import { useHydrated } from "@/hooks/useSessionTools";
import { api } from "@/lib/api";
import { COMPONENT_LABELS, label, pct } from "@/lib/format";
import { useSession } from "@/stores/session";

const DEFAULTS = { artist: 0.25, rare: 0.2, history: 0.2, habits: 0.15, genre: 0.1, prefs: 0.1 };

const FORMULAS: { title: string; tex: string; note: string }[] = [
  { title: "artist similarity", tex: String.raw`\cos(\mathbf{a},\mathbf{b}) = \frac{\mathbf{a}\cdot\mathbf{b}}{\lVert\mathbf{a}\rVert\,\lVert\mathbf{b}\rVert}`, note: "on TF-IDF weighted, time-decayed artist vectors" },
  { title: "rarity", tex: String.raw`\mathrm{idf}(x) = \min\!\Big(\log\frac{N}{\max(n_x,\,n_{\min})},\ c\Big)`, note: "small artists count more; a population floor stops one-listener artists dominating" },
  { title: "time decay", tex: String.raw`w(t) = 2^{-\Delta t / h}`, note: "half-lives of 30, 180 and 730 days" },
  { title: "genre similarity", tex: String.raw`S_{g} = 1 - \sqrt{\mathrm{JSD}(P\,\Vert\,Q)}`, note: "Jensen–Shannon distance, base 2" },
  { title: "historical trajectory", tex: String.raw`S_{h} = 1 - \tfrac{1}{L}\,\mathrm{DTW}_{w}\big(P_{1..T},\,Q_{1..T}\big)`, note: "dynamic time warping over monthly genre mixes, Sakoe–Chiba band" },
  { title: "masked score", tex: String.raw`S = \frac{\sum_i m_i\, w_i\, s_i}{\sum_i m_i\, w_i},\quad \mathrm{coverage} = \frac{\sum_i m_i w_i}{\sum_i w_i}`, note: "signals with no data (m = 0) drop out instead of counting as zero" },
  { title: "reciprocity", tex: String.raw`M_{ab} = \frac{2\,S_{a\to b}\,S_{b\to a}}{S_{a\to b} + S_{b\to a}}`, note: "harmonic mean: a match has to work both ways" },
  { title: "diversity (MMR)", tex: String.raw`\arg\max_{c}\ \lambda\, M_{ac} - (1-\lambda)\max_{s\in R} \mathrm{sim}(c, s)`, note: "so the list isn't ten copies of the same person" },
  { title: "network distance", tex: String.raw`d_{ij} = d_{\min} + (1 - S_{ij})(d_{\max} - d_{\min})`, note: "how far apart two circles settle on the homepage" },
];

function Tex({ tex }: { tex: string }) {
  const html = useMemo(() => katex.renderToString(tex, { throwOnError: false, displayMode: true, output: "htmlAndMathml" }), [tex]);
  return <div className="overflow-x-auto text-[15px]" dangerouslySetInnerHTML={{ __html: html }} />;
}

function Slider({ label: l, value, min = 0, max = 1, step = 0.01, onChange, fmt }: { label: string; value: number; min?: number; max?: number; step?: number; onChange: (v: number) => void; fmt?: (v: number) => string }) {
  return (
    <label className="block">
      <span className="flex justify-between text-[13px]"><span>{l}</span><span className="font-mono text-[12px]">{fmt ? fmt(value) : value.toFixed(2)}</span></span>
      <input type="range" min={min} max={max} step={step} value={value} onChange={(e) => onChange(Number(e.target.value))} className="w-full accent-[var(--connection)]" />
    </label>
  );
}

export default function Explorer() {
  const hydrated = useHydrated();
  const token = useSession((s) => s.token);
  const [weights, setWeights] = useState<Record<string, number>>(DEFAULTS);
  const [mmr, setMmr] = useState(0.75);
  const [pool, setPool] = useState(80);
  const [horizon, setHorizon] = useState<number | null>(null);
  const [rankBy, setRankBy] = useState<"mutual" | "similarity">("mutual");
  const [graph, setGraph] = useState(true);
  const body = useDeferredValue({ weights, mmr_lambda: mmr, pool, horizon_blend: horizon, rank_by: rankBy, use_graph: graph, k: 12 });

  const { data, error, isFetching } = useQuery({
    queryKey: ["explorer", body, token],
    queryFn: () => api<ExplorerResponse>("/api/v1/explorer/simulate", { method: "POST", json: body }),
    enabled: hydrated,
    placeholderData: (prev) => prev,
  });

  return (
    <Page wide>
      <PageTitle eyebrow="resonance explorer" title="move the weights. watch your matches change.">
        this is the real engine running on the demo world. nothing here is saved, and the defaults live in a versioned config file.
      </PageTitle>

      <div className="grid lg:grid-cols-[320px_1fr] gap-8">
        <aside className="paper p-5 space-y-4 h-fit lg:sticky lg:top-24">
          <p className="meta">signal weights (normalized on the server)</p>
          {Object.keys(DEFAULTS).map((k) => (
            <Slider key={k} label={COMPONENT_LABELS[k]} value={weights[k]} onChange={(v) => setWeights((w) => ({ ...w, [k]: v }))} />
          ))}
          <hr className="rule" />
          <Slider label="diversity λ (1 = pure relevance)" value={mmr} onChange={setMmr} />
          <Slider label="candidate pool" value={pool} min={10} max={300} step={10} onChange={setPool} fmt={(v) => String(v)} />
          <label className="flex items-center gap-2 text-[13px]">
            <input type="checkbox" checked={horizon !== null} onChange={(e) => setHorizon(e.target.checked ? 0.5 : null)} className="accent-[var(--connection)]" />
            override time horizon
          </label>
          {horizon !== null && <Slider label="recent (30d) ← → long-term (2y)" value={horizon} onChange={setHorizon} />}
          <label className="flex items-center gap-2 text-[13px]">
            <input type="checkbox" checked={graph} onChange={(e) => setGraph(e.target.checked)} className="accent-[var(--connection)]" />
            add graph candidates (personalized pagerank)
          </label>
          <div className="flex gap-2" role="radiogroup" aria-label="rank by">
            {(["mutual", "similarity"] as const).map((r) => <button key={r} role="radio" aria-checked={rankBy === r} className="chip" onClick={() => setRankBy(r)}>{r === "mutual" ? "rank by mutual" : "rank by one-way"}</button>)}
          </div>
          <button className="btn btn-ghost w-full" onClick={() => { setWeights(DEFAULTS); setMmr(0.75); setPool(80); setHorizon(null); setRankBy("mutual"); setGraph(true); }}>reset to defaults</button>
        </aside>

        <section aria-live="polite">
          <p className="meta mb-3">{data ? `${data.items.length} matches · ${data.elapsed_ms} ms on this machine · pool ${data.candidate_pool}` : ""}{isFetching ? " · recalculating…" : ""}</p>
          <ErrorNote error={error} />
          {!data && !error && <Loading />}
          <ol className="space-y-2">
            {data?.items.map((it) => (
              <li key={it.user.id} className="paper px-4 py-3 flex items-start gap-3">
                <span className="font-mono text-[12px] w-5 pt-0.5 muted">{it.rank}</span>
                <span className="pt-1"><Dot color={it.user.color} /></span>
                <div className="flex-1 min-w-0">
                  <Link href={`/connection/${it.user.id}`} className="text-[15px] hover:underline">{label(it.user)}</Link> <SimTag on={it.user.simulated} />
                  <p className="meta truncate">{it.why?.[0]}</p>
                  <div className="mt-2 flex gap-1" aria-hidden>
                    {Object.entries(it.components).map(([k, v]) => (
                      <span key={k} title={`${COMPONENT_LABELS[k]}: ${pct(v)}`} className="h-1.5 flex-1 rounded-full bg-violet" style={{ opacity: v == null ? 0.08 : 0.15 + 0.85 * v }} />
                    ))}
                  </div>
                </div>
                <div className="text-right">
                  <p className="font-mono text-[14px]">{pct(it.mutual)}</p>
                  <p className="meta">cov {pct(it.coverage)}</p>
                </div>
              </li>
            ))}
          </ol>
        </section>
      </div>

      <section className="mt-16">
        <h2 className="text-[22px] tracking-[-0.03em] font-medium mb-6">the math</h2>
        <div className="grid md:grid-cols-2 gap-4">
          {FORMULAS.map((f) => (
            <div key={f.title} className="paper p-5">
              <p className="meta">{f.title}</p>
              <Tex tex={f.tex} />
              <p className="muted text-[13px]">{f.note}</p>
            </div>
          ))}
        </div>
        <p className="meta mt-4">full derivations and evaluation live in docs/RESONANCE.md.</p>
      </section>
    </Page>
  );
}
