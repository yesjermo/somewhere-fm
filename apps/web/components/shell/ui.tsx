"use client";

import Link from "next/link";
import { useState, type ReactNode } from "react";
import type { RecommendationItem, UserCard } from "@shared/api";
import { useEnsureSession, useHydrated } from "@/hooks/useSessionTools";
import { NODE_COLORS, label, pct, place } from "@/lib/format";
import { useSession } from "@/stores/session";

export function Dot({ color, size = 12 }: { color: UserCard["color"]; size?: number }) {
  return <span aria-hidden className="inline-block rounded-full shrink-0" style={{ width: size, height: size, background: NODE_COLORS[color] ?? NODE_COLORS.blue }} />;
}

export function Loading({ children = "loading…" }: { children?: ReactNode }) {
  return <p className="meta py-6" role="status">{children}</p>;
}

export function ErrorNote({ error }: { error: unknown }) {
  if (!error) return null;
  return <p role="alert" className="text-[14px] text-[#b4235a] py-2">{(error as Error).message}</p>;
}

export function Empty({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="paper p-6 text-center">
      <p className="text-[16px]">{title}</p>
      {children && <div className="muted text-[14px] mt-2">{children}</div>}
    </div>
  );
}

export function SimTag({ on }: { on?: boolean }) {
  if (!on) return null;
  return <span className="meta rounded-full border rule px-2 py-0.5 whitespace-nowrap">simulated</span>;
}

/** For pages that need a session to write: anonymous visitors get a one-tap demo. */
export function RequireSession({ children, why }: { children: ReactNode; why: string }) {
  const hydrated = useHydrated();
  const token = useSession((s) => s.token);
  const ensure = useEnsureSession();
  const [err, setErr] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  if (!hydrated) return <Loading />;
  if (token) return <>{children}</>;
  return (
    <div className="paper p-6 max-w-md">
      <p className="text-[16px]">{why}</p>
      <p className="muted text-[14px] mt-2">start a private demo copy (simulated people, nothing shared), or add your own taste.</p>
      <div className="mt-4 flex flex-wrap gap-2">
        <button className="btn btn-dark" disabled={busy} onClick={async () => {
          setBusy(true);
          try { await ensure(); } catch (e) { setErr(e); } finally { setBusy(false); }
        }}>{busy ? "starting…" : "start the demo"}</button>
        <Link href="/onboarding" className="btn btn-ghost">find my twin</Link>
      </div>
      <ErrorNote error={err} />
    </div>
  );
}

export function PersonCard({ item, footer, children }: { item: Pick<RecommendationItem, "user"> & Partial<RecommendationItem>; footer?: ReactNode; children?: ReactNode }) {
  const u = item.user;
  return (
    <article className="paper p-4 md:p-5 fade-up">
      <div className="flex items-start gap-3">
        <span className="mt-1.5"><Dot color={u.color} size={14} /></span>
        <div className="flex-1 min-w-0">
          <div className="flex items-baseline gap-2 flex-wrap">
            <h3 className="text-[17px] font-medium leading-tight">{label(u)}</h3>
            <SimTag on={u.simulated} />
          </div>
          <p className="meta mt-0.5">{place(u)}{u.university ? ` · ${u.university}` : ""}</p>
        </div>
        {item.similarity != null && (
          <div className="text-right">
            <p className="text-[24px] leading-none tracking-[-0.04em] font-medium">{pct(item.similarity)}</p>
            <p className="meta mt-1">{item.low_confidence ? "low confidence" : "resonance"}</p>
          </div>
        )}
        {item.complement != null && (
          <div className="text-right">
            <p className="text-[24px] leading-none tracking-[-0.04em] font-medium">{pct(item.complement)}</p>
            <p className="meta mt-1">complement</p>
          </div>
        )}
      </div>
      {item.explanation?.sentences?.length ? (
        <ul className="mt-3 space-y-1 text-[14px] leading-snug">
          {item.explanation.sentences.slice(0, 3).map((s) => <li key={s}>{s}</li>)}
        </ul>
      ) : null}
      {children}
      <div className="mt-4 flex flex-wrap gap-2">
        {footer ?? <Link href={`/connection/${u.id}`} className="btn btn-dark">see our parallel lives</Link>}
      </div>
    </article>
  );
}

export function Tabs<T extends string>({ value, options, onChange, label: aria }: { value: T; options: { value: T; label: string }[]; onChange: (v: T) => void; label: string }) {
  return (
    <div role="tablist" aria-label={aria} className="flex flex-wrap gap-2 mb-6">
      {options.map((o) => (
        <button key={o.value} role="tab" aria-selected={value === o.value} type="button" className="chip" onClick={() => onChange(o.value)}>{o.label}</button>
      ))}
    </div>
  );
}

export function download(filename: string, data: Blob) {
  const url = URL.createObjectURL(data);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
