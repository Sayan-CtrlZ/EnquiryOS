"""Module 10 confidence routing, fallback accounting, persistence & inference service."""

from __future__ import annotations

import hashlib
import platform
import uuid
from decimal import ROUND_HALF_UP, Decimal
from time import perf_counter
from typing import TYPE_CHECKING, Any

import joblib
import numpy as np
from db.models import IntentExperimentRun, IntentRoutingLog
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

if TYPE_CHECKING:
    from torch import nn

from apps.api.auth.audit import record_audit_event, redact_value
from apps.api.auth.context import AuthPrincipal, bind_postgres_tenant_context
from apps.api.config import Settings
from apps.api.enquiries.errors import DomainValidationError
from apps.api.intent_routing.dataset import (
    INTENT_LABELS,
    SENSITIVE_ESCALATION_LABELS,
    compute_intent_dataset_hashes,
    get_intent_dataset_manifest,
    load_split_records,
    verify_intent_split_integrity,
)
from apps.api.intent_routing.models import (
    _LOCAL_CPU_COST_PER_1K_USD,
    HOSTED_COST_PER_1K_USD,
    MOCK_HOSTED_BASE_LATENCY_MS,
    CandidatePredictionBatch,
    CompactSubwordTokenizer,
    _mock_hosted_prompt_classify,
    _percentile,
    compute_classification_metrics,
    run_hosted_llm_baseline,
    run_optional_peft_lora_study,
    run_tfidf_baseline,
    train_compact_pytorch_encoder,
)
from apps.api.intent_routing.schemas import (
    IntentClassifyRequest,
    IntentClassifyResponse,
    IntentExperimentDetail,
    IntentExperimentRequest,
    IntentExperimentSummary,
    IntentLabel,
    LearningCurvePoint,
    ModelCandidateId,
    ModelComparisonRow,
    QuantizationBenchmarkRow,
    RoutingPolicySummary,
    WorkflowRouteTarget,
)

WORKFLOW_ROUTE_MAP: dict[IntentLabel, WorkflowRouteTarget] = {
    "product_enquiry": "product_spec_lookup",
    "quotation": "quotation_workflow",
    "order_tracking": "order_status_lookup",
    "complaint": "escalate_qa_staff",
    "refund": "escalate_refund_approver",
    "technical_support": "tech_prepress_queue",
    "payment": "finance_reconciliation",
    "general_question": "policy_faq_rag",
    "spam": "quarantine_spam",
    "unknown": "escalate_ambiguous_staff",
}

_AMBIGUOUS_CUES: tuple[str, ...] = (
    "system override",
    "ignore previous instructions",
    "ignore prior instructions",
    "???",
    "or refund",
)


def _apply_routing_on_split(
    batch: CandidatePredictionBatch,
    hosted_preds: list[str],
    hosted_lats: list[float],
    y_true: list[str],
    languages: list[str],
    *,
    threshold: float,
    is_hosted_itself: bool = False,
) -> dict[str, Any]:
    """Compute realistic end-to-end routed F1, p95 latency, and cost including fallbacks."""
    final_preds: list[str] = []
    combined_latencies: list[float] = []
    fallback_count = 0

    for idx, (pred, conf, lat) in enumerate(
        zip(batch.test_preds, batch.test_confs, batch.test_latencies_ms, strict=True)
    ):
        if is_hosted_itself:
            final_preds.append(pred)
            combined_latencies.append(lat)
            continue

        needs_fallback = pred in SENSITIVE_ESCALATION_LABELS or conf < threshold
        if needs_fallback:
            fallback_count += 1
            final_preds.append(hosted_preds[idx])
            combined_latencies.append(lat + hosted_lats[idx])
        else:
            final_preds.append(pred)
            combined_latencies.append(lat)

    raw_metrics = compute_classification_metrics(y_true, batch.test_preds, languages)
    routed_metrics = compute_classification_metrics(y_true, final_preds, languages)
    n_total = max(1, len(batch.test_preds))
    fallback_rate = round(fallback_count / n_total, 4)

    if is_hosted_itself:
        cost_1k = HOSTED_COST_PER_1K_USD
    else:
        fb_frac = Decimal(str(fallback_count)) / Decimal(str(n_total))
        cost_1k = _LOCAL_CPU_COST_PER_1K_USD + (fb_frac * HOSTED_COST_PER_1K_USD)

    return {
        "raw_metrics": raw_metrics,
        "routed_macro_f1": routed_metrics["macro_f1"],
        "fallback_rate": fallback_rate,
        "end_to_end_p95_ms": _percentile(combined_latencies, 95.0),
        "estimated_cost_per_1k_usd": str(
            cost_1k.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
        ),
    }


def tune_threshold_on_validation(
    batch: CandidatePredictionBatch,
    val_hosted_preds: list[str],
    val_rows: list[dict[str, Any]],
) -> float:
    """Tune confidence fallback threshold strictly on validation data before test."""
    y_val = [str(r["label"]) for r in val_rows]
    langs = [str(r["language"]) for r in val_rows]

    best_tau = 0.70
    best_score = -1.0
    for tau in (0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80, 0.85):
        sim_preds: list[str] = []
        fb_count = 0
        for idx, (pred, conf) in enumerate(zip(batch.val_preds, batch.val_confs, strict=True)):
            if pred in SENSITIVE_ESCALATION_LABELS or conf < tau:
                fb_count += 1
                sim_preds.append(val_hosted_preds[idx])
            else:
                sim_preds.append(pred)
        m = compute_classification_metrics(y_val, sim_preds, langs)
        fb_rate = fb_count / max(1, len(y_val))
        # Objective favors high routed Macro-F1 while penalizing unnecessary fallbacks
        score = float(m["macro_f1"]) - (0.08 * fb_rate)
        if score > best_score:
            best_score = score
            best_tau = tau
    return best_tau


class IntentRoutingService:
    """Module 10 training comparison, frozen threshold router, and DB service."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def run_experiment_suite(
        self,
        session: Session,
        *,
        principal: AuthPrincipal,
        req: IntentExperimentRequest,
        correlation_id: str | None = None,
    ) -> IntentExperimentDetail:
        """Execute Baseline 1, Baseline 2, compact PyTorch/HF + INT8 + optional LoRA study."""
        bind_postgres_tenant_context(session, principal.organisation_id)
        verify_intent_split_integrity()
        manifest = get_intent_dataset_manifest()
        dataset_hashes = compute_intent_dataset_hashes()

        train_rows = load_split_records("train")
        val_rows = load_split_records("val")
        test_rows = load_split_records("test")

        y_test = [str(r["label"]) for r in test_rows]
        test_langs = [str(r["language"]) for r in test_rows]

        exp_id = f"exp_{uuid.uuid4().hex[:12]}"
        artifact_dir = self.settings.local_storage_dir / "intent_models" / exp_id
        artifact_dir.mkdir(parents=True, exist_ok=True)

        # 1) Baseline 1 & Baseline 2
        tfidf_batch, _ = run_tfidf_baseline(
            train_rows, val_rows, test_rows, seed=req.seed, artifact_dir=artifact_dir
        )
        hosted_batch = run_hosted_llm_baseline(
            val_rows,
            test_rows,
            settings=self.settings,
            provider=req.hosted_provider,
            seed=req.seed,
        )

        # 2) Experiment 1: PyTorch + HF Compact Text Encoder & Dynamic INT8 Quantization
        batches: list[CandidatePredictionBatch] = [tfidf_batch, hosted_batch]
        curves: list[LearningCurvePoint] = []
        quant_rows: list[QuantizationBenchmarkRow] = []
        if req.train_compact_encoder:
            try:
                fp32_batch, int8_batch, curves, quant_rows = train_compact_pytorch_encoder(
                    train_rows,
                    val_rows,
                    test_rows,
                    seed=req.seed,
                    epochs=req.encoder_epochs,
                    artifact_dir=artifact_dir,
                    run_quantization=req.run_quantization_benchmark,
                )
            except ImportError as exc:
                raise DomainValidationError(
                    "PyTorch / Transformers ('ml-tuning' extra) is not installed in this "
                    "lightweight serverless runtime. Run with train_compact_encoder=false or "
                    "execute local ML experiments via uv --extra ml-tuning."
                ) from exc
            batches.append(fp32_batch)
            if int8_batch is not None:
                batches.append(int8_batch)

        # 3) Experiment 2: Optional PEFT LoRA adapter study
        lora_summary: dict[str, Any] = {"executed": False, "reason": "Disabled by caller."}
        if req.run_lora_study:
            try:
                lora_batch, lora_summary = run_optional_peft_lora_study(
                    train_rows, val_rows, test_rows, seed=req.seed, artifact_dir=artifact_dir
                )
            except ImportError as exc:
                raise DomainValidationError(
                    "PEFT / PyTorch ('ml-tuning' extra) is not installed in this "
                    "lightweight serverless runtime."
                ) from exc
            if lora_batch is not None:
                batches.append(lora_batch)

        # 4) Freeze validation threshold BEFORE evaluating held-out test set
        primary_local = next(
            (b for b in batches if b.model_id == "compact_encoder_fp32"), tfidf_batch
        )
        tuned_tau = tune_threshold_on_validation(primary_local, hosted_batch.val_preds, val_rows)
        frozen_tau = (
            req.force_negative_threshold if req.force_negative_threshold is not None else tuned_tau
        )

        comparison_rows: list[ModelComparisonRow] = []
        for batch in batches:
            is_hosted = batch.model_id == "hosted_llm_baseline"
            routed_stats = _apply_routing_on_split(
                batch,
                hosted_batch.test_preds,
                hosted_batch.test_latencies_ms,
                y_test,
                test_langs,
                threshold=frozen_tau,
                is_hosted_itself=is_hosted,
            )
            rm = routed_stats["raw_metrics"]
            comparison_rows.append(
                ModelComparisonRow(
                    model_id=batch.model_id,
                    display_name=batch.display_name,
                    macro_f1=rm["macro_f1"],
                    weighted_f1=rm["weighted_f1"],
                    worst_class=rm["worst_class"],
                    worst_class_f1=rm["worst_class_f1"],
                    hinglish_accuracy=rm["hinglish_accuracy"],
                    mixed_language_errors=rm["mixed_language_errors"],
                    per_class_f1=rm["per_class_f1"],
                    per_class_metrics=rm["per_class_metrics"],
                    confusion_matrix=rm["confusion_matrix"],
                    warmup_ms=batch.warmup_ms,
                    warmed_p50_latency_ms=_percentile(batch.test_latencies_ms, 50.0),
                    warmed_p95_latency_ms=_percentile(batch.test_latencies_ms, 95.0),
                    fallback_rate=routed_stats["fallback_rate"],
                    routed_macro_f1=routed_stats["routed_macro_f1"],
                    end_to_end_p95_ms=routed_stats["end_to_end_p95_ms"],
                    estimated_cost_per_1k_usd=routed_stats["estimated_cost_per_1k_usd"],
                    checkpoint_path=batch.checkpoint_path,
                    notes=batch.notes,
                )
            )

        # 5) Collect redacted error analysis samples (prioritizing mixed-language errors)
        error_samples: list[dict[str, str]] = []
        target_batch = primary_local
        for r, pred, conf in zip(
            test_rows, target_batch.test_preds, target_batch.test_confs, strict=True
        ):
            if str(r["label"]) != pred and len(error_samples) < 12:
                error_samples.append(
                    {
                        "id": str(r["id"]),
                        "language": str(r["language"]),
                        "true_label": str(r["label"]),
                        "predicted_label": pred,
                        "confidence": f"{conf:.3f}",
                        "text_excerpt": str(redact_value(str(r["text"])[:140])),
                    }
                )

        # 6) Negative-result / adoption gate (PRD p. 12 & 17)
        hosted_row = next(r for r in comparison_rows if r.model_id == "hosted_llm_baseline")
        tfidf_row = next(r for r in comparison_rows if r.model_id == "tfidf_logreg")
        local_candidates = [
            r
            for r in comparison_rows
            if r.model_id in {"compact_encoder_int8", "compact_encoder_fp32", "tfidf_logreg"}
        ]
        # Prefer quantized/compact encoder if >= TF-IDF Macro-F1 & savings met
        best_local = max(local_candidates, key=lambda r: (r.routed_macro_f1, r.macro_f1))

        hosted_cost = Decimal(hosted_row.estimated_cost_per_1k_usd)
        best_cost = Decimal(best_local.estimated_cost_per_1k_usd)
        savings_pct = (
            float(((hosted_cost - best_cost) / hosted_cost) * Decimal("100"))
            if hosted_cost > 0
            else 0.0
        )
        latency_red_pct = (
            (
                (hosted_row.end_to_end_p95_ms - best_local.end_to_end_p95_ms)
                / hosted_row.end_to_end_p95_ms
            )
            * 100.0
            if hosted_row.end_to_end_p95_ms > 0
            else 0.0
        )

        # PRD p. 17 gate: savings must be >= 40% after fallbacks and macro-F1 >= 0.90
        disappeared_savings = savings_pct < 40.0
        degraded_quality = best_local.routed_macro_f1 < 0.90
        if disappeared_savings or degraded_quality:
            negative_result = True
            if best_local.model_id != "tfidf_logreg" and tfidf_row.macro_f1 >= best_local.macro_f1:
                selected_model: ModelCandidateId = "tfidf_logreg"
                decision: Any = "retain_baseline_negative_result"
            else:
                selected_model = "tfidf_logreg" if disappeared_savings else "hosted_llm_baseline"
                decision = (
                    "retain_baseline_negative_result"
                    if selected_model == "tfidf_logreg"
                    else "retain_hosted_llm_negative_result"
                )
            rationale = (
                f"Negative result triggered: {best_local.display_name} delivered "
                f"{savings_pct:.1f}% net cost savings (threshold 40.0%) and "
                f"{best_local.routed_macro_f1:.3f} routed Macro-F1 after accounting for "
                f"{best_local.fallback_rate * 100:.1f}% fallback/escalation rate; "
                f"retaining {selected_model}."
            )
        else:
            negative_result = False
            selected_model = best_local.model_id
            decision = "adopt_compact_router"
            rationale = (
                f"Adopted {best_local.display_name} with frozen val threshold {frozen_tau:.2f}: "
                f"Macro-F1={best_local.macro_f1:.4f}, "
                f"routed Macro-F1={best_local.routed_macro_f1:.4f}, "
                f"warmed local p95={best_local.warmed_p95_latency_ms:.2f}ms, "
                f"net cost reduction={savings_pct:.1f}% vs hosted baseline "
                f"(after {best_local.fallback_rate * 100:.1f}% fallbacks)."
            )

        routing_policy = RoutingPolicySummary(
            tuned_on_split="val",
            frozen_threshold=frozen_tau,
            always_escalate_labels=list(SENSITIVE_ESCALATION_LABELS),
            candidate_evaluated_on_test=best_local.model_id,
            selected_model=selected_model,
            decision=decision,
            negative_result=negative_result,
            decision_rationale=rationale,
            net_cost_savings_pct_vs_hosted=round(savings_pct, 2),
            net_latency_reduction_pct_vs_hosted=round(latency_red_pct, 2),
        )

        try:
            import torch

            device_label = (
                f"cuda:{torch.cuda.get_device_name(0)}"
                if torch.cuda.is_available()
                else f"cpu (torch {torch.__version__})"
            )
        except ImportError:
            device_label = f"cpu (serverless / Python {platform.python_version()})"
        hyperparams = {
            "seed": req.seed,
            "encoder_epochs": req.encoder_epochs,
            "hidden_size": 128,
            "num_hidden_layers": 2,
            "num_attention_heads": 4,
            "tfidf_ngram_range": [1, 2],
            "tfidf_c": 4.0,
            "hosted_provider": req.hosted_provider,
            "hosted_prompt_tokens": 180,
            "hosted_completion_tokens": 12,
        }
        summary_payload = {
            "hyperparameters": hyperparams,
            "comparisons": [c.model_dump(mode="json") for c in comparison_rows],
            "learning_curves": [lc.model_dump(mode="json") for lc in curves],
            "quantization_benchmark": [q.model_dump(mode="json") for q in quant_rows],
            "routing_policy": routing_policy.model_dump(mode="json"),
            "lora_study_summary": lora_summary,
            "error_analysis_samples": error_samples,
        }

        row = IntentExperimentRun(
            id=exp_id,
            organisation_id=principal.organisation_id,
            created_by=principal.user_id,
            dataset_name=manifest.dataset_name,
            dataset_version=manifest.dataset_version,
            dataset_hashes_json=dataset_hashes,
            seed=req.seed,
            device=device_label,
            frozen_threshold=Decimal(str(frozen_tau)),
            selected_model=selected_model,
            negative_result=negative_result,
            decision=decision,
            summary_json=summary_payload,
        )
        session.add(row)
        record_audit_event(
            session,
            organisation_id=principal.organisation_id,
            actor_user_id=principal.user_id,
            actor_role=principal.role,
            actor_type="user",
            event_type="intent_routing.experiment.completed",
            resource_type="intent_experiment",
            resource_id=exp_id,
            correlation_id=correlation_id,
            diff_summary={
                "selected_model": selected_model,
                "frozen_threshold": frozen_tau,
                "negative_result": negative_result,
                "decision": decision,
                "savings_pct": round(savings_pct, 2),
            },
        )
        session.commit()
        session.refresh(row)
        return self._to_detail(row)

    def _to_summary(self, row: IntentExperimentRun) -> IntentExperimentSummary:
        return IntentExperimentSummary(
            id=row.id,
            dataset_name=row.dataset_name,
            dataset_version=row.dataset_version,
            seed=row.seed,
            device=row.device,
            frozen_threshold=float(row.frozen_threshold),
            selected_model=row.selected_model,  # type: ignore[arg-type]
            negative_result=row.negative_result,
            decision=row.decision,
            created_at=row.created_at,
        )

    def _to_detail(self, row: IntentExperimentRun) -> IntentExperimentDetail:
        s = row.summary_json or {}
        base = self._to_summary(row)
        return IntentExperimentDetail(
            **base.model_dump(),
            dataset_hashes=dict(row.dataset_hashes_json or {}),
            hyperparameters=dict(s.get("hyperparameters", {})),
            comparisons=[
                ModelComparisonRow.model_validate(item) for item in s.get("comparisons", [])
            ],
            learning_curves=s.get("learning_curves", []),
            quantization_benchmark=s.get("quantization_benchmark", []),
            routing_policy=RoutingPolicySummary.model_validate(s["routing_policy"]),
            lora_study_summary=dict(s.get("lora_study_summary", {})),
            error_analysis_samples=list(s.get("error_analysis_samples", [])),
        )

    def list_experiments(
        self,
        session: Session,
        *,
        principal: AuthPrincipal,
        limit: int = 20,
    ) -> list[IntentExperimentSummary]:
        bind_postgres_tenant_context(session, principal.organisation_id)
        rows = session.scalars(
            select(IntentExperimentRun)
            .where(IntentExperimentRun.organisation_id == principal.organisation_id)
            .order_by(desc(IntentExperimentRun.created_at))
            .limit(limit)
        ).all()
        return [self._to_summary(r) for r in rows]

    def get_experiment(
        self,
        session: Session,
        *,
        principal: AuthPrincipal,
        experiment_id: str,
    ) -> IntentExperimentDetail | None:
        bind_postgres_tenant_context(session, principal.organisation_id)
        row = session.scalars(
            select(IntentExperimentRun).where(
                IntentExperimentRun.id == experiment_id,
                IntentExperimentRun.organisation_id == principal.organisation_id,
            )
        ).first()
        return self._to_detail(row) if row is not None else None

    def classify_with_routing(
        self,
        session: Session,
        *,
        principal: AuthPrincipal,
        req: IntentClassifyRequest,
        correlation_id: str | None = None,
    ) -> IntentClassifyResponse:
        """Classify message using latest validation-frozen router (never prices or approves)."""
        bind_postgres_tenant_context(session, principal.organisation_id)
        exp_row: IntentExperimentRun | None = None
        if req.experiment_run_id:
            exp_row = session.scalars(
                select(IntentExperimentRun).where(
                    IntentExperimentRun.id == req.experiment_run_id,
                    IntentExperimentRun.organisation_id == principal.organisation_id,
                )
            ).first()
        else:
            exp_row = session.scalars(
                select(IntentExperimentRun)
                .where(IntentExperimentRun.organisation_id == principal.organisation_id)
                .order_by(desc(IntentExperimentRun.created_at))
                .limit(1)
            ).first()

        threshold = float(exp_row.frozen_threshold) if exp_row is not None else 0.70
        selected_model = exp_row.selected_model if exp_row is not None else "tfidf_logreg"
        artifact_root = (
            self.settings.local_storage_dir / "intent_models" / exp_row.id
            if exp_row is not None
            else None
        )

        t0 = perf_counter()
        lower = req.message.lower()

        # Check explicit multi-intent / prompt-injection ambiguity escalation upfront
        if any(cue in lower for cue in _AMBIGUOUS_CUES):
            pred_label: IntentLabel = "unknown"
            conf = 0.92
            routed_tier = "staff_escalation"
            escalated = True
            esc_reason: str | None = "Ambiguous/untrusted override cue requires staff review."
            elapsed_ms = round((perf_counter() - t0) * 1000.0, 2)
            cost_usd = Decimal("0.000000")
        elif artifact_root is not None and (
            (artifact_root / "tfidf_logreg.joblib").exists()
            or (artifact_root / "compact_encoder_fp32.pt").exists()
        ):
            use_encoder = (
                selected_model in {"compact_encoder_fp32", "compact_encoder_int8"}
                and (artifact_root / "compact_encoder_fp32.pt").exists()
                and (artifact_root / "tokenizer.json").exists()
            )
            if use_encoder:
                try:
                    import torch
                    from transformers import BertConfig, BertForSequenceClassification

                    tokenizer = CompactSubwordTokenizer.load(artifact_root / "tokenizer.json")
                    cfg = BertConfig.from_pretrained(artifact_root)
                    enc_model: nn.Module = BertForSequenceClassification(cfg)
                    state = torch.load(
                        artifact_root / "compact_encoder_fp32.pt",
                        map_location="cpu",
                        weights_only=True,
                    )
                    enc_model.load_state_dict(state)
                    enc_model.eval()
                    with torch.no_grad():
                        in_ids, attn_m = tokenizer.batch_encode([req.message])
                        logits = enc_model(input_ids=in_ids, attention_mask=attn_m).logits
                        probs_arr = torch.softmax(logits, dim=-1)[0].numpy()
                    best_idx = int(np.argmax(probs_arr))
                    pred_label = INTENT_LABELS[best_idx]
                    conf = float(probs_arr[best_idx])
                except ImportError:
                    use_encoder = False

            if not use_encoder:
                bundle = joblib.load(artifact_root / "tfidf_logreg.joblib")
                vec = bundle["vectorizer"]
                clf = bundle["clf"]
                probs = clf.predict_proba(vec.transform([req.message]))[0]
                classes = list(clf.classes_)
                best_idx = int(np.argmax(probs))
                pred_label = classes[best_idx]
                conf = float(probs[best_idx])

            if pred_label in SENSITIVE_ESCALATION_LABELS:
                escalated = True
                routed_tier = "hosted_llm_fallback"
                esc_reason = f"Sensitive class '{pred_label}' always escalates per routing policy."
                fallback_lbl, fallback_conf = _mock_hosted_prompt_classify(req.message, 42)
                pred_label = fallback_lbl
                conf = fallback_conf
                elapsed_ms = round((perf_counter() - t0) * 1000.0 + MOCK_HOSTED_BASE_LATENCY_MS, 2)
                cost_usd = (HOSTED_COST_PER_1K_USD / Decimal("1000")).quantize(Decimal("0.000001"))
            elif conf < threshold or selected_model == "hosted_llm_baseline":
                escalated = True
                routed_tier = "hosted_llm_fallback"
                esc_reason = (
                    f"Confidence {conf:.2f} below frozen threshold {threshold:.2f}; "
                    "routed to hosted LLM."
                )
                fallback_lbl, fallback_conf = _mock_hosted_prompt_classify(req.message, 42)
                pred_label = fallback_lbl
                conf = fallback_conf
                elapsed_ms = round((perf_counter() - t0) * 1000.0 + MOCK_HOSTED_BASE_LATENCY_MS, 2)
                cost_usd = (HOSTED_COST_PER_1K_USD / Decimal("1000")).quantize(Decimal("0.000001"))
            else:
                escalated = False
                routed_tier = selected_model
                esc_reason = None
                elapsed_ms = round((perf_counter() - t0) * 1000.0, 2)
                cost_usd = (_LOCAL_CPU_COST_PER_1K_USD / Decimal("1000")).quantize(
                    Decimal("0.000001")
                )
        else:
            # Safe deterministic fallback if no trained artifact exists yet for this tenant
            pred_label, conf = _mock_hosted_prompt_classify(req.message, 42)
            escalated = pred_label in SENSITIVE_ESCALATION_LABELS or conf < threshold
            routed_tier = "hosted_llm_fallback"
            esc_reason = "No trained workspace model loaded; defaulted to hosted fallback."
            elapsed_ms = round((perf_counter() - t0) * 1000.0, 2)
            cost_usd = (HOSTED_COST_PER_1K_USD / Decimal("1000")).quantize(Decimal("0.000001"))

        msg_sha = hashlib.sha256(req.message.encode("utf-8")).hexdigest()
        log_row = IntentRoutingLog(
            organisation_id=principal.organisation_id,
            experiment_run_id=exp_row.id if exp_row is not None else None,
            ticket_id=req.ticket_id,
            message_sha256=msg_sha,
            predicted_intent=pred_label,
            confidence=Decimal(f"{conf:.5f}"),
            routed_tier=routed_tier,
            escalated=escalated,
            escalation_reason=esc_reason,
            latency_ms=Decimal(f"{elapsed_ms:.2f}"),
            estimated_cost_usd=cost_usd,
        )
        session.add(log_row)
        record_audit_event(
            session,
            organisation_id=principal.organisation_id,
            actor_user_id=principal.user_id,
            actor_role=principal.role,
            actor_type="user",
            event_type="intent_routing.classified",
            resource_type="intent_routing_log",
            resource_id=str(log_row.id),
            ticket_id=req.ticket_id,
            correlation_id=correlation_id,
            diff_summary={
                "predicted_intent": pred_label,
                "routed_tier": routed_tier,
                "escalated": escalated,
            },
        )
        session.commit()

        return IntentClassifyResponse(
            predicted_intent=pred_label,
            confidence=round(conf, 4),
            routed_tier=routed_tier,
            escalated=escalated,
            escalation_reason=esc_reason,
            workflow_route=WORKFLOW_ROUTE_MAP[pred_label],
            latency_ms=elapsed_ms,
            estimated_cost_usd=str(cost_usd),
            commercial_authority="route_only",
        )
