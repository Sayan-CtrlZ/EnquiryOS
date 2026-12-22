import { useState } from "react";
import { Calculator, Plus, Trash2 } from "lucide-react";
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
import type { EvidenceSpan, ExtractedEnquiryFields } from "../types/enquiry";

interface ExtractedFieldsFormProps {
  fields: ExtractedEnquiryFields;
  evidence: EvidenceSpan[];
  isRecalculating: boolean;
  onChange: (nextFields: ExtractedEnquiryFields) => void;
  onRecalculate: (nextFields: ExtractedEnquiryFields) => void;
  onHighlightEvidence: (span: EvidenceSpan | null) => void;
}

const SIZE_ORDER = ["XS", "S", "M", "L", "XL", "XXL", "3XL"];

function EvidenceTrigger({
  fieldName,
  evidence,
  onHighlight,
}: {
  fieldName: string;
  evidence: EvidenceSpan[];
  onHighlight: (span: EvidenceSpan | null) => void;
}) {
  const span = evidence.find((item) => item.field_name === fieldName);
  if (!span) {
    return null;
  }
  return (
    <button
      type="button"
      onMouseEnter={() => onHighlight(span)}
      onMouseLeave={() => onHighlight(null)}
      onFocus={() => onHighlight(span)}
      onBlur={() => onHighlight(null)}
      onClick={() => onHighlight(span)}
      className="max-w-44 truncate text-[11px] text-muted-foreground underline decoration-border underline-offset-2 transition hover:text-foreground hover:decoration-foreground"
      title={`Evidence (${span.source}): "${span.quote}"`}
    >
      “{span.quote}”
    </button>
  );
}

export function ExtractedFieldsForm({
  fields,
  evidence,
  isRecalculating,
  onChange,
  onRecalculate,
  onHighlightEvidence,
}: ExtractedFieldsFormProps) {
  const [newSize, setNewSize] = useState("M");
  const [newQty, setNewQty] = useState("100");

  const updateField = <K extends keyof ExtractedEnquiryFields>(
    key: K,
    value: ExtractedEnquiryFields[K],
  ) => {
    const next = { ...fields, [key]: value };
    onChange(next);
  };

  const sizeEntries = Object.entries(fields.quantities_by_size ?? {}).sort(
    ([a], [b]) => {
      const idxA = SIZE_ORDER.indexOf(a);
      const idxB = SIZE_ORDER.indexOf(b);
      if (idxA !== -1 && idxB !== -1) return idxA - idxB;
      return a.localeCompare(b);
    },
  );

  const handleSizeQtyChange = (size: string, rawVal: string) => {
    const parsed = Number.parseInt(rawVal, 10);
    const current = { ...(fields.quantities_by_size ?? {}) };
    if (Number.isNaN(parsed) || parsed <= 0) {
      delete current[size];
    } else {
      current[size] = parsed;
    }
    updateField(
      "quantities_by_size",
      Object.keys(current).length > 0 ? current : null,
    );
  };

  const handleRemoveSize = (size: string) => {
    const current = { ...(fields.quantities_by_size ?? {}) };
    delete current[size];
    const nextFields: ExtractedEnquiryFields = {
      ...fields,
      quantities_by_size: Object.keys(current).length > 0 ? current : null,
    };
    onChange(nextFields);
    onRecalculate(nextFields);
  };

  const handleAddSize = () => {
    const sizeKey = newSize.trim().toUpperCase();
    const qtyNum = Number.parseInt(newQty, 10);
    if (!sizeKey || Number.isNaN(qtyNum) || qtyNum <= 0) {
      return;
    }
    const current = { ...(fields.quantities_by_size ?? {}) };
    current[sizeKey] = qtyNum;
    const nextFields: ExtractedEnquiryFields = {
      ...fields,
      quantities_by_size: current,
    };
    onChange(nextFields);
    onRecalculate(nextFields);
  };

  const sizeTotal = sizeEntries.reduce((acc, [, qty]) => acc + qty, 0);

  return (
    <section aria-label="Editable extracted fields" className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-sm font-semibold text-foreground">
            Extracted Fields
          </h2>
          <p className="text-xs text-muted-foreground">
            Review or edit extracted details and recalculate pricing.
          </p>
        </div>
        <Button
          type="button"
          size="sm"
          variant="outline"
          onClick={() => onRecalculate(fields)}
          disabled={isRecalculating}
        >
          <Calculator className="h-3.5 w-3.5" />
          <span>{isRecalculating ? "Recalculating..." : "Recalculate"}</span>
        </Button>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <div className="space-y-1.5">
          <div className="flex items-center justify-between gap-2">
            <Label htmlFor="field-product" className="text-xs">
              Product
            </Label>
            <EvidenceTrigger
              fieldName="product"
              evidence={evidence}
              onHighlight={onHighlightEvidence}
            />
          </div>
          <Input
            id="field-product"
            type="text"
            value={fields.product ?? ""}
            placeholder="Cotton T-shirt"
            onChange={(e) => updateField("product", e.target.value || null)}
          />
        </div>

        <div className="space-y-1.5">
          <div className="flex items-center justify-between gap-2">
            <Label htmlFor="field-colour" className="text-xs">
              Colour
            </Label>
            <EvidenceTrigger
              fieldName="colour"
              evidence={evidence}
              onHighlight={onHighlightEvidence}
            />
          </div>
          <Input
            id="field-colour"
            type="text"
            value={fields.colour ?? ""}
            placeholder="Black"
            onChange={(e) => updateField("colour", e.target.value || null)}
          />
        </div>

        <div className="space-y-1.5">
          <div className="flex items-center justify-between gap-2">
            <Label htmlFor="field-material" className="text-xs">
              Material
            </Label>
            <EvidenceTrigger
              fieldName="material"
              evidence={evidence}
              onHighlight={onHighlightEvidence}
            />
          </div>
          <Input
            id="field-material"
            type="text"
            value={fields.material ?? ""}
            placeholder="Cotton"
            onChange={(e) => updateField("material", e.target.value || null)}
          />
        </div>

        <div className="space-y-1.5">
          <div className="flex items-center justify-between gap-2">
            <Label htmlFor="field-gsm" className="text-xs">
              GSM
            </Label>
            <EvidenceTrigger
              fieldName="gsm"
              evidence={evidence}
              onHighlight={onHighlightEvidence}
            />
          </div>
          <Input
            id="field-gsm"
            type="number"
            min={1}
            value={fields.gsm ?? ""}
            placeholder="220"
            onChange={(e) => {
              const parsed = Number.parseInt(e.target.value, 10);
              updateField("gsm", Number.isNaN(parsed) || parsed <= 0 ? null : parsed);
            }}
            className="font-mono-tabular"
          />
        </div>

        <div className="space-y-1.5">
          <div className="flex items-center justify-between gap-2">
            <Label htmlFor="field-total" className="text-xs">
              Requested Total
            </Label>
            <EvidenceTrigger
              fieldName="requested_total_units"
              evidence={evidence}
              onHighlight={onHighlightEvidence}
            />
          </div>
          <Input
            id="field-total"
            type="number"
            min={1}
            value={fields.requested_total_units ?? ""}
            placeholder="500"
            onChange={(e) => {
              const parsed = Number.parseInt(e.target.value, 10);
              updateField(
                "requested_total_units",
                Number.isNaN(parsed) || parsed <= 0 ? null : parsed,
              );
            }}
            className="font-mono-tabular"
          />
        </div>

        <div className="space-y-1.5">
          <div className="flex items-center justify-between gap-2">
            <Label htmlFor="field-printing" className="text-xs">
              Printing
            </Label>
            <EvidenceTrigger
              fieldName="printing_choice"
              evidence={evidence}
              onHighlight={onHighlightEvidence}
            />
          </div>
          <Input
            id="field-printing"
            type="text"
            value={fields.printing_choice ?? ""}
            placeholder="plain"
            onChange={(e) =>
              updateField("printing_choice", e.target.value || null)
            }
          />
        </div>

        <div className="space-y-1.5">
          <div className="flex items-center justify-between gap-2">
            <Label htmlFor="field-destination" className="text-xs">
              Destination
            </Label>
            <EvidenceTrigger
              fieldName="destination"
              evidence={evidence}
              onHighlight={onHighlightEvidence}
            />
          </div>
          <Input
            id="field-destination"
            type="text"
            value={fields.destination ?? ""}
            placeholder="Dubai"
            onChange={(e) => updateField("destination", e.target.value || null)}
          />
        </div>

        <div className="space-y-1.5">
          <div className="flex items-center justify-between gap-2">
            <Label htmlFor="field-deadline" className="text-xs">
              Deadline
            </Label>
            <EvidenceTrigger
              fieldName="deadline_raw"
              evidence={evidence}
              onHighlight={onHighlightEvidence}
            />
          </div>
          <Input
            id="field-deadline"
            type="date"
            value={fields.deadline_date ?? ""}
            onChange={(e) =>
              updateField("deadline_date", e.target.value || null)
            }
            className="font-mono-tabular"
          />
        </div>
      </div>

      <div className="rounded-xl border bg-muted/30 p-4">
        <div className="mb-2.5 flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <span className="text-xs font-medium text-foreground">
              Size Split
            </span>
            <EvidenceTrigger
              fieldName="quantities_by_size"
              evidence={evidence}
              onHighlight={onHighlightEvidence}
            />
          </div>
          <span className="font-mono-tabular text-xs text-muted-foreground">
            Total {sizeTotal}
            {fields.requested_total_units !== null
              ? ` of ${fields.requested_total_units} units`
              : " units"}
          </span>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2">
            {sizeEntries.length === 0 ? (
              <span className="text-xs text-muted-foreground">
                No sizes specified yet.
              </span>
            ) : (
              sizeEntries.map(([size, qty]) => (
                <div
                  key={size}
                  className="flex items-center gap-1.5 rounded-xl border bg-background px-2.5 py-1"
                >
                  <span className="font-mono-tabular text-xs font-semibold text-foreground">
                    {size}
                  </span>
                  <Input
                    id={`size-qty-${size}`}
                    name={`size_qty_${size}`}
                    type="number"
                    min={1}
                    aria-label={`Quantity for size ${size}`}
                    value={qty}
                    onChange={(e) => handleSizeQtyChange(size, e.target.value)}
                    className="font-mono-tabular h-8 w-16 rounded-lg px-2 py-0 text-xs"
                  />
                  <Button
                    type="button"
                    variant="ghost"
                    size="icon-xs"
                    onClick={() => handleRemoveSize(size)}
                    aria-label={`Remove size ${size}`}
                    className="text-muted-foreground hover:text-destructive"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </Button>
                </div>
              ))
            )}
          </div>

          <div className="flex items-center gap-2">
            <Select value={newSize} onValueChange={setNewSize}>
              <SelectTrigger
                id="add-size-select"
                size="sm"
                aria-label="Select size to add"
                className="font-mono-tabular w-24 text-xs"
              >
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {SIZE_ORDER.map((sz) => (
                  <SelectItem key={sz} value={sz} className="font-mono-tabular text-xs">
                    {sz}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>

            <Input
              id="add-size-qty"
              name="add_size_qty"
              type="number"
              min={1}
              value={newQty}
              onChange={(e) => setNewQty(e.target.value)}
              aria-label="Quantity for new size"
              className="font-mono-tabular h-9 w-24 text-xs"
            />

            <Button type="button" variant="outline" size="sm" onClick={handleAddSize}>
              <Plus className="h-3.5 w-3.5" />
              <span>Add</span>
            </Button>
          </div>
        </div>
      </div>
    </section>
  );
}
