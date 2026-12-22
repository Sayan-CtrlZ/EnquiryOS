import type { EvidenceSpan } from "../types/enquiry";

interface OriginalMessagePanelProps {
  originalMessage: string;
  priorMessage: string | null;
  highlightedEvidence: EvidenceSpan | null;
  extractionStatus: "success" | "timeout" | "error" | "manual";
}

function renderHighlightedText(text: string, quote: string | null) {
  if (!quote) {
    return <span>{text}</span>;
  }
  const lowerText = text.toLowerCase();
  const lowerQuote = quote.trim().toLowerCase();
  const idx = lowerQuote ? lowerText.indexOf(lowerQuote) : -1;
  if (idx === -1) {
    return <span>{text}</span>;
  }

  const before = text.slice(0, idx);
  const match = text.slice(idx, idx + quote.trim().length);
  const after = text.slice(idx + quote.trim().length);

  return (
    <>
      <span>{before}</span>
      <mark className="rounded bg-primary px-1 py-0.5 text-primary-foreground">
        {match}
      </mark>
      <span>{after}</span>
    </>
  );
}

export function OriginalMessagePanel({
  originalMessage,
  priorMessage,
  highlightedEvidence,
  extractionStatus,
}: OriginalMessagePanelProps) {
  const highlightCurrent =
    highlightedEvidence && highlightedEvidence.source === "current_message"
      ? highlightedEvidence.quote
      : null;
  const highlightPrior =
    highlightedEvidence && highlightedEvidence.source === "prior_message"
      ? highlightedEvidence.quote
      : null;

  return (
    <section aria-label="Original retained message" className="space-y-3 border-t pt-5">
      <div className="flex items-center justify-between gap-2">
        <h2 className="text-xs font-semibold tracking-wide text-muted-foreground uppercase">
          Original Message
        </h2>
        {extractionStatus === "timeout" ? (
          <span className="text-xs text-muted-foreground">Preserved on timeout</span>
        ) : null}
      </div>

      {priorMessage ? (
        <div className="rounded-xl border bg-muted/30 p-3.5">
          <p className="mb-1 text-[11px] font-medium text-muted-foreground">
            Prior context
          </p>
          <p className="text-sm leading-relaxed whitespace-pre-wrap text-muted-foreground">
            {renderHighlightedText(priorMessage, highlightPrior)}
          </p>
        </div>
      ) : null}

      <div className="rounded-xl border bg-muted/30 p-3.5">
        <p
          data-testid="retained-original-message"
          className="text-sm leading-relaxed whitespace-pre-wrap text-foreground"
        >
          {renderHighlightedText(originalMessage, highlightCurrent)}
        </p>
      </div>

      {highlightedEvidence ? (
        <p className="text-xs text-muted-foreground">
          Matched{" "}
          <span className="font-mono-tabular font-medium text-foreground">
            {highlightedEvidence.field_name}
          </span>
          : “{highlightedEvidence.quote}”
        </p>
      ) : null}
    </section>
  );
}
