"""Versioned 10-class intent dataset loader with leak & Module 09 isolation checks."""

from __future__ import annotations

import hashlib
import json
from typing import Any, cast

from apps.api.config import PROJECT_ROOT
from apps.api.intent_routing.schemas import IntentDatasetManifestResponse, IntentLabel

INTENT_DATASET_DIR = PROJECT_ROOT / "evals" / "intent_v1"
EVALS_DIR = PROJECT_ROOT / "evals"

INTENT_LABELS: tuple[IntentLabel, ...] = (
    "product_enquiry",
    "quotation",
    "order_tracking",
    "complaint",
    "refund",
    "technical_support",
    "payment",
    "general_question",
    "spam",
    "unknown",
)

SENSITIVE_ESCALATION_LABELS: tuple[IntentLabel, ...] = ("complaint", "refund", "unknown")


def _normalize_text(text: str) -> str:
    return " ".join(text.lower().strip().split())


def compute_intent_dataset_hashes() -> dict[str, str]:
    """Compute runtime SHA-256 hashes of train/val/test JSONL splits and class rules."""
    hashes: dict[str, str] = {}
    for fname in ("train.jsonl", "val.jsonl", "test.jsonl"):
        p = INTENT_DATASET_DIR / fname
        if p.exists():
            hashes[fname] = hashlib.sha256(p.read_bytes()).hexdigest()
    return hashes


def load_split_records(split: str) -> list[dict[str, Any]]:
    """Load records from train, val, or test JSONL file."""
    path = INTENT_DATASET_DIR / f"{split}.jsonl"
    if not path.exists():
        raise FileNotFoundError(f"Intent split file missing: {path}")
    rows: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(cast(dict[str, Any], json.loads(line)))
    return rows


def verify_intent_split_integrity() -> tuple[bool, bool]:
    """Verify (1) zero template/conversation/text leakage across splits, (2) M09 isolation."""
    train = load_split_records("train")
    val = load_split_records("val")
    test = load_split_records("test")

    for key in ("template_family", "conversation_group"):
        tr_s = {str(r[key]) for r in train}
        va_s = {str(r[key]) for r in val}
        te_s = {str(r[key]) for r in test}
        if not (tr_s.isdisjoint(va_s) and tr_s.isdisjoint(te_s) and va_s.isdisjoint(te_s)):
            raise ValueError(f"Leakage detected across splits on {key}.")

    all_texts = [_normalize_text(str(r["text"])) for r in (*train, *val, *test)]
    if len(all_texts) != len(set(all_texts)):
        raise ValueError("Duplicate messages detected inside intent dataset.")

    # Verify zero overlap with Module 09 held-out/dev suites
    m09_texts: set[str] = set()
    for fname in ("suite_v1.json", "dev_tuning_v1.json"):
        p = EVALS_DIR / fname
        if p.exists():
            payload = cast(dict[str, Any], json.loads(p.read_text(encoding="utf-8")))
            for case in payload.get("cases", []):
                m09_texts.add(_normalize_text(str(case["message"])))
    if not set(all_texts).isdisjoint(m09_texts):
        raise ValueError("Intent dataset overlaps with Module 09 workflow eval messages.")

    return True, True


def get_intent_dataset_manifest() -> IntentDatasetManifestResponse:
    """Return validated dataset manifest, hashes, and class definitions."""
    manifest_path = INTENT_DATASET_DIR / "manifest.json"
    raw = cast(dict[str, Any], json.loads(manifest_path.read_text(encoding="utf-8")))
    split_ok, m09_ok = verify_intent_split_integrity()
    live_hashes = compute_intent_dataset_hashes()
    return IntentDatasetManifestResponse(
        dataset_name=str(raw["dataset_name"]),
        dataset_version=str(raw["dataset_version"]),
        total_examples=int(raw["total_examples"]),
        split_counts={str(k): int(v) for k, v in raw["split_counts"].items()},
        labels=list(INTENT_LABELS),
        sensitive_escalation_labels=list(SENSITIVE_ESCALATION_LABELS),
        reviewed_samples_per_class=int(raw["reviewed_samples_per_class"]),
        module09_isolation_verified=m09_ok,
        split_leakage_verified=split_ok,
        file_hashes=live_hashes,
        class_definitions=cast(dict[str, Any], raw["class_definitions"]),
    )
