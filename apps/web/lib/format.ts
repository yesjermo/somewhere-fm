import type { NodeColor, UserCard } from "@shared/api";

export const NODE_COLORS: Record<NodeColor, string> = {
  blue: "#60B5ED",
  green: "#71D596",
  yellow: "#DFE954",
  purple: "#B878EF",
  pink: "#FF91BB",
  orange: "#FF995C",
};

export const COLOR_NAMES = Object.keys(NODE_COLORS) as NodeColor[];

export function label(u: Pick<UserCard, "alias" | "age">) {
  return u.age ? `${u.alias}, ${u.age}` : u.alias;
}

export function place(u: Pick<UserCard, "city" | "country">) {
  if (u.city && u.country) return `${u.city}, ${u.country}`;
  return u.city ?? u.country ?? "somewhere";
}

export function pct(x: number | null | undefined) {
  return x == null ? "—" : `${Math.round(x * 100)}%`;
}

export const COMPONENT_LABELS: Record<string, string> = {
  artist: "artist similarity",
  rare: "rare interest overlap",
  history: "historical trajectory",
  habits: "listening habits",
  genre: "genre similarity",
  prefs: "explicit preferences",
  track: "current track",
  mood: "self-selected mood",
};

const MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"];
export function monthShort(ym: string) {
  const [y, m] = ym.split("-");
  return `${MONTHS[Number(m) - 1]} ${y.slice(2)}`;
}

export function hourLabel(h: number) {
  const hh = ((h % 24) + 24) % 24;
  return `${String(hh).padStart(2, "0")}:00`;
}

// deterministic 32-bit hash -> [0, 1)
export function hash01(s: string, salt = 0) {
  let h = 2166136261 ^ salt;
  for (let i = 0; i < s.length; i++) {
    h ^= s.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  return ((h >>> 0) % 100000) / 100000;
}
