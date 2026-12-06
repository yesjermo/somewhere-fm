"use client";

import { forwardRef, useEffect, useImperativeHandle, useRef } from "react";
import { NetworkEngine, type EngineLinkInput, type EngineNodeInput, type Theme } from "@/lib/network/engine";

export interface NetworkHandle {
  zoomBy(f: number): void;
  reset(): void;
  centerOn(id: string): void;
  reheat(): void;
  select(id: string | null): void;
  reveal(bestId: string | null, topIds: string[]): void;
  clearReveal(): void;
}

interface Props {
  nodes: EngineNodeInput[];
  links: EngineLinkInput[];
  viewerId: string | null;
  selectedId: string | null;
  onSelect: (id: string | null) => void;
  onHover?: (id: string | null) => void;
  paused?: boolean;
  reducedMotion?: boolean;
  theme?: Theme;
  filter?: ((id: string) => boolean) | null;
  label?: string;
  labelMinRadius?: number;
  className?: string;
}

/**
 * Canvas + d3-force network. The canvas is aria-hidden; the same people are listed
 * as real buttons for keyboard and screen reader users (visually hidden until focused;
 * the parent can also show a full list view).
 */
export const NetworkCanvas = forwardRef<NetworkHandle, Props>(function NetworkCanvas(
  { nodes, links, viewerId, selectedId, onSelect, onHover, paused = false, reducedMotion = false, theme = "day", filter = null, label = "listener network", labelMinRadius = 0, className = "" },
  ref,
) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const engineRef = useRef<NetworkEngine | null>(null);
  const cbRef = useRef({ onSelect, onHover });
  useEffect(() => {
    cbRef.current = { onSelect, onHover };
  });

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const engine = new NetworkEngine(
      canvas,
      { onSelect: (id) => cbRef.current.onSelect(id), onHover: (id) => cbRef.current.onHover?.(id) },
      { reducedMotion },
    );
    engineRef.current = engine;
    return () => {
      engine.destroy();
      engineRef.current = null;
    };
    // the engine lives for the lifetime of the canvas
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    engineRef.current?.setData(nodes, links, viewerId);
  }, [nodes, links, viewerId]);

  useEffect(() => {
    engineRef.current?.select(selectedId, { silent: true });
  }, [selectedId]);

  useEffect(() => engineRef.current?.setPaused(paused), [paused]);
  useEffect(() => engineRef.current?.setReducedMotion(reducedMotion), [reducedMotion]);
  useEffect(() => engineRef.current?.setTheme(theme), [theme]);
  useEffect(() => engineRef.current?.setFilter(filter), [filter]);
  useEffect(() => engineRef.current?.setLabelMinRadius(labelMinRadius), [labelMinRadius]);

  useImperativeHandle(ref, () => ({
    zoomBy: (f) => engineRef.current?.zoomBy(f),
    reset: () => engineRef.current?.reset(),
    centerOn: (id) => engineRef.current?.centerOn(id),
    reheat: () => engineRef.current?.reheat(),
    select: (id) => engineRef.current?.select(id),
    reveal: (b, t) => engineRef.current?.reveal(b, t),
    clearReveal: () => engineRef.current?.clearReveal(),
  }));

  return (
    <div className={`absolute inset-0 ${className}`}>
      <canvas ref={canvasRef} aria-hidden="true" className="absolute inset-0 h-full w-full touch-none select-none cursor-grab active:cursor-grabbing" data-testid="network-canvas" />
      <ul aria-label={label} className="sr-only">
        {nodes
          .filter((n) => !n.isViewer)
          .map((n) => (
            <li key={n.id}>
              <button type="button" onClick={() => onSelect(n.id)} aria-pressed={selectedId === n.id}>
                {n.label}
                {n.similarity != null ? `, ${Math.round(n.similarity * 100)}% resonance` : ""}
              </button>
            </li>
          ))}
      </ul>
    </div>
  );
});
