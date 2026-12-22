"""Pydantic v2 schemas for deterministic product catalog and draft quotations."""

from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, PlainSerializer

DecimalStr = Annotated[
    Decimal,
    PlainSerializer(lambda v: f"{v:.2f}", return_type=str, when_used="json"),
]


class CatalogProductRow(BaseModel):
    """Single SKU + size row loaded from the product catalog fixture."""

    model_config = ConfigDict(frozen=True)

    sku: str
    product_name: str
    colour: str
    material: str
    gsm: int
    size: str
    available_units: int
    unit_rate: DecimalStr
    currency: str
    rate_version: str
    stock_checked_at: datetime
    warehouse: str


class StockShortfall(BaseModel):
    """Explicit inventory shortage details for a requested SKU size."""

    sku: str
    size: str
    requested_units: int
    available_units: int
    shortfall_units: int
    warehouse: str
    checked_at: datetime


class QuoteLine(BaseModel):
    """Deterministic line item calculated from catalog records."""

    sku: str
    product_name: str
    colour: str
    material: str
    gsm: int
    size: str
    quantity: int
    available_units: int
    shortfall_units: int
    unit_rate: DecimalStr
    line_total: DecimalStr
    currency: str
    rate_version: str


class QuoteExclusions(BaseModel):
    """Charges and commitments explicitly left unconfirmed in Module 01."""

    freight: str = "Unconfirmed — excluded from goods subtotal"
    tax: str = "Unconfirmed — excluded from goods subtotal"
    delivery: str = "Unconfirmed — subject to stock check and operations approval"


class QuoteDraft(BaseModel):
    """Structured deterministic quotation output."""

    status: Literal[
        "ready",
        "blocked_incomplete",
        "blocked_stock_shortfall",
        "blocked_no_match",
        "blocked_mixed_currency",
    ]
    can_send: bool = False
    send_blocked_reason: str
    matched_sku: str | None = None
    lines: list[QuoteLine] = []
    goods_subtotal: DecimalStr | None = None
    currency: str | None = None
    exclusions: QuoteExclusions = QuoteExclusions()
    stock_checked_at: datetime | None = None
    stock_shortfalls: list[StockShortfall] = []
    notes: list[str] = []
