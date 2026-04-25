import { useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";

import { ApiError, api } from "../api";
import type { Difficulty, ProblemSummary } from "../api";
import { useAuth } from "../auth";

const DIFFICULTIES: Difficulty[] = ["easy", "medium", "hard"];

export default function ProblemsList() {
  const { user, logout } = useAuth();
  const [difficulty, setDifficulty] = useState<Difficulty | "">("");
  const [tag, setTag] = useState("");

  const query = useQuery<ProblemSummary[], ApiError>({
    queryKey: ["problems", { difficulty: difficulty || undefined, tag: tag || undefined }],
    queryFn: () =>
      api.listProblems({
        difficulty: difficulty || undefined,
        tag: tag.trim() || undefined,
      }),
  });

  return (
    <div className="min-h-full p-6">
      <header className="flex items-center justify-between border-b border-border pb-4 mb-4">
        <h1 className="text-xl font-semibold">CodeCoach · Problems</h1>
        <div className="flex items-center gap-3 text-muted text-sm">
          <Link to="/dashboard" className="text-accent hover:underline">
            Dashboard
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

      <div className="flex gap-3 mb-4 text-sm">
        <label className="flex items-center gap-2">
          <span className="text-muted">Difficulty</span>
          <select
            value={difficulty}
            onChange={(e) => setDifficulty(e.target.value as Difficulty | "")}
            className="bg-bg border border-border rounded px-2 py-1"
          >
            <option value="">any</option>
            {DIFFICULTIES.map((d) => (
              <option key={d} value={d}>
                {d}
              </option>
            ))}
          </select>
        </label>
        <label className="flex items-center gap-2">
          <span className="text-muted">Tag</span>
          <input
            value={tag}
            onChange={(e) => setTag(e.target.value)}
            placeholder="e.g. hashmap"
            className="bg-bg border border-border rounded px-2 py-1"
          />
        </label>
      </div>

      {query.isLoading && <p className="text-muted">Loading…</p>}
      {query.isError && (
        <p className="text-danger">Failed to load problems: {query.error.message}</p>
      )}
      {query.data && query.data.length === 0 && (
        <p className="text-muted">
          No problems found. Did you run <code>poetry run python scripts/seed_problems.py</code>?
        </p>
      )}

      {query.data && query.data.length > 0 && (
        <table className="w-full text-sm">
          <thead>
            <tr className="text-left text-muted border-b border-border">
              <th className="py-2 pr-4">Title</th>
              <th className="py-2 pr-4">Difficulty</th>
              <th className="py-2">Tags</th>
            </tr>
          </thead>
          <tbody>
            {query.data.map((p) => (
              <tr key={p.id} className="border-b border-border/60 hover:bg-panel">
                <td className="py-2 pr-4">
                  <Link to={`/problems/${p.slug}`} className="text-accent hover:underline">
                    {p.title}
                  </Link>
                </td>
                <td className="py-2 pr-4">
                  <DifficultyBadge d={p.difficulty} />
                </td>
                <td className="py-2">
                  <div className="flex flex-wrap gap-1">
                    {p.tags.map((t) => (
                      <span
                        key={t}
                        className="px-2 py-0.5 text-xs rounded bg-panel2 text-muted"
                      >
                        {t}
                      </span>
                    ))}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}

function DifficultyBadge({ d }: { d: Difficulty }) {
  const color =
    d === "easy" ? "text-ok" : d === "medium" ? "text-accent" : "text-danger";
  return <span className={`font-medium ${color}`}>{d}</span>;
}
