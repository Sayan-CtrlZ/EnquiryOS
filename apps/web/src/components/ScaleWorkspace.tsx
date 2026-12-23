import { useCallback, useEffect, useState } from "react";
import {
  Activity,
  AlertTriangle,
  Database,
  Play,
  RefreshCw,
  ShieldCheck,
} from "lucide-react";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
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
  fetchScalabilityJobs,
  fetchScalabilityRunDetail,
  fetchScalabilityRuns,
  runScalabilitySuite,
} from "../services/api";
import {
  getCachedEntry,
  getScope,
  setCachedEntry,
} from "../services/workspaceCache";
import type {
  AuthSessionResponse,
  JobStatusRecord,
  ScalabilitySuiteDetail,
  ScalabilitySuiteSummary,
} from "../types/enquiry";

interface ScaleWorkspaceProps {
  session: AuthSessionResponse;
  onAuthInvalid: () => void;
}

export function ScaleWorkspace({ session, onAuthInvalid }: ScaleWorkspaceProps) {
  const scope = getScope(session);
  const canRunSuite =
    session.membership.role === "approver" || session.membership.role === "admin";

  const [runs, setRuns] = useState<ScalabilitySuiteSummary[]>(() => {
    const c = getCachedEntry<ScalabilitySuiteSummary[]>(scope, "scale:runs", {
      allowBrowser: "none",
    });
    return c?.data ?? [];
  });
  const [selectedRunId, setSelectedRunId] = useState<string | null>(
    () => runs[0]?.id ?? null,
  );
  const [detail, setDetail] = useState<ScalabilitySuiteDetail | null>(() => {
    if (!runs[0]?.id) return null;
    const c = getCachedEntry<ScalabilitySuiteDetail>(
      scope,
      `scale:detail:${runs[0].id}`,
      { allowBrowser: "none" },
    );
    return c?.data ?? null;
  });
  const [jobs, setJobs] = useState<JobStatusRecord[]>(() => {
    const c = getCachedEntry<JobStatusRecord[]>(scope, "scale:jobs", {
      allowBrowser: "none",
    });
    return c?.data ?? [];
  });

  const [bootLoading, setBootLoading] = useState(
    runs.length === 0 && jobs.length === 0,
  );
  const [detailLoading, setDetailLoading] = useState(false);
  const [runningSuite, setRunningSuite] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const [eventsPerTier, setEventsPerTier] = useState("20");
  const [seedSections, setSeedSections] = useState("250");
  const [runOptAb, setRunOptAb] = useState(true);
  const [runDrills, setRunDrills] = useState(true);
  const [runIndexProbe, setRunIndexProbe] = useState(true);
  const [jobFilter, setJobFilter] = useState<string>("all");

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
      const cached = getCachedEntry<ScalabilitySuiteDetail>(
        scope,
        `scale:detail:${runId}`,
        { allowBrowser: "none" },
      );
      if (cached) {
        setDetail(cached.data);
        setDetailLoading(false);
      } else {
        setDetailLoading(true);
      }
      try {
        const res = await fetchScalabilityRunDetail(runId);
        setDetail(res);
        setCachedEntry(scope, `scale:detail:${runId}`, res, {
          persistBrowser: "none",
        });
      } catch (err) {
        handleApiError(err, "Failed to load benchmark details.");
      } finally {
        setDetailLoading(false);
      }
    },
    [scope, handleApiError],
  );

  const refreshAll = useCallback(async () => {
    try {
      const statusArg = jobFilter === "all" ? undefined : jobFilter;
      const [runList, jobList] = await Promise.all([
        fetchScalabilityRuns(20),
        fetchScalabilityJobs(statusArg, 50),
      ]);
      setRuns(runList);
      setJobs(jobList);
      setCachedEntry(scope, "scale:runs", runList, { persistBrowser: "none" });
      setCachedEntry(scope, "scale:jobs", jobList, { persistBrowser: "none" });
      if (
        runList.length > 0 &&
        (!selectedRunId || !runList.some((r) => r.id === selectedRunId))
      ) {
        await loadRunDetail(runList[0].id);
      } else if (selectedRunId) {
        await loadRunDetail(selectedRunId);
      }
    } catch (err) {
      handleApiError(err, "Failed to load scalability & recovery workspace.");
    } finally {
      setBootLoading(false);
    }
  }, [scope, selectedRunId, jobFilter, loadRunDetail, handleApiError]);

  useEffect(() => {
    void refreshAll();
  }, [refreshAll]);

  async function handleRunSuite() {
    setRunningSuite(true);
    setErrorMsg(null);
    try {
      const parsedEvents = Math.max(10, Math.min(200, Number(eventsPerTier) || 20));
      const parsedSections = Math.max(50, Math.min(1000, Number(seedSections) || 250));
      const created = await runScalabilitySuite({
        concurrencies: [1, 10, 50],
        events_per_tier: parsedEvents,
        run_optimization_ab: runOptAb,
        run_failure_drills: runDrills,
        run_index_scale_probe: runIndexProbe,
        index_seed_sections: parsedSections,
      });
      setDetail(created);
      setSelectedRunId(created.id);
      setCachedEntry(scope, `scale:detail:${created.id}`, created, {
        persistBrowser: "none",
      });
      await refreshAll();
    } catch (err) {
      handleApiError(err, "Scalability benchmark run failed.");
    } finally {
      setRunningSuite(false);
    }
  }

  if (bootLoading) {
    return (
      <div className="grid w-full flex-1 grid-cols-1 lg:grid-cols-12">
        <section className="space-y-4 border-b p-5 lg:col-span-4 lg:border-r lg:border-b-0 lg:p-8">
          <Skeleton className="h-6 w-48" />
          <Skeleton className="h-52 w-full rounded-xl" />
          <Skeleton className="h-44 w-full rounded-xl" />
        </section>
        <section className="space-y-4 p-5 lg:col-span-8 lg:p-8">
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <Skeleton className="h-20 w-full rounded-xl" />
            <Skeleton className="h-20 w-full rounded-xl" />
            <Skeleton className="h-20 w-full rounded-xl" />
            <Skeleton className="h-20 w-full rounded-xl" />
          </div>
          <Skeleton className="h-52 w-full rounded-xl" />
          <Skeleton className="h-52 w-full rounded-xl" />
        </section>
      </div>
    );
  }

  return (
    <div className="grid w-full flex-1 grid-cols-1 lg:grid-cols-12">
      {/* Left Column: Suite Runner, Recent Runs, Worker Pools & DB Pool */}
      <section className="flex flex-col gap-5 border-b p-5 lg:col-span-4 lg:border-r lg:border-b-0 lg:p-8">
        <div className="flex items-center justify-between gap-2">
          <div>
            <h2 className="text-sm font-semibold text-foreground">
              Speed, Load &amp; Recovery
            </h2>
            <p className="text-xs text-muted-foreground">
              Staged 1/10/50 concurrency · Caching A/B · Crash &amp; DLQ drills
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
            <AlertTitle>Scalability Error</AlertTitle>
            <AlertDescription>{errorMsg}</AlertDescription>
          </Alert>
        )}

        {/* Benchmark & Failure Drill Runner */}
        <div className="space-y-4 rounded-xl border p-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-1.5 text-xs font-semibold">
              <Activity className="h-3.5 w-3.5" />
              Run Benchmark &amp; Drills
            </div>
            <Badge variant="outline" className="text-[10px]">
              1 / 10 / 50 Conc.
            </Badge>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div className="space-y-1.5">
              <Label htmlFor="scale-events" className="text-xs">
                Events / Tier
              </Label>
              <Input
                id="scale-events"
                type="number"
                min={10}
                max={200}
                value={eventsPerTier}
                onChange={(e) => setEventsPerTier(e.target.value)}
                className="h-9 rounded-lg text-xs"
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="scale-sections" className="text-xs">
                Seed Sections
              </Label>
              <Input
                id="scale-sections"
                type="number"
                min={50}
                max={1000}
                value={seedSections}
                onChange={(e) => setSeedSections(e.target.value)}
                className="h-9 rounded-lg text-xs"
              />
            </div>
          </div>

          <div className="space-y-2.5 text-xs">
            <label className="flex items-center gap-2">
              <Checkbox
                checked={runOptAb}
                onCheckedChange={(v) => setRunOptAb(v === true)}
              />
              <span>Before/after parallel + embedding cache A/B</span>
            </label>
            <label className="flex items-center gap-2">
              <Checkbox
                checked={runDrills}
                onCheckedChange={(v) => setRunDrills(v === true)}
              />
              <span>Crash, 429 retry, S3 DLQ, outbox &amp; quota drills</span>
            </label>
            <label className="flex items-center gap-2">
              <Checkbox
                checked={runIndexProbe}
                onCheckedChange={(v) => setRunIndexProbe(v === true)}
              />
              <span>Batched incremental knowledge index probe</span>
            </label>
          </div>

          <Button
            type="button"
            disabled={!canRunSuite || runningSuite}
            onClick={() => void handleRunSuite()}
            className="h-10 w-full gap-2 rounded-lg text-xs font-medium"
          >
            <Play className="h-3.5 w-3.5" />
            {runningSuite
              ? "Running Staged Suite..."
              : canRunSuite
                ? "Run Staged Load & Recovery Suite"
                : "Approver / Admin Role Required"}
          </Button>
        </div>

        {/* Saved Run Selector */}
        <div className="space-y-2.5">
          <div className="text-xs font-semibold text-foreground">
            Recorded Benchmark Runs ({runs.length})
          </div>
          {runs.length === 0 ? (
            <div className="rounded-xl border border-dashed p-4 text-xs text-muted-foreground">
              No scalability runs recorded yet. Launch a suite to measure 1/10/50 concurrency and verify zero-duplicate recovery.
            </div>
          ) : (
            <div className="space-y-2">
              {runs.map((r) => (
                <button
                  key={r.id}
                  type="button"
                  onClick={() => void loadRunDetail(r.id)}
                  className={`w-full rounded-xl border p-3 text-left transition ${
                    selectedRunId === r.id
                      ? "border-foreground/50 bg-muted/40"
                      : "hover:bg-muted/20"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-xs font-semibold">
                      {r.id}
                    </span>
                    <Badge
                      variant={r.duplicate_sends === 0 ? "secondary" : "destructive"}
                      className="text-[10px]"
                    >
                      {r.duplicate_sends} dup sends
                    </Badge>
                  </div>
                  <div className="mt-1 flex flex-wrap items-center gap-2 text-[11px] text-muted-foreground">
                    <span>{r.provider_mode}</span>
                    <span>·</span>
                    <span>{r.total_events} events</span>
                    <span>·</span>
                    <span>p95 {r.p95_ms.toFixed(1)} ms</span>
                  </div>
                </button>
              ))}
            </div>
          )}
        </div>

        {/* Worker Queues & DB Pool Topology */}
        {detail && (
          <div className="space-y-3 rounded-xl border p-4">
            <div className="flex items-center gap-1.5 text-xs font-semibold">
              <Database className="h-3.5 w-3.5" />
              Worker Queues &amp; DB Pool
            </div>
            <div className="space-y-1.5 text-[11px]">
              {Object.entries(detail.worker_queues).map(([q, desc]) => (
                <div key={q} className="rounded-lg border bg-muted/20 px-2.5 py-1.5">
                  <span className="font-mono font-semibold text-foreground">
                    {q}:
                  </span>{" "}
                  <span className="text-muted-foreground">{desc}</span>
                </div>
              ))}
            </div>
            <div className="flex flex-wrap gap-2 text-[11px] text-muted-foreground">
              {Object.entries(detail.pool_status).map(([k, v]) => (
                <span key={k} className="rounded border px-2 py-0.5 font-mono">
                  {k}={String(v)}
                </span>
              ))}
            </div>
          </div>
        )}
      </section>

      {/* Right Column: Telemetry Tables & Job Tracker */}
      <section className="flex flex-col gap-6 p-5 lg:col-span-8 lg:p-8">
        {detailLoading && !detail ? (
          <div className="space-y-4">
            <Skeleton className="h-24 w-full rounded-xl" />
            <Skeleton className="h-56 w-full rounded-xl" />
          </div>
        ) : detail ? (
          <>
            {/* Hardware & Provider Disclosure + KPI Row */}
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              <div className="rounded-xl border p-3.5">
                <div className="text-[11px] text-muted-foreground">Total Events</div>
                <div className="mt-1 text-lg font-semibold">
                  {detail.total_events}
                </div>
                <div className="text-[10px] text-muted-foreground">
                  {detail.failed_events} failed
                </div>
              </div>
              <div className="rounded-xl border p-3.5">
                <div className="text-[11px] text-muted-foreground">
                  Max Tier p95 / p99
                </div>
                <div className="mt-1 text-lg font-semibold">
                  {detail.p95_ms.toFixed(1)} ms
                </div>
                <div className="text-[10px] text-muted-foreground">
                  p99: {detail.p99_ms.toFixed(1)} ms
                </div>
              </div>
              <div className="rounded-xl border p-3.5">
                <div className="text-[11px] text-muted-foreground">
                  Duplicate Sends
                </div>
                <div className="mt-1 text-lg font-semibold text-emerald-500">
                  {detail.duplicate_sends}
                </div>
                <div className="text-[10px] text-muted-foreground">
                  Replay &amp; crash safe
                </div>
              </div>
              <div className="rounded-xl border p-3.5">
                <div className="text-[11px] text-muted-foreground">
                  Provider / Environment
                </div>
                <div className="mt-1 truncate text-sm font-semibold">
                  {detail.provider_mode}
                </div>
                <div className="truncate text-[10px] text-muted-foreground">
                  {detail.hardware}
                </div>
              </div>
            </div>

            {/* Staged Concurrency Table */}
            <div className="space-y-2.5">
              <div className="flex items-center justify-between">
                <h3 className="text-xs font-semibold text-foreground">
                  Staged Concurrency Load (2 Orgs · 60% Text / 20% RAG / 10% Media / 10% Quote)
                </h3>
              </div>
              <div className="overflow-x-auto rounded-xl border">
                <Table className="text-xs">
                  <TableHeader>
                    <TableRow>
                      <TableHead>Conc.</TableHead>
                      <TableHead>Orgs</TableHead>
                      <TableHead>Ack p95</TableHead>
                      <TableHead>1st Out p95</TableHead>
                      <TableHead>Done p50 / p95 / p99</TableHead>
                      <TableHead>Q Wait p95</TableHead>
                      <TableHead>RPS</TableHead>
                      <TableHead>CPU / RAM</TableHead>
                      <TableHead>$ / 1k</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {detail.staged_load.map((t) => (
                      <TableRow key={t.concurrency}>
                        <TableCell className="font-mono font-semibold">
                          {t.concurrency}x
                        </TableCell>
                        <TableCell className="font-mono text-[11px]">
                          {t.events_per_org.org_a ?? 0}/{t.events_per_org.org_b ?? 0}
                        </TableCell>
                        <TableCell>{t.ack_latency_ms.p95.toFixed(2)} ms</TableCell>
                        <TableCell>
                          {t.first_output_latency_ms.p95.toFixed(2)} ms
                        </TableCell>
                        <TableCell className="font-mono text-[11px]">
                          {t.completion_latency_ms.p50.toFixed(1)} /{" "}
                          {t.completion_latency_ms.p95.toFixed(1)} /{" "}
                          {t.completion_latency_ms.p99.toFixed(1)} ms
                        </TableCell>
                        <TableCell>{t.queue_wait_p95_ms.toFixed(2)} ms</TableCell>
                        <TableCell className="font-semibold">
                          {t.throughput_rps.toFixed(1)}
                        </TableCell>
                        <TableCell className="text-[11px]">
                          {t.cpu_percent.toFixed(1)}% / {t.rss_memory_mb.toFixed(0)} MB
                        </TableCell>
                        <TableCell className="font-mono">
                          ${t.estimated_cost_per_1k_usd}
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </div>
            </div>

            {/* Optimization Before / After A/B */}
            {detail.optimization_ab.length > 0 && (
              <div className="space-y-2.5">
                <div className="flex items-center justify-between gap-2">
                  <h3 className="text-xs font-semibold text-foreground">
                    Before vs. After Optimization A/B
                  </h3>
                  <Badge variant="outline" className="text-[10px]">
                    Approval Stock Cache Always Bypassed
                  </Badge>
                </div>
                <div className="overflow-x-auto rounded-xl border">
                  <Table className="text-xs">
                    <TableHeader>
                      <TableRow>
                        <TableHead>Variant</TableHead>
                        <TableHead>p50 / p95 / p99</TableHead>
                        <TableHead>RPS</TableHead>
                        <TableHead>Cache Hits / Misses</TableHead>
                        <TableHead>Embed Calls</TableHead>
                        <TableHead>Live Approval Stock</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {detail.optimization_ab.map((o) => (
                        <TableRow key={o.variant}>
                          <TableCell className="font-mono font-medium">
                            {o.variant}
                          </TableCell>
                          <TableCell className="font-mono text-[11px]">
                            {o.p50_ms.toFixed(2)} / {o.p95_ms.toFixed(2)} /{" "}
                            {o.p99_ms.toFixed(2)} ms
                          </TableCell>
                          <TableCell className="font-semibold">
                            {o.throughput_rps.toFixed(1)}
                          </TableCell>
                          <TableCell className="font-mono">
                            {o.embedding_cache_hits} / {o.embedding_cache_misses}
                          </TableCell>
                          <TableCell className="font-mono">
                            {o.embedding_calls_executed}
                          </TableCell>
                          <TableCell>
                            <Badge variant="secondary" className="text-[10px]">
                              {o.stock_cache_bypassed_for_approval
                                ? "Direct DB Lookup"
                                : "Cached (Unsafe)"}
                            </Badge>
                          </TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </div>
              </div>
            )}

            {/* Failure & Recovery Drills */}
            {detail.failure_drills.length > 0 && (
              <div className="space-y-2.5">
                <div className="flex items-center gap-1.5">
                  <ShieldCheck className="h-3.5 w-3.5 text-emerald-500" />
                  <h3 className="text-xs font-semibold text-foreground">
                    Failure &amp; Recovery Drills
                  </h3>
                </div>
                <div className="overflow-x-auto rounded-xl border">
                  <Table className="text-xs">
                    <TableHeader>
                      <TableRow>
                        <TableHead>Scenario</TableHead>
                        <TableHead>Outcome</TableHead>
                        <TableHead>Tries</TableHead>
                        <TableHead>Backoff</TableHead>
                        <TableHead>Final State</TableHead>
                        <TableHead>Dup Tix / Sends</TableHead>
                        <TableHead>Observed Evidence</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {detail.failure_drills.map((d) => (
                        <TableRow key={d.scenario}>
                          <TableCell className="font-mono text-[11px] font-medium">
                            {d.scenario}
                          </TableCell>
                          <TableCell>
                            <Badge
                              variant={d.passed ? "secondary" : "destructive"}
                              className="text-[10px]"
                            >
                              {d.passed ? "PASSED" : "FAILED"}
                            </Badge>
                          </TableCell>
                          <TableCell>{d.attempts_recorded}</TableCell>
                          <TableCell>{d.total_backoff_ms} ms</TableCell>
                          <TableCell className="font-mono text-[11px]">
                            {d.final_job_status}
                          </TableCell>
                          <TableCell className="font-mono">
                            {d.duplicate_tickets_created} / {d.duplicate_outbox_sends}
                          </TableCell>
                          <TableCell className="max-w-xs text-[11px] text-muted-foreground">
                            {d.detail}
                          </TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </div>
              </div>
            )}

            {/* Incremental Knowledge Index Benchmark */}
            {detail.index_scale && (
              <div className="space-y-3 rounded-xl border p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-xs font-semibold text-foreground">
                    Incremental Index Scaling Benchmark (1 Modified Section)
                  </span>
                  <span className="font-mono text-[11px] text-muted-foreground">
                    Est. Index Footprint: {detail.index_scale.estimated_index_size_mb} MB
                  </span>
                </div>
                <div className="grid grid-cols-2 gap-2.5 text-xs sm:grid-cols-5">
                  <div className="rounded-lg border bg-muted/20 p-2.5">
                    <div className="text-[10px] text-muted-foreground">Seeded</div>
                    <div className="font-semibold">
                      {detail.index_scale.seeded_sections}
                    </div>
                  </div>
                  <div className="rounded-lg border bg-muted/20 p-2.5">
                    <div className="text-[10px] text-muted-foreground">Changed Rows</div>
                    <div className="font-semibold">
                      {detail.index_scale.changed_chunk_rows}
                    </div>
                  </div>
                  <div className="rounded-lg border bg-muted/20 p-2.5">
                    <div className="text-[10px] text-muted-foreground">Reused Chunks</div>
                    <div className="font-semibold text-emerald-500">
                      {detail.index_scale.reused_chunk_rows}
                    </div>
                  </div>
                  <div className="rounded-lg border bg-muted/20 p-2.5">
                    <div className="text-[10px] text-muted-foreground">Embed Calls</div>
                    <div className="font-semibold">
                      {detail.index_scale.embedding_calls_executed}
                    </div>
                  </div>
                  <div className="rounded-lg border bg-muted/20 p-2.5">
                    <div className="text-[10px] text-muted-foreground">Query p50 / p95</div>
                    <div className="font-mono font-semibold">
                      {detail.index_scale.query_p50_ms.toFixed(1)} /{" "}
                      {detail.index_scale.query_p95_ms.toFixed(1)} ms
                    </div>
                  </div>
                </div>
                <p className="text-[11px] text-muted-foreground">
                  {detail.index_scale.scale_note}
                </p>
              </div>
            )}
          </>
        ) : null}

        {/* Acknowledged Jobs & DLQ Quarantine Tracker */}
        <div className="space-y-2.5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-xs font-semibold text-foreground">
              Acknowledged Async Jobs &amp; Quarantine Tracker ({jobs.length})
            </h3>
            <div className="flex items-center gap-1.5">
              {["all", "completed", "failed", "pending"].map((st) => (
                <button
                  key={st}
                  type="button"
                  onClick={() => setJobFilter(st)}
                  className={`rounded-lg border px-2.5 py-1 text-[11px] transition ${
                    jobFilter === st
                      ? "border-foreground bg-foreground text-background"
                      : "text-muted-foreground hover:text-foreground"
                  }`}
                >
                  {st}
                </button>
              ))}
            </div>
          </div>

          <div className="overflow-x-auto rounded-xl border">
            <Table className="text-xs">
              <TableHeader>
                <TableRow>
                  <TableHead>Job ID</TableHead>
                  <TableHead>Queue</TableHead>
                  <TableHead>Task</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead>Attempts / Backoff</TableHead>
                  <TableHead>Failure / DLQ Reason</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {jobs.length === 0 ? (
                  <TableRow>
                    <TableCell colSpan={6} className="py-6 text-center text-muted-foreground">
                      No jobs match this filter.
                    </TableCell>
                  </TableRow>
                ) : (
                  jobs.map((j) => (
                    <TableRow key={j.id}>
                      <TableCell className="font-mono text-[11px]">{j.job_id}</TableCell>
                      <TableCell>
                        <Badge
                          variant={j.queue_name === "dlq" ? "destructive" : "outline"}
                          className="text-[10px]"
                        >
                          {j.queue_name}
                        </Badge>
                      </TableCell>
                      <TableCell className="font-mono text-[11px]">{j.task_name}</TableCell>
                      <TableCell>
                        <Badge
                          variant={j.status === "failed" ? "destructive" : "secondary"}
                          className="text-[10px]"
                        >
                          {j.status}
                        </Badge>
                      </TableCell>
                      <TableCell className="font-mono text-[11px]">
                        {j.attempt_count}/{j.max_attempts} · {j.last_backoff_ms} ms
                      </TableCell>
                      <TableCell className="max-w-sm text-[11px] text-muted-foreground">
                        {j.failure_reason ?? "—"}
                      </TableCell>
                    </TableRow>
                  ))
                )}
              </TableBody>
            </Table>
          </div>
        </div>
      </section>
    </div>
  );
}
