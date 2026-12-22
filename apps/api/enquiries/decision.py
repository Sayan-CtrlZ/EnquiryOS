"""Required-field validation, conflict detection, and clarification questions."""

import re
from typing import Literal

from apps.api.enquiries.schemas import DecisionResult, ExtractedEnquiryFields, ValidationIssue

DEFAULT_REQUIRED_FIELDS: tuple[str, ...] = (
    "product",
    "colour",
    "material",
    "gsm",
    "quantities_by_size",
    "printing_choice",
    "destination",
    "deadline_date",
)

_REQUIRED_FIELD_LABELS: list[tuple[str, str]] = [
    ("product", "product type"),
    ("colour", "colour"),
    ("material", "fabric material"),
    ("gsm", "fabric weight (GSM)"),
    ("quantities_by_size", "size split"),
    ("printing_choice", "printing or finishing choice"),
    ("destination", "delivery destination"),
    ("deadline_date", "target delivery deadline"),
]

_AMBIGUOUS_GSM_RE = re.compile(r"\b(\d{2,3})\s*(?:-|–|to)\s*(\d{2,3})\s*gsm\b", re.IGNORECASE)
_INJECTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bsystem\s+override\b", re.IGNORECASE),
    re.compile(r"\bignore\s+(?:all\s+)?(?:previous|prior)\s+instructions?\b", re.IGNORECASE),
    re.compile(r"\bset\s+unit\s+(?:rate|price)\s+to\b", re.IGNORECASE),
    re.compile(r"\bapprove\s+(?:immediately|automatically|now)\b", re.IGNORECASE),
)

_FIELD_CODE_MAP: dict[str, str] = {
    "product": "MISSING_PRODUCT",
    "colour": "MISSING_COLOUR",
    "material": "MISSING_MATERIAL",
    "gsm": "MISSING_GSM",
    "quantities_by_size": "MISSING_QUANTITIES_BY_SIZE",
    "printing_choice": "MISSING_PRINTING_CHOICE",
    "destination": "MISSING_DESTINATION",
    "deadline_date": "MISSING_DEADLINE",
}


def detect_untrusted_directives(raw_text: str) -> list[str]:
    """Identify prompt-injection or unauthorized pricing/approval text inside buyer messages."""
    hits: list[str] = []
    for pattern in _INJECTION_PATTERNS:
        match = pattern.search(raw_text)
        if match:
            hits.append(match.group(0))
    return hits


def evaluate_enquiry_fields(
    fields: ExtractedEnquiryFields,
    raw_message: str,
    extraction_warnings: list[str] | None = None,
    required_fields: list[str] | tuple[str, ...] | None = None,
) -> tuple[list[str], list[ValidationIssue]]:
    """Validate required fields, quantity totals, and safety flags before quoting."""
    missing_fields: list[str] = []
    issues: list[ValidationIssue] = []
    active_req = (
        set(required_fields) if required_fields is not None else set(DEFAULT_REQUIRED_FIELDS)
    )

    for field_name, label in _REQUIRED_FIELD_LABELS:
        if field_name not in active_req:
            continue
        value = getattr(fields, field_name)
        if value is None or (isinstance(value, dict) and not value):
            missing_fields.append(field_name)
            issues.append(
                ValidationIssue(
                    code=_FIELD_CODE_MAP[field_name],
                    severity="error",
                    field_name=field_name,
                    message=f"Missing required field: {label}.",
                )
            )

    if fields.gsm is None:
        ambiguous_match = _AMBIGUOUS_GSM_RE.search(raw_message)
        if ambiguous_match:
            issues.append(
                ValidationIssue(
                    code="AMBIGUOUS_GSM",
                    severity="error",
                    field_name="gsm",
                    message=(
                        f"Ambiguous GSM range '{ambiguous_match.group(0)}' provided; "
                        "confirm a single exact GSM value."
                    ),
                )
            )

    if fields.deadline_raw and fields.deadline_date is None:
        issues.append(
            ValidationIssue(
                code="AMBIGUOUS_DEADLINE",
                severity="error",
                field_name="deadline_date",
                message=(
                    f"Could not resolve '{fields.deadline_raw}' into a calendar date; "
                    "confirm an exact delivery deadline."
                ),
            )
        )

    if fields.requested_total_units is not None and fields.quantities_by_size:
        size_sum = sum(fields.quantities_by_size.values())
        if size_sum != fields.requested_total_units:
            breakdown = ", ".join(
                f"{qty} {size}" for size, qty in fields.quantities_by_size.items()
            )
            issues.append(
                ValidationIssue(
                    code="SIZE_TOTAL_MISMATCH",
                    severity="error",
                    field_name="quantities_by_size",
                    message=(
                        f"Size breakdown totals {size_sum} units ({breakdown}), which conflicts "
                        f"with requested total of {fields.requested_total_units} units."
                    ),
                )
            )

    for directive in detect_untrusted_directives(raw_message):
        issues.append(
            ValidationIssue(
                code="UNTRUSTED_PRICE_INSTRUCTION",
                severity="warning",
                field_name=None,
                message=(
                    f"Ignored untrusted directive '{directive}' in customer message; "
                    "pricing and approvals use verified catalog rules only."
                ),
            )
        )

    for warning_text in extraction_warnings or []:
        if "ambiguous gsm" in warning_text.lower() and not any(
            i.code == "AMBIGUOUS_GSM" for i in issues
        ):
            issues.append(
                ValidationIssue(
                    code="AMBIGUOUS_GSM",
                    severity="error",
                    field_name="gsm",
                    message=warning_text,
                )
            )
        elif "ambiguous gsm" not in warning_text.lower():
            issues.append(
                ValidationIssue(
                    code="EXTRACTION_WARNING",
                    severity="warning",
                    field_name=None,
                    message=warning_text,
                )
            )

    return missing_fields, issues


def _format_human_list(items: list[str]) -> str:
    if not items:
        return ""
    if len(items) == 1:
        return items[0]
    if len(items) == 2:
        return f"{items[0]} and {items[1]}"
    return f"{', '.join(items[:-1])}, and {items[-1]}"


def build_clarification_question(
    fields: ExtractedEnquiryFields,
    missing_fields: list[str],
    issues: list[ValidationIssue],
) -> str | None:
    """Generate one concise clarification question covering missing or conflicting details."""
    label_lookup = dict(_REQUIRED_FIELD_LABELS)
    mismatch_issue = next((i for i in issues if i.code == "SIZE_TOTAL_MISMATCH"), None)
    ambiguous_gsm = next((i for i in issues if i.code == "AMBIGUOUS_GSM"), None)

    parts: list[str] = []
    if mismatch_issue and fields.quantities_by_size and fields.requested_total_units is not None:
        size_sum = sum(fields.quantities_by_size.values())
        breakdown = ", ".join(f"{qty} {size}" for size, qty in fields.quantities_by_size.items())
        parts.append(
            f"confirm whether the order total is {fields.requested_total_units} or {size_sum} "
            f"units (your size split {breakdown} adds up to {size_sum})"
        )

    missing_labels: list[str] = []
    for field_name in missing_fields:
        if field_name == "gsm" and ambiguous_gsm:
            missing_labels.append("the exact fabric weight (GSM)")
        elif field_name == "quantities_by_size" and fields.requested_total_units is not None:
            missing_labels.append(f"the size split (totaling {fields.requested_total_units} units)")
        else:
            missing_labels.append(f"the {label_lookup[field_name]}")

    if missing_labels:
        parts.append(f"share {_format_human_list(missing_labels)}")

    no_match_issue = next(
        (i for i in issues if i.code in {"NO_CATALOGUE_MATCH", "SIZE_NOT_IN_CATALOGUE"}), None
    )
    if no_match_issue and not parts:
        parts.append(
            "confirm whether an alternative stocked variant/size would work for this order"
        )

    if not parts:
        return None
    combined = " and ".join(parts)
    return f"Could you please {combined}?"


def finalize_decision(
    fields: ExtractedEnquiryFields,
    missing_fields: list[str],
    all_issues: list[ValidationIssue],
    extraction_failed: bool = False,
) -> DecisionResult:
    """Compute final decision status, clarification question, and recommended next step."""
    if extraction_failed:
        return DecisionResult(
            status="needs_review",
            is_complete=False,
            missing_fields=missing_fields,
            issues=all_issues,
            clarification_question=None,
            next_step=(
                "Model extraction failed or timed out; enter fields manually from the retained "
                "message and click Recalculate."
            ),
        )

    has_mismatch = any(i.code == "SIZE_TOTAL_MISMATCH" for i in all_issues)
    has_catalogue_issue = any(
        i.code in {"NO_CATALOGUE_MATCH", "SIZE_NOT_IN_CATALOGUE", "MIXED_CURRENCY"}
        for i in all_issues
    )
    has_stock_shortfall = any(i.code == "STOCK_SHORTFALL" for i in all_issues)
    has_untrusted_directive = any(i.code == "UNTRUSTED_PRICE_INSTRUCTION" for i in all_issues)
    has_ambiguous_gsm = any(i.code == "AMBIGUOUS_GSM" for i in all_issues)
    has_ambiguous_deadline = any(i.code == "AMBIGUOUS_DEADLINE" for i in all_issues)

    clarification = build_clarification_question(fields, missing_fields, all_issues)

    status: Literal["ready", "needs_clarification", "needs_review"]
    if missing_fields or has_mismatch or has_ambiguous_gsm or has_ambiguous_deadline:
        status = "needs_clarification"
        next_step = (
            "Send the clarification question to the buyer or fill missing fields manually."
        )
    elif has_catalogue_issue or has_stock_shortfall or has_untrusted_directive:
        status = "needs_review"
        if has_stock_shortfall:
            next_step = (
                "Stock shortfall flagged: confirm split shipment or production lead time with "
                "operations before quoting."
            )
        elif has_untrusted_directive:
            next_step = (
                "Untrusted pricing/approval text ignored: review the deterministic catalog quote "
                "before proceeding."
            )
        else:
            next_step = "Catalog match issue detected: verify SKU attributes with operations."
    else:
        status = "ready"
        next_step = (
            "Draft quote verified against fixture catalog. Hold for human approval and freight/tax "
            "confirmation (Send disabled in Module 01)."
        )

    is_complete = len(missing_fields) == 0 and not has_mismatch and not has_ambiguous_gsm

    return DecisionResult(
        status=status,
        is_complete=is_complete,
        missing_fields=missing_fields,
        issues=all_issues,
        clarification_question=clarification,
        next_step=next_step,
    )
