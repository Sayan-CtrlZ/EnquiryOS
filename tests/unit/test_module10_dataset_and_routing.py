"""Unit tests for Module 10 10-class intent dataset isolation and confidence routing."""

from __future__ import annotations

from apps.api.intent_routing.dataset import (
    INTENT_LABELS,
    SENSITIVE_ESCALATION_LABELS,
    get_intent_dataset_manifest,
    load_split_records,
    verify_intent_split_integrity,
)
from apps.api.intent_routing.models import CandidatePredictionBatch, compute_classification_metrics
from apps.api.intent_routing.service import tune_threshold_on_validation


def test_intent_dataset_has_1500_examples_70_15_15_and_no_leakage() -> None:
    split_ok, m09_ok = verify_intent_split_integrity()
    assert split_ok is True
    assert m09_ok is True

    manifest = get_intent_dataset_manifest()
    assert manifest.total_examples == 1500
    assert manifest.split_counts == {"train": 1050, "val": 220, "test": 230}
    assert set(manifest.labels) == set(INTENT_LABELS)
    assert len(manifest.labels) == 10
    assert set(manifest.sensitive_escalation_labels) == {"complaint", "refund", "unknown"}
    assert manifest.reviewed_samples_per_class >= 5
    assert {"train.jsonl", "val.jsonl", "test.jsonl"} <= set(manifest.file_hashes.keys())


def test_every_intent_class_has_balanced_representation_and_hinglish_slices() -> None:
    for split, expected_per_class in (("train", 105), ("val", 22), ("test", 23)):
        rows = load_split_records(split)
        for lbl in INTENT_LABELS:
            subset = [r for r in rows if r["label"] == lbl]
            assert len(subset) == expected_per_class, (split, lbl)
            assert any(r["language"] == "hinglish" for r in subset), (split, lbl)


def test_validation_threshold_tuner_selects_valid_tau() -> None:
    val_rows = load_split_records("val")[:10]
    preds = [str(r["label"]) for r in val_rows]
    confs = [0.91 if i % 2 == 0 else 0.58 for i in range(len(val_rows))]
    batch = CandidatePredictionBatch(
        model_id="tfidf_logreg",
        display_name="Test",
        val_preds=preds,
        val_confs=confs,
        test_preds=[],
        test_confs=[],
        test_latencies_ms=[],
        warmup_ms=0.1,
        checkpoint_path=None,
    )
    tau = tune_threshold_on_validation(batch, preds, val_rows)
    assert 0.50 <= tau <= 0.85
    assert "complaint" in SENSITIVE_ESCALATION_LABELS

    metrics = compute_classification_metrics(preds, preds, [str(r["language"]) for r in val_rows])
    assert metrics["weighted_f1"] >= 0.99
