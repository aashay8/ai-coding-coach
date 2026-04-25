import { useCallback, useState } from "react";
import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";

import { api, ApiError } from "../api";
import type { Difficulty, DifficultyStats, RecentAttempt, SolvedProblem, Suggestion, SuggestResponse, UserStats } from "../api";
import { useAuth } from "../auth";

// ─── Relative-time helper ────────────────────────────────────────────────────

function relativeTime(iso: string): string {
  const diffMs = Date.now() - new Date(iso).getTime();
  const diffMin = Math.floor(diffMs / 60_000);
  if (diffMin < 60) return `${diffMin}m ago`;
  const diffHr = Math.floor(diffMin / 60);
  if (diffHr < 24) return `${diffHr}h ago`;
  return `${Math.floor(diffHr / 24)}d ago`;
}

// ─── Shared sub-components ───────────────────────────────────────────────────

function DifficultyBadge({ d }: { d: Difficulty }) {
  const color =
    d === "easy" ? "text-ok" : d === "medium" ? "text-accent" : "text-danger";
  return <span className={`font-medium capitalize ${color}`}>{d}</span>;
}

function SectionHeader({ title, right }: { title: string; right?: ReactNode }) {
  return (
    <div className="flex items-center justify-between mb-4">
      <h2 className="text-lg font-semibold">{title}</h2>
      {right}
    </div>
  );
}

// ─── StatsSection ────────────────────────────────────────────────────────────

const DIFFICULTY_ORDER: Difficulty[] = ["easy", "medium", "hard"];

function diffDot(d: Difficulty): string {
  return d === "easy" ? "bg-ok" : d === "medium" ? "bg-accent" : "bg-danger";
}

function StatCard({ children }: { children: ReactNode }) {
  return (
    <div className="bg-panel border border-border rounded-lg p-5">{children}</div>
  );
}

function StatSkeleton() {
  return (
    <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 animate-pulse">
      {[0, 1, 2].map((i) => (
        <div key={i} className="bg-panel border border-border rounded-lg p-5 space-y-3">
          <div className="h-4 bg-panel2 rounded w-1/3" />
          <div className="h-8 bg-panel2 rounded w-1/2" />
          <div className="h-3 bg-panel2 rounded w-2/3" />
        </div>
      ))}
    </div>
  );
}

function StatsSection({ stats }: { stats: UserStats }) {
  const fallback: DifficultyStats = { attempted: 0, solved: 0 };

  return (
    <section aria-label="Your statistics">
      <SectionHeader title="Your Progress" />

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        {/* Solved card */}
        <StatCard>
          <p className="text-muted text-sm mb-1">Solved</p>
          <p className="text-4xl font-bold text-text">{stats.total_solved}</p>
          <p className="text-muted text-sm mt-1">/ {stats.total_attempted} attempted</p>
        </StatCard>

        {/* Difficulty breakdown card */}
        <StatCard>
          <p className="text-muted text-sm mb-3">By difficulty</p>
          <ul className="space-y-2">
            {DIFFICULTY_ORDER.map((d) => {
              const s = stats.by_difficulty[d] ?? fallback;
              return (
                <li key={d} className="flex items-center gap-2 text-sm">
                  <span
                    className={`w-2.5 h-2.5 rounded-full flex-shrink-0 ${diffDot(d)}`}
                    aria-hidden="true"
                  />
                  <span className="capitalize text-muted w-14">{d}</span>
                  <span className="text-text font-medium">
                    {s.solved}
                    <span className="text-muted font-normal">/{s.attempted}</span>
                  </span>
                </li>
              );
            })}
          </ul>
        </StatCard>

        {/* Hints card */}
        <StatCard>
          <p className="text-muted text-sm mb-1">Hints used</p>
          <p className="text-4xl font-bold text-text">{stats.hint_sessions}</p>
          <p className="text-muted text-sm mt-1">sessions started</p>
        </StatCard>
      </div>

      {/* Weak tags */}
      {stats.weak_tags.length > 0 && (
        <div className="mt-4 flex flex-wrap items-center gap-2">
          <span className="text-muted text-sm">Weak areas:</span>
          {stats.weak_tags.map((tag) => (
            <span
              key={tag}
              className="px-2 py-0.5 text-xs rounded bg-panel2 text-muted border border-border"
            >
              {tag}
            </span>
          ))}
        </div>
      )}
    </section>
  );
}

// ─── RecentActivity ──────────────────────────────────────────────────────────

function statusColor(status: string): string {
  if (status === "passed") return "text-ok";
  if (status === "failed") return "text-danger";
  return "text-accent";
}

function statusDot(status: string): string {
  if (status === "passed") return "bg-ok";
  if (status === "failed") return "bg-danger";
  return "bg-accent";
}

function RecentActivity({ attempts }: { attempts: RecentAttempt[] }) {
  const shown = attempts.slice(0, 10);

  return (
    <section aria-label="Recent runs">
      <SectionHeader title="Recent Runs" />

      {shown.length === 0 ? (
        <p className="text-muted text-sm">
          No runs yet — try a problem to see your history here.
        </p>
      ) : (
        <ul className="space-y-1">
          {shown.map((a, idx) => (
            <li
              key={`${a.problem_slug}-${a.submitted_at}-${idx}`}
              className="flex items-center gap-3 py-2 border-b border-border/60 text-sm last:border-b-0"
            >
              {/* Status dot */}
              <span
                className={`w-2.5 h-2.5 rounded-full flex-shrink-0 ${statusDot(a.status)}`}
                aria-hidden="true"
              />

              {/* Problem link */}
              <Link
                to={`/problems/${a.problem_slug}`}
                className="text-accent hover:underline flex-1 min-w-0 truncate"
              >
                {a.problem_title}
              </Link>

              {/* Difficulty badge */}
              <DifficultyBadge d={a.difficulty} />

              {/* Status */}
              <span className={`uppercase font-medium tracking-wide text-xs ${statusColor(a.status)}`}>
                {a.status}
              </span>

              {/* Relative time */}
              <span className="text-muted text-xs whitespace-nowrap">
                {relativeTime(a.submitted_at)}
              </span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

// ─── CompletedProblems ───────────────────────────────────────────────────────

function CompletedProblems({ problems }: { problems: SolvedProblem[] }) {
  return (
    <section aria-label="Completed problems">
      <SectionHeader title={`Completed (${problems.length})`} />

      {problems.length === 0 ? (
        <p className="text-muted text-sm">
          No problems solved yet — submit a passing solution to see them here.
        </p>
      ) : (
        <ul className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2">
          {problems.map((p) => (
            <li key={p.slug}>
              <Link
                to={`/problems/${p.slug}`}
                className="flex items-center gap-2 px-3 py-2 rounded border border-border bg-panel hover:border-accent/60 text-sm transition-colors"
              >
                <span
                  className={`w-2 h-2 rounded-full flex-shrink-0 ${
                    p.difficulty === "easy"
                      ? "bg-ok"
                      : p.difficulty === "medium"
                      ? "bg-accent"
                      : "bg-danger"
                  }`}
                  aria-hidden="true"
                />
                <span className="truncate text-text">{p.title}</span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

// ─── SuggestionsSection ──────────────────────────────────────────────────────

function SuggestionCard({ s }: { s: Suggestion }) {
  return (
    <div className="bg-panel border border-border rounded-lg p-4 flex flex-col gap-3">
      {/* Title row */}
      <div className="flex items-center gap-3 flex-wrap">
        <span className="font-medium text-text">{s.title}</span>
        <DifficultyBadge d={s.difficulty} />
        {s.tags.map((tag) => (
          <span
            key={tag}
            className="px-2 py-0.5 text-xs rounded bg-panel2 text-muted border border-border"
          >
            {tag}
          </span>
        ))}
      </div>

      {/* Reason */}
      <p className="text-muted text-sm italic">{s.reason}</p>

      {/* CTA */}
      <div>
        <Link
          to={`/problems/${s.slug}`}
          className="inline-block text-sm font-medium text-accent hover:underline"
        >
          Try it →
        </Link>
      </div>
    </div>
  );
}

function SuggestionsSection() {
  const [suggestions, setSuggestions] = useState<Suggestion[] | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fetchSuggestions = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data: SuggestResponse = await api.getSuggestions();
      setSuggestions(data.suggestions);
    } catch (err) {
      const msg =
        err instanceof ApiError
          ? err.message
          : "Coach unavailable — try again.";
      setError(msg);
    } finally {
      setLoading(false);
    }
  }, []);

  return (
    <section aria-label="AI suggestions">
      <SectionHeader
        title="What to try next"
        right={
          <button
            type="button"
            onClick={fetchSuggestions}
            disabled={loading}
            className="px-4 py-1.5 rounded bg-accent text-bg text-sm font-medium hover:opacity-90 disabled:opacity-50 disabled:cursor-not-allowed"
          >
            {loading ? "Asking AI coach…" : "Get suggestions"}
          </button>
        }
      />

      {error && <p className="text-danger text-sm">{error}</p>}

      {suggestions === null && !loading && !error && (
        <p className="text-muted text-sm">
          Click "Get suggestions" to ask the AI coach what you should practice next.
        </p>
      )}

      {suggestions !== null && suggestions.length === 0 && (
        <p className="text-muted text-sm">Nothing new to suggest — you're crushing it!</p>
      )}

      {suggestions !== null && suggestions.length > 0 && (
        <ul className="space-y-3">
          {suggestions.map((s) => (
            <li key={s.slug}>
              <SuggestionCard s={s} />
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

// ─── Page ────────────────────────────────────────────────────────────────────

export default function Dashboard() {
  const { user, logout } = useAuth();

  const statsQuery = useQuery<UserStats, ApiError>({
    queryKey: ["me", "stats"],
    queryFn: api.getStats,
  });

  return (
    <div className="min-h-full p-6">
      {/* Header — mirrors ProblemsList */}
      <header className="flex items-center justify-between border-b border-border pb-4 mb-4">
        <h1 className="text-xl font-semibold">CodeCoach · Dashboard</h1>
        <div className="flex items-center gap-3 text-muted text-sm">
          <Link to="/problems" className="text-accent hover:underline">
            Problems
          </Link>
          <span>{user?.email}</span>
          <button
            type="button"
            onClick={logout}
            className="px-3 py-1 rounded border border-border text-text"
          >
            Log out
          </button>
        </div>
      </header>

      <main className="max-w-5xl mx-auto space-y-8">
        {/* Stats */}
        {statsQuery.isLoading && <StatSkeleton />}
        {statsQuery.isError && (
          <p className="text-muted text-sm">Could not load stats.</p>
        )}
        {statsQuery.data && (
          <>
            <StatsSection stats={statsQuery.data} />
            <CompletedProblems problems={statsQuery.data.solved_problems} />
            <RecentActivity attempts={statsQuery.data.recent_attempts} />
          </>
        )}

        {/* AI Suggestions — always shown, user-triggered fetch */}
        <SuggestionsSection />
      </main>
    </div>
  );
}
