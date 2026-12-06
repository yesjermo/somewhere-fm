"use client";

import type { ReactNode } from "react";

function Ctl({ label, onClick, pressed, children }: { label: string; onClick: () => void; pressed?: boolean; children: ReactNode }) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-label={label}
      title={label}
      aria-pressed={pressed}
      className={`h-10 w-10 md:h-9 md:w-9 grid place-items-center rounded-full text-[15px] transition-colors ${pressed ? "bg-[var(--text)] text-[var(--surface)]" : "hover:bg-black/5"}`}
    >
      {children}
    </button>
  );
}

export type Filter = "all" | "closest" | "region" | "campus";

export function NetworkControls(p: {
  onZoomIn: () => void;
  onZoomOut: () => void;
  onReset: () => void;
  onCenter: () => void;
  onShuffle: () => void;
  paused: boolean;
  onPause: () => void;
  listView: boolean;
  onListView: () => void;
  filter: Filter;
  onFilter: (f: Filter) => void;
}) {
  return (
    <div className="fixed z-30 right-3 md:right-6 top-20 md:top-auto md:bottom-6 flex flex-col items-end gap-2">
      <div className="paper flex flex-col md:flex-row items-center p-1" role="toolbar" aria-label="network controls">
        <Ctl label="zoom in" onClick={p.onZoomIn}>+</Ctl>
        <Ctl label="zoom out" onClick={p.onZoomOut}>−</Ctl>
        <Ctl label="reset view" onClick={p.onReset}>⤢</Ctl>
        <Ctl label="center on me" onClick={p.onCenter}>◎</Ctl>
        <Ctl label="shuffle layout" onClick={p.onShuffle}>↻</Ctl>
        <Ctl label={p.paused ? "resume motion" : "pause motion"} onClick={p.onPause} pressed={p.paused}>{p.paused ? "▶" : "❙❙"}</Ctl>
        <Ctl label="list view" onClick={p.onListView} pressed={p.listView}>☰</Ctl>
      </div>
      <div className="paper hidden md:flex items-center gap-1 p-1 text-[12px]" role="group" aria-label="filter listeners">
        {(["all", "closest", "region", "campus"] as Filter[]).map((f) => (
          <button key={f} type="button" aria-pressed={p.filter === f} onClick={() => p.onFilter(f)} className={`px-2.5 h-7 rounded-full ${p.filter === f ? "bg-[var(--text)] text-[var(--surface)]" : "muted hover:opacity-100"}`}>
            {f === "closest" ? "closest 12" : f === "region" ? "my region" : f}
          </button>
        ))}
      </div>
    </div>
  );
}
