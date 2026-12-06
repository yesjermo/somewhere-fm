"use client";

import { create } from "zustand";
import { persist } from "zustand/middleware";
import type { Me, NodeColor, RecommendationItem } from "@shared/api";

export interface OnboardingDraft {
  step: number;
  alias: string;
  adult: boolean;
  age: string;
  showAge: boolean;
  country: string;
  city: string;
  university: string;
  zodiac: string;
  languages: string[];
  artists: string[];
  tracks: { artist: string; title: string }[];
  genres: string[];
  listenTimes: string[];
  listenerType: string | null;
  lookingFor: string[];
  color: NodeColor;
  illustration: string;
  bio: string;
  acceptsPostcards: boolean;
  discoveryConsent: boolean;
}

export const emptyDraft: OnboardingDraft = {
  step: 0,
  alias: "",
  adult: false,
  age: "",
  showAge: false,
  country: "",
  city: "",
  university: "",
  zodiac: "",
  languages: [],
  artists: [],
  tracks: [],
  genres: [],
  listenTimes: [],
  listenerType: null,
  lookingFor: [],
  color: "green",
  illustration: "headphones",
  bio: "",
  acceptsPostcards: true,
  discoveryConsent: false,
};

interface SessionState {
  token: string | null;
  kind: "anon" | "demo" | "member";
  me: Me | null;
  draft: OnboardingDraft;
  reveal: RecommendationItem[] | null;
  reducedMotion: boolean | null; // null = follow the system setting
  paused: boolean;
  setAuth: (token: string, me: Me) => void;
  setMe: (me: Me) => void;
  signOut: () => void;
  patchDraft: (patch: Partial<OnboardingDraft>) => void;
  resetDraft: () => void;
  setReveal: (r: RecommendationItem[] | null) => void;
  setReducedMotion: (v: boolean | null) => void;
  setPaused: (v: boolean) => void;
}

export const useSession = create<SessionState>()(
  persist(
    (set) => ({
      token: null,
      kind: "anon",
      me: null,
      draft: emptyDraft,
      reveal: null,
      reducedMotion: null,
      paused: false,
      setAuth: (token, me) => set({ token, me, kind: me.kind }),
      setMe: (me) => set({ me, kind: me.kind }),
      signOut: () => set({ token: null, me: null, kind: "anon" }),
      patchDraft: (patch) => set((s) => ({ draft: { ...s.draft, ...patch } })),
      resetDraft: () => set({ draft: emptyDraft }),
      setReveal: (reveal) => set({ reveal }),
      setReducedMotion: (reducedMotion) => set({ reducedMotion }),
      setPaused: (paused) => set({ paused }),
    }),
    {
      name: "somewhere.fm",
      partialize: (s) => ({ token: s.token, kind: s.kind, me: s.me, draft: s.draft, reducedMotion: s.reducedMotion }),
    },
  ),
);
