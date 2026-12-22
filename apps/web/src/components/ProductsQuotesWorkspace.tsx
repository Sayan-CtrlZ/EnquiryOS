import { useCallback, useEffect, useRef, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  FileDown,
  GitCompare,
  Package,
  RefreshCw,
  Upload,
  XCircle,
} from "lucide-react";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { Textarea } from "@/components/ui/textarea";
import {
  ApiRequestError,
  approvePersistedQuote,
  commitCatalogCsv,
  fetchCatalogOverview,
  fetchQuotePdfBlobUrl,
  fetchTicketDetail,
  fetchTickets,
  previewCatalogCsv,
} from "../services/api";
import {
  ProductsQuotesCatalogSkeleton,
  ProductsQuotesDetailSkeleton,
} from "./WorkspaceSkeletons";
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
  CatalogOverviewResponse,
  CsvImportPreviewResponse,
  PersistedQuoteSummary,
  TicketDetailResponse,
  TicketListItem,
} from "../types/enquiry";

interface ProductsQuotesWorkspaceProps {
  databaseReady: boolean;
  session: AuthSessionResponse;
  onAuthInvalid: () => void;
}

const SAMPLE_IMPORT_CSV = `sku,product_name,colour,material,gsm,size,available_units,unit_rate,currency,rate_version,min_qty,max_qty,warehouse
TSH-BLK-220,Cotton T-shirt,Black,Cotton,220,M,600,4.20,USD,v2027.01,1,999,Dubai-WH1
TSH-BLK-220,Cotton T-shirt,Black,Cotton,220,L,500,4.20,USD,v2027.01,1,999,Dubai-WH1`;

export function ProductsQuotesWorkspace({
  databaseReady,
  session,
  onAuthInvalid,
}: ProductsQuotesWorkspaceProps) {
  const scope = getScope(session);
  const isAdmin = session.membership.role === "admin";
  const initialCatalog = getCachedEntry<CatalogOverviewResponse>(
    scope,
    "products:catalog",
    { allowBrowser: "session" },
  );
  const initialTickets = getCachedEntry<TicketListItem[]>(scope, "tickets:queue:all", {
    allowBrowser: "session",
  });
  const savedTicketId =
    getTabState<string | null>(scope, "products:selectedTicketId", null) ??
    initialTickets?.data[0]?.id ??
    null;
  const initialTicketDetail = savedTicketId
    ? getCachedEntry<TicketDetailResponse>(scope, `tickets:detail:${savedTicketId}`, {
        allowBrowser: "none",
      })
    : null;

  const [catalog, setCatalog] = useState<CatalogOverviewResponse | null>(
    () => initialCatalog?.data ?? null,
  );
  const [tickets, setTickets] = useState<TicketListItem[]>(
    () => initialTickets?.data ?? [],
  );
  const [selectedTicketId, setSelectedTicketIdState] = useState<string | null>(
    savedTicketId,
  );
  const [ticketDetail, setTicketDetail] = useState<TicketDetailResponse | null>(
    () => initialTicketDetail?.data ?? null,
  );

  const setSelectedTicketId = useCallback(
    (id: string | null) => {
      setSelectedTicketIdState(id);
      setTabState(scope, "products:selectedTicketId", id);
    },
    [scope],
  );
  const selectedTicketIdRef = useRef<string | null>(selectedTicketId);
  useEffect(() => {
    selectedTicketIdRef.current = selectedTicketId;
  }, [selectedTicketId]);

  const [csvText, setCsvText] = useState<string>(SAMPLE_IMPORT_CSV);
  const [preview, setPreview] = useState<CsvImportPreviewResponse | null>(null);
  const [expandedSku, setExpandedSku] = useState<string | null>(null);

  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [isBusy, setIsBusy] = useState<boolean>(false);
  const [isLoadingCatalog, setIsLoadingCatalog] = useState<boolean>(
    () => databaseReady && (!initialCatalog || !initialTickets),
  );
  const [isLoadingDetail, setIsLoadingDetail] = useState<boolean>(
    () => Boolean(databaseReady && savedTicketId && !initialTicketDetail),
  );
  const catalogSeqRef = useRef<number>(0);
  const detailSeqRef = useRef<number>(0);

  const loadData = useCallback(
    async (force = false) => {
      if (!databaseReady) return;
      const seq = ++catalogSeqRef.current;
      const catPlan = getFetchPlan<CatalogOverviewResponse>(
        scope,
        "products:catalog",
        force,
        { allowBrowser: "session" },
      );
      const tickPlan = getFetchPlan<TicketListItem[]>(scope, "tickets:queue:all", force, {
        allowBrowser: "session",
      });

      if (catPlan.cached) {
        const cachedCat = catPlan.cached.data;
        setCatalog((prev) =>
          prev && fingerprintData(prev) === catPlan.cached?.fingerprint ? prev : cachedCat,
        );
      }
      if (tickPlan.cached) {
        const cachedTick = tickPlan.cached.data;
        setTickets((prev) =>
          fingerprintData(prev) === tickPlan.cached?.fingerprint ? prev : cachedTick,
        );
        if (cachedTick.length > 0 && !selectedTicketIdRef.current) {
          setSelectedTicketId(cachedTick[0].id);
        }
      }

      if (catPlan.skipNetwork && tickPlan.skipNetwork) {
        setIsLoadingCatalog(false);
        setErrorMsg(null);
        return;
      }

      if (!catPlan.silentBackground && !tickPlan.silentBackground) {
        setIsLoadingCatalog(true);
      }
      setErrorMsg(null);
      try {
        const [catRes, tickRes] = await Promise.all([
          catPlan.skipNetwork && catPlan.cached
            ? Promise.resolve(catPlan.cached.data)
            : fetchCatalogOverview(),
          tickPlan.skipNetwork && tickPlan.cached
            ? Promise.resolve(tickPlan.cached.data)
            : fetchTickets(),
        ]);
        if (seq !== catalogSeqRef.current) return;
        const catFp = setCachedEntry(scope, "products:catalog", catRes, {
          persistBrowser: "session",
        });
        const tickFp = setCachedEntry(scope, "tickets:queue:all", tickRes, {
          persistBrowser: "session",
        });
        if (!catPlan.cached || catFp !== catPlan.cached.fingerprint || force) {
          setCatalog(catRes);
        }
        if (!tickPlan.cached || tickFp !== tickPlan.cached.fingerprint || force) {
          setTickets(tickRes);
        }
        if (tickRes.length > 0 && !selectedTicketIdRef.current) {
          setSelectedTicketId(tickRes[0].id);
        }
      } catch (err) {
        if (seq !== catalogSeqRef.current) return;
        if (err instanceof ApiRequestError && err.status === 401) {
          onAuthInvalid();
          return;
        }
        if (!catPlan.cached) {
          setErrorMsg(
            err instanceof Error ? err.message : "Failed to load catalog & quotes.",
          );
        }
      } finally {
        if (seq === catalogSeqRef.current) {
          setIsLoadingCatalog(false);
        }
      }
    },
    [databaseReady, onAuthInvalid, scope, setSelectedTicketId],
  );

  const loadTicketQuotes = useCallback(
    async (tid: string, force = false) => {
      const seq = ++detailSeqRef.current;
      const detailKey = `tickets:detail:${tid}`;
      const plan = getFetchPlan<TicketDetailResponse>(scope, detailKey, force, {
        allowBrowser: "none",
      });
      if (plan.cached) {
        const cachedDetail = plan.cached.data;
        setTicketDetail((prev) =>
          prev && fingerprintData(prev) === plan.cached?.fingerprint
            ? prev
            : cachedDetail,
        );
      }
      if (plan.skipNetwork) {
        setIsLoadingDetail(false);
        return;
      }
      if (!plan.silentBackground) {
        setIsLoadingDetail(true);
      }
      try {
        const d = await fetchTicketDetail(tid);
        if (seq !== detailSeqRef.current) return;
        const newFp = setCachedEntry(scope, detailKey, d, { persistBrowser: "none" });
        if (!plan.cached || newFp !== plan.cached.fingerprint || force) {
          setTicketDetail(d);
        }
      } catch (err) {
        if (seq !== detailSeqRef.current) return;
        if (err instanceof ApiRequestError && err.status === 401) {
          onAuthInvalid();
          return;
        }
        if (!plan.cached) {
          setErrorMsg(
            err instanceof Error ? err.message : "Failed to load ticket quotes.",
          );
        }
      } finally {
        if (seq === detailSeqRef.current) {
          setIsLoadingDetail(false);
        }
      }
    },
    [onAuthInvalid, scope],
  );

  useEffect(() => {
    void loadData();
  }, [loadData]);

  useEffect(() => {
    if (selectedTicketId && databaseReady) {
      void loadTicketQuotes(selectedTicketId);
    }
  }, [selectedTicketId, databaseReady, loadTicketQuotes]);

  async function handleCsvFilePick(file: File | null) {
    if (!file) return;
    const text = await file.text();
    setCsvText(text);
    setPreview(null);
  }

  async function handlePreviewCsv() {
    setIsBusy(true);
    setErrorMsg(null);
    setNotice(null);
    try {
      const res = await previewCatalogCsv(csvText);
      setPreview(res);
      setNotice(
        `CSV validation preview: ${res.valid_count} valid, ${res.error_count} error(s).`,
      );
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "CSV preview failed.");
    } finally {
      setIsBusy(false);
    }
  }

  async function handleCommitCsv() {
    setIsBusy(true);
    setErrorMsg(null);
    setNotice(null);
    try {
      const res = await commitCatalogCsv(csvText);
      setNotice(
        `Committed ${res.imported_rows} row(s) (${res.rates_created} approved rate versions created).`,
      );
      setPreview(null);
      await loadData(true);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "CSV commit failed.");
    } finally {
      setIsBusy(false);
    }
  }

  async function handleOpenPdf(quoteId: string) {
    try {
      const url = await fetchQuotePdfBlobUrl(quoteId);
      window.open(url, "_blank", "noopener,noreferrer");
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Could not open PDF.");
    }
  }

  async function handleDecide(quote: PersistedQuoteSummary, decision: "approve" | "reject") {
    if (!ticketDetail) return;
    setIsBusy(true);
    setErrorMsg(null);
    try {
      await approvePersistedQuote(
        quote.id,
        quote.quote_revision,
        decision,
        decision === "reject" ? "Rejected in Products & Quotes review" : undefined,
      );
      setNotice(`Quote v${quote.quote_revision} updated (${decision}).`);
      await loadTicketQuotes(ticketDetail.id, true);
      await loadData(true);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Approval action failed.");
    } finally {
      setIsBusy(false);
    }
  }

  if (!databaseReady) {
    return (
      <div className="flex flex-1 items-center justify-center p-6 text-sm text-muted-foreground">
        Migrate PostgreSQL to manage Products & Quotes.
      </div>
    );
  }

  const quotesList = ticketDetail?.quotes ?? [];
  const latestPair = quotesList.length >= 2 ? quotesList.slice(-2) : quotesList.slice(-1);

  return (
    <div className="grid w-full flex-1 grid-cols-1 lg:grid-cols-12">
      {/* Left Pane: CSV Import & Product Rate History */}
      <section className="flex flex-col gap-6 border-b p-5 lg:col-span-6 lg:border-r lg:border-b-0 lg:p-8">
        <div className="flex items-center justify-between gap-2">
          <div>
            <h1 className="text-base font-semibold text-foreground">
              Products, Stock & Price Breaks
            </h1>
            <p className="text-xs text-muted-foreground">
              Validated CSV import preview, stock snapshot timestamps, and approved rate history.
            </p>
          </div>
          <Button
            type="button"
            variant="outline"
            size="icon-sm"
            disabled={isLoadingCatalog}
            onClick={() => void loadData(true)}
          >
            <RefreshCw className={`h-3.5 w-3.5 ${isLoadingCatalog ? "animate-spin" : ""}`} />
          </Button>
        </div>

        {errorMsg ? (
          <Alert variant="destructive">
            <AlertCircle className="h-4 w-4" />
            <AlertTitle className="text-xs font-semibold">Validation / Error</AlertTitle>
            <AlertDescription className="text-xs">{errorMsg}</AlertDescription>
          </Alert>
        ) : null}

        {notice ? (
          <Alert>
            <CheckCircle2 className="h-4 w-4" />
            <AlertDescription className="text-xs">{notice}</AlertDescription>
          </Alert>
        ) : null}

        {isAdmin ? (
          <div className="space-y-3 rounded-xl border p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-xs font-semibold text-foreground">
                Catalogue CSV Import (Preview Before Commit)
              </span>
              <label className="cursor-pointer text-xs text-muted-foreground underline underline-offset-2 hover:text-foreground">
                Load .csv file
                <input
                  type="file"
                  accept=".csv,text/csv"
                  className="hidden"
                  onChange={(e) => void handleCsvFilePick(e.target.files?.[0] ?? null)}
                />
              </label>
            </div>
            <Textarea
              rows={4}
              value={csvText}
              onChange={(e) => {
                setCsvText(e.target.value);
                setPreview(null);
              }}
              className="font-mono-tabular text-xs"
            />
            <div className="flex flex-wrap justify-end gap-2">
              <Button
                type="button"
                variant="outline"
                size="sm"
                disabled={isBusy}
                onClick={() => void handlePreviewCsv()}
              >
                Validate Preview
              </Button>
              <Button
                type="button"
                size="sm"
                disabled={isBusy || !preview?.can_commit}
                onClick={() => void handleCommitCsv()}
              >
                <Upload className="h-3.5 w-3.5" />
                <span>Commit Valid Rows</span>
              </Button>
            </div>

            {preview ? (
              <div className="overflow-x-auto rounded-lg border">
                <Table className="text-xs">
                  <TableHeader className="bg-muted/40">
                    <TableRow>
                      <TableHead className="px-2">Row</TableHead>
                      <TableHead className="px-2">Status</TableHead>
                      <TableHead className="px-2">SKU / Size</TableHead>
                      <TableHead className="px-2">Rate</TableHead>
                      <TableHead className="px-2">Notes</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {preview.rows.map((r) => (
                      <TableRow key={r.row_number}>
                        <TableCell className="font-mono-tabular px-2">{r.row_number}</TableCell>
                        <TableCell className="px-2">
                          <Badge variant={r.valid ? "outline" : "destructive"} className="text-[10px]">
                            {r.valid ? "Valid" : "Error"}
                          </Badge>
                        </TableCell>
                        <TableCell className="font-mono-tabular px-2">
                          {r.sku} · {r.size}
                        </TableCell>
                        <TableCell className="font-mono-tabular px-2">
                          {r.unit_rate ? `${r.currency} ${r.unit_rate}` : "—"}
                        </TableCell>
                        <TableCell className="px-2 text-rose-600 dark:text-rose-400">
                          {r.errors.length > 0 ? r.errors.join("; ") : r.rate_version}
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </div>
            ) : null}
          </div>
        ) : null}

        {catalog && catalog.discount_rules.length > 0 ? (
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <span className="font-medium text-muted-foreground">Authorized Quantity Breaks:</span>
            {catalog.discount_rules.map((dr) => (
              <Badge key={dr.code} variant="outline" className="font-mono-tabular text-[11px]">
                {dr.code}: {dr.min_qty}+ pcs → {dr.discount_pct} off
              </Badge>
            ))}
          </div>
        ) : null}

        <div className="space-y-2">
          <h2 className="flex items-center gap-1.5 text-xs font-semibold tracking-wide text-muted-foreground uppercase">
            <Package className="h-3.5 w-3.5" />
            <span>
              Tenant Catalogue ({isLoadingCatalog && !catalog ? "…" : (catalog?.products.length ?? 0)} SKUs)
            </span>
          </h2>
          {isLoadingCatalog && !catalog ? (
            <ProductsQuotesCatalogSkeleton />
          ) : (
            <div
              className={`space-y-2 transition-opacity duration-150 ${
                isLoadingCatalog ? "opacity-65" : "opacity-100"
              }`}
            >
              {(catalog?.products ?? []).map((p) => (
              <div key={p.product_id} className="rounded-xl border p-3.5 text-xs">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-medium text-foreground">
                    <span className="font-mono-tabular font-semibold">{p.sku}</span> · {p.product_name} ({p.colour}, {p.material}, {p.gsm} GSM)
                  </span>
                  <Button
                    type="button"
                    variant="ghost"
                    size="xs"
                    onClick={() => setExpandedSku(expandedSku === p.sku ? null : p.sku)}
                  >
                    {expandedSku === p.sku ? "Hide Rate History" : `Rate History (${p.variants.length})`}
                  </Button>
                </div>

                <div className="mt-2 overflow-x-auto rounded border">
                  <Table className="text-xs">
                    <TableHeader className="bg-muted/30">
                      <TableRow>
                        <TableHead className="px-2">Size</TableHead>
                        <TableHead className="px-2">Available</TableHead>
                        <TableHead className="px-2">Rate</TableHead>
                        <TableHead className="px-2">Version</TableHead>
                        <TableHead className="px-2">Stock Checked</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {p.variants.map((v) => (
                        <TableRow key={v.variant_id}>
                          <TableCell className="font-mono-tabular px-2 font-medium">{v.size}</TableCell>
                          <TableCell className="font-mono-tabular px-2">
                            {v.available_units} ({v.warehouse || "Main"})
                          </TableCell>
                          <TableCell className="font-mono-tabular px-2">
                            {v.current_rate ? `${v.currency} ${v.current_rate}` : "—"}
                          </TableCell>
                          <TableCell className="font-mono-tabular px-2 text-muted-foreground">
                            {v.current_rate_version || "—"}
                          </TableCell>
                          <TableCell className="font-mono-tabular px-2 text-muted-foreground">
                            {v.stock_checked_at
                              ? new Date(v.stock_checked_at).toLocaleString()
                              : "—"}
                          </TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </div>

                {expandedSku === p.sku ? (
                  <div className="mt-2 space-y-1 rounded-lg bg-muted/30 p-2.5">
                    {p.variants.map((v) => (
                      <div key={`${v.variant_id}-hist`} className="font-mono-tabular text-[11px]">
                        <span className="font-semibold text-foreground">{v.size}:</span>{" "}
                        {v.rate_history
                          .map(
                            (rh) =>
                              `${rh.rate_version} (${rh.currency} ${rh.unit_rate}, qty ${rh.min_qty}${rh.max_qty ? `-${rh.max_qty}` : "+"})`,
                          )
                          .join(" · ")}
                      </div>
                    ))}
                  </div>
                ) : null}
              </div>
            ))}
          </div>
          )}
        </div>
      </section>

      {/* Right Pane: Side-by-Side Draft Revision Diff, PDF & Approval */}
      <section className="flex flex-col gap-5 p-5 lg:col-span-6 lg:p-8">
        <div>
          <h2 className="flex items-center gap-1.5 text-base font-semibold text-foreground">
            <GitCompare className="h-4 w-4" />
            <span>Quote Revision Comparison & Approval</span>
          </h2>
          <p className="text-xs text-muted-foreground">
            Inspect side-by-side quote drafts, open generated PDFs, and approve or reject.
          </p>
        </div>

        <div className="space-y-4">
          <div
            className={`h-1 w-full rounded-full transition-opacity duration-150 ${
              isLoadingDetail && ticketDetail ? "skeleton-shimmer opacity-100" : "opacity-0"
            }`}
            aria-hidden="true"
          />
          {!isLoadingCatalog && !isLoadingDetail ? (
            <div className="flex flex-wrap gap-2">
              {tickets.slice(0, 8).map((t) => (
                <Button
                  key={t.id}
                  type="button"
                  size="xs"
                  variant={selectedTicketId === t.id ? "default" : "outline"}
                  onClick={() => setSelectedTicketId(t.id)}
                >
                  {t.product || "Ticket"} {t.active_quote_subtotal ? `· ${t.active_quote_currency} ${t.active_quote_subtotal}` : ""}
                </Button>
              ))}
            </div>
          ) : tickets.length > 0 ? (
            <div className="flex flex-wrap gap-2">
              {tickets.slice(0, 8).map((t) => (
                <Button
                  key={t.id}
                  type="button"
                  size="xs"
                  variant={selectedTicketId === t.id ? "default" : "outline"}
                  onClick={() => setSelectedTicketId(t.id)}
                >
                  {t.product || "Ticket"} {t.active_quote_subtotal ? `· ${t.active_quote_currency} ${t.active_quote_subtotal}` : ""}
                </Button>
              ))}
            </div>
          ) : null}

          {(isLoadingCatalog || isLoadingDetail || (Boolean(selectedTicketId) && !ticketDetail && !errorMsg)) &&
          quotesList.length === 0 ? (
            <ProductsQuotesDetailSkeleton />
          ) : !ticketDetail || quotesList.length === 0 ? (
            <div className="rounded-xl border border-dashed p-8 text-center text-xs text-muted-foreground">
              Select a ticket with quote drafts to compare revisions, view PDFs, or record approval decisions.
            </div>
          ) : (
            <div
              className={`grid grid-cols-1 gap-4 transition-opacity duration-150 xl:grid-cols-2 ${
                isLoadingDetail ? "opacity-65" : "opacity-100"
              }`}
            >
            {latestPair.map((q) => (
              <div key={q.id} className="space-y-3 rounded-xl border p-4 text-xs">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b pb-2">
                  <div>
                    <span className="font-mono-tabular text-sm font-semibold text-foreground">
                      Quote v{q.quote_revision}
                    </span>
                    <p className="font-mono-tabular text-[11px] text-muted-foreground">
                      Ticket rev v{q.ticket_revision} · {q.matched_sku || "SKU"}
                    </p>
                  </div>
                  <Badge variant={q.is_valid ? "default" : "secondary"}>{q.status}</Badge>
                </div>

                <div className="font-mono-tabular text-lg font-semibold text-foreground">
                  {q.currency} {q.goods_subtotal}
                </div>

                <div className="space-y-1">
                  {q.lines.map((ln) => (
                    <div
                      key={ln.id}
                      className="flex items-center justify-between rounded bg-muted/40 px-2.5 py-1.5 font-mono-tabular text-[11px]"
                    >
                      <span>
                        {ln.size} × {ln.quantity} @ {ln.unit_rate} ({ln.rate_version})
                      </span>
                      <span className="font-semibold">
                        {ln.currency} {ln.line_total}
                      </span>
                    </div>
                  ))}
                </div>

                {q.invalidation_reason ? (
                  <p className="text-rose-600 dark:text-rose-400">
                    Invalidated: {q.invalidation_reason}
                  </p>
                ) : null}

                <div className="flex flex-wrap items-center gap-2 pt-2">
                  {q.pdf_ready ? (
                    <Button
                      type="button"
                      variant="outline"
                      size="xs"
                      onClick={() => void handleOpenPdf(q.id)}
                    >
                      <FileDown className="h-3.5 w-3.5" />
                      <span>Preview PDF</span>
                    </Button>
                  ) : null}
                  {q.is_valid &&
                  q.status === "in_review" &&
                  ticketDetail.permitted_actions.includes("approve_quote") ? (
                    <>
                      <Button
                        type="button"
                        size="xs"
                        disabled={isBusy}
                        onClick={() => void handleDecide(q, "approve")}
                      >
                        Approve
                      </Button>
                      <Button
                        type="button"
                        size="xs"
                        variant="outline"
                        disabled={isBusy}
                        onClick={() => void handleDecide(q, "reject")}
                      >
                        <XCircle className="h-3 w-3" />
                        <span>Reject</span>
                      </Button>
                    </>
                  ) : null}
                </div>
              </div>
            ))}
            </div>
          )}
        </div>
      </section>
    </div>
  );
}
