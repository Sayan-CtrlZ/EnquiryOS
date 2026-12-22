import { useCallback, useEffect, useState } from "react";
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
  onAuthInvalid,
  onOpenTicket,
}: PipelineWorkspaceProps) {
  const [viewMode, setViewMode] = useState<"table" | "board">("table");
  const [search, setSearch] = useState<string>("");
  const [stageFilter, setStageFilter] = useState<string>("all");
  const [data, setData] = useState<OverviewDashboardResponse | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const loadPipeline = useCallback(async () => {
    if (!databaseReady) return;
    setIsLoading(true);
    setErrorMsg(null);
    try {
      const res = await fetchOverviewDashboard({ search });
      setData(res);
    } catch (err) {
      if (err instanceof ApiRequestError && err.status === 401) {
        onAuthInvalid();
        return;
      }
      setErrorMsg(err instanceof Error ? err.message : "Failed to load enquiry pipeline.");
    } finally {
      setIsLoading(false);
    }
  }, [databaseReady, onAuthInvalid, search]);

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
      await loadPipeline();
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
            onClick={() => void loadPipeline()}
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
          className="max-w-sm text-xs"
        />
        <Select value={stageFilter} onValueChange={setStageFilter}>
          <SelectTrigger className="w-44 text-xs">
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

      {visibleItems.length === 0 ? (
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
