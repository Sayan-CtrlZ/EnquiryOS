"""CSV product catalog loader and variant matching helpers."""

import csv
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from apps.api.quotes.schemas import CatalogProductRow

_PRODUCT_ALIASES: dict[str, str] = {
    "t-shirt": "cotton t-shirt",
    "t-shirts": "cotton t-shirt",
    "tshirt": "cotton t-shirt",
    "tshirts": "cotton t-shirt",
    "cotton t-shirt": "cotton t-shirt",
    "cotton t-shirts": "cotton t-shirt",
    "polo": "polo shirt",
    "polos": "polo shirt",
    "polo shirt": "polo shirt",
    "polo shirts": "polo shirt",
    "hoodie": "fleece hoodie",
    "hoodies": "fleece hoodie",
    "fleece hoodie": "fleece hoodie",
    "fleece hoodies": "fleece hoodie",
}


_PRODUCT_KEYWORD_MAP: tuple[tuple[tuple[str, ...], str], ...] = (
    (("t-shirt", "tshirt", "t shirt"), "cotton t-shirt"),
    (("polo",), "polo shirt"),
    (("hoodie",), "fleece hoodie"),
)


def normalize_text(value: str) -> str:
    """Normalize whitespace and casing for deterministic attribute comparison."""
    return " ".join(value.strip().lower().split())


def normalize_product_name(product: str) -> str:
    """Normalize plural/singular and adjective-prefixed product names to canonical catalog names."""
    cleaned = normalize_text(product)
    if cleaned in _PRODUCT_ALIASES:
        return _PRODUCT_ALIASES[cleaned]
    for keywords, canonical in _PRODUCT_KEYWORD_MAP:
        if any(keyword in cleaned for keyword in keywords):
            return canonical
    return cleaned.rstrip("s") if cleaned.endswith("s") else cleaned


def load_catalog(csv_path: Path) -> list[CatalogProductRow]:
    """Load product, stock, and rate rows from a CSV fixture using Decimal rates."""
    rows: list[CatalogProductRow] = []
    with csv_path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        for raw_row in reader:
            rows.append(
                CatalogProductRow(
                    sku=raw_row["sku"].strip(),
                    product_name=raw_row["product_name"].strip(),
                    colour=raw_row["colour"].strip(),
                    material=raw_row["material"].strip(),
                    gsm=int(raw_row["gsm"]),
                    size=raw_row["size"].strip().upper(),
                    available_units=int(raw_row["available_units"]),
                    unit_rate=Decimal(raw_row["unit_rate"].strip()),
                    currency=raw_row["currency"].strip().upper(),
                    rate_version=raw_row["rate_version"].strip(),
                    stock_checked_at=datetime.fromisoformat(
                        raw_row["stock_checked_at"].strip().replace("Z", "+00:00")
                    ),
                    warehouse=raw_row["warehouse"].strip(),
                )
            )
    return rows


def apply_stock_overrides(
    rows: list[CatalogProductRow],
    stock_overrides: dict[str, int] | None,
) -> list[CatalogProductRow]:
    """Return catalog rows with deterministic stock overrides applied (non-mutating).

    Keys may be ``"SKU:SIZE"`` (exact) or ``"SIZE"`` (applies to matching size).
    """
    if not stock_overrides:
        return rows

    normalized_overrides = {key.strip().upper(): value for key, value in stock_overrides.items()}
    updated: list[CatalogProductRow] = []
    for row in rows:
        sku_size_key = f"{row.sku.upper()}:{row.size.upper()}"
        override_units = normalized_overrides.get(
            sku_size_key, normalized_overrides.get(row.size.upper())
        )
        if override_units is not None:
            updated.append(row.model_copy(update={"available_units": override_units}))
        else:
            updated.append(row)
    return updated


def match_variant_rows(
    rows: list[CatalogProductRow],
    product: str,
    colour: str,
    material: str,
    gsm: int,
) -> list[CatalogProductRow]:
    """Return catalog rows matching product, colour, material, and GSM."""
    target_product = normalize_product_name(product)
    target_colour = normalize_text(colour)
    target_material = normalize_text(material)

    return [
        row
        for row in rows
        if normalize_product_name(row.product_name) == target_product
        and normalize_text(row.colour) == target_colour
        and normalize_text(row.material) == target_material
        and row.gsm == gsm
    ]
