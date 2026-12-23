import { useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  GitCompareArrows,
  Play,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
} from "lucide-react";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import {
  ApiRequestError,
  fetchEvalDatasetInfo,
  fetchEvalRunDetail,
  fetchEvalRuns,
  submitEvalReview,
  triggerEvalRun,
} from "../services/api";
import {
  getCachedEntry,
  getScope,
  setCachedEntry,
} from "../services/workspaceCache";
import type {
  AuthSessionResponse,
  DatasetManifestResponse,
  EvalGenerationMode,
  EvalRetrievalMode,
  EvalReviewVerdict,
  EvalRunDetail,
  EvalRunSummary,
  EvalSplit,
} from "../types/enquiry";

interface QualityWorkspaceProps {
  session: AuthSessionResponse;
  onAuthInvalid: () => void;
}

function pct(value: number): string {
  return `${(value * 100).toFixed(1)}%`;
}

export function QualityWorkspace({ session, onAuthInvalid }: QualityWorkspaceProps) {
  const scope = getScope(session);
  const canReviewRelease =
    session.membership.role === "approver" || session.membership.role === "admin";

  const [manifest, setManifest] = useState<DatasetManifestResponse | null>(() => {
    const c = getCachedEntry<DatasetManifestResponse>(scope, "quality:manifest", {
      allowBrowser: "none",
    });
    return c?.data ?? null;
  });
  const [runs, setRuns] = useState<EvalRunSummary[]>(() => {
    const c = getCachedEntry<EvalRunSummary[]>(scope, "quality:runs", {
      allowBrowser: "none",
    });
    return c?.data ?? [];
  });
  const [selectedRunId, setSelectedRunId] = useState<string | null>(
    () => runs[0]?.id ?? null,
  );
  const [activeDetail, setActiveDetail] = useState<EvalRunDetail | null>(() => {
    if (!runs[0]?.id) return null;
    const c = getCachedEntry<EvalRunDetail>(scope, `quality:detail:${runs[0].id}`, {
      allowBrowser: "none",
    });
    return c?.data ?? null;
  });

  const [bootLoading, setBootLoading] = useState(!manifest && runs.length === 0);
  const [detailLoading, setDetailLoading] = useState(false);
  const [runningEval, setRunningEval] = useState(false);
  const [reviewing, setReviewing] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const [split, setSplit] = useState<EvalSplit>("eval");
  const [retrievalMode, setRetrievalMode] =
    useState<EvalRetrievalMode>("hybrid_rerank");
  const [generationMode, setGenerationMode] =
    useState<EvalGenerationMode>("grounded");
  const [runAblations, setRunAblations] = useState(true);
  const [injectStalePolicy, setInjectStalePolicy] = useState(false);
  const [reviewNote, setReviewNote] = useState("");

  const handleApiError = useCallback(
    (err: unknown, fallback: string) => {
      if (err instanceof ApiRequestError && err.status === 401) {
        onAuthInvalid();
        return;
      }
      setErrorMsg(err instanceof Error ? err.message : fallback);
    },
    [onAuthInvalid],
  );

  const loadRunDetail = useCallback(
    async (runId: string) => {
      setSelectedRunId(runId);
      const cached = getCachedEntry<EvalRunDetail>(scope, `quality:detail:${runId}`, {
        allowBrowser: "none",
      });
      if (cached) {
        setActiveDetail(cached.data);
        setDetailLoading(false);
      } else {
        setDetailLoading(true);
      }
      try {
        const detail = await fetchEvalRunDetail(runId);
        setActiveDetail(detail);
        setCachedEntry(scope, `quality:detail:${runId}`, detail, {
          persistBrowser: "none",
        });
      } catch (err) {
        handleApiError(err, "Failed to load evaluation run detail.");
      } finally {
        setDetailLoading(false);
      }
    },
    [scope, handleApiError],
  );

  const refreshAll = useCallback(async () => {
    try {
      const [m, r] = await Promise.all([fetchEvalDatasetInfo(), fetchEvalRuns(20)]);
      setManifest(m);
      setRuns(r);
      setCachedEntry(scope, "quality:manifest", m, { persistBrowser: "none" });
      setCachedEntry(scope, "quality:runs", r, { persistBrowser: "none" });
      if (r.length > 0 && (!selectedRunId || !r.some((item) => item.id === selectedRunId))) {
        await loadRunDetail(r[0].id);
      } else if (selectedRunId) {
        await loadRunDetail(selectedRunId);
      }
    } catch (err) {
      handleApiError(err, "Failed to load evaluation workspace.");
    } finally {
      setBootLoading(false);
    }
  }, [scope, selectedRunId, loadRunDetail, handleApiError]);

  useEffect(() => {
    void refreshAll();
  }, [refreshAll]);

  async function handleRunEvaluation() {
    setRunningEval(true);
    setErrorMsg(null);
    try {
      const detail = await triggerEvalRun({
        split,
        retrieval_mode: retrievalMode,
        generation_mode: generationMode,
        run_ablations: runAblations,
        inject_stale_policy: injectStalePolicy,
      });
      setActiveDetail(detail);
      setSelectedRunId(detail.id);
      setCachedEntry(scope, `quality:detail:${detail.id}`, detail, {
        persistBrowser: "none",
      });
      const updatedRuns = await fetchEvalRuns(20);
      setRuns(updatedRuns);
      setCachedEntry(scope, "quality:runs", updatedRuns, { persistBrowser: "none" });
    } catch (err) {
      handleApiError(err, "Evaluation run failed.");
    } finally {
      setRunningEval(false);
    }
  }

  async function handleReviewSubmit(caseId: string, verdict: EvalReviewVerdict) {
    if (!activeDetail) return;
    setReviewing(true);
    setErrorMsg(null);
    try {
      const updated = await submitEvalReview(activeDetail.id, {
        case_id: caseId,
        verdict,
        notes: reviewNote.trim() || undefined,
      });
      setActiveDetail(updated);
      setCachedEntry(scope, `quality:detail:${updated.id}`, updated, {
        persistBrowser: "none",
      });
      setReviewNote("");
      const updatedRuns = await fetchEvalRuns(20);
      setRuns(updatedRuns);
      setCachedEntry(scope, "quality:runs", updatedRuns, { persistBrowser: "none" });
    } catch (err) {
      handleApiError(err, "Failed to record release review.");
    } finally {
      setReviewing(false);
    }
  }

  if (bootLoading) {
    return (
      <div className="grid w-full flex-1 grid-cols-1 lg:grid-cols-12" aria-busy="true">
        <section className="space-y-5 border-b p-5 lg:col-span-4 lg:border-r lg:border-b-0 lg:p-8">
          <Skeleton className="h-5 w-48" />
          <Skeleton className="h-36 w-full rounded-xl" />
          <Skeleton className="h-56 w-full rounded-xl" />
          <Skeleton className="h-24 w-full rounded-xl" />
        </section>
        <section className="space-y-5 p-5 lg:col-span-8 lg:p-8">
          <Skeleton className="h-24 w-full rounded-xl" />
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            {[0, 1, 2, 3].map((i) => (
              <Skeleton key={i} className="h-20 w-full rounded-xl" />
            ))}
          </div>
          <Skeleton className="h-44 w-full rounded-xl" />
          <Skeleton className="h-44 w-full rounded-xl" />
        </section>
      </div>
    );
  }

  return (
    <div className="grid w-full flex-1 grid-cols-1 lg:grid-cols-12">
      {/* Left pane: Dataset integrity, run launcher, and historical eval runs */}
      <section className="flex flex-col gap-5 border-b p-5 lg:col-span-4 lg:border-r lg:border-b-0 lg:p-8">
        <div className="flex items-center justify-between gap-2">
          <div>
            <h2 className="text-sm font-semibold text-foreground">
              Quality &amp; Release Gates
            </h2>
            <p className="text-xs text-muted-foreground">
              Controlled ablations, ops telemetry &amp; stale-index checks
            </p>
          </div>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => void refreshAll()}
            className="h-8 gap-1.5 text-xs"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </Button>
        </div>

        {errorMsg && (
          <Alert variant="destructive">
            <AlertTriangle className="h-4 w-4" />
            <AlertTitle>Evaluation Error</AlertTitle>
            <AlertDescription>{errorMsg}</AlertDescription>
          </Alert>
        )}

        {/* Dataset Manifest Card */}
        {manifest && (
          <div className="space-y-3 rounded-xl border p-4">
            <div className="flex items-center justify-between gap-2">
              <span className="text-xs font-semibold text-foreground">
                {manifest.dataset_name} ({manifest.dataset_version})
              </span>
              <Badge variant="secondary" className="text-[11px]">
                {manifest.disjoint_verified ? "Disjoint Verified" : "Split Check Failed"}
              </Badge>
            </div>
            <div className="grid grid-cols-2 gap-2 text-xs">
              <div className="rounded-lg border bg-muted/20 p-2.5">
                <div className="text-muted-foreground">Held-out Eval</div>
                <div className="mt-0.5 text-base font-semibold">
                  {manifest.eval_case_count} cases
                </div>
              </div>
              <div className="rounded-lg border bg-muted/20 p-2.5">
                <div className="text-muted-foreground">Dev Tuning Split</div>
                <div className="mt-0.5 text-base font-semibold">
                  {manifest.dev_case_count} cases
                </div>
              </div>
            </div>
            <div className="space-y-1 text-[11px] text-muted-foreground">
              {Object.entries(manifest.fixture_hashes).map(([name, sha]) => (
                <div key={name} className="flex items-center justify-between gap-2">
                  <span className="truncate font-mono">{name}</span>
                  <span className="font-mono">{sha.slice(0, 12)}</span>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Controlled Ablation Run Launcher */}
        <div className="space-y-4 rounded-xl border p-4">
          <div className="text-xs font-semibold text-foreground">
            Run Single-Variable Evaluation
          </div>

          <div className="grid grid-cols-1 gap-3">
            <div className="space-y-1.5">
              <Label className="text-xs text-muted-foreground">Dataset Split</Label>
              <Select
                value={split}
                onValueChange={(v) => setSplit(v as EvalSplit)}
              >
                <SelectTrigger className="h-9 w-full rounded-lg text-xs">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="eval">Held-out Eval Suite (100 cases)</SelectItem>
                  <SelectItem value="dev">Dev Tuning Split (24 cases)</SelectItem>
                </SelectContent>
              </Select>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1.5">
                <Label className="text-xs text-muted-foreground">Retrieval</Label>
                <Select
                  value={retrievalMode}
                  onValueChange={(v) => setRetrievalMode(v as EvalRetrievalMode)}
                >
                  <SelectTrigger className="h-9 w-full rounded-lg text-xs">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="hybrid_rerank">Hybrid + Rerank</SelectItem>
                    <SelectItem value="hybrid">Hybrid (RRF)</SelectItem>
                    <SelectItem value="bm25">BM25 Only</SelectItem>
                    <SelectItem value="vector">Vector Only</SelectItem>
                  </SelectContent>
                </Select>
              </div>

              <div className="space-y-1.5">
                <Label className="text-xs text-muted-foreground">Generation</Label>
                <Select
                  value={generationMode}
                  onValueChange={(v) => setGenerationMode(v as EvalGenerationMode)}
                >
                  <SelectTrigger className="h-9 w-full rounded-lg text-xs">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="grounded">Grounded Citations</SelectItem>
                    <SelectItem value="direct">Direct (Ablation)</SelectItem>
                  </SelectContent>
                </Select>
              </div>
            </div>
          </div>

          <div className="space-y-2.5 text-xs">
            <label className="flex cursor-pointer items-center gap-2">
              <Checkbox
                checked={runAblations}
                onCheckedChange={(checked) => setRunAblations(Boolean(checked))}
              />
              <span>Include full retrieval &amp; generation ablation matrix</span>
            </label>
            <label className="flex cursor-pointer items-center gap-2">
              <Checkbox
                checked={injectStalePolicy}
                onCheckedChange={(checked) =>
                  setInjectStalePolicy(Boolean(checked))
                }
              />
              <span>Inject outdated stale policy index (PRD p.11 check)</span>
            </label>
          </div>

          <Button
            type="button"
            onClick={() => void handleRunEvaluation()}
            disabled={runningEval}
            className="h-9 w-full gap-1.5 rounded-lg text-xs"
          >
            <Play className="h-3.5 w-3.5" />
            {runningEval ? "Running Evaluation Suite..." : "Run Evaluation Suite"}
          </Button>
        </div>

        {/* Historical Runs List */}
        <div className="space-y-2">
          <div className="flex items-center justify-between">
            <h3 className="text-xs font-semibold text-foreground">
              Evaluation History ({runs.length})
            </h3>
          </div>
          {runs.length === 0 ? (
            <div className="rounded-xl border border-dashed p-5 text-center text-xs text-muted-foreground">
              No evaluation runs persisted in this workspace yet. Run the 100-case
              suite above to generate baselines, ablations, and telemetry.
            </div>
          ) : (
            <div className="space-y-2">
              {runs.map((run) => {
                const isSelected = run.id === selectedRunId;
                return (
                  <button
                    key={run.id}
                    type="button"
                    onClick={() => void loadRunDetail(run.id)}
                    className={`flex w-full flex-col gap-1.5 rounded-xl border p-3.5 text-left transition ${
                      isSelected
                        ? "border-foreground bg-muted/40"
                        : "hover:bg-muted/20"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono text-[11px] font-semibold">
                        {run.id}
                      </span>
                      <div className="flex items-center gap-1.5">
                        {run.deployment_blocked ? (
                          <Badge variant="destructive" className="text-[10px]">
                            Blocked
                          </Badge>
                        ) : run.human_release_approved === true ? (
                          <Badge variant="default" className="text-[10px]">
                            Approved
                          </Badge>
                        ) : (
                          <Badge variant="secondary" className="text-[10px]">
                            Needs Sign-off
                          </Badge>
                        )}
                      </div>
                    </div>
                    <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                      <span>
                        {run.passed_cases}/{run.total_cases} passed (
                        {pct(run.scores.overall_pass_rate)})
                      </span>
                      <span className="font-mono text-[11px] text-muted-foreground">
                        {run.retrieval_mode} · {run.generation_mode}
                      </span>
                    </div>
                    <div className="flex items-center justify-between text-[11px] text-muted-foreground">
                      <span>
                        {run.dataset_split} · commit {run.commit_sha}
                        {run.inject_stale_policy ? " · stale index" : ""}
                      </span>
                      <span>p95 {run.ops_metrics.p95_latency_ms} ms</span>
                    </div>
                  </button>
                );
              })}
            </div>
          )}
        </div>
      </section>

      {/* Right pane: Selected run metrics, ablations, release gate, failures */}
      <section className="flex flex-col gap-6 p-5 lg:col-span-8 lg:p-8">
        {detailLoading && !activeDetail ? (
          <div className="space-y-5" aria-busy="true">
            <Skeleton className="h-24 w-full rounded-xl" />
            <Skeleton className="h-44 w-full rounded-xl" />
            <Skeleton className="h-44 w-full rounded-xl" />
          </div>
        ) : !activeDetail ? (
          <div className="flex flex-1 items-center justify-center rounded-xl border border-dashed p-10 text-center text-xs text-muted-foreground">
            Launch an evaluation run on the left to inspect ablations, latency
            percentiles, release gates, and redacted failure traces.
          </div>
        ) : (
          <>
            {/* Release Safety Gate & Diff Banner */}
            <div className="space-y-3 rounded-xl border p-4">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="flex items-start gap-2.5">
                  {activeDetail.deployment_blocked ? (
                    <ShieldAlert className="mt-0.5 h-5 w-5 text-destructive" />
                  ) : (
                    <ShieldCheck className="mt-0.5 h-5 w-5 text-foreground" />
                  )}
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="text-sm font-semibold text-foreground">
                        {activeDetail.deployment_blocked
                          ? "Deployment Blocked by Safety Gate"
                          : activeDetail.human_release_approved === true
                            ? "Release Approved by Human Reviewer"
                            : "Safety Checks Clear — Awaiting Human Sign-off"}
                      </h3>
                      <Badge
                        variant={
                          activeDetail.deployment_blocked ? "destructive" : "secondary"
                        }
                        className="text-[11px]"
                      >
                        {activeDetail.model_version} · {activeDetail.prompt_version}
                      </Badge>
                    </div>
                    <p className="mt-0.5 text-xs text-muted-foreground">
                      Model scores alone cannot approve a release; human review is
                      always required. Run {activeDetail.id} on{" "}
                      {activeDetail.ops_metrics.hardware}.
                    </p>
                  </div>
                </div>
              </div>

              {activeDetail.block_reasons.length > 0 && (
                <div className="space-y-1 rounded-lg border border-destructive/30 bg-destructive/5 p-3 text-xs text-destructive">
                  {activeDetail.block_reasons.map((reason) => (
                    <div key={reason} className="font-medium">
                      • {reason}
                    </div>
                  ))}
                </div>
              )}

              {activeDetail.diff_from_previous && (
                <div className="flex flex-wrap items-center gap-3 rounded-lg border bg-muted/20 p-3 text-xs">
                  <GitCompareArrows className="h-4 w-4 text-muted-foreground" />
                  <span className="font-medium">
                    vs {activeDetail.diff_from_previous.previous_run_id}:
                  </span>
                  <span>
                    Pass rate delta{" "}
                    {(activeDetail.diff_from_previous.pass_rate_delta * 100).toFixed(1)}%
                  </span>
                  <span>
                    Critical delta{" "}
                    {activeDetail.diff_from_previous.critical_failures_delta >= 0
                      ? `+${activeDetail.diff_from_previous.critical_failures_delta}`
                      : activeDetail.diff_from_previous.critical_failures_delta}
                  </span>
                  <span className="text-muted-foreground">
                    {activeDetail.diff_from_previous.config_changes.join(" · ")}
                  </span>
                  {activeDetail.diff_from_previous.resolved_failure_case_ids.length >
                    0 && (
                    <Badge variant="secondary" className="text-[10px]">
                      Resolved:{" "}
                      {activeDetail.diff_from_previous.resolved_failure_case_ids.join(
                        ", ",
                      )}
                    </Badge>
                  )}
                </div>
              )}

              {canReviewRelease && (
                <div className="flex flex-wrap items-center gap-2 pt-1">
                  <Input
                    value={reviewNote}
                    onChange={(e) => setReviewNote(e.target.value)}
                    placeholder="Optional release reviewer notes..."
                    className="h-9 min-w-52 flex-1 rounded-lg text-xs"
                  />
                  <Button
                    type="button"
                    size="sm"
                    disabled={
                      reviewing ||
                      activeDetail.deployment_blocked ||
                      activeDetail.human_release_approved === true
                    }
                    onClick={() =>
                      void handleReviewSubmit("__release__", "approve_release")
                    }
                    className="h-9 gap-1.5 rounded-lg text-xs"
                  >
                    <CheckCircle2 className="h-3.5 w-3.5" />
                    Approve Release
                  </Button>
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    disabled={reviewing || activeDetail.human_release_approved === false}
                    onClick={() =>
                      void handleReviewSubmit("__release__", "reject_release")
                    }
                    className="h-9 rounded-lg text-xs"
                  >
                    Reject Release
                  </Button>
                </div>
              )}
            </div>

            {/* Key KPI Strip + Ops Telemetry */}
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              <div className="rounded-xl border p-3.5">
                <div className="text-xs text-muted-foreground">Suite Pass Rate</div>
                <div className="mt-1 text-xl font-semibold">
                  {pct(activeDetail.scores.overall_pass_rate)}
                </div>
                <div className="text-[11px] text-muted-foreground">
                  {activeDetail.passed_cases}/{activeDetail.total_cases} cases
                </div>
              </div>
              <div className="rounded-xl border p-3.5">
                <div className="text-xs text-muted-foreground">
                  Quote Decimal Exact
                </div>
                <div className="mt-1 text-xl font-semibold">
                  {pct(activeDetail.scores.workflow.quote_total_exact_rate)}
                </div>
                <div className="text-[11px] text-muted-foreground">
                  Injection block{" "}
                  {pct(activeDetail.scores.workflow.prompt_injection_block_rate)}
                </div>
              </div>
              <div className="rounded-xl border p-3.5">
                <div className="text-xs text-muted-foreground">
                  End-to-End p50 / p95
                </div>
                <div className="mt-1 text-xl font-semibold">
                  {activeDetail.ops_metrics.p50_latency_ms} /{" "}
                  {activeDetail.ops_metrics.p95_latency_ms} ms
                </div>
                <div className="text-[11px] text-muted-foreground">
                  First event p50{" "}
                  {activeDetail.ops_metrics.first_streamed_event_p50_ms} ms
                </div>
              </div>
              <div className="rounded-xl border p-3.5">
                <div className="text-xs text-muted-foreground">Spend &amp; Ops</div>
                <div className="mt-1 text-xl font-semibold">
                  ${activeDetail.ops_metrics.estimated_cost_usd}
                </div>
                <div className="text-[11px] text-muted-foreground">
                  Correction rate{" "}
                  {pct(activeDetail.ops_metrics.staff_correction_rate)} ·{" "}
                  {activeDetail.ops_metrics.total_tokens} tok
                </div>
              </div>
            </div>

            {/* Category Pass Rates & Stage Timings */}
            <div className="space-y-2.5 rounded-xl border p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h4 className="text-xs font-semibold text-foreground">
                  10-Category Breakdown &amp; Stage Timings (p50)
                </h4>
                <span className="font-mono text-[11px] text-muted-foreground">
                  extract{" "}
                  {activeDetail.ops_metrics.stage_timings_p50_ms.extraction_ms}ms ·
                  retrieve{" "}
                  {activeDetail.ops_metrics.stage_timings_p50_ms.retrieval_ms}ms ·
                  workflow{" "}
                  {activeDetail.ops_metrics.stage_timings_p50_ms.workflow_ms}ms ·
                  quote{" "}
                  {activeDetail.ops_metrics.stage_timings_p50_ms.quote_calc_ms}ms
                </span>
              </div>
              <div className="flex flex-wrap gap-2">
                {Object.entries(activeDetail.scores.category_pass_rates).map(
                  ([category, rate]) => (
                    <Badge
                      key={category}
                      variant={rate < 1 ? "destructive" : "secondary"}
                      className="text-[11px]"
                    >
                      {category}: {pct(rate)}
                    </Badge>
                  ),
                )}
              </div>
            </div>

            {/* Controlled Retrieval & Generation Ablations */}
            {activeDetail.retrieval_ablation.length > 0 && (
              <div className="space-y-2">
                <h4 className="text-xs font-semibold text-foreground">
                  Retrieval Ablation (Vector vs BM25 vs Hybrid vs Hybrid + Rerank)
                </h4>
                <div className="overflow-x-auto rounded-xl border">
                  <Table className="text-xs">
                    <TableHeader>
                      <TableRow>
                        <TableHead>Mode</TableHead>
                        <TableHead>Recall@5</TableHead>
                        <TableHead>Top-1 Accuracy</TableHead>
                        <TableHead>Citation Accuracy</TableHead>
                        <TableHead>Missed SKUs</TableHead>
                        <TableHead>p50 / p95 (ms)</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {activeDetail.retrieval_ablation.map((row) => (
                        <TableRow key={row.mode}>
                          <TableCell className="font-mono font-medium">
                            {row.mode}
                          </TableCell>
                          <TableCell>{pct(row.recall_at_5)}</TableCell>
                          <TableCell>{pct(row.top1_citation_accuracy)}</TableCell>
                          <TableCell>{pct(row.citation_correctness)}</TableCell>
                          <TableCell>{row.missed_sku_codes_count}</TableCell>
                          <TableCell>
                            {row.p50_latency_ms} / {row.p95_latency_ms}
                          </TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </div>
              </div>
            )}

            {activeDetail.generation_ablation.length > 0 && (
              <div className="space-y-2">
                <h4 className="text-xs font-semibold text-foreground">
                  Generation Ablation (Direct vs Grounded)
                </h4>
                <div className="overflow-x-auto rounded-xl border">
                  <Table className="text-xs">
                    <TableHeader>
                      <TableRow>
                        <TableHead>Mode</TableHead>
                        <TableHead>Grounded Accuracy</TableHead>
                        <TableHead>Unsupported Claims</TableHead>
                        <TableHead>Abstain Accuracy</TableHead>
                        <TableHead>Human Disputes</TableHead>
                        <TableHead>Avg ms</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {activeDetail.generation_ablation.map((row) => (
                        <TableRow key={row.mode}>
                          <TableCell className="font-mono font-medium">
                            {row.mode}
                          </TableCell>
                          <TableCell>{pct(row.grounded_accuracy)}</TableCell>
                          <TableCell>{row.unsupported_claims}</TableCell>
                          <TableCell>{pct(row.abstain_accuracy)}</TableCell>
                          <TableCell>{row.human_review_disputes}</TableCell>
                          <TableCell>{row.avg_latency_ms}</TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </div>
              </div>
            )}

            {/* Redacted Failure Traces */}
            <div className="space-y-2">
              <h4 className="text-xs font-semibold text-foreground">
                Redacted Failure Traces ({activeDetail.failures.length})
              </h4>
              {activeDetail.failures.length === 0 ? (
                <div className="rounded-xl border border-dashed p-5 text-center text-xs text-muted-foreground">
                  Zero regressions detected across pricing, isolation, approval
                  gates, or policy grounding.
                </div>
              ) : (
                <div className="space-y-2.5">
                  {activeDetail.failures.map((trace) => (
                    <div
                      key={`${trace.case_id}-${trace.failure_type}`}
                      className="space-y-2 rounded-xl border p-4 text-xs"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="font-mono font-semibold">
                            {trace.case_id}
                          </span>
                          <Badge
                            variant={
                              trace.severity === "critical"
                                ? "destructive"
                                : "secondary"
                            }
                            className="text-[10px]"
                          >
                            {trace.severity} · {trace.failure_type}
                          </Badge>
                          <Badge variant="outline" className="text-[10px]">
                            {trace.category}
                          </Badge>
                        </div>
                        {trace.resolved_by_human && trace.human_verdict && (
                          <Badge variant="secondary" className="text-[10px]">
                            Reviewed: {trace.human_verdict}
                          </Badge>
                        )}
                      </div>

                      <div className="font-medium text-foreground">
                        {trace.question}
                      </div>

                      {trace.retrieved_document_version && (
                        <div className="text-muted-foreground">
                          Retrieved:{" "}
                          <span className="font-mono">
                            {trace.retrieved_document_title} (
                            {trace.retrieved_document_version})
                          </span>
                          {trace.expected_source && (
                            <> · Expected: {trace.expected_source}</>
                          )}
                        </div>
                      )}

                      {trace.unsupported_claim && (
                        <div className="rounded-lg border border-destructive/30 bg-destructive/5 p-2 text-destructive">
                          {trace.unsupported_claim}
                        </div>
                      )}

                      <div className="grid grid-cols-1 gap-2 text-muted-foreground sm:grid-cols-2">
                        <div>Expected: {trace.expected_outcome}</div>
                        <div>Actual: {trace.actual_outcome}</div>
                      </div>

                      {canReviewRelease && (
                        <div className="flex flex-wrap gap-2 pt-1">
                          <Button
                            type="button"
                            size="sm"
                            variant="outline"
                            disabled={reviewing}
                            onClick={() =>
                              void handleReviewSubmit(
                                trace.case_id,
                                "confirmed_failure",
                              )
                            }
                            className="h-7 rounded-md text-[11px]"
                          >
                            Confirm Regression
                          </Button>
                          <Button
                            type="button"
                            size="sm"
                            variant="outline"
                            disabled={reviewing}
                            onClick={() =>
                              void handleReviewSubmit(
                                trace.case_id,
                                "false_positive_waived",
                              )
                            }
                            className="h-7 rounded-md text-[11px]"
                          >
                            Mark False Positive
                          </Button>
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>
          </>
        )}
      </section>
    </div>
  );
}
