"use client";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Suspense, useEffect, useState, type ReactNode } from "react";
import { Wordmark } from "@/components/brand/Logo";
import { setTokenGetter } from "@/lib/api";
import { useSession } from "@/stores/session";

const NAV = [
  { href: "/parallel", label: "parallel lives" },
  { href: "/midnight", label: "midnight radio" },
  { href: "/dna", label: "my music dna" },
  { href: "/postcards", label: "postcards" },
  { href: "/wrapped", label: "wrapped" },
];

setTokenGetter(() => useSession.getState().token);

function ThemeSync() {
  const path = usePathname();
  useEffect(() => {
    document.documentElement.dataset.theme = path.startsWith("/midnight") ? "midnight" : "day";
  }, [path]);
  return null;
}

function Nav() {
  const path = usePathname();
  const kind = useSession((s) => s.kind);
  return (
    <>
      <nav aria-label="primary" className="pointer-events-auto hidden md:flex items-center gap-4 xl:gap-6 text-[14px] pt-1.5 whitespace-nowrap">
        {NAV.map((n) => {
          const active = path.startsWith(n.href);
          return (
            <Link key={n.href} href={n.href} aria-current={active ? "page" : undefined} className={`relative py-1 ${active ? "" : "muted hover:opacity-100"}`}>
              {n.label}
              {active && <span className="absolute left-0 right-0 -bottom-0.5 h-px bg-current" />}
            </Link>
          );
        })}
      </nav>
      <div className="pointer-events-auto flex items-center gap-2 md:gap-4 text-[14px]">
        {kind === "member" ? (
          <Link href="/profile" className="hidden md:inline muted hover:opacity-100">profile</Link>
        ) : (
          <Link href="/connect/spotify" className="hidden md:inline hover:opacity-70 underline underline-offset-4">sign in</Link>
        )}
        <Link href="/settings" className="hidden md:inline muted hover:opacity-100">settings</Link>
        {kind === "member" ? (
          <Link href="/parallel" className="btn btn-ghost">my matches</Link>
        ) : (
          <>
            {/* wrapped: .btn sets display itself, so md:hidden on the link wouldn't win */}
            <span className="md:hidden"><Link href="/connect/spotify" className="btn btn-ghost">sign in</Link></span>
            <Link href="/onboarding" className="btn btn-dark"><span className="sm:hidden">join</span><span className="hidden sm:inline">find my twin</span></Link>
          </>
        )}
      </div>
    </>
  );
}

function MobileNav() {
  const path = usePathname();
  if (path.startsWith("/onboarding")) return null;
  const items = [
    { href: "/", label: "network" },
    { href: "/parallel", label: "parallel" },
    { href: "/midnight", label: "midnight" },
    { href: "/dna", label: "dna" },
    { href: "/wrapped", label: "wrapped" },
    { href: "/postcards", label: "postcards" },
  ];
  return (
    <nav aria-label="mobile" className="md:hidden fixed bottom-0 inset-x-0 z-40 safe-bottom pointer-events-none">
      <div className="pointer-events-auto mx-3 paper flex justify-between px-1">
        {items.map((n) => {
          const active = n.href === "/" ? path === "/" : path.startsWith(n.href);
          return (
            <Link key={n.href} href={n.href} aria-current={active ? "page" : undefined}
              className={`flex-1 text-center text-[12px] min-h-[44px] flex items-center justify-center ${active ? "font-medium" : "muted"}`}>
              {n.label}
            </Link>
          );
        })}
      </div>
    </nav>
  );
}

export function AppShell({ children }: { children: ReactNode }) {
  const [client] = useState(() => new QueryClient({ defaultOptions: { queries: { staleTime: 30_000, retry: 1, refetchOnWindowFocus: false } } }));
  return (
    <QueryClientProvider client={client}>
      <Suspense fallback={null}>
        <ThemeSync />
      </Suspense>
      <header className="fixed top-0 inset-x-0 z-40 pointer-events-none header-fade">
        <div className="flex items-start justify-between gap-4 px-4 md:px-6 pt-4 pb-6">
          <Link href="/" className="pointer-events-auto leading-tight">
            <Wordmark size={19} />
            <span className="hidden lg:block meta mt-1 pl-[43px] whitespace-nowrap">someone, somewhere, listens like you.</span>
          </Link>
          <Suspense fallback={<div className="h-9" />}>
            <Nav />
          </Suspense>
        </div>
      </header>
      {children}
      <Suspense fallback={null}>
        <MobileNav />
      </Suspense>
    </QueryClientProvider>
  );
}

/** Standard page frame for the non-canvas pages. */
export function Page({ children, wide = false }: { children: ReactNode; wide?: boolean }) {
  return (
    <main className={`mx-auto px-4 md:px-6 pt-24 md:pt-28 pb-32 ${wide ? "max-w-6xl" : "max-w-3xl"}`}>{children}</main>
  );
}

export function PageTitle({ eyebrow, title, children }: { eyebrow?: string; title: string; children?: ReactNode }) {
  return (
    <div className="mb-8 fade-up">
      {eyebrow && <p className="meta mb-2">{eyebrow}</p>}
      <h1 className="text-[clamp(28px,5vw,44px)] leading-[1.05] tracking-[-0.04em] font-medium">{title}</h1>
      {children && <div className="mt-3 muted max-w-xl">{children}</div>}
    </div>
  );
}
