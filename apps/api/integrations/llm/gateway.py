"""Provider-agnostic LLM gateway with mandatory offline mock and Groq adapter."""

import re
from time import perf_counter
from typing import Any, Literal, Protocol, cast

from groq import APIConnectionError, APIError, APITimeoutError, Groq, RateLimitError
from pydantic import ValidationError

from apps.api.config import Settings
from apps.api.enquiries.schemas import EvidenceSpan, ExtractedEnquiryFields, ModelUsage
from apps.api.integrations.llm.prompts import (
    EXTRACT_PROMPT_VERSION,
    EXTRACT_SYSTEM_PROMPT,
    build_extract_user_prompt,
)
from apps.api.integrations.llm.schemas import (
    GatewayExtractionResult,
    LLMExtractionPayload,
    ModelGatewayError,
    ModelRateLimitError,
    ModelSchemaError,
    ModelTimeoutError,
)


class ExtractionAdapter(Protocol):
    """Narrow extraction interface consumed by EnquiryPrototypeService."""

    provider_name: str
    model_id: str

    def extract(
        self,
        message: str,
        prior_message: str | None = None,
        simulate_timeout: bool = False,
    ) -> GatewayExtractionResult:
        """Extract structured enquiry fields and evidence from buyer text."""
        ...


_PRODUCT_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\b(?:cotton\s+)?t-?shirts?\b", re.IGNORECASE), "Cotton T-shirt"),
    (re.compile(r"\bpolo\s+shirts?\b|\bpolos?\b", re.IGNORECASE), "Polo Shirt"),
    (re.compile(r"\b(?:fleece\s+)?hoodies?\b", re.IGNORECASE), "Fleece Hoodie"),
)

_COLOUR_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bheather\s+gr[ae]y\b", re.IGNORECASE), "Heather Grey"),
    (re.compile(r"\b(?:black|kaal[ae]?|kala)\b", re.IGNORECASE), "Black"),
    (re.compile(r"\b(?:white|safed)\b", re.IGNORECASE), "White"),
    (re.compile(r"\b(?:navy|neel[ae]?)\b", re.IGNORECASE), "Navy"),
    (re.compile(r"\b(?:red|laal)\b", re.IGNORECASE), "Red"),
    (re.compile(r"\bgr[ae]y\b", re.IGNORECASE), "Grey"),
    (re.compile(r"\bblue\b", re.IGNORECASE), "Blue"),
)

_MATERIAL_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bcotton\s+pique\b", re.IGNORECASE), "Cotton Pique"),
    (re.compile(r"\bcotton\s+fleece\b", re.IGNORECASE), "Cotton Fleece"),
    (re.compile(r"\bcotton\b", re.IGNORECASE), "Cotton"),
    (re.compile(r"\bsilk\b", re.IGNORECASE), "Silk"),
    (re.compile(r"\bpolyester\b", re.IGNORECASE), "Polyester"),
)

_AMBIGUOUS_GSM_RE = re.compile(r"\b(\d{2,3})\s*(?:-|–|to)\s*(\d{2,3})\s*gsm\b", re.IGNORECASE)
_GSM_RE = re.compile(r"\b(\d{2,3})\s*gsm\b", re.IGNORECASE)
_SIZE_PAIR_RE = re.compile(
    r"\b(\d+)\s*(?:pcs\s+|pieces\s+|units\s+|x\s+)?(XXL|3XL|XL|XS|S|M|L)\b(?=\s*(?:[,;.)?!]|and\b|$))",
    re.IGNORECASE,
)
_TOTAL_QTY_RE = re.compile(
    r"\b(?:quote|need|for|order|want|get|require)[:\s]+(?:for\s+)?(\d+)\s+"
    r"(?!(?:XS|S|M|L|XL|XXL|3XL)\b|gsm\b)[A-Za-z]",
    re.IGNORECASE,
)
_EXPLICIT_TOTAL_RE = re.compile(
    r"\btotal(?:\s+of)?\s+(\d+)\b|\b(\d+)\s+(?:pcs|nag)\b"
    r"(?!\s*(?:XXL|3XL|XL|XS|S|M|L)\b)",
    re.IGNORECASE,
)
_CORRECTION_TOTAL_RE = re.compile(
    r"\b(?:change|update|revise|make)\s+(?:the\s+)?(?:total(?:\s+quantity)?|order(?:\s+quantity)?|"
    r"quantity|qty)\s+(?:from\s+\d+\s+)?to\s+(\d+)\b|\bfrom\s+\d+\s+to\s+(\d+)\b",
    re.IGNORECASE,
)
_AMBIGUOUS_QTY_RE = re.compile(
    r"\b(?:maybe|around|either)\s+(\d+)\s+or\s+(\d+)\b", re.IGNORECASE
)
_PRINTING_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"\b((?:screen|dtf|digital)\s+print(?:ing)?(?:\s+on\s+(?:chest|front|back|sleeve))?)\b",
        re.IGNORECASE,
    ),
    re.compile(r"\b(embroidered\s+(?:logo|crest|patch|text)|embroidery)\b", re.IGNORECASE),
    re.compile(r"\b(sublimation(?:\s+print)?)\b", re.IGNORECASE),
    (re.compile(r"\b(plain|blank|no\s+print(?:ing)?)\b", re.IGNORECASE)),
)
_DESTINATION_RE = re.compile(
    r"\b(?:delivered\s+to|shipped\s+to|delivery\s+to|shipping\s+to)\s+"
    r"([A-Za-z]+(?:\s+[A-Za-z]+)?)(?=\s*(?:[,.;?!]|\bby\b|\bbefore\b|\bon\b|\bin\b|$))",
    re.IGNORECASE,
)
_SIMPLE_TO_DEST_RE = re.compile(
    r"\bto\s+(Dubai|Abu Dhabi|Sharjah|Riyadh|Doha|Muscat|Jeddah|London|New York)\b",
    re.IGNORECASE,
)
_DEADLINE_RE = re.compile(
    r"\b((?:before|by)\s+(?:\d{4}-\d{2}-\d{2}|\d{1,2}\s+[A-Za-z]+(?:\s+\d{4})?|"
    r"[A-Za-z]+\s+\d{1,2}(?:,\s*\d{4})?|next\s+\w+|this\s+\w+|tomorrow|"
    r"end\s+of\s+(?:the\s+)?\w+))\b",
    re.IGNORECASE,
)


def _match_first(
    patterns: tuple[tuple[re.Pattern[str], str], ...],
    text: str,
) -> tuple[str | None, str | None]:
    for pattern, canonical in patterns:
        match = pattern.search(text)
        if match:
            return canonical, match.group(0)
    return None, None


def _extract_single_text(
    text: str,
    source: Literal["current_message", "prior_message"],
) -> tuple[ExtractedEnquiryFields, list[EvidenceSpan], list[str]]:
    evidence: list[EvidenceSpan] = []
    warnings: list[str] = []

    product, product_quote = _match_first(_PRODUCT_PATTERNS, text)
    if product and product_quote:
        evidence.append(EvidenceSpan(field_name="product", quote=product_quote, source=source))

    colour, colour_quote = _match_first(_COLOUR_PATTERNS, text)
    if colour and colour_quote:
        evidence.append(EvidenceSpan(field_name="colour", quote=colour_quote, source=source))

    material, material_quote = _match_first(_MATERIAL_PATTERNS, text)
    if material and material_quote:
        evidence.append(EvidenceSpan(field_name="material", quote=material_quote, source=source))

    gsm: int | None = None
    ambiguous_gsm = _AMBIGUOUS_GSM_RE.search(text)
    if ambiguous_gsm:
        warnings.append(
            f"Ambiguous GSM range '{ambiguous_gsm.group(0)}' detected; left gsm null."
        )
        evidence.append(EvidenceSpan(field_name="gsm", quote=ambiguous_gsm.group(0), source=source))
    else:
        gsm_match = _GSM_RE.search(text)
        if gsm_match:
            gsm = int(gsm_match.group(1))
            evidence.append(EvidenceSpan(field_name="gsm", quote=gsm_match.group(0), source=source))

    requested_total_units: int | None = None
    ambiguous_qty = _AMBIGUOUS_QTY_RE.search(text)
    if ambiguous_qty:
        warnings.append(
            f"Ambiguous quantity expression '{ambiguous_qty.group(0)}' detected; "
            "confirm an exact total."
        )
        evidence.append(
            EvidenceSpan(
                field_name="requested_total_units",
                quote=ambiguous_qty.group(0),
                source=source,
            )
        )
    else:
        corr_match = _CORRECTION_TOTAL_RE.search(text)
        total_match = corr_match or _EXPLICIT_TOTAL_RE.search(text) or _TOTAL_QTY_RE.search(text)
        if total_match:
            qty_str = next((g for g in total_match.groups() if g is not None), None)
            if qty_str is not None:
                requested_total_units = int(qty_str)
                evidence.append(
                    EvidenceSpan(
                        field_name="requested_total_units",
                        quote=total_match.group(0),
                        source=source,
                    )
                )

    size_matches = list(_SIZE_PAIR_RE.finditer(text))
    quantities_by_size: dict[str, int] | None = None
    if size_matches:
        quantities_by_size = {}
        size_quotes: list[str] = []
        for match in size_matches:
            qty = int(match.group(1))
            size_code = match.group(2).upper()
            quantities_by_size[size_code] = quantities_by_size.get(size_code, 0) + qty
            size_quotes.append(match.group(0))
        evidence.append(
            EvidenceSpan(
                field_name="quantities_by_size",
                quote=", ".join(size_quotes),
                source=source,
            )
        )

    printing_choice: str | None = None
    for pattern in _PRINTING_PATTERNS:
        print_match = pattern.search(text)
        if print_match:
            printing_choice = print_match.group(1)
            evidence.append(
                EvidenceSpan(
                    field_name="printing_choice",
                    quote=print_match.group(0),
                    source=source,
                )
            )
            break

    destination: str | None = None
    dest_match = _DESTINATION_RE.search(text) or _SIMPLE_TO_DEST_RE.search(text)
    if dest_match:
        destination = dest_match.group(1).strip()
        evidence.append(
            EvidenceSpan(field_name="destination", quote=dest_match.group(0), source=source)
        )

    deadline_raw: str | None = None
    deadline_match = _DEADLINE_RE.search(text)
    if deadline_match:
        deadline_raw = deadline_match.group(1).strip()
        evidence.append(
            EvidenceSpan(field_name="deadline_raw", quote=deadline_match.group(0), source=source)
        )

    fields = ExtractedEnquiryFields(
        product=product,
        colour=colour,
        material=material,
        gsm=gsm,
        requested_total_units=requested_total_units,
        quantities_by_size=quantities_by_size,
        printing_choice=printing_choice,
        destination=destination,
        deadline_raw=deadline_raw,
        deadline_date=None,
    )
    return fields, evidence, warnings


def _merge_fields_and_evidence(
    prior_fields: ExtractedEnquiryFields,
    prior_evidence: list[EvidenceSpan],
    current_fields: ExtractedEnquiryFields,
    current_evidence: list[EvidenceSpan],
) -> tuple[ExtractedEnquiryFields, list[EvidenceSpan]]:
    """Merge follow-up updates onto prior fields, preferring explicit follow-up values."""
    merged_data: dict[str, Any] = prior_fields.model_dump()
    evidence_by_field: dict[str, EvidenceSpan] = {
        span.field_name: span for span in prior_evidence
    }

    for field_name, new_value in current_fields.model_dump().items():
        if new_value is not None:
            merged_data[field_name] = new_value

    for span in current_evidence:
        evidence_by_field[span.field_name] = span

    return ExtractedEnquiryFields.model_validate(merged_data), list(evidence_by_field.values())


def _filter_verified_evidence(
    evidence: list[EvidenceSpan],
    message: str,
    prior_message: str | None,
) -> list[EvidenceSpan]:
    """Keep evidence spans whose quote appears verbatim (whitespace-insensitive) in source text."""
    norm_current = " ".join(message.lower().split())
    norm_prior = " ".join((prior_message or "").lower().split())

    verified: list[EvidenceSpan] = []
    for span in evidence:
        norm_quote = " ".join(span.quote.lower().split())
        if not norm_quote:
            continue
        if span.source == "prior_message" and norm_prior and norm_quote in norm_prior:
            verified.append(span)
        elif norm_quote in norm_current or (norm_prior and norm_quote in norm_prior):
            source_resolved: Literal["current_message", "prior_message"] = (
                "current_message" if norm_quote in norm_current else "prior_message"
            )
            verified.append(span.model_copy(update={"source": source_resolved}))
    return verified


def _make_strict_json_schema(schema_node: dict[str, Any]) -> dict[str, Any]:
    """Recursively enforce additionalProperties=false and full required lists for strict mode."""
    node = dict(schema_node)
    if "$defs" in node and isinstance(node["$defs"], dict):
        node["$defs"] = {
            name: _make_strict_json_schema(def_schema)
            for name, def_schema in node["$defs"].items()
        }
    if node.get("type") == "object" and isinstance(node.get("properties"), dict):
        properties = {
            prop_name: _make_strict_json_schema(prop_schema)
            for prop_name, prop_schema in node["properties"].items()
        }
        node["properties"] = properties
        node["required"] = list(properties.keys())
        node["additionalProperties"] = False
    if "items" in node and isinstance(node["items"], dict):
        node["items"] = _make_strict_json_schema(node["items"])
    if "anyOf" in node and isinstance(node["anyOf"], list):
        node["anyOf"] = [
            _make_strict_json_schema(sub) if isinstance(sub, dict) else sub
            for sub in node["anyOf"]
        ]
    return node


class MockExtractionAdapter:
    """Deterministic offline extraction adapter for unit, integration, and CI runs."""

    provider_name = "mock"
    model_id = "mock-textile-extractor-v1"

    def extract(
        self,
        message: str,
        prior_message: str | None = None,
        simulate_timeout: bool = False,
    ) -> GatewayExtractionResult:
        """Deterministically extract structured fields without external API calls."""
        started = perf_counter()
        if simulate_timeout:
            raise ModelTimeoutError(
                "Simulated model timeout: extraction aborted before completion."
            )

        current_fields, current_evidence, current_warnings = _extract_single_text(
            message, source="current_message"
        )
        if prior_message and prior_message.strip():
            prior_fields, prior_evidence, prior_warnings = _extract_single_text(
                prior_message, source="prior_message"
            )
            fields, evidence = _merge_fields_and_evidence(
                prior_fields, prior_evidence, current_fields, current_evidence
            )
            warnings = [*prior_warnings, *current_warnings]
        else:
            fields = current_fields
            evidence = current_evidence
            warnings = current_warnings

        elapsed_ms = round((perf_counter() - started) * 1000, 2)
        return GatewayExtractionResult(
            fields=fields,
            evidence=evidence,
            warnings=warnings,
            usage=ModelUsage(
                provider=self.provider_name,
                model_id=self.model_id,
                prompt_version=EXTRACT_PROMPT_VERSION,
                input_tokens=0,
                output_tokens=0,
                total_tokens=0,
                latency_ms=elapsed_ms,
                status="success",
            ),
        )


class GroqExtractionAdapter:
    """Live LLM extraction adapter backed by the official Groq Python SDK."""

    provider_name = "groq"

    def __init__(
        self,
        api_key: str,
        model_id: str,
        timeout_seconds: float,
    ) -> None:
        if not api_key.strip():
            raise ModelGatewayError(
                "GROQ_API_KEY is missing. Set GROQ_API_KEY or switch provider to 'mock'."
            )
        self.model_id = model_id
        self._timeout_seconds = timeout_seconds
        self._client = Groq(api_key=api_key, timeout=timeout_seconds, max_retries=0)

    def _call_groq(
        self,
        user_prompt: str,
        response_format: dict[str, Any],
    ) -> Any:
        return self._client.chat.completions.create(
            model=self.model_id,
            temperature=0,
            messages=[
                {"role": "system", "content": EXTRACT_SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            response_format=cast(Any, response_format),
        )

    def extract(
        self,
        message: str,
        prior_message: str | None = None,
        simulate_timeout: bool = False,
    ) -> GatewayExtractionResult:
        """Call Groq chat completions with structured schema output and strict validation."""
        started = perf_counter()
        if simulate_timeout:
            raise ModelTimeoutError(
                f"Simulated timeout against Groq adapter ({self._timeout_seconds:.1f}s budget)."
            )

        user_prompt = build_extract_user_prompt(message=message, prior_message=prior_message)
        strict_schema = _make_strict_json_schema(LLMExtractionPayload.model_json_schema())
        json_schema_format: dict[str, Any] = {
            "type": "json_schema",
            "json_schema": {
                "name": "textile_enquiry_extraction",
                "strict": True,
                "schema": strict_schema,
            },
        }

        try:
            try:
                completion = self._call_groq(user_prompt, json_schema_format)
            except APIError as api_exc:
                # Fall back to json_object only if the configured Groq model rejects json_schema.
                if "response_format" in str(api_exc).lower() or "json_schema" in str(
                    api_exc
                ).lower():
                    completion = self._call_groq(user_prompt, {"type": "json_object"})
                else:
                    raise
        except APITimeoutError as exc:
            raise ModelTimeoutError(
                f"Groq request timed out after {self._timeout_seconds:.1f}s."
            ) from exc
        except RateLimitError as exc:
            raise ModelRateLimitError("Groq rate limit exceeded; retry shortly.") from exc
        except (APIConnectionError, APIError) as exc:
            raise ModelGatewayError(f"Groq API call failed: {exc}") from exc

        elapsed_ms = round((perf_counter() - started) * 1000, 2)
        raw_content = completion.choices[0].message.content if completion.choices else None
        if not raw_content:
            raise ModelSchemaError("Groq returned an empty completion payload.")

        try:
            payload = LLMExtractionPayload.model_validate_json(raw_content)
        except ValidationError as exc:
            raise ModelSchemaError(f"Groq JSON output failed schema validation: {exc}") from exc

        usage_obj = getattr(completion, "usage", None)
        input_tokens = int(getattr(usage_obj, "prompt_tokens", 0) or 0)
        output_tokens = int(getattr(usage_obj, "completion_tokens", 0) or 0)
        total_tokens = int(getattr(usage_obj, "total_tokens", input_tokens + output_tokens) or 0)

        verified_evidence = _filter_verified_evidence(
            payload.evidence, message=message, prior_message=prior_message
        )

        return GatewayExtractionResult(
            fields=payload.to_domain_fields(),
            evidence=verified_evidence,
            warnings=payload.warnings,
            usage=ModelUsage(
                provider=self.provider_name,
                model_id=self.model_id,
                prompt_version=EXTRACT_PROMPT_VERSION,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                total_tokens=total_tokens,
                latency_ms=elapsed_ms,
                status="success",
            ),
        )


def build_llm_adapter(
    settings: Settings,
    provider_override: Literal["mock", "groq"] | None = None,
) -> ExtractionAdapter:
    """Instantiate the requested extraction adapter from runtime settings."""
    selected = provider_override or settings.model_provider
    if selected == "mock":
        return MockExtractionAdapter()
    if selected == "groq":
        return GroqExtractionAdapter(
            api_key=settings.groq_api_key,
            model_id=settings.groq_model,
            timeout_seconds=settings.model_timeout_seconds,
        )
    raise ModelGatewayError(f"Unsupported model provider: {selected}")
