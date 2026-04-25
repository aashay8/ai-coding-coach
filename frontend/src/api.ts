// Thin fetch wrapper for the CodeCoach backend. Attaches the JWT when present,
// surfaces `{ detail: "..." }` errors from FastAPI as thrown ApiError, and
// returns parsed JSON. Deliberately small — once the app grows past auth we
// can swap this for TanStack Query + Zod.
//
// This module is the ONLY place in the SPA that knows HTTP paths exist. Pages
// call `api.xxx()` and stay transport-agnostic — a future swap to GraphQL,
// tRPC, or a code-generated OpenAPI client only rewrites this file.

// Version the API surface so v1 and v2 can coexist during any future
// migration. Keep the constant in one place so bumping it is a one-line
// change (and so grep for "/api/v" finds it).
const API_BASE = "/api/v1";
const TOKEN_KEY = "codecoach.token";

export type User = {
  id: number;
  email: string;
  is_active: boolean;
  is_admin: boolean;
  created_at: string;
  updated_at: string;
};

export type Token = { access_token: string; token_type: string };

// Mirrors backend/app/db/models/problem.py::Difficulty.
export type Difficulty = "easy" | "medium" | "hard";

// Mirrors backend/app/schemas/problem.py::ProblemSummary.
export type ProblemSummary = {
  id: number;
  slug: string;
  title: string;
  difficulty: Difficulty;
  tags: string[];
};

// Mirrors backend/app/schemas/problem.py::ProblemRead.
export type Problem = ProblemSummary & {
  description: string;
  starter_code: Record<string, string>;
  created_at: string;
};

// Mirrors backend/app/schemas/run.py.
export type RunStatus =
  | "passed"
  | "failed"
  | "rejected"
  | "import_error"
  | "missing_entrypoint"
  | "overall_timeout"
  | "harness_error";

export type TestResultStatus = "passed" | "failed" | "error" | "timeout";

export type TestResult = {
  status: TestResultStatus;
  passed: boolean;
  expected: unknown;
  output: unknown;
  stdout: string;
  stderr: string;
  duration_ms: number;
  error: string | null;
};

export type RunResponse = {
  status: RunStatus;
  results: TestResult[];
  message: string | null;
  total_duration_ms: number;
};

export class ApiError extends Error {
  constructor(
    public readonly status: number,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

export const tokenStore = {
  get: (): string | null => localStorage.getItem(TOKEN_KEY),
  set: (t: string) => localStorage.setItem(TOKEN_KEY, t),
  clear: () => localStorage.removeItem(TOKEN_KEY),
};

async function request<T>(
  path: string,
  init: RequestInit & { auth?: boolean } = {},
): Promise<T> {
  const headers = new Headers(init.headers);
  if (!headers.has("Content-Type") && init.body && !(init.body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
  }
  if (init.auth !== false) {
    const t = tokenStore.get();
    if (t) headers.set("Authorization", `Bearer ${t}`);
  }

  const res = await fetch(`${API_BASE}${path}`, { ...init, headers });
  if (!res.ok) {
    // FastAPI validation errors come back as {detail: [...]}; keep it simple
    // and stringify so the form can show *something* meaningful.
    let detail = res.statusText;
    try {
      const body = (await res.json()) as { detail?: unknown };
      if (typeof body.detail === "string") detail = body.detail;
      else if (body.detail) detail = JSON.stringify(body.detail);
    } catch {
      // body wasn't JSON — fall back to statusText
    }
    // A 401 on an authed call means the token expired mid-session. Drop it
    // and bounce to /login — the useAuth bootstrap re-runs on a fresh load
    // and the router's auth gate takes over from there. Skip when caller
    // opted out of auth (login/register don't have a token yet).
    if (res.status === 401 && init.auth !== false) {
      tokenStore.clear();
      if (typeof window !== "undefined" && window.location.pathname !== "/login") {
        window.location.assign("/login");
      }
    }
    throw new ApiError(res.status, detail);
  }
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

// Mirrors backend/app/schemas/me.py::DifficultyStats.
export type DifficultyStats = { attempted: number; solved: number };

// Mirrors backend/app/schemas/me.py::RecentAttempt.
export type RecentAttempt = {
  problem_slug: string;
  problem_title: string;
  difficulty: Difficulty;
  status: string;
  submitted_at: string;
};

// Mirrors backend/app/schemas/me.py::SolvedProblem.
export type SolvedProblem = {
  slug: string;
  title: string;
  difficulty: Difficulty;
};

// Mirrors backend/app/schemas/me.py::StatsResponse.
export type UserStats = {
  total_attempted: number;
  total_solved: number;
  by_difficulty: Record<Difficulty, DifficultyStats>;
  weak_tags: string[];
  recent_attempts: RecentAttempt[];
  hint_sessions: number;
  solved_problems: SolvedProblem[];
};

// Mirrors backend/app/schemas/suggest.py::Suggestion.
export type Suggestion = {
  slug: string;
  title: string;
  difficulty: Difficulty;
  tags: string[];
  reason: string;
};

// Mirrors backend/app/schemas/suggest.py::SuggestResponse.
export type SuggestResponse = {
  suggestions: Suggestion[];
};

export type Aggressiveness = "subtle" | "balanced" | "explicit";

export type Session = {
  id: number;
  problem_id: number;
  aggressiveness: Aggressiveness;
  current_level: number;
  created_at: string;
  updated_at: string;
};

export type HintResult = {
  level: number;
  content: string;
  cached: boolean;
};

export const api = {
  register: (email: string, password: string) =>
    request<User>("/auth/register", {
      method: "POST",
      body: JSON.stringify({ email, password }),
      auth: false,
    }),

  // FastAPI's OAuth2PasswordRequestForm expects application/x-www-form-urlencoded
  // with `username` + `password` — not JSON, and not `email`.
  login: (email: string, password: string) => {
    const body = new URLSearchParams({ username: email, password });
    return request<Token>("/auth/token", {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body,
      auth: false,
    });
  },

  me: () => request<User>("/auth/me"),

  listProblems: (params?: { difficulty?: Difficulty; tag?: string }) => {
    const qs = new URLSearchParams();
    if (params?.difficulty) qs.set("difficulty", params.difficulty);
    if (params?.tag) qs.set("tag", params.tag);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return request<ProblemSummary[]>(`/problems${suffix}`);
  },

  getProblem: (slug: string) => request<Problem>(`/problems/${encodeURIComponent(slug)}`),

  runCode: (slug: string, code: string) =>
    request<RunResponse>(`/problems/${encodeURIComponent(slug)}/run`, {
      method: "POST",
      body: JSON.stringify({ language: "python", code }),
    }),

  createSession: (problem_slug: string, aggressiveness: Aggressiveness) =>
    request<Session>("/sessions", {
      method: "POST",
      body: JSON.stringify({ problem_slug, aggressiveness }),
    }),

  getHint: (session_id: number, code: string, advance: boolean) =>
    request<HintResult>(`/sessions/${session_id}/hint`, {
      method: "POST",
      body: JSON.stringify({ code, advance }),
    }),

  getStats: () => request<UserStats>("/me/stats"),

  getSuggestions: () =>
    request<SuggestResponse>("/me/suggest", {
      method: "POST",
      body: JSON.stringify({}),
    }),
};
