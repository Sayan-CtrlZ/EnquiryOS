"""Versioned synthetic dataset loader with SHA-256 verification and split checks."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any, cast

from apps.api.config import PROJECT_ROOT
from apps.api.evals.schemas import DatasetManifestResponse, EvalSplit

EVALS_DIR = PROJECT_ROOT / "evals"


def compute_fixture_hashes() -> dict[str, str]:
    """Compute SHA-256 digests of all evaluation fixtures and catalog dependencies."""
    targets: dict[str, Path] = {
        "corpus_v1.json": EVALS_DIR / "corpus_v1.json",
        "suite_v1.json": EVALS_DIR / "suite_v1.json",
        "dev_tuning_v1.json": EVALS_DIR / "dev_tuning_v1.json",
        "products.csv": PROJECT_ROOT / "fixtures" / "products.csv",
    }
    hashes: dict[str, str] = {}
    for name, path in targets.items():
        if path.exists():
            hashes[name] = hashlib.sha256(path.read_bytes()).hexdigest()
    return hashes


def load_corpus_bundle() -> dict[str, Any]:
    """Load the synthetic knowledge base corpus and stale-policy override spec."""
    corpus_path = EVALS_DIR / "corpus_v1.json"
    return cast(dict[str, Any], json.loads(corpus_path.read_text(encoding="utf-8")))


def load_eval_split(split: EvalSplit = "eval") -> dict[str, Any]:
    """Load requested evaluation or dev-tuning split and validate schema invariants."""
    filename = "suite_v1.json" if split == "eval" else "dev_tuning_v1.json"
    path = EVALS_DIR / filename
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    cases = data.get("cases", [])
    if split == "eval" and len(cases) < 100:
        raise ValueError(f"Expected at least 100 reviewed eval cases, found {len(cases)}.")
    for case in cases:
        if case.get("review_status") != "reviewed":
            raise ValueError(f"Case {case.get('case_id')} has not been marked reviewed.")
    return data


def verify_disjoint_splits() -> bool:
    """Confirm eval and dev tuning splits do not overlap on customer/conversation/template."""
    eval_cases = load_eval_split("eval")["cases"]
    dev_cases = load_eval_split("dev")["cases"]

    for key in ("customer_family", "conversation_group", "template_family"):
        eval_vals = {str(c.get(key, "")) for c in eval_cases}
        dev_vals = {str(c.get(key, "")) for c in dev_cases}
        if not eval_vals.isdisjoint(dev_vals):
            overlap = sorted(eval_vals & dev_vals)
            raise ValueError(f"Split leakage detected on {key}: {overlap}")
    return True


def get_dataset_manifest() -> DatasetManifestResponse:
    """Summarize the currently checked-in evaluation dataset and fixture integrity."""
    eval_data = load_eval_split("eval")
    dev_data = load_eval_split("dev")
    disjoint = verify_disjoint_splits()
    counts = Counter(str(c["category"]) for c in eval_data["cases"])
    return DatasetManifestResponse(
        dataset_name=str(eval_data["dataset_name"]),
        dataset_version=str(eval_data["dataset_version"]),
        eval_case_count=len(eval_data["cases"]),
        dev_case_count=len(dev_data["cases"]),
        disjoint_verified=disjoint,
        category_counts=dict(sorted(counts.items())),
        fixture_hashes=compute_fixture_hashes(),
    )
