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
import {
  fingerprintData,
  getCachedEntry,
  getFetchPlan,
  getScope,
  getTabState,
  setCachedEntry,
  setTabState,
} from "../services/workspaceCache";
import { OverviewQueueSkeleton } from "./WorkspaceSkeletons";
import { Skeleton } from "@/components/ui/skeleton";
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
  const scope = getScope(session);
  const [bucket, setBucketState] = useState<string>(() =>
    getTabState(scope, "overview:bucket", "all", { cookieKey: "overviewBucket" }),
  );
  const [ownerFilter, setOwnerFilterState] = useState<string>(() =>
    getTabState(scope, "overview:owner", "all", { cookieKey: "overviewOwner" }),
  );
  const [channelFilter, setChannelFilterState] = useState<string>(() =>
    getTabState(scope, "overview:channel", "all", { cookieKey: "overviewChannel" }),
  );
  const [dateFrom, setDateFromState] = useState<string>(() =>
    getTabState(scope, "overview:dateFrom", ""),
  );
  const [dateTo, setDateToState] = useState<string>(() =>
    getTabState(scope, "overview:dateTo", ""),
  );
  const [search, setSearchState] = useState<string>(() =>
    getTabState(scope, "overview:search", ""),
  );

  function setBucket(val: string) {
    setBucketState(val);
    setTabState(scope, "overview:bucket", val, { cookieKey: "overviewBucket" });
  }
  function setOwnerFilter(val: string) {
    setOwnerFilterState(val);
    setTabState(scope, "overview:owner", val, { cookieKey: "overviewOwner" });
  }
  function setChannelFilter(val: string) {
    setChannelFilterState(val);
    setTabState(scope, "overview:channel", val, { cookieKey: "overviewChannel" });
  }
  function setDateFrom(val: string) {
    setDateFromState(val);
    setTabState(scope, "overview:dateFrom", val);
  }
  function setDateTo(val: string) {
    setDateToState(val);
    setTabState(scope, "overview:dateTo", val);
  }
  function setSearch(val: string) {
    setSearchState(val);
    setTabState(scope, "overview:search", val);
  }

  const cacheKey = `overview:${bucket}:${ownerFilter}:${channelFilter}:${search.trim()}:${dateFrom}:${dateTo}`;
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
  const [focusedIdx, setFocusedIdx] = useState<number>(0);

  const rowRefs = useRef<Array<HTMLButtonElement | null>>([]);
  const requestSeqRef = useRef<number>(0);

  const loadOverview = useCallback(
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
        const res = await fetchOverviewDashboard({
          bucket,
          owner_id: ownerFilter,
          channel: channelFilter,
          search,
          date_from: dateFrom || undefined,
          date_to: dateTo || undefined,
        });
        if (seq !== requestSeqRef.current) return;
        const newFp = setCachedEntry(scope, cacheKey, res, {
          persistBrowser: "session",
        });
        if (!plan.cached || newFp !== plan.cached.fingerprint || force) {
          setData(res);
        }
        setFocusedIdx(0);
      } catch (err) {
        if (seq !== requestSeqRef.current) return;
        if (err instanceof ApiRequestError && err.status === 401) {
          onAuthInvalid();
          return;
        }
        if (!plan.cached) {
          setErrorMsg(
            err instanceof Error ? err.message : "Failed to load overview metrics.",
          );
        }
      } finally {
        if (seq === requestSeqRef.current) {
          setIsLoading(false);
        }
      }
    },
    [
      bucket,
      cacheKey,
      channelFilter,
      databaseReady,
      dateFrom,
      dateTo,
      onAuthInvalid,
      ownerFilter,
      scope,
      search,
    ],
  );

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
            onClick={() => void loadOverview(true)}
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
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-muted-foreground">
            <span className="font-medium">All Open/Total</span>
            <Inbox className="h-3.5 w-3.5" />
          </div>
          <div className="mt-2 font-mono-tabular text-2xl font-semibold text-foreground">
            {data ? data.counts.total : isLoading ? <Skeleton className="h-8 w-12" /> : "—"}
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
              <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-muted-foreground">
                <span className="font-medium">{card.label}</span>
                <Icon className="h-3.5 w-3.5" />
              </div>
              <div className="mt-2 font-mono-tabular text-2xl font-semibold text-foreground">
                {data ? val : isLoading ? <Skeleton className="h-8 w-12" /> : "—"}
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
          <Label htmlFor="ov-assignee" className="text-xs text-muted-foreground">Assignee</Label>
          <Select value={ownerFilter} onValueChange={setOwnerFilter}>
            <SelectTrigger id="ov-assignee" aria-label="Filter by assignee" className="w-full text-xs">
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
          <Label htmlFor="ov-channel" className="text-xs text-muted-foreground">Channel</Label>
          <Select value={channelFilter} onValueChange={setChannelFilter}>
            <SelectTrigger id="ov-channel" aria-label="Filter by channel" className="w-full text-xs">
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
              className="min-w-0 flex-1 font-mono-tabular text-xs"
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
            <Button type="button" size="xs" variant="outline" onClick={() => void loadOverview(true)}>
              Retry
            </Button>
          </AlertDescription>
        </Alert>
      ) : null}

      {/* Queue List */}
      <div className="space-y-2">
        <div
          className={`h-1 w-full rounded-full transition-opacity duration-150 ${
            isLoading && data !== null ? "skeleton-shimmer opacity-100" : "opacity-0"
          }`}
          aria-hidden="true"
        />

        <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-muted-foreground">
          {isLoading && !data ? (
            <>
              <Skeleton className="h-3.5 w-60" />
              <Skeleton className="h-3.5 w-24" />
            </>
          ) : (
            <>
              <span>
                Queue Results ({data?.items.length ?? 0}) · Use ↑ / ↓ and Enter to open a ticket
              </span>
              {data ? (
                <span className="font-mono-tabular">
                  As of {new Date(data.as_of).toLocaleTimeString()}
                </span>
              ) : null}
            </>
          )}
        </div>

        {isLoading && !data ? (
          <OverviewQueueSkeleton count={4} />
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
          <div
            className={`space-y-2 transition-opacity duration-150 ${
              isLoading && data !== null ? "opacity-65" : "opacity-100"
            }`}
            role="listbox"
            aria-label="Overview enquiry queue"
          >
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
