import { Lock, Send } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import type { DecisionResult, QuoteDraft } from "../types/enquiry";

interface QuotePanelProps {
  quote: QuoteDraft;
  decision: DecisionResult;
}

export function QuotePanel({ quote, decision }: QuotePanelProps) {
  return (
    <section aria-label="Deterministic draft quotation" className="space-y-4">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <div>
          <h2 className="text-sm font-semibold text-foreground">
            Draft Quotation
          </h2>
          {quote.stock_checked_at ? (
            <p className="font-mono-tabular text-xs text-muted-foreground">
              {quote.matched_sku ? `${quote.matched_sku} · ` : ""}
              Stock checked {new Date(quote.stock_checked_at).toISOString()}
            </p>
          ) : null}
        </div>

        <div
          className="font-mono-tabular text-xl font-semibold tracking-tight text-foreground"
          data-testid="goods-subtotal"
        >
          {quote.goods_subtotal && quote.currency
            ? `${quote.currency} ${quote.goods_subtotal}`
            : "Pending"}
        </div>
      </div>

      {quote.lines.length > 0 ? (
        <div className="overflow-hidden rounded-xl border">
          <Table className="text-xs">
            <TableHeader className="bg-muted/40">
              <TableRow className="hover:bg-transparent">
                <TableHead className="h-9 px-3 text-muted-foreground">Size</TableHead>
                <TableHead className="h-9 px-3 text-right text-muted-foreground">Qty</TableHead>
                <TableHead className="h-9 px-3 text-right text-muted-foreground">Available</TableHead>
                <TableHead className="h-9 px-3 text-right text-muted-foreground">Unit Rate</TableHead>
                <TableHead className="h-9 px-3 text-muted-foreground">Rate Version</TableHead>
                <TableHead className="h-9 px-3 text-right text-muted-foreground">Line Total</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {quote.lines.map((line) => (
                <TableRow key={`${line.sku}-${line.size}`}>
                  <TableCell className="font-mono-tabular px-3 py-2.5 font-semibold text-foreground">
                    {line.size}
                  </TableCell>
                  <TableCell className="font-mono-tabular px-3 py-2.5 text-right text-foreground">
                    {line.quantity}
                  </TableCell>
                  <TableCell className="font-mono-tabular px-3 py-2.5 text-right">
                    <span
                      className={
                        line.shortfall_units > 0
                          ? "font-semibold text-rose-600 dark:text-rose-400"
                          : "text-muted-foreground"
                      }
                    >
                      {line.available_units}
                      {line.shortfall_units > 0 ? ` (-${line.shortfall_units})` : ""}
                    </span>
                  </TableCell>
                  <TableCell className="font-mono-tabular px-3 py-2.5 text-right text-muted-foreground">
                    {line.currency} {line.unit_rate}
                  </TableCell>
                  <TableCell className="font-mono-tabular px-3 py-2.5 text-muted-foreground">
                    {line.rate_version}
                  </TableCell>
                  <TableCell className="font-mono-tabular px-3 py-2.5 text-right font-medium text-foreground">
                    {line.currency} {line.line_total}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      ) : (
        <div className="rounded-xl border border-dashed bg-muted/20 p-5 text-center text-xs text-muted-foreground">
          Complete product specifications and size quantities to generate line items.
        </div>
      )}

      <div className="grid grid-cols-1 gap-3 rounded-xl border bg-muted/30 p-3.5 text-xs sm:grid-cols-3">
        <div>
          <span className="font-medium text-muted-foreground">Freight</span>
          <p className="mt-0.5 text-foreground">{quote.exclusions.freight}</p>
        </div>
        <div>
          <span className="font-medium text-muted-foreground">Tax / Duties</span>
          <p className="mt-0.5 text-foreground">{quote.exclusions.tax}</p>
        </div>
        <div>
          <span className="font-medium text-muted-foreground">Delivery</span>
          <p className="mt-0.5 text-foreground">{quote.exclusions.delivery}</p>
        </div>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border bg-muted/20 px-4 py-3">
        <div className="space-y-0.5 text-xs">
          <p className="font-medium text-foreground">{decision.next_step}</p>
          <p className="flex items-center gap-1.5 text-muted-foreground">
            <Lock className="h-3.5 w-3.5 shrink-0" />
            <span>{quote.send_blocked_reason}</span>
          </p>
        </div>
        <Button
          type="button"
          variant="secondary"
          size="sm"
          disabled
          aria-disabled="true"
          title={quote.send_blocked_reason}
        >
          <Send className="h-3.5 w-3.5" />
          <span>Send Quote (Disabled)</span>
        </Button>
      </div>
    </section>
  );
}
