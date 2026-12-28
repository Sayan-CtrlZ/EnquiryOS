import { useCallback, useEffect, useRef, useState } from "react";
import {
  AlertCircle,
  Columns3,
  RefreshCw,
  Table2,
} from "lucide-react";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { ApiRequestError, fetchOverviewDashboard, patchTicket } from "../services/api";
import { PipelineSkeleton } from "./WorkspaceSkeletons";
import {
  fingerprintData,
  getCachedEntry,
  getFetchPlan,
  getScope,
  getTabState,
  setCachedEntry,
  setTabState,
} from "../services/workspaceCache";
import type {
  AuthSessionResponse,
  OverviewDashboardResponse,
  TicketStage,
} from "../types/enquiry";

interface PipelineWorkspaceProps {
  databaseReady: boolean;
  session: AuthSessionResponse;
  onAuthInvalid: () => void;
  onOpenTicket: (ticketId: string) => void;
}

const STAGES: Array<{ key: TicketStage; label: string }> = [
  { key: "new", label: "New" },
  { key: "clarifying", label: "Clarifying" },
  { key: "ready", label: "Ready" },
  { key: "in_review", label: "In Review" },
  { key: "approved", label: "Approved" },
  { key: "sent", label: "Sent" },
  { key: "closed", label: "Closed" },
];

export function PipelineWorkspace({
  databaseReady,
  session,
  onAuthInvalid,
  onOpenTicket,
}: PipelineWorkspaceProps) {
  const scope = getScope(session);
  const [viewMode, setViewModeState] = useState<"table" | "board">(() =>
    getTabState(scope, "pipeline:viewMode", "table", { cookieKey: "pipelineViewMode" }),
  );
  const [search, setSearchState] = useState<string>(() =>
    getTabState(scope, "pipeline:search", ""),
  );
  const [stageFilter, setStageFilterState] = useState<string>(() =>
    getTabState(scope, "pipeline:stageFilter", "all", {
      cookieKey: "pipelineStageFilter",
    }),
  );

  function setViewMode(mode: "table" | "board") {
    setViewModeState(mode);
    setTabState(scope, "pipeline:viewMode", mode, { cookieKey: "pipelineViewMode" });
  }
  function setSearch(val: string) {
    setSearchState(val);
    setTabState(scope, "pipeline:search", val);
  }
  function setStageFilter(val: string) {
    setStageFilterState(val);
    setTabState(scope, "pipeline:stageFilter", val, {
      cookieKey: "pipelineStageFilter",
    });
  }

  const cacheKey = `pipeline:${search.trim()}`;
  const [data, setData] = useState<OverviewDashboardResponse | null>(
    () =>
      getCachedEntry<OverviewDashboardResponse>(scope, cacheKey, {
        allowBrowser: "session",
      })?.data ?? null,
  );
  const [isLoading, setIsLoading] = useState<boolean>(
    () =>
      databaseReady &&
      !getCachedEntry<OverviewDashboardResponse>(scope, cacheKey, {
        allowBrowser: "session",
      }),
  );
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const requestSeqRef = useRef<number>(0);

  const loadPipeline = useCallback(
    async (force = false) => {
      if (!databaseReady) return;
      const seq = ++requestSeqRef.current;
      const plan = getFetchPlan<OverviewDashboardResponse>(scope, cacheKey, force, {
        allowBrowser: "session",
      });

      if (plan.cached) {
        const cachedData = plan.cached.data;
        setData((prev) =>
          prev && fingerprintData(prev) === plan.cached?.fingerprint ? prev : cachedData,
        );
      }

      if (plan.skipNetwork) {
        setIsLoading(false);
        setErrorMsg(null);
        return;
      }

      if (!plan.silentBackground) {
        setIsLoading(true);
      }
      setErrorMsg(null);
      try {
        const res = await fetchOverviewDashboard({ search });
        if (seq !== requestSeqRef.current) return;
        const newFp = setCachedEntry(scope, cacheKey, res, {
          persistBrowser: "session",
        });
        if (!plan.cached || newFp !== plan.cached.fingerprint || force) {
          setData(res);
        }
      } catch (err) {
        if (seq !== requestSeqRef.current) return;
        if (err instanceof ApiRequestError && err.status === 401) {
          onAuthInvalid();
          return;
        }
        if (!plan.cached) {
          setErrorMsg(
            err instanceof Error ? err.message : "Failed to load enquiry pipeline.",
          );
        }
      } finally {
        if (seq === requestSeqRef.current) {
          setIsLoading(false);
        }
      }
    },
    [cacheKey, databaseReady, onAuthInvalid, scope, search],
  );

  useEffect(() => {
    void loadPipeline();
  }, [loadPipeline]);

  async function handleStageMove(
    ticketId: string,
    revision: number,
    nextStage: TicketStage,
  ) {
    setErrorMsg(null);
    setNotice(null);
    try {
      await patchTicket(ticketId, {
        expected_revision: revision,
        stage: nextStage,
        ...(nextStage === "closed"
          ? { closed_outcome: "lost", closed_reason: "Closed from Pipeline view" }
          : {}),
      });
      setNotice(`Ticket ${ticketId.slice(0, 8)} transitioned to '${nextStage}'.`);
      await loadPipeline(true);
    } catch (err) {
      if (err instanceof ApiRequestError && err.status === 401) {
        onAuthInvalid();
        return;
      }
      setErrorMsg(err instanceof Error ? err.message : "Stage transition rejected.");
    }
  }

  const visibleItems = (data?.items ?? []).filter(
    (item) => stageFilter === "all" || item.stage === stageFilter,
  );

  if (!databaseReady) {
    return (
      <div className="flex flex-1 items-center justify-center p-6 text-sm text-muted-foreground">
        Migrate PostgreSQL to inspect the Enquiry Pipeline.
      </div>
    );
  }

  return (
    <div className="flex w-full flex-1 flex-col gap-5 p-4 sm:p-6 lg:p-8">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-base font-semibold text-foreground">Enquiry Pipeline</h1>
          <p className="text-xs text-muted-foreground">
            Track owner, age, deadline, next action, and lifecycle rules across stages.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="flex rounded-lg border bg-muted/40 p-0.5">
            <Button
              type="button"
              size="xs"
              variant={viewMode === "table" ? "default" : "ghost"}
              onClick={() => setViewMode("table")}
            >
              <Table2 className="h-3.5 w-3.5" />
              <span>Table</span>
            </Button>
            <Button
              type="button"
              size="xs"
              variant={viewMode === "board" ? "default" : "ghost"}
              onClick={() => setViewMode("board")}
            >
              <Columns3 className="h-3.5 w-3.5" />
              <span>Stages</span>
            </Button>
          </div>

          <Button
            type="button"
            variant="outline"
            size="sm"
            disabled={isLoading}
            onClick={() => void loadPipeline(true)}
          >
            <RefreshCw className={`h-3.5 w-3.5 ${isLoading ? "animate-spin" : ""}`} />
            <span>Refresh</span>
          </Button>
        </div>
      </div>

      <div className="flex flex-wrap gap-3">
        <Input
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search buyer, SKU, destination, or next action..."
          className="w-full text-xs sm:max-w-sm"
        />
        <Select value={stageFilter} onValueChange={setStageFilter}>
          <SelectTrigger className="w-full text-xs sm:w-44">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all" className="text-xs">All Stages</SelectItem>
            {STAGES.map((st) => (
              <SelectItem key={st.key} value={st.key} className="text-xs">
                {st.label}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>

      {errorMsg ? (
        <Alert variant="destructive">
          <AlertCircle className="h-4 w-4" />
          <AlertTitle className="text-xs font-semibold">Transition / Pipeline Notice</AlertTitle>
          <AlertDescription className="text-xs">{errorMsg}</AlertDescription>
        </Alert>
      ) : null}

      {notice ? (
        <Alert>
          <AlertDescription className="text-xs">{notice}</AlertDescription>
        </Alert>
      ) : null}

      <div
        className={`h-1 w-full rounded-full transition-opacity duration-150 ${
          isLoading && data !== null ? "skeleton-shimmer opacity-100" : "opacity-0"
        }`}
        aria-hidden="true"
      />

      {isLoading && !data ? (
        <PipelineSkeleton viewMode={viewMode} />
      ) : visibleItems.length === 0 ? (
        <div className="rounded-xl border border-dashed p-8 text-center text-xs text-muted-foreground">
          No enquiries found matching current pipeline filters.
        </div>
      ) : viewMode === "table" ? (
        <div className="overflow-x-auto rounded-xl border">
          <Table className="text-xs">
            <TableHeader className="bg-muted/40">
              <TableRow>
                <TableHead className="px-3">Enquiry</TableHead>
                <TableHead className="px-3">Stage</TableHead>
                <TableHead className="px-3">Owner</TableHead>
                <TableHead className="px-3">Age</TableHead>
                <TableHead className="px-3">Deadline</TableHead>
                <TableHead className="px-3">Next Action / Reason</TableHead>
                <TableHead className="px-3">Move Stage</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {visibleItems.map((item) => (
                <TableRow key={item.id}>
                  <TableCell className="px-3">
                    <button
                      type="button"
                      onClick={() => onOpenTicket(item.id)}
                      className="text-left font-medium text-foreground underline-offset-2 hover:underline"
                    >
                      {item.product || "Unclassified"}
                      {item.requested_total_units ? ` (${item.requested_total_units} pcs)` : ""}
                    </button>
                    <p className="font-mono-tabular text-[11px] text-muted-foreground">
                      {item.customer_name || "Buyer"} · {item.channel || "web_chat"}
                    </p>
                  </TableCell>
                  <TableCell className="px-3">
                    <div className="flex flex-wrap items-center gap-1">
                      <Badge variant="outline" className="text-[11px]">
                        {item.stage}
                      </Badge>
                      {item.is_overdue ? (
                        <Badge variant="destructive" className="text-[10px]">
                          Overdue
                        </Badge>
                      ) : null}
                    </div>
                  </TableCell>
                  <TableCell className="px-3 text-muted-foreground">
                    {item.owner_name || "Unassigned"}
                  </TableCell>
                  <TableCell className="font-mono-tabular px-3 text-muted-foreground">
                    {item.age_hours}h
                  </TableCell>
                  <TableCell className="font-mono-tabular px-3 text-muted-foreground">
                    {item.due_date || "—"}
                  </TableCell>
                  <TableCell className="max-w-xs px-3">
                    <p className="truncate text-foreground">{item.next_action}</p>
                    {item.overdue_reason ? (
                      <p className="truncate text-[11px] text-rose-600 dark:text-rose-400">
                        {item.overdue_reason}
                      </p>
                    ) : null}
                  </TableCell>
                  <TableCell className="px-3">
                    <Select
                      value={item.stage}
                      onValueChange={(val) =>
                        void handleStageMove(item.id, item.revision, val as TicketStage)
                      }
                    >
                      <SelectTrigger size="sm" className="w-32 text-[11px]">
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        {STAGES.map((st) => (
                          <SelectItem key={st.key} value={st.key} className="text-xs">
                            {st.label}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-3 md:grid-cols-3 xl:grid-cols-7">
          {STAGES.map((st) => {
            const colItems = visibleItems.filter((i) => i.stage === st.key);
            return (
              <div key={st.key} className="space-y-2 rounded-xl border bg-muted/20 p-3">
                <div className="flex items-center justify-between text-xs font-semibold text-foreground">
                  <span>{st.label}</span>
                  <Badge variant="outline" className="font-mono-tabular text-[11px]">
                    {colItems.length}
                  </Badge>
                </div>
                <div className="space-y-2">
                  {colItems.length === 0 ? (
                    <p className="rounded border border-dashed p-3 text-center text-[11px] text-muted-foreground">
                      Empty
                    </p>
                  ) : (
                    colItems.map((c) => (
                      <button
                        key={c.id}
                        type="button"
                        onClick={() => onOpenTicket(c.id)}
                        className="w-full rounded-lg border bg-background p-2.5 text-left text-xs transition hover:bg-muted/40"
                      >
                        <p className="font-medium text-foreground">
                          {c.product || "Unclassified"}
                        </p>
                        <p className="mt-0.5 truncate text-[11px] text-muted-foreground">
                          {c.owner_name || "Unassigned"} · {c.age_hours}h
                        </p>
                        {c.is_overdue ? (
                          <Badge variant="destructive" className="mt-1 text-[10px]">
                            Overdue
                          </Badge>
                        ) : null}
                      </button>
                    ))
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
