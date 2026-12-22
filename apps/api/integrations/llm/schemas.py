"""Typed extraction payload and gateway result schemas."""

from typing import Literal

from pydantic import BaseModel, Field

from apps.api.enquiries.schemas import EvidenceSpan, ExtractedEnquiryFields, ModelUsage


class SizeQuantityItem(BaseModel):
    """Strict-schema-compatible size + quantity pair for structured LLM output."""

    size: str = Field(description="Garment size code such as XS, S, M, L, XL, XXL.")
    quantity: int = Field(gt=0, description="Positive integer piece count for this size.")


class LLMExtractionPayload(BaseModel):
    """Wire schema returned by LLM adapters before domain normalization."""

    product: str | None = None
    colour: str | None = None
    material: str | None = None
    gsm: int | None = Field(default=None, gt=0)
    requested_total_units: int | None = Field(default=None, gt=0)
    size_quantities: list[SizeQuantityItem] = []
    printing_choice: str | None = None
    destination: str | None = None
    deadline_raw: str | None = None
    notes: str | None = None
    warnings: list[str] = []
    evidence: list[EvidenceSpan] = []

    def to_domain_fields(self) -> ExtractedEnquiryFields:
        """Convert wire schema into normalized domain fields."""
        qty_map: dict[str, int] | None = None
        if self.size_quantities:
            qty_map = {}
            for item in self.size_quantities:
                key = item.size.strip().upper()
                qty_map[key] = qty_map.get(key, 0) + item.quantity

        return ExtractedEnquiryFields(
            product=self.product,
            colour=self.colour,
            material=self.material,
            gsm=self.gsm,
            requested_total_units=self.requested_total_units,
            quantities_by_size=qty_map,
            printing_choice=self.printing_choice,
            destination=self.destination,
            deadline_raw=self.deadline_raw,
            deadline_date=None,
            notes=self.notes,
        )


class GatewayExtractionResult(BaseModel):
    """Combined result returned by any LLMGateway extraction adapter."""

    fields: ExtractedEnquiryFields
    evidence: list[EvidenceSpan] = []
    warnings: list[str] = []
    usage: ModelUsage


class ModelGatewayError(Exception):
    """Base error for model gateway failures."""

    code: str = "MODEL_ERROR"
    usage_status: Literal["timeout", "rate_limited", "schema_error", "error"] = "error"


class ModelTimeoutError(ModelGatewayError):
    """Raised when an LLM extraction call exceeds its timeout budget."""

    code = "MODEL_TIMEOUT"
    usage_status = "timeout"


class ModelRateLimitError(ModelGatewayError):
    """Raised when an upstream LLM provider rate-limits requests."""

    code = "MODEL_RATE_LIMITED"
    usage_status = "rate_limited"


class ModelSchemaError(ModelGatewayError):
    """Raised when an LLM output fails structured schema validation."""

    code = "MODEL_SCHEMA_ERROR"
    usage_status = "schema_error"
