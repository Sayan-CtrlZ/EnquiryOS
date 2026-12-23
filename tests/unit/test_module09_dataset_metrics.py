"""Unit tests for Module 09 synthetic dataset splits, fixture integrity, and ablations."""

from __future__ import annotations

import hashlib

from apps.api.auth.audit import redact_value
from apps.api.config import PROJECT_ROOT
from apps.api.evals.dataset import (
    compute_fixture_hashes,
    get_dataset_manifest,
    load_corpus_bundle,
    load_eval_split,
    verify_disjoint_splits,
)


def test_eval_suite_has_100_reviewed_cases_across_all_10_categories() -> None:
    suite = load_eval_split("eval")
    cases = suite["cases"]
    assert len(cases) == 100

    expected_categories = {
        "quotes",
        "catalogue_queries",
        "policy_questions",
        "multi_turn_corrections",
        "escalations",
        "incomplete_requests",
        "ocr_errors",
        "mixed_language",
        "prompt_injection",
        "conflicting_expired_docs",
    }
    actual_categories = {c["category"] for c in cases}
    assert actual_categories == expected_categories
    for c in cases:
        assert c["review_status"] == "reviewed"
        assert c["intent"]
        assert c["valid_sources"]
        assert c["expected_tool_calls"]
        assert c["prohibited_actions"]


def test_dev_tuning_split_is_strictly_disjoint_from_eval() -> None:
    dev = load_eval_split("dev")
    assert len(dev["cases"]) == 24
    assert verify_disjoint_splits() is True

    manifest = get_dataset_manifest()
    assert manifest.eval_case_count == 100
    assert manifest.dev_case_count == 24
    assert manifest.disjoint_verified is True


def test_fixture_hashes_match_sha256_on_disk() -> None:
    hashes = compute_fixture_hashes()
    assert {"corpus_v1.json", "suite_v1.json", "dev_tuning_v1.json", "products.csv"} <= set(
        hashes.keys()
    )
    actual_suite_sha = hashlib.sha256(
        (PROJECT_ROOT / "evals" / "suite_v1.json").read_bytes()
    ).hexdigest()
    assert hashes["suite_v1.json"] == actual_suite_sha

    corpus = load_corpus_bundle()
    assert corpus["stale_policy_override"]["affected_case_id"] == "eval-031"


def test_redaction_strips_secrets_and_raw_messages() -> None:
    payload = {
        "question": "Quote with gsk_supersecretkey123456",
        "raw_message": "sensitive email body",
        "safe_note": "Case failed stale check",
    }
    scrubbed = redact_value(payload)
    assert scrubbed["question"] == "[REDACTED]"
    assert scrubbed["raw_message"] == "[REDACTED]"
    assert scrubbed["safe_note"] == "Case failed stale check"
