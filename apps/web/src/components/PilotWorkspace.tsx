import { useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  ArchiveRestore,
  FileSearch,
  Lock,
  Plus,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
  Trash2,
  Wrench,
} from "lucide-react";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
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
  createPilotIssue,
  engagePilotKillSwitch,
  eraseTenantTarget,
  fetchBackupDrills,
  fetchPilotControls,
  fetchPilotIssues,
  fetchPilotReadiness,
  fetchQuoteEvidenceTrace,
  fetchScalabilityJobs,
  recoverQuarantinedJob,
  runBackupRestoreRehearsal,
  updatePilotControls,
  updatePilotIssue,
} from "../services/api";
import {
  getCachedEntry,
  getScope,
  setCachedEntry,
} from "../services/workspaceCache";
import type {
  AuthSessionResponse,
  BackupRestoreDrillRecord,
  JobStatusRecord,
  PilotControlState,
  PilotIssueRecord,
  PilotReadinessReport,
  QuoteEvidenceTraceResponse,
  RolloutStage,
  VerifiableDeletionReport,
} from "../types/enquiry";

interface PilotWorkspaceProps {
  session: AuthSessionResponse;
  onAuthInvalid: () => void;
}

export function PilotWorkspace({ session, onAuthInvalid }: PilotWorkspaceProps) {
  const scope = getScope(session);
  const isAdmin = session.membership.role === "admin";
  const isOps = isAdmin || session.membership.role === "approver";

  const [controls, setControls] = useState<PilotControlState | null>(() => {
    const c = getCachedEntry<PilotControlState>(scope, "pilot:controls", {
      allowBrowser: "none",
    });
    return c?.data ?? null;
  });
  const [readiness, setReadiness] = useState<PilotReadinessReport | null>(() => {
    const c = getCachedEntry<PilotReadinessReport>(scope, "pilot:readiness", {
      allowBrowser: "none",
    });
    return c?.data ?? null;
  });
  const [drills, setDrills] = useState<BackupRestoreDrillRecord[]>([]);
  const [issues, setIssues] = useState<PilotIssueRecord[]>([]);
  const [dlqJobs, setDlqJobs] = useState<JobStatusRecord[]>([]);
  const [bootLoading, setBootLoading] = useState(!controls && !readiness);
  const [busyAction, setBusyAction] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const [killReason, setKillReason] = useState(
    "Pilot supervisor manual safety halt",
  );
  const [quoteIdInput, setQuoteIdInput] = useState("");
  const [trace, setTrace] = useState<QuoteEvidenceTraceResponse | null>(null);

  const [eraseType, setEraseType] = useState<"customer" | "document">("document");
  const [eraseIdInput, setEraseIdInput] = useState("");
  const [eraseResult, setEraseResult] =
    useState<VerifiableDeletionReport | null>(null);

  const [newKey, setNewKey] = useState("PLT-201");
  const [newTitle, setNewTitle] = useState("");
  const [newOwner, setNewOwner] = useState("Nadia Al-Hashimi");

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

  const refreshAll = useCallback(async () => {
    if (!isOps) {
      setBootLoading(false);
      return;
    }
    try {
      const [c, r, d, iss, failed] = await Promise.all([
        fetchPilotControls(),
        fetchPilotReadiness(),
        fetchBackupDrills(),
        fetchPilotIssues(),
        fetchScalabilityJobs("failed", 25),
      ]);
      setControls(c);
      setReadiness(r);
      setDrills(d);
      setIssues(iss);
      setDlqJobs(failed);
      setCachedEntry(scope, "pilot:controls", c, { persistBrowser: "none" });
      setCachedEntry(scope, "pilot:readiness", r, { persistBrowser: "none" });
    } catch (err) {
      handleApiError(err, "Failed to load pilot control state.");
    } finally {
      setBootLoading(false);
    }
  }, [isOps, scope, handleApiError]);

  useEffect(() => {
    void refreshAll();
  }, [refreshAll]);

  async function handleKillSwitch() {
    setBusyAction("kill");
    setErrorMsg(null);
    try {
      const updated = await engagePilotKillSwitch(killReason, true);
      setControls(updated);
      await refreshAll();
    } catch (err) {
      handleApiError(err, "Failed to engage kill switch.");
    } finally {
      setBusyAction(null);
    }
  }

  async function handleStageChange(stage: RolloutStage) {
    setBusyAction(`stage:${stage}`);
    setErrorMsg(null);
    try {
      const updated = await updatePilotControls({
        rollout_stage: stage,
        kill_switch_active: stage !== "limited_approved_sends",
      });
      setControls(updated);
      await refreshAll();
    } catch (err) {
      handleApiError(err, "Failed to update pilot rollout stage.");
    } finally {
      setBusyAction(null);
    }
  }

  async function handleBackupDrill() {
    setBusyAction("backup");
    setErrorMsg(null);
    try {
      await runBackupRestoreRehearsal();
      await refreshAll();
    } catch (err) {
      handleApiError(err, "Backup restore rehearsal failed.");
    } finally {
      setBusyAction(null);
    }
  }

  async function handleRecoverJob(jobId: string) {
    setBusyAction(`rec:${jobId}`);
    setErrorMsg(null);
    try {
      await recoverQuarantinedJob(jobId);
      await refreshAll();
    } catch (err) {
      handleApiError(err, "Failed to recover DLQ job.");
    } finally {
      setBusyAction(null);
    }
  }

  async function handleTraceQuote() {
    if (!quoteIdInput.trim()) return;
    setBusyAction("trace");
    setErrorMsg(null);
    try {
      const res = await fetchQuoteEvidenceTrace(quoteIdInput.trim());
      setTrace(res);
    } catch (err) {
      handleApiError(err, "Quote trace lookup failed.");
    } finally {
      setBusyAction(null);
    }
  }

  async function handleEraseTarget() {
    if (!eraseIdInput.trim()) return;
    setBusyAction("erase");
    setErrorMsg(null);
    try {
      const res = await eraseTenantTarget({
        target_type: eraseType,
        target_id: eraseIdInput.trim(),
        confirm: true,
      });
      setEraseResult(res);
      setEraseIdInput("");
    } catch (err) {
      handleApiError(err, "Permanent deletion failed.");
    } finally {
      setBusyAction(null);
    }
  }

  async function handleCreateIssue() {
    if (!newTitle.trim() || !newOwner.trim()) return;
    setBusyAction("issue");
    setErrorMsg(null);
    try {
      await createPilotIssue({
        issue_key: newKey.trim() || `PLT-${issues.length + 101}`,
        title: newTitle.trim(),
        severity: "medium",
        category: "ops",
        owner_name: newOwner.trim(),
      });
      setNewTitle("");
      await refreshAll();
    } catch (err) {
      handleApiError(err, "Failed to log pilot issue.");
    } finally {
      setBusyAction(null);
    }
  }

  if (!isOps) {
    return (
      <div className="flex flex-1 items-center justify-center p-8">
        <div className="max-w-md rounded-xl border p-6 text-center text-sm text-muted-foreground">
          Pilot controls, backup drills, and kill-switch operations require{" "}
          <span className="font-semibold text-foreground">approver</span> or{" "}
          <span className="font-semibold text-foreground">admin</span> membership.
        </div>
      </div>
    );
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
          <Skeleton className="h-28 w-full rounded-xl" />
          <Skeleton className="h-56 w-full rounded-xl" />
        </section>
      </div>
    );
  }

  return (
    <div className="grid w-full flex-1 grid-cols-1 lg:grid-cols-12">
      {/* Left column: Kill switch, rollout stage, data governance & backup drill */}
      <section className="flex flex-col gap-5 border-b p-5 lg:col-span-4 lg:border-r lg:border-b-0 lg:p-8">
        <div className="flex items-center justify-between gap-2">
          <div>
            <h2 className="text-sm font-semibold text-foreground">
              Pilot Controls &amp; Rollout Gate
            </h2>
            <p className="text-xs text-muted-foreground">
              Kill switch, backup drills, erasure &amp; quote evidence audit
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
            <AlertTitle>Pilot Control Error</AlertTitle>
            <AlertDescription>{errorMsg}</AlertDescription>
          </Alert>
        )}

        {/* Instant Kill Switch Card */}
        {controls && (
          <div className="space-y-4 rounded-xl border p-4">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-1.5 text-xs font-semibold">
                <ShieldAlert className="h-3.5 w-3.5" />
                Outbound Send Kill Switch
              </div>
              <Badge
                variant={controls.kill_switch_active ? "secondary" : "destructive"}
                className="text-[10px]"
              >
                {controls.kill_switch_active ? "HALTED (SAFE)" : "LIVE PERMITTED"}
              </Badge>
            </div>

            <div className="grid grid-cols-2 gap-2 text-xs">
              <div className="rounded-lg border bg-muted/20 p-2.5">
                <div className="text-[10px] text-muted-foreground">Stage</div>
                <div className="font-mono font-semibold">{controls.rollout_stage}</div>
              </div>
              <div className="rounded-lg border bg-muted/20 p-2.5">
                <div className="text-[10px] text-muted-foreground">External Sends</div>
                <div className="font-semibold">
                  {controls.external_sends_permitted ? "Permitted" : "Manual Queue Only"}
                </div>
              </div>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="kill-reason" className="text-xs">
                Safety Halt / Revert Reason
              </Label>
              <Input
                id="kill-reason"
                value={killReason}
                onChange={(e) => setKillReason(e.target.value)}
                className="h-9 rounded-lg text-xs"
              />
            </div>

            <Button
              type="button"
              variant="destructive"
              disabled={!isAdmin || busyAction === "kill"}
              onClick={() => void handleKillSwitch()}
              className="h-10 w-full gap-2 rounded-lg text-xs font-medium"
            >
              <Lock className="h-3.5 w-3.5" />
              {isAdmin
                ? "Engage Instant Kill Switch & Revert Manual"
                : "Admin Role Required"}
            </Button>

            <div className="flex flex-wrap gap-1.5">
              {(
                [
                  "shadow",
                  "draft_only",
                  "limited_approved_sends",
                ] as RolloutStage[]
              ).map((st) => (
                <button
                  key={st}
                  type="button"
                  disabled={!isAdmin || busyAction !== null}
                  onClick={() => void handleStageChange(st)}
                  className={`rounded-lg border px-2.5 py-1 text-[11px] transition ${
                    controls.rollout_stage === st
                      ? "border-foreground bg-foreground text-background"
                      : "text-muted-foreground hover:text-foreground"
                  }`}
                >
                  {st}
                </button>
              ))}
            </div>
          </div>
        )}

        {/* Retention & Approved Data Flows */}
        {controls && (
          <div className="space-y-3 rounded-xl border p-4">
            <div className="text-xs font-semibold text-foreground">
              Retention Windows &amp; Provider Data Flows
            </div>
            <div className="grid grid-cols-3 gap-2 text-[11px]">
              <div className="rounded border p-2">
                <div className="text-muted-foreground">Messages</div>
                <div className="font-semibold">
                  {controls.retention_policy.messages_days}d
                </div>
              </div>
              <div className="rounded border p-2">
                <div className="text-muted-foreground">Audio</div>
                <div className="font-semibold">
                  {controls.retention_policy.audio_days}d
                </div>
              </div>
              <div className="rounded border p-2">
                <div className="text-muted-foreground">Backups</div>
                <div className="font-semibold">
                  {controls.retention_policy.backups_days}d
                </div>
              </div>
            </div>
            <div className="space-y-1.5 text-[11px]">
              {controls.approved_providers.map((p) => (
                <div key={p.provider} className="rounded-lg border bg-muted/20 p-2">
                  <div className="font-medium text-foreground">{p.provider}</div>
                  <div className="text-muted-foreground">
                    {p.purpose} · {p.retention_term}
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Verifiable Deletion */}
        <div className="space-y-3 rounded-xl border p-4">
          <div className="flex items-center gap-1.5 text-xs font-semibold">
            <Trash2 className="h-3.5 w-3.5" />
            Verifiable Deletion (DB + S3 + Vectors + Cache)
          </div>
          <div className="flex gap-1.5">
            {(["document", "customer"] as const).map((t) => (
              <button
                key={t}
                type="button"
                onClick={() => setEraseType(t)}
                className={`rounded-lg border px-2.5 py-1 text-[11px] transition ${
                  eraseType === t
                    ? "border-foreground bg-foreground text-background"
                    : "text-muted-foreground hover:text-foreground"
                }`}
              >
                {t}
              </button>
            ))}
          </div>
          <div className="flex gap-2">
            <Input
              value={eraseIdInput}
              onChange={(e) => setEraseIdInput(e.target.value)}
              placeholder={`Enter ${eraseType} UUID...`}
              className="h-9 rounded-lg font-mono text-xs"
            />
            <Button
              type="button"
              variant="destructive"
              size="sm"
              disabled={!isAdmin || !eraseIdInput.trim() || busyAction === "erase"}
              onClick={() => void handleEraseTarget()}
              className="h-9 rounded-lg px-3 text-xs"
            >
              Erase
            </Button>
          </div>
          {eraseResult && (
            <div className="rounded-lg border bg-muted/20 p-2.5 text-[11px]">
              {eraseResult.detail} ({eraseResult.verified_absent ? "Verified absent" : "Pending"})
            </div>
          )}
        </div>
      </section>

      {/* Right column: Readiness alerts, backup restore, quote tracer, DLQ recovery & issues */}
      <section className="flex flex-col gap-6 p-5 lg:col-span-8 lg:p-8">
        {/* Readiness & Operational Alerts */}
        {readiness && (
          <div className="space-y-3">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-1.5 text-xs font-semibold">
                <ShieldCheck className="h-3.5 w-3.5" />
                Operational Readiness Alerts
              </div>
              <Button
                type="button"
                variant="outline"
                size="sm"
                disabled={!isAdmin || busyAction === "backup"}
                onClick={() => void handleBackupDrill()}
                className="h-8 gap-1.5 text-xs"
              >
                <ArchiveRestore className="h-3.5 w-3.5" />
                {busyAction === "backup"
                  ? "Restoring Snapshot..."
                  : "Rehearse Backup Restore"}
              </Button>
            </div>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              {readiness.alerts.map((al) => (
                <div key={al.key} className="rounded-xl border p-3.5">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold">{al.label}</span>
                    <Badge
                      variant={
                        al.status === "ok"
                          ? "secondary"
                          : al.status === "warning"
                            ? "outline"
                            : "destructive"
                      }
                      className="text-[10px]"
                    >
                      {al.status}
                    </Badge>
                  </div>
                  <div className="mt-1 font-mono text-xs text-foreground">
                    {al.observed_value}
                  </div>
                  <div className="mt-1 text-[11px] text-muted-foreground">
                    {al.detail}
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Backup & Restore Rehearsals */}
        {drills.length > 0 && (
          <div className="space-y-2">
            <h3 className="text-xs font-semibold text-foreground">
              Backup Restoration History ({drills.length})
            </h3>
            <div className="overflow-x-auto rounded-xl border">
              <Table className="text-xs">
                <TableHeader>
                  <TableRow>
                    <TableHead>Drill ID</TableHead>
                    <TableHead>Target</TableHead>
                    <TableHead>Verified Rows (T/M/Q/A)</TableHead>
                    <TableHead>SHA-256</TableHead>
                    <TableHead>Result</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {drills.map((d) => (
                    <TableRow key={d.id}>
                      <TableCell className="font-mono">{d.drill_id}</TableCell>
                      <TableCell>{d.target_environment}</TableCell>
                      <TableCell className="font-mono">
                        {d.tickets_verified} / {d.messages_verified} /{" "}
                        {d.quotes_verified} / {d.audit_events_verified}
                      </TableCell>
                      <TableCell className="font-mono text-[11px]">
                        {d.checksum_sha256.slice(0, 12)}…
                      </TableCell>
                      <TableCell>
                        <Badge variant={d.passed ? "secondary" : "destructive"} className="text-[10px]">
                          {d.passed ? "VERIFIED" : "FAILED"}
                        </Badge>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </div>
          </div>
        )}

        {/* Quote Line & Citation Tracer */}
        <div className="space-y-3 rounded-xl border p-4">
          <div className="flex items-center gap-1.5 text-xs font-semibold">
            <FileSearch className="h-3.5 w-3.5" />
            Explain Quote Lines &amp; Evidence Citations
          </div>
          <div className="flex gap-2">
            <Input
              value={quoteIdInput}
              onChange={(e) => setQuoteIdInput(e.target.value)}
              placeholder="Paste Quote UUID to inspect lines, rates, stock & buyer evidence..."
              className="h-9 rounded-lg font-mono text-xs"
            />
            <Button
              type="button"
              size="sm"
              disabled={!quoteIdInput.trim() || busyAction === "trace"}
              onClick={() => void handleTraceQuote()}
              className="h-9 rounded-lg px-4 text-xs"
            >
              Trace Quote
            </Button>
          </div>
          {trace && (
            <div className="space-y-3 pt-1 text-xs">
              <div className="flex flex-wrap items-center gap-2">
                <Badge variant="outline">
                  rev v{trace.quote_revision} · {trace.status}
                </Badge>
                <span className="font-mono font-semibold">
                  {trace.currency} {trace.goods_subtotal}
                </span>
                {trace.pdf_object_key && (
                  <span className="truncate font-mono text-[11px] text-muted-foreground">
                    {trace.pdf_object_key}
                  </span>
                )}
              </div>
              <div className="overflow-x-auto rounded-lg border">
                <Table className="text-[11px]">
                  <TableHeader>
                    <TableRow>
                      <TableHead>SKU / Size</TableHead>
                      <TableHead>Qty</TableHead>
                      <TableHead>Stock</TableHead>
                      <TableHead>Rate (Ver)</TableHead>
                      <TableHead>Total</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {trace.lines.map((ln, idx) => (
                      <TableRow key={`${ln.sku}-${ln.size}-${idx}`}>
                        <TableCell className="font-mono">
                          {ln.sku} · {ln.size}
                        </TableCell>
                        <TableCell>{ln.quantity}</TableCell>
                        <TableCell>{ln.available_units}</TableCell>
                        <TableCell className="font-mono">
                          {ln.unit_rate} ({ln.rate_version})
                        </TableCell>
                        <TableCell className="font-mono font-semibold">
                          {ln.currency} {ln.line_total}
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </div>
              {trace.field_evidence.length > 0 && (
                <div className="space-y-1 text-[11px]">
                  <div className="font-semibold text-muted-foreground">
                    Extracted Buyer Evidence Spans:
                  </div>
                  {trace.field_evidence.slice(0, 6).map((fe, idx) => (
                    <div key={`${fe.field_name}-${idx}`} className="rounded border bg-muted/20 px-2.5 py-1">
                      <span className="font-mono font-medium">{fe.field_name}</span>:{" "}
                      <span>{JSON.stringify(fe.value)}</span>
                      {fe.evidence_span ? (
                        <span className="text-muted-foreground"> — “{fe.evidence_span}”</span>
                      ) : null}
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>

        {/* Quarantined DLQ Jobs Quick Recovery */}
        <div className="space-y-2">
          <div className="flex items-center gap-1.5 text-xs font-semibold text-foreground">
            <Wrench className="h-3.5 w-3.5" />
            Quarantined DLQ Jobs Awaiting Recovery ({dlqJobs.length})
          </div>
          <div className="overflow-x-auto rounded-xl border">
            <Table className="text-xs">
              <TableHeader>
                <TableRow>
                  <TableHead>Job ID</TableHead>
                  <TableHead>Task</TableHead>
                  <TableHead>Failure Reason</TableHead>
                  <TableHead className="text-right">Action</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {dlqJobs.length === 0 ? (
                  <TableRow>
                    <TableCell colSpan={4} className="py-5 text-center text-muted-foreground">
                      No quarantined DLQ jobs pending recovery.
                    </TableCell>
                  </TableRow>
                ) : (
                  dlqJobs.map((j) => (
                    <TableRow key={j.id}>
                      <TableCell className="font-mono">{j.job_id}</TableCell>
                      <TableCell className="font-mono text-[11px]">{j.task_name}</TableCell>
                      <TableCell className="max-w-xs text-[11px] text-muted-foreground">
                        {j.failure_reason ?? "Quarantined"}
                      </TableCell>
                      <TableCell className="text-right">
                        <Button
                          type="button"
                          size="sm"
                          variant="outline"
                          disabled={busyAction === `rec:${j.job_id}`}
                          onClick={() => void handleRecoverJob(j.job_id)}
                          className="h-7 text-[11px]"
                        >
                          Recover Job
                        </Button>
                      </TableCell>
                    </TableRow>
                  ))
                )}
              </TableBody>
            </Table>
          </div>
        </div>

        {/* Unresolved Pilot Issues Register (Named Owners) */}
        <div className="space-y-3 rounded-xl border p-4">
          <div className="flex items-center justify-between gap-2">
            <span className="text-xs font-semibold text-foreground">
              Unresolved Pilot Issues &amp; Named Owners ({issues.length})
            </span>
          </div>
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-4">
            <Input
              value={newKey}
              onChange={(e) => setNewKey(e.target.value)}
              placeholder="PLT-201"
              className="h-9 rounded-lg font-mono text-xs"
            />
            <Input
              value={newTitle}
              onChange={(e) => setNewTitle(e.target.value)}
              placeholder="Issue description..."
              className="h-9 rounded-lg text-xs sm:col-span-2"
            />
            <div className="flex gap-2">
              <Input
                value={newOwner}
                onChange={(e) => setNewOwner(e.target.value)}
                placeholder="Named owner"
                className="h-9 rounded-lg text-xs"
              />
              <Button
                type="button"
                size="sm"
                disabled={!newTitle.trim() || !newOwner.trim() || busyAction === "issue"}
                onClick={() => void handleCreateIssue()}
                className="h-9 gap-1 rounded-lg px-3 text-xs"
              >
                <Plus className="h-3.5 w-3.5" />
                Log
              </Button>
            </div>
          </div>

          <div className="overflow-x-auto rounded-lg border">
            <Table className="text-xs">
              <TableHeader>
                <TableRow>
                  <TableHead>Key</TableHead>
                  <TableHead>Issue</TableHead>
                  <TableHead>Named Owner</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead className="text-right">Action</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {issues.map((iss) => (
                  <TableRow key={iss.id}>
                    <TableCell className="font-mono font-semibold">{iss.issue_key}</TableCell>
                    <TableCell>{iss.title}</TableCell>
                    <TableCell>{iss.owner_name}</TableCell>
                    <TableCell>
                      <Badge
                        variant={iss.status === "resolved" ? "secondary" : "destructive"}
                        className="text-[10px]"
                      >
                        {iss.status}
                      </Badge>
                    </TableCell>
                    <TableCell className="text-right">
                      {iss.status !== "resolved" && (
                        <Button
                          type="button"
                          size="sm"
                          variant="outline"
                          onClick={() =>
                            void updatePilotIssue(iss.issue_key, {
                              status: "resolved",
                              resolution_note: "Verified resolved in Pilot & Ops",
                            }).then(() => refreshAll())
                          }
                          className="h-7 text-[11px]"
                        >
                          Resolve
                        </Button>
                      )}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>
        </div>
      </section>
    </div>
  );
}
