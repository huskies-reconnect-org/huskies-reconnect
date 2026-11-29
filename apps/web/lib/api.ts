import { supabase } from "@/lib/supabase";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

/** Fetch from the FastAPI backend with the current Supabase session's token. */
export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const { data } = await supabase.auth.getSession();
  const token = data.session?.access_token;
  const res = await fetch(`${API_URL}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...init.headers,
    },
  });
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (typeof body?.detail === "string") detail = body.detail;
    } catch {}
    throw new ApiError(res.status, detail);
  }
  return res.json() as Promise<T>;
}

export type Course = {
  id: string;
  code: string;
  title: string;
  term: string;
  section: string | null;
  ends_on: string;
  member_count: number;
  joined: boolean;
  membership: "active" | "alumni" | null;
  open_to_help?: boolean | null;
  help_note?: string | null;
};

/** Someone who took this course in an earlier semester and offered to help ("Been there"). */
export type Helper = {
  user_id: string;
  full_name: string | null;
  major: string | null;
  grad_year: number | null;
  avatar_color: string | null;
  avatar_badge: string | null;
  is_demo: boolean;
  took: string;
  help_note: string | null;
  shared: string[];
  connection: "none" | "pending_out" | "pending_in" | "connected";
  connection_id: string | null;
};

export type Me = {
  id: string;
  email: string;
  full_name: string | null;
  major: string | null;
  grad_year: number | null;
  interests: string | null;
  goals: string | null;
  // Optional until the avatar migration is live everywhere (PR #38).
  avatar_color?: string | null;
  avatar_badge?: string | null;
  profile_complete: boolean;
  matchable: boolean;
  is_admin: boolean;
};

export type ProfileIn = {
  full_name: string;
  major: string;
  grad_year: number | null;
  interests: string;
  goals: string;
  avatar_color?: string | null;
  avatar_badge?: string | null;
};

export type ProfileOut = Me & { embedding_status: "updated" | "unchanged" | "failed" };

export type Match = {
  user_id: string;
  full_name: string | null;
  major: string | null;
  grad_year: number | null;
  interests: string | null;
  goals: string | null;
  avatar_color?: string | null;
  avatar_badge?: string | null;
  similarity: number;
  strength: "strong" | "good" | "possible";
  is_demo: boolean;
  // Optional until the connect-loop API is live.
  shared?: string[];
  connection?: "none" | "pending_out" | "pending_in" | "connected";
  connection_id?: string | null;
};

export type Person = {
  user_id: string;
  full_name: string | null;
  major: string | null;
  avatar_color: string | null;
  avatar_badge: string | null;
  is_demo: boolean;
  email: string | null; // only once connected
};

export type Connection = {
  id: string;
  status: "pending" | "connected";
  direction: "incoming" | "outgoing";
  person: Person;
  course: { id: string; code: string; title: string; my_membership: "active" | "alumni" | null };
  message: string | null;
  created_at: string;
  responded_at: string | null;
  shared: string[];
  also_in: string[];
};

export type Nudge = {
  kind: "catch_up" | "shared_course";
  text: string;
  connection_id: string;
  course_id: string;
  user_id: string;
};

export type Pack = { incoming: Connection[]; outgoing: Connection[]; connected: Connection[]; nudges: Nudge[] };
export type PackSummary = { incoming: number; connected: number };

export type Pulse = {
  members: number;
  with_profiles: number;
  connections: number;
  interests: { label: string; count: number }[];
  goals: { label: string; count: number }[];
};

/** One of the classmates behind a pulse theme. */
export type PulsePerson = {
  user_id: string;
  full_name: string | null;
  major: string | null;
  avatar_color: string | null;
  avatar_badge: string | null;
  is_demo: boolean;
  is_me: boolean;
  connection: "none" | "pending_out" | "pending_in" | "connected";
  connection_id: string | null;
  email: string | null; // only once you're connected
};

export type Impact = {
  scope: "live" | "simulation";
  students: number;
  profiles_complete: number;
  demo_students: number;
  courses_in_use: number;
  requests_sent: number;
  connections: number;
  acceptance_rate: number | null;
  outlived_semester: number;
  cross_course: number;
  top_courses: { code: string; members: number; connections: number }[];
};

/** Pages fire this after a connection changes, so the nav badge refreshes. */
export const PACK_UPDATED = "huskies:pack-updated";

export type Icebreaker = { status: "ok" | "blocked"; message: string | null; model: string };
