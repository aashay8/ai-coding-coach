import { useEffect, useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useMutation, useQuery } from "@tanstack/react-query";
import Editor from "@monaco-editor/react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

import { ApiError, api } from "../api";
import type { Aggressiveness, HintResult, Problem, RunResponse, TestResult } from "../api";
import { useAuth } from "../auth";

// Per-problem autosaved draft of the learner's code. Keyed by slug so moving
// between problems preserves each one's state independently.
const draftKey = (slug: string) => `codecoach.draft.${slug}`;

export default function ProblemDetail() {
  const { slug = "" } = useParams<{ slug: string }>();
  const { user, logout } = useAuth();

  const problemQuery = useQuery<Problem, ApiError>({
    queryKey: ["problem", slug],
    queryFn: () => api.getProblem(slug),
    enabled: slug.length > 0,
  });

  const starter = problemQuery.data?.starter_code?.python ?? "";
  const [code, setCode] = useState<string>("");

  // When the problem loads, seed the editor from (1) the saved draft if any,
  // else (2) the starter code. Only runs when the problem id changes so we
  // don't clobber in-flight edits on a refetch.
  useEffect(() => {
    if (!problemQuery.data) return;
    const saved = localStorage.getItem(draftKey(slug));
    setCode(saved ?? starter);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [problemQuery.data?.id]);

  // Autosave drafts on every edit. Cheap — localStorage writes are synchronous
  // but bounded by how fast the user can type.
  useEffect(() => {
    if (!problemQuery.data) return;
    localStorage.setItem(draftKey(slug), code);
  }, [code, slug, problemQuery.data]);

  const runMutation = useMutation<RunResponse, ApiError, string>({
    mutationFn: (source) => api.runCode(slug, source),
  });

  const onRun = () => {
    runMutation.mutate(code);
  };

  const onReset = () => {
    if (!confirm("Reset editor to starter code? Your draft will be discarded.")) return;
    setCode(starter);
  };

  // Hint state
  const [aggressiveness, setAggressiveness] = useState<Aggressiveness>("balanced");
  const [sessionId, setSessionId] = useState<number | null>(null);
  const [hint, setHint] = useState<HintResult | null>(null);
  const [hintError, setHintError] = useState<string | null>(null);

  const hintMutation = useMutation<HintResult, ApiError, { advance: boolean }>({
    mutationFn: async ({ advance }) => {
      let sid = sessionId;
      if (sid === null) {
        const session = await api.createSession(slug, aggressiveness);
        setSessionId(session.id);
        sid = session.id;
      }
      return api.getHint(sid, code, advance);
    },
    onSuccess: (data) => {
      setHint(data);
      setHintError(null);
    },
    onError: (err) => {
      setHintError(err.message);
    },
  });

  const onAggressivenessChange = (value: Aggressiveness) => {
    setAggressiveness(value);
    // New aggressiveness → new session
    setSessionId(null);
    setHint(null);
    setHintError(null);
  };

  const [leftTab, setLeftTab] = useState<"description" | "hints">("description");

  const statusBanner = useMemo(() => {
    if (!runMutation.data) return null;
    return <RunStatusBanner run={runMutation.data} />;
  }, [runMutation.data]);

  return (
    <div className="h-full flex flex-col">
      <header className="flex items-center justify-between border-b border-border px-6 py-3 shrink-0">
        <div className="flex items-center gap-3">
          <Link to="/dashboard" className="text-muted hover:text-text text-sm">
            Dashboard
          </Link>
          <span className="text-text/60">/</span>
          <Link to="/problems" className="text-muted hover:text-text text-sm">
            Problems
          </Link>
          <span className="text-text/60">/</span>
          <span className="text-sm">{problemQuery.data?.title ?? slug}</span>
        </div>
        <div className="flex items-center gap-3 text-muted text-sm">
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

      {problemQuery.isLoading && <div className="p-6 text-muted">Loading problem…</div>}
      {problemQuery.isError && (
        <div className="p-6 text-danger">
          Failed to load problem: {problemQuery.error.message}
        </div>
      )}

      {problemQuery.data && (
        <div className="flex-1 min-h-0 grid grid-cols-2 gap-0">
          {/* Left: tabs → description | hints */}
          <section className="flex flex-col min-h-0 border-r border-border">
            {/* Tab bar */}
            <div className="flex border-b border-border shrink-0">
              {(["description", "hints"] as const).map((tab) => (
                <button
                  key={tab}
                  type="button"
                  onClick={() => setLeftTab(tab)}
                  className={`px-4 py-2 text-sm capitalize border-b-2 transition-colors ${
                    leftTab === tab
                      ? "border-accent text-text"
                      : "border-transparent text-muted hover:text-text"
                  }`}
                >
                  {tab}
                  {tab === "hints" && hint && (
                    <span className="ml-1.5 text-xs text-accent">
                      L{hint.level + 1}
                    </span>
                  )}
                </button>
              ))}
            </div>

            {/* Tab content */}
            <div className="flex-1 overflow-y-auto p-6">
              {leftTab === "description" && (
                <>
                  <h1 className="text-2xl font-semibold mb-2">{problemQuery.data.title}</h1>
                  <div className="flex gap-2 mb-4 text-sm">
                    <span className="px-2 py-0.5 rounded bg-panel2 text-muted capitalize">
                      {problemQuery.data.difficulty}
                    </span>
                    {problemQuery.data.tags.map((t) => (
                      <span key={t} className="px-2 py-0.5 rounded bg-panel2 text-muted">
                        {t}
                      </span>
                    ))}
                  </div>
                  <div className="prose prose-invert prose-sm max-w-none prose-pre:bg-panel prose-pre:border prose-pre:border-border prose-code:text-accent prose-code:before:content-none prose-code:after:content-none prose-headings:text-text prose-headings:font-semibold prose-h2:mt-6 prose-h2:text-lg prose-h3:text-base prose-strong:text-text prose-a:text-accent">
                    <ReactMarkdown remarkPlugins={[remarkGfm]}>
                      {problemQuery.data.description}
                    </ReactMarkdown>
                  </div>
                </>
              )}

              {leftTab === "hints" && (
                <HintPanel
                  aggressiveness={aggressiveness}
                  onAggressivenessChange={onAggressivenessChange}
                  hint={hint}
                  hintError={hintError}
                  isPending={hintMutation.isPending}
                  onGetHint={() => hintMutation.mutate({ advance: false })}
                  onNextHint={() => hintMutation.mutate({ advance: true })}
                />
              )}
            </div>
          </section>

          {/* Right: editor + toolbar + results */}
          <section className="flex flex-col min-h-0">
            <div className="flex items-center gap-2 px-4 py-2 border-b border-border shrink-0">
              <span className="text-xs text-muted">python</span>
              <div className="flex-1" />
              <button
                type="button"
                onClick={onReset}
                className="px-3 py-1 text-sm rounded border border-border text-muted"
              >
                Reset
              </button>
              <button
                type="button"
                onClick={onRun}
                disabled={runMutation.isPending || !code.trim()}
                className="px-4 py-1 text-sm rounded bg-accent text-white disabled:opacity-60"
              >
                {runMutation.isPending ? "Running…" : "Run"}
              </button>
            </div>

            <div className="flex-1 min-h-0">
              <Editor
                language="python"
                theme="vs-dark"
                value={code}
                onChange={(v) => setCode(v ?? "")}
                options={{
                  minimap: { enabled: false },
                  fontSize: 13,
                  scrollBeyondLastLine: false,
                  automaticLayout: true,
                  tabSize: 4,
                }}
              />
            </div>

            <div className="border-t border-border max-h-[45%] overflow-y-auto shrink-0">
              {runMutation.isError && (
                <p className="p-4 text-danger text-sm">
                  Run failed: {runMutation.error.message}
                </p>
              )}
              {!runMutation.data && !runMutation.isError && (
                <p className="p-4 text-muted text-sm">
                  Press <kbd className="px-1 rounded bg-panel2">Run</kbd> to execute against
                  the hidden test cases.
                </p>
              )}
              {runMutation.data && (
                <div className="p-4 space-y-3">
                  {statusBanner}
                  {runMutation.data.message && (
                    <pre className="text-xs bg-panel p-3 rounded whitespace-pre-wrap">
                      {runMutation.data.message}
                    </pre>
                  )}
                  {runMutation.data.results.length > 0 && (
                    <ResultsTable results={runMutation.data.results} />
                  )}
                  <p className="text-xs text-muted">
                    Total: {runMutation.data.total_duration_ms} ms
                  </p>
                </div>
              )}
            </div>
          </section>
        </div>
      )}
    </div>
  );
}

function RunStatusBanner({ run }: { run: RunResponse }) {
  const color =
    run.status === "passed"
      ? "text-ok"
      : run.status === "failed"
        ? "text-danger"
        : "text-accent";
  const summary =
    run.results.length > 0
      ? `${run.results.filter((r) => r.passed).length} / ${run.results.length} tests passing`
      : null;
  return (
    <div className="flex items-center gap-3 text-sm">
      <span className={`font-semibold uppercase ${color}`}>{run.status}</span>
      {summary && <span className="text-muted">{summary}</span>}
    </div>
  );
}

function ResultsTable({ results }: { results: TestResult[] }) {
  return (
    <div className="space-y-2">
      {results.map((r, i) => (
        <details
          key={i}
          className="border border-border rounded"
          open={!r.passed}
        >
          <summary className="px-3 py-2 cursor-pointer text-sm flex items-center gap-2">
            <span
              className={
                r.status === "passed"
                  ? "text-ok"
                  : r.status === "timeout"
                    ? "text-accent"
                    : "text-danger"
              }
            >
              ●
            </span>
            <span>
              Test #{i + 1} — <span className="uppercase">{r.status}</span>
            </span>
            <span className="text-muted ml-auto text-xs">{r.duration_ms} ms</span>
          </summary>
          <div className="px-3 pb-3 text-xs space-y-2">
            <Kv k="expected" v={r.expected} />
            <Kv k="output" v={r.output} />
            {r.stdout && (
              <div>
                <div className="text-muted">stdout</div>
                <pre className="bg-panel p-2 rounded whitespace-pre-wrap">{r.stdout}</pre>
              </div>
            )}
            {r.stderr && (
              <div>
                <div className="text-muted">stderr</div>
                <pre className="bg-panel p-2 rounded whitespace-pre-wrap">{r.stderr}</pre>
              </div>
            )}
            {r.error && (
              <div>
                <div className="text-muted">error</div>
                <pre className="bg-panel p-2 rounded whitespace-pre-wrap text-danger">
                  {r.error}
                </pre>
              </div>
            )}
          </div>
        </details>
      ))}
    </div>
  );
}

function Kv({ k, v }: { k: string; v: unknown }) {
  return (
    <div>
      <div className="text-muted">{k}</div>
      <pre className="bg-panel p-2 rounded whitespace-pre-wrap">{JSON.stringify(v)}</pre>
    </div>
  );
}

const AGGRESSIVENESS_LABELS: { value: Aggressiveness; label: string; desc: string }[] = [
  { value: "subtle", label: "Subtle", desc: "Nudge only" },
  { value: "balanced", label: "Balanced", desc: "Concept + direction" },
  { value: "explicit", label: "Explicit", desc: "Full explanation" },
];

const LEVEL_LABELS: Record<number, string> = {
  0: "Nudge",
  1: "Concept",
  2: "Approach",
  3: "Pseudocode",
  4: "Code suggestion",
  5: "Full solution",
};

type HintPanelProps = {
  aggressiveness: Aggressiveness;
  onAggressivenessChange: (v: Aggressiveness) => void;
  hint: HintResult | null;
  hintError: string | null;
  isPending: boolean;
  onGetHint: () => void;
  onNextHint: () => void;
};

function HintPanel({
  aggressiveness,
  onAggressivenessChange,
  hint,
  hintError,
  isPending,
  onGetHint,
  onNextHint,
}: HintPanelProps) {
  return (
    <div className="space-y-4">
      {/* Level indicator */}
      {hint && (
        <p className="text-xs text-muted">
          Level {hint.level + 1}/6 — <span className="text-text">{LEVEL_LABELS[hint.level] ?? "Hint"}</span>
          {hint.cached && <span className="ml-1 opacity-50">(cached)</span>}
        </p>
      )}

      {/* Aggressiveness picker */}
      <div>
        <p className="text-xs text-muted mb-2">Hint style</p>
        <div className="flex rounded border border-border overflow-hidden text-xs">
          {AGGRESSIVENESS_LABELS.map(({ value, label, desc }) => (
            <button
              key={value}
              type="button"
              title={desc}
              onClick={() => onAggressivenessChange(value)}
              className={`flex-1 py-1.5 transition-colors ${
                aggressiveness === value
                  ? "bg-accent text-white"
                  : "text-muted hover:bg-panel2"
              }`}
            >
              {label}
            </button>
          ))}
        </div>
      </div>

      {/* Action buttons */}
      <div className="flex gap-2">
        {!hint ? (
          <button
            type="button"
            onClick={onGetHint}
            disabled={isPending}
            className="px-4 py-1.5 text-sm rounded bg-accent text-white disabled:opacity-60"
          >
            {isPending ? "Thinking…" : "Get Hint"}
          </button>
        ) : (
          <>
            <button
              type="button"
              onClick={onGetHint}
              disabled={isPending}
              className="px-3 py-1.5 text-sm rounded border border-border text-muted disabled:opacity-60"
            >
              {isPending ? "Thinking…" : "Same hint"}
            </button>
            {hint.level < 5 && (
              <button
                type="button"
                onClick={onNextHint}
                disabled={isPending}
                className="px-4 py-1.5 text-sm rounded bg-accent text-white disabled:opacity-60"
              >
                {isPending ? "Thinking…" : "Next hint →"}
              </button>
            )}
            {hint.level >= 5 && (
              <span className="text-xs text-muted self-center">
                Maximum hint level reached.
              </span>
            )}
          </>
        )}
      </div>

      {/* Hint content */}
      {hintError && (
        <p className="text-danger text-sm">Hint unavailable: {hintError}</p>
      )}

      {hint && !hintError && (
        <div className="prose prose-invert prose-sm max-w-none prose-pre:bg-panel prose-pre:border prose-pre:border-border prose-code:text-accent prose-code:before:content-none prose-code:after:content-none prose-headings:text-text prose-strong:text-text">
          <ReactMarkdown remarkPlugins={[remarkGfm]}>{hint.content}</ReactMarkdown>
        </div>
      )}
    </div>
  );
}
