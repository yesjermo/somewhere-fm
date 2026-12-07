"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";
import type { ProfilePage } from "@shared/api";
import { Compose } from "@/components/postcards/Compose";
import { Page } from "@/components/shell/AppShell";
import { Dot, ErrorNote, Loading, SimTag } from "@/components/shell/ui";
import { useHydrated } from "@/hooks/useSessionTools";
import { api } from "@/lib/api";
import { label, pct, place } from "@/lib/format";
import { useSession } from "@/stores/session";

export function ProfileView() {
  const { handle } = useParams<{ handle: string }>();
  const hydrated = useHydrated();
  const token = useSession((s) => s.token);
  const [composing, setComposing] = useState(false);
  const [shareMsg, setShareMsg] = useState<string | null>(null);
  const q = useQuery({ queryKey: ["u", handle, token], queryFn: () => api<ProfilePage>(`/api/v1/u/${encodeURIComponent(handle)}`), enabled: hydrated && !!handle });

  if (q.isLoading || !hydrated) return <Page><Loading>opening their page…</Loading></Page>;
  if (q.error) return <Page><ErrorNote error={q.error} /><Link href="/midnight" className="link-underline text-[14px]">find people on midnight radio</Link></Page>;
  if (!q.data) return null;
  const p = q.data;
  const u = p.user;

  const share = async () => {
    const url = `${window.location.origin}/u/${u.handle}`;
    setShareMsg(null);
    if (navigator.share) {
      try {
        await navigator.share({ title: `${u.alias} on somewhere.fm`, url });
        return;
      } catch (e) {
        if (e instanceof DOMException && e.name === "AbortError") return; // they closed the share sheet
      }
    }
    try {
      await navigator.clipboard.writeText(url);
      setShareMsg("link copied");
    } catch {
      setShareMsg(`couldn't copy. the link is ${url}`);
    }
  };

  return (
    <Page>
      <div className="mx-auto max-w-lg">
        <div className="paper p-6 md:p-8 text-center fade-up">
          <span className="inline-block"><Dot color={u.color} size={44} /></span>
          <h1 className="mt-3 text-[clamp(28px,5vw,40px)] leading-[1.05] tracking-[-0.04em] font-medium">{label(u)}</h1>
          <p className="meta mt-1 flex items-center justify-center gap-2 flex-wrap">@{u.handle} · {place(u)} <SimTag on={u.simulated} /></p>
          {u.bio && <p className="mt-3 text-[15px]">“{u.bio}”</p>}
          {p.top_genres.length > 0 && <p className="meta mt-3">{p.top_genres.join(" · ")}</p>}

          <div className="mt-6 flex flex-col gap-2">
            {p.top_artists.map((a) => (
              <div key={a} className="rounded-xl border border-black/10 px-4 py-3 text-[15px]">{a}</div>
            ))}
          </div>

          {p.you && (
            <div className="mt-6 text-left">
              <p className="meta">you and {u.alias}</p>
              <p className="text-[40px] leading-none tracking-[-0.05em] font-medium mt-1">{pct(p.you.similarity)}</p>
              {p.you.low_confidence && <p className="meta mt-1">low confidence: not enough shared data yet.</p>}
              <ul className="mt-3 space-y-1 text-[15px]">{p.you.sentences.map((t) => <li key={t}>{t}</li>)}</ul>
              {p.you.shared_artists.length > 0 && <p className="meta mt-2">you both play {p.you.shared_artists.join(", ")}</p>}
            </div>
          )}

          {p.twin && (
            <p className="mt-6 text-[14px]">
              <span className="meta">their closest listener</span>{" "}
              <Link href={`/u/${p.twin.user.handle}`} className="link-underline">{p.twin.user.alias}</Link> · {pct(p.twin.similarity)}
            </p>
          )}

          <div className="mt-6 flex flex-wrap justify-center gap-2">
            <button type="button" className="btn btn-dark" onClick={share}>share this page</button>
            {!p.self && p.accepts_postcards && (
              <button type="button" className="btn btn-ghost" onClick={() => setComposing((v) => !v)}>{composing ? "close postcard" : "send a postcard"}</button>
            )}
            {!p.self && <Link href={`/connection/${u.id}`} className="btn btn-ghost">compare histories</Link>}
            {p.self && <Link href="/settings" className="btn btn-ghost">edit</Link>}
          </div>
          {shareMsg && <p className="meta mt-3 break-all" role="status">{shareMsg}</p>}
          {p.private && <p className="meta mt-3">your profile is private, so only you can see this page. turn on discovery in settings to share it.</p>}
        </div>

        {composing && (
          <div className="mt-4">
            <Compose recipientId={u.id} recipientName={u.alias} suggestedArtist={p.you?.shared_artists[0] ?? p.top_artists[0]} />
          </div>
        )}
      </div>
    </Page>
  );
}
