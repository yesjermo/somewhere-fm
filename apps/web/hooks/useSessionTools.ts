"use client";

import { useCallback, useSyncExternalStore } from "react";
import type { Me } from "@shared/api";
import { api } from "@/lib/api";
import { useSession } from "@/stores/session";

export function useReducedMotion() {
  const override = useSession((s) => s.reducedMotion);
  const system = useSyncExternalStore(
    (cb) => {
      const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
      mq.addEventListener("change", cb);
      return () => mq.removeEventListener("change", cb);
    },
    () => window.matchMedia("(prefers-reduced-motion: reduce)").matches,
    () => false,
  );
  return override ?? system;
}

/** Anonymous visitors browse the read-only demo persona. Writing anything starts their own demo copy. */
export function useEnsureSession() {
  const token = useSession((s) => s.token);
  const setAuth = useSession((s) => s.setAuth);
  return useCallback(async () => {
    if (token) return token;
    const res = await api<{ token: string; user: Me }>("/api/v1/demo/start", { method: "POST" });
    setAuth(res.token, res.user);
    return res.token;
  }, [token, setAuth]);
}

export function useHydrated() {
  return useSyncExternalStore(
    (cb) => useSession.persist.onFinishHydration(cb),
    () => useSession.persist.hasHydrated(),
    () => false,
  );
}
