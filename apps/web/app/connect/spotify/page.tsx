import { Suspense } from "react";
import { SpotifyConnect } from "./SpotifyConnect";

export default function SpotifyPage() {
  return (
    <Suspense fallback={<main className="pt-28 px-6 meta">opening spotify sign-in…</main>}>
      <SpotifyConnect />
    </Suspense>
  );
}
