import { Suspense } from "react";
import { ProfileView } from "./ProfileView";

export default function ProfilePage() {
  return (
    <Suspense fallback={<main className="pt-28 px-6 meta">opening their page…</main>}>
      <ProfileView />
    </Suspense>
  );
}
