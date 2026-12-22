"""Module 01 prototype orchestration service shared across API routes and tests."""

from datetime import UTC, datetime
from time import perf_counter
from typing import Literal

from apps.api.config import Settings
from apps.api.enquiries.deadline import get_zoneinfo, resolve_deadline
from apps.api.enquiries.decision import evaluate_enquiry_fields, finalize_decision
from apps.api.enquiries.schemas import (
    EnquiryEvaluationResponse,
    EvidenceSpan,
    ExtractedEnquiryFields,
    ModelUsage,
    ProcessEnquiryRequest,
    RecalculateEnquiryRequest,
    ValidationIssue,
)
from apps.api.integrations.llm.gateway import build_llm_adapter
from apps.api.integrations.llm.prompts import EXTRACT_PROMPT_VERSION
from apps.api.integrations.llm.schemas import ModelGatewayError
from apps.api.quotes.calculator import calculate_draft_quote
from apps.api.quotes.catalog import apply_stock_overrides, load_catalog
from apps.api.quotes.schemas import QuoteDraft, QuoteExclusions


def _resolve_reference_context(
    reference_time: datetime | None,
    timezone_name: str | None,
    default_timezone: str,
) -> tuple[datetime, str]:
    tz_name = (timezone_name or default_timezone).strip()
    get_zoneinfo(tz_name)
    ref_dt = reference_time or datetime.now(UTC)
    if ref_dt.tzinfo is None:
        ref_dt = ref_dt.replace(tzinfo=UTC)
    return ref_dt, tz_name


class EnquiryPrototypeService:
    """Orchestrates intake extraction, decision rules, and deterministic quote math."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def _run_deterministic_pipeline(
        self,
        *,
        fields: ExtractedEnquiryFields,
        combined_message: str,
        reference_time: datetime,
        timezone_name: str,
        extraction_warnings: list[str] | None,
        stock_overrides: dict[str, int] | None,
    ) -> tuple[ExtractedEnquiryFields, QuoteDraft, list[str], list[ValidationIssue]]:
        resolved_deadline = fields.deadline_date
        if resolved_deadline is None and fields.deadline_raw:
            resolved_deadline = resolve_deadline(
                fields.deadline_raw,
                reference_time=reference_time,
                timezone_name=timezone_name,
            )

        normalized_fields = fields.model_copy(update={"deadline_date": resolved_deadline})
        missing_fields, field_issues = evaluate_enquiry_fields(
            normalized_fields,
            raw_message=combined_message,
            extraction_warnings=extraction_warnings,
        )

        base_catalog = load_catalog(self._settings.products_csv_path)
        catalog_rows = apply_stock_overrides(base_catalog, stock_overrides)

        quote, quote_issues = calculate_draft_quote(
            fields=normalized_fields,
            issues=field_issues,
            catalog_rows=catalog_rows,
        )
        all_issues = [*field_issues, *quote_issues]
        return normalized_fields, quote, missing_fields, all_issues

    def process_enquiry(
        self,
        request: ProcessEnquiryRequest,
        correlation_id: str,
    ) -> EnquiryEvaluationResponse:
        """Run model extraction followed by deterministic validation and quote pricing."""
        started = perf_counter()
        ref_dt, tz_name = _resolve_reference_context(
            request.reference_time,
            request.timezone,
            self._settings.default_timezone,
        )

        combined_message = (
            f"{request.prior_message}\n{request.message}"
            if request.prior_message
            else request.message
        )

        provider_name = request.provider or self._settings.model_provider
        fallback_model_id = (
            self._settings.groq_model
            if provider_name == "groq"
            else "mock-textile-extractor-v1"
        )

        try:
            adapter = build_llm_adapter(self._settings, provider_override=request.provider)
            extraction = adapter.extract(
                message=request.message,
                prior_message=request.prior_message,
                simulate_timeout=request.simulate_timeout,
            )
        except ModelGatewayError as exc:
            elapsed_ms = round((perf_counter() - started) * 1000, 2)
            extraction_status: Literal["timeout", "error"] = (
                "timeout" if exc.usage_status == "timeout" else "error"
            )
            failure_issue = ValidationIssue(
                code=exc.code,
                severity="error",
                field_name=None,
                message=(
                    f"{exc} Original message has been retained intact for manual field entry."
                ),
            )
            empty_fields = ExtractedEnquiryFields()
            decision = finalize_decision(
                fields=empty_fields,
                missing_fields=[],
                all_issues=[failure_issue],
                extraction_failed=True,
            )
            blocked_quote = QuoteDraft(
                status="blocked_incomplete",
                can_send=False,
                send_blocked_reason=(
                    "Automatic extraction did not complete; enter fields manually and recalculate."
                ),
                exclusions=QuoteExclusions(),
                notes=["Original message preserved despite extraction failure."],
            )
            return EnquiryEvaluationResponse(
                correlation_id=correlation_id,
                original_message=request.message,
                prior_message=request.prior_message,
                extraction_status=extraction_status,
                reference_time=ref_dt,
                timezone=tz_name,
                fields=empty_fields,
                evidence=[],
                decision=decision,
                quote=blocked_quote,
                elapsed_ms=elapsed_ms,
                model_usage=ModelUsage(
                    provider=provider_name,
                    model_id=fallback_model_id,
                    prompt_version=EXTRACT_PROMPT_VERSION,
                    input_tokens=0,
                    output_tokens=0,
                    total_tokens=0,
                    latency_ms=elapsed_ms,
                    status=exc.usage_status,
                ),
                error=str(exc),
            )

        normalized_fields, quote, missing_fields, all_issues = self._run_deterministic_pipeline(
            fields=extraction.fields,
            combined_message=combined_message,
            reference_time=ref_dt,
            timezone_name=tz_name,
            extraction_warnings=extraction.warnings,
            stock_overrides=request.stock_overrides,
        )
        decision = finalize_decision(
            fields=normalized_fields,
            missing_fields=missing_fields,
            all_issues=all_issues,
            extraction_failed=False,
        )
        elapsed_ms = round((perf_counter() - started) * 1000, 2)

        return EnquiryEvaluationResponse(
            correlation_id=correlation_id,
            original_message=request.message,
            prior_message=request.prior_message,
            extraction_status="success",
            reference_time=ref_dt,
            timezone=tz_name,
            fields=normalized_fields,
            evidence=extraction.evidence,
            decision=decision,
            quote=quote,
            elapsed_ms=elapsed_ms,
            model_usage=extraction.usage,
            error=None,
        )

    def recalculate_enquiry(
        self,
        request: RecalculateEnquiryRequest,
        correlation_id: str,
    ) -> EnquiryEvaluationResponse:
        """Recalculate validation issues and deterministic quote from staff-edited fields."""
        started = perf_counter()
        ref_dt, tz_name = _resolve_reference_context(
            request.reference_time,
            request.timezone,
            self._settings.default_timezone,
        )
        combined_message = (
            f"{request.prior_message}\n{request.original_message}"
            if request.prior_message
            else request.original_message
        )

        normalized_fields, quote, missing_fields, all_issues = self._run_deterministic_pipeline(
            fields=request.fields,
            combined_message=combined_message,
            reference_time=ref_dt,
            timezone_name=tz_name,
            extraction_warnings=None,
            stock_overrides=request.stock_overrides,
        )
        decision = finalize_decision(
            fields=normalized_fields,
            missing_fields=missing_fields,
            all_issues=all_issues,
            extraction_failed=False,
        )
        elapsed_ms = round((perf_counter() - started) * 1000, 2)

        evidence: list[EvidenceSpan] = request.evidence
        return EnquiryEvaluationResponse(
            correlation_id=correlation_id,
            original_message=request.original_message,
            prior_message=request.prior_message,
            extraction_status="manual",
            reference_time=ref_dt,
            timezone=tz_name,
            fields=normalized_fields,
            evidence=evidence,
            decision=decision,
            quote=quote,
            elapsed_ms=elapsed_ms,
            model_usage=ModelUsage(
                provider="deterministic",
                model_id="manual-recalculation",
                prompt_version=EXTRACT_PROMPT_VERSION,
                input_tokens=0,
                output_tokens=0,
                total_tokens=0,
                latency_ms=0.0,
                status="skipped",
            ),
            error=None,
        )
