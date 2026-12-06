"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import type { RecommendationItem } from "@shared/api";

export const REVEAL_MESSAGES = [
  "looking for someone like you...",
  "comparing listening histories...",
  "finding the rare artists you share...",
  "someone, somewhere, listens like you.",
];

/**
 * Status messages, then hands off to the canvas (onStart) for the 1.5s reveal choreography,
 * then reports the best match (onDone). With no candidates it shows an honest empty state.
 */
export function MatchReveal({ items, reducedMotion, onStart, onDone }: {
  items: RecommendationItem[];
  reducedMotion: boolean;
  onStart: () => void;
  onDone: (bestId: string | null) => void;
}) {
  const [i, setI] = useState(0);
  const [phase, setPhase] = useState<"messages" | "canvas" | "empty">("messages");
  const cbs = useRef({ onStart, onDone });
  useEffect(() => {
    cbs.current = { onStart, onDone };
  });

  const empty = items.length === 0;
  const msgs = empty ? REVEAL_MESSAGES.slice(0, 3) : REVEAL_MESSAGES;

  useEffect(() => {
    const step = reducedMotion ? 350 : 750;
    const timers: number[] = [];
    msgs.forEach((_, k) => k > 0 && timers.push(window.setTimeout(() => setI(k), step * k)));
    timers.push(
      window.setTimeout(() => {
        if (empty) {
          setPhase("empty");
          return;
        }
        setPhase("canvas");
        cbs.current.onStart();
        timers.push(window.setTimeout(() => cbs.current.onDone(items[0]?.user.id ?? null), reducedMotion ? 100 : 1600));
      }, step * msgs.length),
    );
    return () => timers.forEach(clearTimeout);
    // runs once per reveal
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  if (phase === "canvas") return null;

  return (
    <div className="fixed inset-0 z-50 grid place-items-center bg-[color-mix(in_srgb,var(--bg)_82%,transparent)] backdrop-blur-[2px]" role="status" aria-live="polite">
      {phase === "messages" ? (
        <p key={i} className="fade-up text-[clamp(18px,3vw,26px)] tracking-[-0.03em] px-6 text-center">{msgs[i]}</p>
      ) : (
        <div className="paper p-6 max-w-sm text-center fade-up">
          <p className="text-[17px]">no one close enough yet.</p>
          <p className="muted text-[14px] mt-2">
            we only show people when there&apos;s enough overlap to mean something. add a few more artists, or import your listening history, and we&apos;ll look again.
          </p>
          <div className="mt-4 flex gap-2 justify-center">
            <Link href="/profile" className="btn btn-dark">import history</Link>
            <button type="button" className="btn btn-ghost" onClick={() => onDone(null)}>see the network</button>
          </div>
        </div>
      )}
    </div>
  );
}
