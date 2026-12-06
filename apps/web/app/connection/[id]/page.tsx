import { Suspense } from "react";
import { ConnectionView } from "./ConnectionView";

export default function ConnectionPage() {
  return (
    <Suspense fallback={<main className="pt-28 px-6 meta">opening both histories…</main>}>
      <ConnectionView />
    </Suspense>
  );
}
