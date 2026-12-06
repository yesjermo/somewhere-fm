"use client";

import { useQuery } from "@tanstack/react-query";
import { useRef, useState } from "react";
import type { DnaResponse } from "@shared/api";
import { Page, PageTitle } from "@/components/shell/AppShell";
import { ErrorNote, Loading, Tabs, download } from "@/components/shell/ui";
import { Clock, Constellation, Evolution, Fingerprint, Metrics, drawPoster } from "@/components/visualization/Dna";
import { useEnsureSession, useHydrated } from "@/hooks/useSessionTools";
import { api } from "@/lib/api";
import { useSession } from "@/stores/session";

type Mode = "fingerprint" | "clock" | "evolution" | "constellation" | "numbers";
const SIZES = [
  { label: "story · 1080×1920", w: 1080, h: 1920 },
  { label: "portrait · 1080×1350", w: 1080, h: 1350 },
  { label: "square · 1080×1080", w: 1080, h: 1080 },
];

export default function DnaPage() {
  const hydrated = useHydrated();
  const token = useSession((s) => s.token);
  const ensure = useEnsureSession();
  const [mode, setMode] = useState<Mode>("fingerprint");
  const [size, setSize] = useState(0);
  const [preview, setPreview] = useState<string | null>(null);
  const [capsule, setCapsule] = useState<string | null>(null);
  const [err, setErr] = useState<unknown>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const { data, error, isLoading } = useQuery({ queryKey: ["dna", token], queryFn: () => api<DnaResponse>("/api/v1/dna"), enabled: hydrated });

  const makePoster = () => {
    if (!data || !canvas.current) return;
    const s = SIZES[size];
    drawPoster(canvas.current, data, s.w, s.h);
    setPreview(canvas.current.toDataURL("image/png"));
  };

  return (
    <Page wide>
      <PageTitle eyebrow="my music dna" title={data ? data.archetype.label : "your listening, drawn."}>
        {data ? `${data.archetype.reason}. ${data.archetype.disclaimer}` : "five ways of looking at how you listen."}
      </PageTitle>
      {isLoading && <Loading>reading your history…</Loading>}
      <ErrorNote error={error} />
      {data && (
        <>
          <p className="meta -mt-4 mb-6">
            {data.source === "history" ? `${data.total_events.toLocaleString()} plays over ${data.months_of_history} months` : "based on the favourites you picked. import your history for the full picture."}
          </p>
          <Tabs label="visualization" value={mode} onChange={setMode} options={[
            { value: "fingerprint", label: "fingerprint" },
            { value: "clock", label: "listening clock" },
            { value: "evolution", label: "evolution" },
            { value: "constellation", label: "artist constellation" },
            { value: "numbers", label: "the numbers" },
          ]} />
          <div key={mode} className="fade-up min-h-[340px] grid place-items-center">
            {mode === "fingerprint" && <Fingerprint dna={data} size={400} />}
            {mode === "clock" && <Clock hours={data.hours} size={340} />}
            {mode === "evolution" && <div className="w-full"><Evolution dna={data} /></div>}
            {mode === "constellation" && <Constellation dna={data} size={420} />}
            {mode === "numbers" && <div className="w-full"><Metrics dna={data} /></div>}
          </div>

          <section className="mt-16 grid md:grid-cols-2 gap-8 items-start">
            <div>
              <h2 className="text-[22px] tracking-[-0.03em] font-medium">make a poster</h2>
              <p className="muted text-[14px] mt-1">drawn in your browser. nothing is uploaded.</p>
              <div className="mt-4 flex flex-wrap gap-2" role="radiogroup" aria-label="poster size">
                {SIZES.map((s, i) => <button key={s.label} role="radio" aria-checked={size === i} className="chip" onClick={() => setSize(i)}>{s.label}</button>)}
              </div>
              <div className="mt-4 flex gap-2">
                <button className="btn btn-dark" onClick={makePoster}>draw poster</button>
                {preview && <button className="btn btn-ghost" onClick={() => canvas.current?.toBlob((b) => b && download(`somewhere-dna-${SIZES[size].w}x${SIZES[size].h}.png`, b))}>save png</button>}
              </div>

              <h2 className="text-[22px] tracking-[-0.03em] font-medium mt-12">time capsule</h2>
              <p className="muted text-[14px] mt-1">freeze this version of your taste. later, see how far you&apos;ve drifted.</p>
              <button className="btn btn-ghost mt-3" onClick={async () => {
                setErr(null);
                try {
                  await ensure();
                  const r = await api<{ id: string; created_at: string }>("/api/v1/dna/capsule", { method: "POST" });
                  setCapsule(`sealed ${r.created_at.slice(0, 10)}.`);
                } catch (e) {
                  setErr(e);
                }
              }}>seal a capsule</button>
              {capsule && <p className="meta mt-2" role="status">{capsule}</p>}
              <ErrorNote error={err} />
            </div>
            <div className="grid place-items-center">
              <canvas ref={canvas} className="hidden" />
              {preview ? (
                // eslint-disable-next-line @next/next/no-img-element
                <img src={preview} alt="your music dna poster" className="max-h-[560px] w-auto rounded-[12px] border rule shadow-sm" />
              ) : (
                <div className="paper w-full max-w-[315px] aspect-[9/16] grid place-items-center meta">poster preview</div>
              )}
            </div>
          </section>
        </>
      )}
    </Page>
  );
}
