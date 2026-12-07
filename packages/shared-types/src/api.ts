// Shared API contract for apps/web. Mirrors apps/api/somewhere_api responses.

export type NodeColor = "blue" | "green" | "yellow" | "purple" | "pink" | "orange";

export interface UserCard {
  id: string;
  alias: string;
  age: number | null;
  city: string | null;
  country: string | null;
  region: string | null;
  university: string | null;
  color: NodeColor;
  simulated: boolean;
  demo: boolean;
  bio: string | null;
  illustration: string | null;
  kind: "synthetic" | "member" | "demo" | "gone";
  /** public link name for /u/<handle>; simulated listeners use their id */
  handle: string;
}

export type ComponentKey = "artist" | "rare" | "history" | "habits" | "genre" | "prefs";
export type Components = Partial<Record<ComponentKey, number | null>>;

export interface NetworkNode extends UserCard {
  is_viewer: boolean;
  similarity: number | null;
  coverage: number | null;
  low_confidence: boolean;
  rank: number | null;
}

export interface NetworkEdge {
  source: string;
  target: string;
  similarity: number;
}

export interface NetworkResponse {
  viewer: string;
  nodes: NetworkNode[];
  edges: NetworkEdge[];
  simulated: boolean;
  elapsed_ms: number;
}

export interface Explanation {
  sentences: string[];
  shared_artist_count?: number;
  favourite_overlap?: string[];
  shared_artists?: string[];
}

export interface RecommendationItem {
  user: UserCard;
  similarity: number;
  mutual: number;
  coverage: number;
  low_confidence: boolean;
  components: Components;
  retrieved_by: string[];
  explanation?: Explanation;
  rare_overlaps?: { name: string; listener_share: number }[];
  complement?: number;
  rank?: number;
  why?: string[];
}

export interface SharedArtist {
  artist_id: string;
  name: string;
  listener_share: number;
  idf: number;
  weight: number;
  strength: number;
}

export interface DiscoveryCoincidence {
  artist_id: string;
  name: string;
  month: string;
  label: string;
  exact: boolean;
}

export interface SimilarityResponse {
  user: UserCard;
  viewer: UserCard;
  similarity: number;
  coverage: number;
  low_confidence: boolean;
  components: Components;
  weights: Record<ComponentKey, number>;
  directional: { viewer_to_them: number; them_to_viewer: number };
  mutual: number;
  graph: { adamic_adar: number };
  explanation: {
    sentences: string[];
    shared_artists: SharedArtist[];
    shared_artist_count: number;
    favourite_overlap: string[];
    discovery_coincidences: DiscoveryCoincidence[];
    rare_overlaps: SharedArtist[];
    shared_genres: string[];
    peak: { a: string | null; b: string | null };
  };
  model: string;
  disclaimer: string;
}

export interface Milestone {
  month: string;
  artist_id: string;
  name: string;
  shared: boolean;
  strength: number;
}

export interface TimelineResponse {
  months: string[];
  a: { milestones: Milestone[]; dominant: { month: string; genre: string; share: number }[] };
  b: { milestones: Milestone[]; dominant: { month: string; genre: string; share: number }[] };
  links: { artist_id: string; name: string; a_month: string; b_month: string; exact: boolean }[];
  alignment: { a_month: string; b_month: string }[];
  has_history: boolean;
  user: UserCard;
  viewer: UserCard;
}

export interface CoincidenceResponse {
  available: boolean;
  reason?: string;
  window_minutes?: number;
  observed?: number;
  expected_by_chance?: number;
  p_value?: number;
  permutations?: number;
  unusual?: boolean;
  note?: string;
  items: { track: string; artist: string; viewer_at: string; them_at: string; minutes_apart: number }[];
}

export interface PathResponse {
  path: { kind: "you" | "artist" | "listener"; label: string }[];
  hops: number | null;
}

export interface DnaMetrics {
  genre_diversity: number | null;
  artist_diversity: number | null;
  top5_concentration: number | null;
  discoveries_per_month: number | null;
  consistency: number | null;
  repeat_ratio: number | null;
  niche: number | null;
  seasonal_variation: number | null;
}

export interface DnaResponse {
  user_id: string;
  user: UserCard;
  metrics: DnaMetrics;
  archetype: { label: string; reason: string; disclaimer: string };
  artists: { artist_id: string; name: string; weight: number; genres: string[] }[];
  genres: Record<string, number>;
  hours: number[] | null;
  evolution: { period: string; genres: Record<string, number> }[];
  months_of_history: number;
  total_events: number;
  source: "history" | "manual";
}

export interface LivePoint {
  session_id: string;
  user: Partial<UserCard>;
  user_id: string | null;
  track_title: string;
  artist_name: string;
  mood: string | null;
  region: string | null;
  local_hour: number;
  simulated: boolean;
  score?: number;
  coverage?: number;
  components?: Record<string, number | null>;
  reasons?: string[];
}

export interface Postcard {
  id: string;
  direction: "sent" | "received";
  other: UserCard;
  body: string;
  artist_ref: string | null;
  track_ref: string | null;
  link: string | null;
  prompt: string | null;
  stamp: "moon" | "cassette" | "wave" | "star" | "headphones" | "flower";
  from_region: string | null;
  to_region: string | null;
  status: "draft" | "sent" | "accepted" | "declined";
  simulated: boolean;
  created_at: string;
  recipient_is_simulated?: boolean;
}

export interface Me {
  id: string;
  kind: "demo" | "member";
  profile: {
    alias: string;
    handle: string | null;
    age: number | null;
    show_age: boolean;
    city: string | null;
    country: string | null;
    region: string | null;
    university: string | null;
    zodiac: string | null;
    color: NodeColor;
    illustration: string | null;
    bio: string | null;
    discoverable: boolean;
    accepts_postcards: boolean;
    visibility: Record<string, string>;
  };
  preferences: {
    artists: string[];
    tracks: { artist: string; title: string }[];
    listen_times: string[];
    listener_type: string | null;
    looking_for: string[];
    languages: string[];
  };
}

export interface ExplorerResponse {
  items: RecommendationItem[];
  edges: NetworkEdge[];
  viewer: UserCard;
  weights: Record<ComponentKey, number>;
  elapsed_ms: number;
  candidate_pool: number;
}

export interface ApiErrorBody {
  error: { code: number; message: string; request_id?: string; fields?: { field: string; message: string }[] };
}

// ---- wrapped twin finder ----
export interface WrappedHalf {
  city?: string;
  country?: string;
  age?: number;
  zodiac?: string;
  joined?: string; // YYYY or YYYY-MM
  artists?: string[];
  genre?: string;
}

export interface WrappedCardPayload {
  id: string;
  user: UserCard;
  facts: WrappedHalf;
  clues: WrappedHalf;
  note: string | null;
  simulated: boolean;
  posted: string;
  public: boolean;
  year: number;
}

export interface WrappedMe {
  card: WrappedCardPayload | null;
  editable: boolean;
  suggested: WrappedHalf;
  year: number;
}

export interface WrappedDirection {
  score: number;
  candidate: boolean;
  matched: (keyof WrappedHalf)[];
  mismatched: (keyof WrappedHalf)[];
  contradicted: boolean;
  shared_artists: string[];
}

export interface WrappedMatchItem {
  card: WrappedCardPayload;
  kind: "mutual" | "yours" | "theirs";
  forward: WrappedDirection;
  backward: WrappedDirection;
}

export interface WrappedMatches {
  items: WrappedMatchItem[];
  has_card: boolean;
  pool_size: number;
  simulated_in_pool: number;
}

export interface ProfilePage {
  user: UserCard;
  self: boolean;
  private: boolean;
  top_artists: string[];
  top_genres: string[];
  accepts_postcards: boolean;
  you: { similarity: number; low_confidence: boolean; sentences: string[]; shared_artists: string[] } | null;
  twin: { user: UserCard; similarity: number } | null;
}

export type NearbyScope = "city" | "elsewhere" | "taste";
export interface NearbyResponse {
  scope: NearbyScope;
  city: string | null;
  items: RecommendationItem[];
}
