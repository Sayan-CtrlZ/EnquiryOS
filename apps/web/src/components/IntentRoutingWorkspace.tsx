import { useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  Cpu,
  FlaskConical,
  RefreshCw,
  Route,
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
  classifyIntentRoute,
  fetchIntentDatasetInfo,
  fetchIntentExperimentDetail,
  fetchIntentExperiments,
  runIntentExperiment,
} from "../services/api";
import {
  getCachedEntry,
  getScope,
  setCachedEntry,
} from "../services/workspaceCache";
import type {
  AuthSessionResponse,
  IntentClassifyResponse,
  IntentDatasetManifestResponse,
  IntentExperimentDetail,
  IntentExperimentSummary,
} from "../types/enquiry";

interface IntentRoutingWorkspaceProps {
  session: AuthSessionResponse;
  onAuthInvalid: () => void;
}

function pct(val: number): string {
  return `${(val * 100).toFixed(1)}%`;
}

export function IntentRoutingWorkspace({
  session,
  onAuthInvalid,
}: IntentRoutingWorkspaceProps) {
  const scope = getScope(session);
  const canRunTraining =
    session.membership.role === "approver" || session.membership.role === "admin";

  const [manifest, setManifest] =
    useState<IntentDatasetManifestResponse | null>(() => {
      const c = getCachedEntry<IntentDatasetManifestResponse>(
        scope,
        "intent:manifest",
        { allowBrowser: "none" },
      );
      return c?.data ?? null;
    });
  const [experiments, setExperiments] = useState<IntentExperimentSummary[]>(() => {
    const c = getCachedEntry<IntentExperimentSummary[]>(
      scope,
      "intent:experiments",
      { allowBrowser: "none" },
    );
    return c?.data ?? [];
  });
  const [selectedExpId, setSelectedExpId] = useState<string | null>(
    () => experiments[0]?.id ?? null,
  );
  const [detail, setDetail] = useState<IntentExperimentDetail | null>(() => {
    if (!experiments[0]?.id) return null;
    const c = getCachedEntry<IntentExperimentDetail>(
      scope,
      `intent:detail:${experiments[0].id}`,
      { allowBrowser: "none" },
    );
    return c?.data ?? null;
  });

  const [bootLoading, setBootLoading] = useState(
    !manifest && experiments.length === 0,
  );
  const [detailLoading, setDetailLoading] = useState(false);
  const [runningTraining, setRunningTraining] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const [trainEncoder, setTrainEncoder] = useState(true);
  const [runQuant, setRunQuant] = useState(true);
  const [runLora, setRunLora] = useState(true);
  const [epochs, setEpochs] = useState("8");
  const [simulateNegativeResult, setSimulateNegativeResult] = useState(false);

  const [probeMessage, setProbeMessage] = useState(
    "Bhai 500 black cotton t-shirt 220 gsm Dubai ke liye quote chahiye",
  );
  const [probeLoading, setProbeLoading] = useState(false);
  const [probeResult, setProbeResult] = useState<IntentClassifyResponse | null>(
    null,
  );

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

  const loadDetail = useCallback(
    async (expId: string) => {
      setSelectedExpId(expId);
      const cached = getCachedEntry<IntentExperimentDetail>(
        scope,
        `intent:detail:${expId}`,
        { allowBrowser: "none" },
      );
      if (cached) {
        setDetail(cached.data);
        setDetailLoading(false);
      } else {
        setDetailLoading(true);
      }
      try {
        const res = await fetchIntentExperimentDetail(expId);
        setDetail(res);
        setCachedEntry(scope, `intent:detail:${expId}`, res, {
          persistBrowser: "none",
        });
      } catch (err) {
        handleApiError(err, "Failed to load experiment details.");
      } finally {
        setDetailLoading(false);
      }
    },
    [scope, handleApiError],
  );

  const refreshAll = useCallback(async () => {
    try {
      const [m, list] = await Promise.all([
        fetchIntentDatasetInfo(),
        fetchIntentExperiments(20),
      ]);
      setManifest(m);
      setExperiments(list);
      setCachedEntry(scope, "intent:manifest", m, { persistBrowser: "none" });
      setCachedEntry(scope, "intent:experiments", list, {
        persistBrowser: "none",
      });
      if (
        list.length > 0 &&
        (!selectedExpId || !list.some((x) => x.id === selectedExpId))
      ) {
        await loadDetail(list[0].id);
      } else if (selectedExpId) {
        await loadDetail(selectedExpId);
      }
    } catch (err) {
      handleApiError(err, "Failed to load intent routing workspace.");
    } finally {
      setBootLoading(false);
    }
  }, [scope, selectedExpId, loadDetail, handleApiError]);

  useEffect(() => {
    void refreshAll();
  }, [refreshAll]);

  async function handleRunExperiment() {
    setRunningTraining(true);
    setErrorMsg(null);
    try {
      const parsedEpochs = Math.max(1, Math.min(20, Number(epochs) || 8));
      const res = await runIntentExperiment({
        seed: 42,
        train_compact_encoder: trainEncoder,
        run_quantization_benchmark: runQuant,
        run_lora_study: runLora,
        encoder_epochs: parsedEpochs,
        hosted_provider: "mock",
        force_negative_threshold: simulateNegativeResult ? 0.999 : null,
      });
      setDetail(res);
      setSelectedExpId(res.id);
      setCachedEntry(scope, `intent:detail:${res.id}`, res, {
        persistBrowser: "none",
      });
      const updatedList = await fetchIntentExperiments(20);
      setExperiments(updatedList);
      setCachedEntry(scope, "intent:experiments", updatedList, {
        persistBrowser: "none",
      });
    } catch (err) {
      handleApiError(err, "Intent routing experiment failed.");
    } finally {
      setRunningTraining(false);
    }
  }

  async function handleClassifyProbe() {
    if (!probeMessage.trim()) return;
    setProbeLoading(true);
    setErrorMsg(null);
    try {
      const res = await classifyIntentRoute({
        message: probeMessage.trim(),
        experiment_run_id: selectedExpId,
      });
      setProbeResult(res);
    } catch (err) {
      handleApiError(err, "Classification probe failed.");
    } finally {
      setProbeLoading(false);
    }
  }

  if (bootLoading) {
    return (
      <div
        className="grid w-full flex-1 grid-cols-1 lg:grid-cols-12"
        aria-busy="true"
      >
        <section className="space-y-5 border-b p-5 lg:col-span-4 lg:border-r lg:border-b-0 lg:p-8">
          <Skeleton className="h-5 w-48" />
          <Skeleton className="h-36 w-full rounded-xl" />
          <Skeleton className="h-56 w-full rounded-xl" />
          <Skeleton className="h-36 w-full rounded-xl" />
        </section>
        <section className="space-y-5 p-5 lg:col-span-8 lg:p-8">
          <Skeleton className="h-24 w-full rounded-xl" />
          <Skeleton className="h-56 w-full rounded-xl" />
          <Skeleton className="h-44 w-full rounded-xl" />
        </section>
      </div>
    );
  }

  const winningCandidate = detail?.comparisons.find(
    (c) => c.model_id === detail.selected_model,
  );

  return (
    <div className="grid w-full flex-1 grid-cols-1 lg:grid-cols-12">
      {/* Left column: Dataset manifest, experiment runner, live route-only classifier */}
      <section className="flex flex-col gap-5 border-b p-5 lg:col-span-4 lg:border-r lg:border-b-0 lg:p-8">
        <div className="flex items-center justify-between gap-2">
          <div>
            <h2 className="text-sm font-semibold text-foreground">
              Intent Classifier &amp; Routing
            </h2>
            <p className="text-xs text-muted-foreground">
              10-class routing benchmarks · Route-only (zero pricing authority)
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
            <AlertTitle>Intent Routing Error</AlertTitle>
            <AlertDescription>{errorMsg}</AlertDescription>
          </Alert>
        )}

        {/* Dataset Partition Card */}
        {manifest && (
          <div className="space-y-3 rounded-xl border p-4">
            <div className="flex items-center justify-between gap-2">
              <span className="text-xs font-semibold text-foreground">
                {manifest.dataset_name} ({manifest.dataset_version})
              </span>
              <Badge variant="secondary" className="text-[11px]">
                {manifest.split_leakage_verified &&
                manifest.module09_isolation_verified
                  ? "70/15/15 Leak-Free"
                  : "Check Failed"}
              </Badge>
            </div>
            <div className="grid grid-cols-3 gap-2 text-xs">
              <div className="rounded-lg border bg-muted/20 p-2">
                <div className="text-muted-foreground">Train</div>
                <div className="font-semibold">
                  {manifest.split_counts.train ?? 0}
                </div>
              </div>
              <div className="rounded-lg border bg-muted/20 p-2">
                <div className="text-muted-foreground">Val</div>
                <div className="font-semibold">
                  {manifest.split_counts.val ?? 0}
                </div>
              </div>
              <div className="rounded-lg border bg-muted/20 p-2">
                <div className="text-muted-foreground">Held-Out Test</div>
                <div className="font-semibold">
                  {manifest.split_counts.test ?? 0}
                </div>
              </div>
            </div>
            <div className="text-[11px] text-muted-foreground">
              Sensitive classes always escalated:{" "}
              <span className="font-mono">
                {manifest.sensitive_escalation_labels.join(", ")}
              </span>
            </div>
          </div>
        )}

        {/* Live Route-Only Classifier Probe */}
        <div className="space-y-3 rounded-xl border p-4">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-1.5 text-xs font-semibold">
              <Route className="h-3.5 w-3.5" />
              Test Confidence Router
            </div>
            <Badge variant="outline" className="text-[10px]">
              route_only
            </Badge>
          </div>
          <Input
            value={probeMessage}
            onChange={(e) => setProbeMessage(e.target.value)}
            placeholder="Enter buyer enquiry or Hinglish message..."
            className="h-9 rounded-lg text-xs"
          />
          <Button
            type="button"
            variant="outline"
            onClick={() => void handleClassifyProbe()}
            disabled={probeLoading}
            className="h-9 w-full rounded-lg text-xs"
          >
            {probeLoading ? "Routing..." : "Classify & Check Escalation"}
          </Button>
          {probeResult && (
            <div className="space-y-1.5 rounded-lg border bg-muted/20 p-3 text-xs">
              <div className="flex items-center justify-between gap-2">
                <span className="font-mono font-semibold">
                  {probeResult.predicted_intent}
                </span>
                <Badge
                  variant={probeResult.escalated ? "destructive" : "secondary"}
                  className="text-[10px]"
                >
                  {probeResult.routed_tier} ({pct(probeResult.confidence)})
                </Badge>
              </div>
              <div className="text-muted-foreground">
                Workflow target:{" "}
                <span className="font-mono">{probeResult.workflow_route}</span>{" "}
                · {probeResult.latency_ms} ms · ${probeResult.estimated_cost_usd}
              </div>
              {probeResult.escalation_reason && (
                <div className="text-[11px] text-destructive">
                  {probeResult.escalation_reason}
                </div>
              )}
            </div>
          )}
        </div>

        {/* Experiment Launcher */}
        <div className="space-y-3 rounded-xl border p-4">
          <div className="flex items-center justify-between">
            <span className="flex items-center gap-1.5 text-xs font-semibold">
              <FlaskConical className="h-3.5 w-3.5" />
              Train &amp; Benchmark Suite
            </span>
          </div>
          <div className="space-y-1.5">
            <Label className="text-xs text-muted-foreground">
              PyTorch Compact Encoder Epochs
            </Label>
            <Input
              value={epochs}
              onChange={(e) => setEpochs(e.target.value)}
              type="number"
              min={1}
              max={20}
              className="h-9 rounded-lg text-xs"
            />
          </div>
          <div className="space-y-2 text-xs">
            <label className="flex cursor-pointer items-center gap-2">
              <Checkbox
                checked={trainEncoder}
                onCheckedChange={(c) => setTrainEncoder(Boolean(c))}
              />
              <span>Train Compact PyTorch/HF Encoder</span>
            </label>
            <label className="flex cursor-pointer items-center gap-2">
              <Checkbox
                checked={runQuant}
                onCheckedChange={(c) => setRunQuant(Boolean(c))}
              />
              <span>Benchmark FP32 vs Dynamic INT8</span>
            </label>
            <label className="flex cursor-pointer items-center gap-2">
              <Checkbox
                checked={runLora}
                onCheckedChange={(c) => setRunLora(Boolean(c))}
              />
              <span>Include PEFT LoRA Adapter Study</span>
            </label>
            <label className="flex cursor-pointer items-center gap-2">
              <Checkbox
                checked={simulateNegativeResult}
                onCheckedChange={(c) => setSimulateNegativeResult(Boolean(c))}
              />
              <span>Simulate 0.999 threshold (negative-result drill)</span>
            </label>
          </div>
          <Button
            type="button"
            onClick={() => void handleRunExperiment()}
            disabled={!canRunTraining || runningTraining}
            className="h-9 w-full rounded-lg text-xs"
          >
            {runningTraining
              ? "Training & Evaluating..."
              : canRunTraining
                ? "Run Frozen Model Ladder"
                : "Approver/Admin Required to Train"}
          </Button>
        </div>

        {/* History */}
        <div className="space-y-2">
          <h3 className="text-xs font-semibold text-foreground">
            Saved Experiment Runs ({experiments.length})
          </h3>
          {experiments.map((exp) => (
            <button
              key={exp.id}
              type="button"
              onClick={() => void loadDetail(exp.id)}
              className={`flex w-full flex-col gap-1 rounded-xl border p-3 text-left text-xs transition ${
                exp.id === selectedExpId
                  ? "border-foreground bg-muted/40"
                  : "hover:bg-muted/20"
              }`}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="font-mono text-[11px] font-semibold">
                  {exp.id}
                </span>
                <Badge
                  variant={exp.negative_result ? "destructive" : "secondary"}
                  className="text-[10px]"
                >
                  {exp.negative_result ? "Negative Result" : exp.selected_model}
                </Badge>
              </div>
              <div className="text-[11px] text-muted-foreground">
                tau={exp.frozen_threshold.toFixed(2)} · seed={exp.seed} ·{" "}
                {exp.device}
              </div>
            </button>
          ))}
        </div>
      </section>

      {/* Right column: Routing decision, comparison table, per-class F1, quantization, LoRA */}
      <section className="flex flex-col gap-6 p-5 lg:col-span-8 lg:p-8">
        {detailLoading && !detail ? (
          <div className="space-y-4" aria-busy="true">
            <Skeleton className="h-24 w-full rounded-xl" />
            <Skeleton className="h-56 w-full rounded-xl" />
          </div>
        ) : !detail ? (
          <div className="flex flex-1 items-center justify-center rounded-xl border border-dashed p-10 text-center text-xs text-muted-foreground">
            Run the validation-frozen model comparison ladder on the left to
            compare TF-IDF, Hosted LLM, PyTorch + HF Encoder, INT8 Quantization,
            and PEFT LoRA.
          </div>
        ) : (
          <>
            {/* Validation-Frozen Decision Banner */}
            <div className="space-y-2.5 rounded-xl border p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <ShieldCheck className="h-5 w-5" />
                  <h3 className="text-sm font-semibold">
                    {detail.negative_result
                      ? "Negative Result: Baseline Retained"
                      : `Adopted Compact Router: ${detail.selected_model}`}
                  </h3>
                </div>
                <Badge
                  variant={detail.negative_result ? "destructive" : "default"}
                  className="text-[11px]"
                >
                  Net Savings:{" "}
                  {detail.routing_policy.net_cost_savings_pct_vs_hosted.toFixed(
                    1,
                  )}
                  % vs Hosted
                </Badge>
              </div>
              <p className="text-xs text-muted-foreground">
                {detail.routing_policy.decision_rationale}
              </p>
              <div className="flex flex-wrap gap-3 font-mono text-[11px] text-muted-foreground">
                <span>
                  Frozen Val Threshold:{" "}
                  {detail.routing_policy.frozen_threshold.toFixed(2)}
                </span>
                <span>
                  Always Escalate:{" "}
                  {detail.routing_policy.always_escalate_labels.join(", ")}
                </span>
                <span>Device: {detail.device}</span>
              </div>
            </div>

            {/* Model Ladder Comparison Table */}
            <div className="space-y-2">
              <h4 className="text-xs font-semibold text-foreground">
                Held-Out Test Comparison (Including Fallbacks &amp; Hinglish)
              </h4>
              <div className="overflow-x-auto rounded-xl border">
                <Table className="text-xs">
                  <TableHeader>
                    <TableRow>
                      <TableHead>Model</TableHead>
                      <TableHead>Macro-F1</TableHead>
                      <TableHead>Routed F1</TableHead>
                      <TableHead>Worst Class</TableHead>
                      <TableHead>Hinglish</TableHead>
                      <TableHead>Local p95</TableHead>
                      <TableHead>Fallback</TableHead>
                      <TableHead>E2E p95</TableHead>
                      <TableHead>Cost / 1k</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {detail.comparisons.map((row) => (
                      <TableRow key={row.model_id}>
                        <TableCell className="font-medium">
                          {row.display_name}
                        </TableCell>
                        <TableCell>{row.macro_f1.toFixed(4)}</TableCell>
                        <TableCell>{row.routed_macro_f1.toFixed(4)}</TableCell>
                        <TableCell>
                          {row.worst_class} ({row.worst_class_f1.toFixed(2)})
                        </TableCell>
                        <TableCell>{pct(row.hinglish_accuracy)}</TableCell>
                        <TableCell>{row.warmed_p95_latency_ms} ms</TableCell>
                        <TableCell>{pct(row.fallback_rate)}</TableCell>
                        <TableCell>{row.end_to_end_p95_ms} ms</TableCell>
                        <TableCell>${row.estimated_cost_per_1k_usd}</TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </div>
            </div>

            {/* Per-Class F1 for Selected Model */}
            {winningCandidate && (
              <div className="space-y-2 rounded-xl border p-4">
                <h4 className="text-xs font-semibold">
                  Per-Class F1 ({winningCandidate.display_name})
                </h4>
                <div className="flex flex-wrap gap-2">
                  {Object.entries(winningCandidate.per_class_f1).map(
                    ([lbl, f1]) => (
                      <Badge
                        key={lbl}
                        variant={f1 < 0.85 ? "destructive" : "secondary"}
                        className="text-[11px]"
                      >
                        {lbl}: {f1.toFixed(3)}
                      </Badge>
                    ),
                  )}
                </div>
              </div>
            )}

            {/* Quantization Benchmark & Learning Curves */}
            <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
              {detail.quantization_benchmark.length > 0 && (
                <div className="space-y-2">
                  <h4 className="text-xs font-semibold">
                    FP32 vs Dynamic INT8 Quantization Benchmark
                  </h4>
                  <div className="overflow-x-auto rounded-xl border">
                    <Table className="text-xs">
                      <TableHeader>
                        <TableRow>
                          <TableHead>Variant</TableHead>
                          <TableHead>Size MB</TableHead>
                          <TableHead>p95 ms</TableHead>
                          <TableHead>Throughput</TableHead>
                          <TableHead>F1</TableHead>
                        </TableRow>
                      </TableHeader>
                      <TableBody>
                        {detail.quantization_benchmark.map((q) => (
                          <TableRow key={q.variant}>
                            <TableCell className="font-mono">
                              {q.variant}
                            </TableCell>
                            <TableCell>{q.model_size_mb}</TableCell>
                            <TableCell>{q.p95_latency_ms}</TableCell>
                            <TableCell>{q.throughput_rps} req/s</TableCell>
                            <TableCell>{q.test_macro_f1.toFixed(4)}</TableCell>
                          </TableRow>
                        ))}
                      </TableBody>
                    </Table>
                  </div>
                </div>
              )}

              {detail.learning_curves.length > 0 && (
                <div className="space-y-2">
                  <h4 className="text-xs font-semibold">
                    PyTorch / HF Training Learning Curve
                  </h4>
                  <div className="overflow-x-auto rounded-xl border">
                    <Table className="text-xs">
                      <TableHeader>
                        <TableRow>
                          <TableHead>Epoch</TableHead>
                          <TableHead>Train Loss</TableHead>
                          <TableHead>Val Loss</TableHead>
                          <TableHead>Val Macro-F1</TableHead>
                        </TableRow>
                      </TableHeader>
                      <TableBody>
                        {detail.learning_curves.map((lc) => (
                          <TableRow key={lc.epoch}>
                            <TableCell>{lc.epoch}</TableCell>
                            <TableCell>{lc.train_loss}</TableCell>
                            <TableCell>{lc.val_loss}</TableCell>
                            <TableCell>{lc.val_macro_f1.toFixed(4)}</TableCell>
                          </TableRow>
                        ))}
                      </TableBody>
                    </Table>
                  </div>
                </div>
              )}
            </div>

            {/* PEFT LoRA Hardware Study */}
            {Boolean(detail.lora_study_summary?.executed) && (
              <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border p-4 text-xs">
                <div className="flex items-center gap-2 font-medium">
                  <Cpu className="h-4 w-4 text-muted-foreground" />
                  <span>
                    PEFT LoRA Study:{" "}
                    {String(detail.lora_study_summary.trainable_params)} /{" "}
                    {String(detail.lora_study_summary.total_params)} trainable
                    params ({String(detail.lora_study_summary.trainable_pct)}%)
                  </span>
                </div>
                <span className="text-muted-foreground">
                  {String(detail.lora_study_summary.host_note)}
                </span>
              </div>
            )}

            {/* Misclassification Error Analysis */}
            {detail.error_analysis_samples.length > 0 && (
              <div className="space-y-2">
                <h4 className="text-xs font-semibold">
                  Held-Out Misclassification &amp; Mixed-Language Error Sample
                </h4>
                <div className="space-y-2">
                  {detail.error_analysis_samples.slice(0, 6).map((err) => (
                    <div
                      key={err.id}
                      className="flex flex-col gap-1 rounded-xl border p-3 text-xs"
                    >
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-mono font-semibold">
                          {err.id}
                        </span>
                        <Badge variant="outline" className="text-[10px]">
                          {err.language}
                        </Badge>
                        <span>
                          True:{" "}
                          <span className="font-mono">{err.true_label}</span> ·
                          Pred:{" "}
                          <span className="font-mono text-destructive">
                            {err.predicted_label}
                          </span>{" "}
                          ({err.confidence})
                        </span>
                      </div>
                      <div className="text-muted-foreground">
                        {err.text_excerpt}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </>
        )}
      </section>
    </div>
  );
}
