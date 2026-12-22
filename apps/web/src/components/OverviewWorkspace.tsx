import { useCallback, useEffect, useRef, useState } from "react";
import {
  AlertCircle,
  BellRing,
  CheckCircle2,
  Clock,
  Inbox,
  RefreshCw,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { ApiRequestError, fetchOverviewDashboard } from "../services/api";
import type {
  AuthSessionResponse,
  OverviewDashboardResponse,
  QueueBucket,
} from "../types/enquiry";

interface OverviewWorkspaceProps {
  databaseReady: boolean;
  session: AuthSessionResponse;
  onAuthInvalid: () => void;
  onOpenTicket: (ticketId: string) => void;
}

const BUCKET_META: Array<{
  key: QueueBucket;
  label: string;
  hint: string;
  icon: typeof Sparkles;
}> = [
  { key: "new", label: "New", hint: "Unreviewed intake", icon: Sparkles },
  { key: "waiting", label: "Waiting", hint: "Buyer / rep reply", icon: Clock },
  { key: "overdue", label: "Overdue", hint: "Past deadline or stale", icon: AlertCircle },
  {
    key: "awaiting_approval",
    label: "Awaiting Approval",
    hint: "Quote review / send",
    icon: ShieldCheck,
  },
  { key: "closed", label: "Closed", hint: "Won / lost / merged", icon: CheckCircle2 },
];

export function OverviewWorkspace({
  databaseReady,
  session,
  onAuthInvalid,
  onOpenTicket,
}: OverviewWorkspaceProps) {
  const [bucket, setBucket] = useState<string>("all");
  const [ownerFilter, setOwnerFilter] = useState<string>("all");
  const [channelFilter, setChannelFilter] = useState<string>("all");
  const [dateFrom, setDateFrom] = useState<string>("");
  const [dateTo, setDateTo] = useState<string>("");
  const [search, setSearch] = useState<string>("");

  const [data, setData] = useState<OverviewDashboardResponse | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [focusedIdx, setFocusedIdx] = useState<number>(0);

  const rowRefs = useRef<Array<HTMLButtonElement | null>>([]);

  const loadOverview = useCallback(async () => {
    if (!databaseReady) return;
    setIsLoading(true);
    setErrorMsg(null);
    try {
      const res = await fetchOverviewDashboard({
        bucket,
        owner_id: ownerFilter,
        channel: channelFilter,
        search,
        date_from: dateFrom || undefined,
        date_to: dateTo || undefined,
      });
      setData(res);
      setFocusedIdx(0);
    } catch (err) {
      if (err instanceof ApiRequestError && err.status === 401) {
        onAuthInvalid();
        return;
      }
      setErrorMsg(err instanceof Error ? err.message : "Failed to load overview metrics.");
    } finally {
      setIsLoading(false);
    }
  }, [bucket, channelFilter, databaseReady, dateFrom, dateTo, onAuthInvalid, ownerFilter, search]);

  useEffect(() => {
    void loadOverview();
  }, [loadOverview]);

  function resetFilters() {
    setBucket("all");
    setOwnerFilter("all");
    setChannelFilter("all");
    setDateFrom("");
    setDateTo("");
    setSearch("");
  }

  function handleQueueKeyDown(e: React.KeyboardEvent, idx: number, ticketId: string) {
    if (!data || data.items.length === 0) return;
    if (e.key === "ArrowDown") {
      e.preventDefault();
      const next = Math.min(data.items.length - 1, idx + 1);
      setFocusedIdx(next);
      rowRefs.current[next]?.focus();
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      const prev = Math.max(0, idx - 1);
      setFocusedIdx(prev);
      rowRefs.current[prev]?.focus();
    } else if (e.key === "Enter") {
      e.preventDefault();
      onOpenTicket(ticketId);
    }
  }

  if (!databaseReady) {
    return (
      <div className="flex flex-1 items-center justify-center p-6">
        <div className="max-w-lg rounded-xl border p-6 text-center text-sm text-muted-foreground">
          Configure PostgreSQL and run <span className="font-mono-tabular">alembic upgrade head</span> to enable Overview metrics.
        </div>
      </div>
    );
  }

  return (
    <div className="flex w-full flex-1 flex-col gap-6 p-4 sm:p-6 lg:p-8">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-base font-semibold text-foreground">Daily Operations Overview</h1>
          <p className="text-xs text-muted-foreground">
            {session.organisation.name} · Which buyers are waiting, who owns each enquiry, and what moves next.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button
            type="button"
            variant="outline"
            size="sm"
            disabled={isLoading}
            onClick={() => void loadOverview()}
          >
            <RefreshCw className={`h-3.5 w-3.5 ${isLoading ? "animate-spin" : ""}`} />
            <span>Refresh</span>
          </Button>
        </div>
      </div>

      {/* Clickable Metric Cards */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
        <button
          type="button"
          onClick={() => setBucket("all")}
          className={`flex flex-col justify-between rounded-xl border p-4 text-left transition ${
            bucket === "all" ? "border-foreground bg-muted/50" : "hover:bg-muted/30"
          }`}
        >
          <div className="flex items-center justify-between text-xs text-muted-foreground">
            <span className="font-medium">All Open/Total</span>
            <Inbox className="h-3.5 w-3.5" />
          </div>
          <div className="mt-2 font-mono-tabular text-2xl font-semibold text-foreground">
            {data ? data.counts.total : "—"}
          </div>
          <span className="mt-1 text-[11px] text-muted-foreground">
            {bucket === "all" ? "Showing all matches" : "Click to clear bucket"}
          </span>
        </button>

        {BUCKET_META.map((card) => {
          const Icon = card.icon;
          const active = bucket === card.key;
          const val = data ? data.counts[card.key] : 0;
          return (
            <button
              key={card.key}
              type="button"
              onClick={() => setBucket(active ? "all" : card.key)}
              aria-pressed={active}
              className={`flex flex-col justify-between rounded-xl border p-4 text-left transition ${
                active ? "border-foreground bg-muted/60" : "hover:bg-muted/30"
              }`}
            >
              <div className="flex items-center justify-between text-xs text-muted-foreground">
                <span className="font-medium">{card.label}</span>
                <Icon className="h-3.5 w-3.5" />
              </div>
              <div className="mt-2 font-mono-tabular text-2xl font-semibold text-foreground">
                {data ? val : "—"}
              </div>
              <span className="mt-1 text-[11px] text-muted-foreground">
                {active ? "Active filter" : card.hint}
              </span>
            </button>
          );
        })}
      </div>

      {/* Filters */}
      <div className="grid grid-cols-1 gap-3 rounded-xl border bg-muted/20 p-4 sm:grid-cols-2 lg:grid-cols-5">
        <div className="space-y-1.5">
          <Label htmlFor="ov-search" className="text-xs text-muted-foreground">
            Search Buyer / SKU / Thread
          </Label>
          <Input
            id="ov-search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Filter enquiries..."
            className="text-xs"
          />
        </div>

        <div className="space-y-1.5">
          <Label className="text-xs text-muted-foreground">Assignee</Label>
          <Select value={ownerFilter} onValueChange={setOwnerFilter}>
            <SelectTrigger aria-label="Filter by assignee" className="w-full text-xs">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all" className="text-xs">All Assignees</SelectItem>
              {(data?.assignees ?? []).map((a) => (
                <SelectItem key={a.id} value={a.id} className="text-xs">
                  {a.full_name} ({a.role})
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>

        <div className="space-y-1.5">
          <Label className="text-xs text-muted-foreground">Channel</Label>
          <Select value={channelFilter} onValueChange={setChannelFilter}>
            <SelectTrigger aria-label="Filter by channel" className="w-full text-xs">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all" className="text-xs">All Channels</SelectItem>
              {Array.from(
                new Set(["web_chat", "email", "voice", "whatsapp", ...(data?.channels ?? [])]),
              ).map((ch) => (
                <SelectItem key={ch} value={ch} className="text-xs">
                  {ch}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>

        <div className="space-y-1.5">
          <Label htmlFor="ov-from" className="text-xs text-muted-foreground">
            From Date
          </Label>
          <Input
            id="ov-from"
            type="date"
            value={dateFrom}
            onChange={(e) => setDateFrom(e.target.value)}
            className="font-mono-tabular text-xs"
          />
        </div>

        <div className="space-y-1.5">
          <Label htmlFor="ov-to" className="text-xs text-muted-foreground">
            To Date
          </Label>
          <div className="flex gap-2">
            <Input
              id="ov-to"
              type="date"
              value={dateTo}
              onChange={(e) => setDateTo(e.target.value)}
              className="font-mono-tabular text-xs"
            />
            <Button type="button" variant="outline" size="sm" onClick={resetFilters}>
              Clear
            </Button>
          </div>
        </div>
      </div>

      {errorMsg ? (
        <Alert variant="destructive">
          <AlertCircle className="h-4 w-4" />
          <AlertTitle className="text-xs font-semibold">Failed to load overview</AlertTitle>
          <AlertDescription className="mt-1 flex flex-wrap items-center justify-between gap-2 text-xs">
            <span>{errorMsg}</span>
            <Button type="button" size="xs" variant="outline" onClick={() => void loadOverview()}>
              Retry
            </Button>
          </AlertDescription>
        </Alert>
      ) : null}

      {/* Queue List */}
      <div className="space-y-2">
        <div className="flex items-center justify-between text-xs text-muted-foreground">
          <span>
            Queue Results ({data?.items.length ?? 0}) · Use ↑ / ↓ and Enter to open a ticket
          </span>
          {data ? (
            <span className="font-mono-tabular">
              As of {new Date(data.as_of).toLocaleTimeString()}
            </span>
          ) : null}
        </div>

        {isLoading && !data ? (
          <div className="rounded-xl border border-dashed p-8 text-center text-xs text-muted-foreground">
            Loading workspace overview...
          </div>
        ) : data && data.items.length === 0 ? (
          <div className="space-y-3 rounded-xl border border-dashed p-8 text-center">
            <p className="text-sm font-medium text-foreground">No matching enquiries</p>
            <p className="text-xs text-muted-foreground">
              No tickets match the selected bucket, assignee, channel, or date filters.
            </p>
            <Button type="button" size="sm" variant="outline" onClick={resetFilters}>
              Reset All Filters
            </Button>
          </div>
        ) : (
          <div className="space-y-2" role="listbox" aria-label="Overview enquiry queue">
            {(data?.items ?? []).map((item, idx) => (
              <button
                key={item.id}
                ref={(el) => {
                  rowRefs.current[idx] = el;
                }}
                type="button"
                role="option"
                aria-selected={focusedIdx === idx}
                onFocus={() => setFocusedIdx(idx)}
                onClick={() => onOpenTicket(item.id)}
                onKeyDown={(e) => handleQueueKeyDown(e, idx, item.id)}
                className="w-full rounded-xl border p-4 text-left transition hover:bg-muted/40 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-sm font-semibold text-foreground">
                      {item.product || "Unclassified Enquiry"}
                      {item.requested_total_units ? ` · ${item.requested_total_units} pcs` : ""}
                    </span>
                    <Badge variant="outline" className="text-[11px]">
                      {item.stage} · rev v{item.revision}
                    </Badge>
                    {item.is_overdue ? (
                      <Badge variant="destructive" className="gap-1 text-[11px]">
                        <AlertCircle className="h-3 w-3" />
                        <span>Overdue</span>
                      </Badge>
                    ) : null}
                    {item.active_reminder_count > 0 ? (
                      <Badge variant="secondary" className="gap-1 text-[11px]">
                        <BellRing className="h-3 w-3" />
                        <span>Reminder Active</span>
                      </Badge>
                    ) : null}
                  </div>
                  <div className="font-mono-tabular text-xs text-muted-foreground">
                    {item.active_quote_subtotal
                      ? `${item.active_quote_currency} ${item.active_quote_subtotal}`
                      : `Age: ${item.age_hours}h`}
                  </div>
                </div>

                <p className="mt-1.5 text-xs text-foreground">
                  Next: {item.next_action}
                  {item.overdue_reason ? ` (${item.overdue_reason})` : ""}
                </p>

                <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-[11px] text-muted-foreground">
                  <span className="font-mono-tabular">
                    Buyer: {item.customer_name || "Unknown"} · Owner: {item.owner_name || "Unassigned"} · Channel: {item.channel || "web_chat"}
                  </span>
                  <span className="font-mono-tabular">
                    {item.due_date ? `Due: ${item.due_date}` : "No due date"}
                  </span>
                </div>
              </button>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
