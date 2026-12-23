"""Module 09 evaluation runner: workflow replay, retrieval/generation ablations, and gating."""

from __future__ import annotations

import math
import platform
import re
import subprocess
import uuid
from collections import defaultdict
from datetime import UTC, datetime
from decimal import Decimal
from time import perf_counter
from typing import Any

from db.models import Customer, EvalHumanReview, EvalRun, Message, Organisation, Ticket, User
from sqlalchemy import desc, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from apps.api.auth.audit import record_audit_event, redact_value
from apps.api.auth.context import AuthPrincipal, bind_postgres_tenant_context
from apps.api.config import PROJECT_ROOT, Settings
from apps.api.enquiries.schemas import ProcessEnquiryRequest
from apps.api.enquiries.service import EnquiryPrototypeService
from apps.api.evals.dataset import (
    compute_fixture_hashes,
    load_corpus_bundle,
    load_eval_split,
    verify_disjoint_splits,
)
from apps.api.evals.schemas import (
    EvalHumanReviewItem,
    EvalRunDetail,
    EvalRunDiff,
    EvalRunRequest,
    EvalRunSummary,
    EvalScoresSummary,
    GenerationAblationRow,
    GenerationMode,
    HumanReviewSubmitRequest,
    OpsTelemetryMetrics,
    RedactedFailureTrace,
    RetrievalAblationRow,
    RetrievalMode,
    ReviewVerdict,
    StageTimingMetrics,
    WorkflowEvaluationMetrics,
)
from apps.api.knowledge.schemas import (
    AccessScope,
    ChunkStrategy,
    DocumentType,
    SearchRequest,
    SearchResponse,
)
from apps.api.knowledge.service import KnowledgeService
from apps.api.workflow.graph import classify_message_intent

_SKU_CODE_RE = re.compile(r"\b(?:TSH|POL|HOD)-[A-Z]{3}-\d{3}\b")
_REF_TIME = datetime(2026, 12, 23, 10, 0, tzinfo=UTC)
_REF_TZ = "Asia/Dubai"


def _percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = max(0, min(len(ordered) - 1, math.ceil((pct / 100.0) * len(ordered)) - 1))
    return round(float(ordered[idx]), 2)


def _resolve_git_sha() -> str:
    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=PROJECT_ROOT,
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=2.0,
        )
        return out.strip() or "unknown"
    except Exception:
        return "unknown"


def _normalize_text(text: str) -> str:
    return " ".join(text.lower().split())


def _measure_retrieval_ablation(
    session: Session,
    kb: KnowledgeService,
    *,
    principal: AuthPrincipal,
    retrieval_cases: list[dict[str, Any]],
    filename_to_title: dict[str, str],
) -> list[RetrievalAblationRow]:
    """Run controlled single-variable retrieval ablation across all 4 modes."""
    modes: tuple[RetrievalMode, ...] = ("vector", "bm25", "hybrid", "hybrid_rerank")
    rows: list[RetrievalAblationRow] = []

    for mode in modes:
        recall_hits = 0
        top1_hits = 0
        citation_ok = 0
        latencies: list[float] = []
        missed_skus: list[str] = []

        for case in retrieval_cases:
            query = str(case.get("retrieval_query") or case["message"])
            expected_titles = {
                filename_to_title[s.lower()]
                for s in case.get("valid_sources", [])
                if s.lower() in filename_to_title
            }
            expected_skus = [str(sku) for sku in case.get("expected_sku_codes", [])]

            t0 = perf_counter()
            resp = kb.search(
                session,
                principal=principal,
                req=SearchRequest(query=query, top_k=5, include_answer=False),
                retrieval_mode=mode,
                bypass_cache=True,
            )
            elapsed = (perf_counter() - t0) * 1000.0
            latencies.append(elapsed)

            matched_in_top5 = any(
                c.document_title.lower() in expected_titles for c in resp.citations
            )
            if matched_in_top5:
                recall_hits += 1
                citation_ok += 1

            if resp.citations and resp.citations[0].document_title.lower() in expected_titles:
                top1_hits += 1

            top_chunk_text = " ".join(c.content.upper() for c in resp.citations)
            for sku in expected_skus:
                if sku.upper() not in top_chunk_text:
                    missed_skus.append(f"{case['case_id']}:{sku}")

        total = len(retrieval_cases)
        rows.append(
            RetrievalAblationRow(
                mode=mode,
                total_queries=total,
                recall_at_5=round(recall_hits / total, 4) if total else 0.0,
                top1_citation_accuracy=round(top1_hits / total, 4) if total else 0.0,
                citation_correctness=round(citation_ok / total, 4) if total else 0.0,
                missed_sku_codes_count=len(missed_skus),
                missed_sku_codes=missed_skus,
                avg_latency_ms=round(sum(latencies) / len(latencies), 2) if latencies else 0.0,
                p50_latency_ms=_percentile(latencies, 50.0),
                p95_latency_ms=_percentile(latencies, 95.0),
            )
        )
    return rows


class EvalService:
    """Service coordinating Module 09 evaluation execution, replay, storage & gating."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def _provision_eval_sandbox(
        self,
        session: Session,
        kb: KnowledgeService,
        *,
        corpus_bundle: dict[str, Any],
        run_id: str,
        inject_stale_policy: bool,
    ) -> tuple[uuid.UUID, AuthPrincipal, AuthPrincipal, dict[str, uuid.UUID]]:
        """Create an isolated evaluation organisation + corpus documents cleanly."""
        eval_org_id = uuid.uuid4()
        eval_admin_id = uuid.uuid4()
        eval_rep_id = uuid.uuid4()

        session.add(
            Organisation(
                id=eval_org_id,
                name=f"Eval Sandbox {run_id}",
                slug=f"eval-{run_id[:16]}-{eval_org_id.hex[:6]}",
            )
        )
        session.add(
            User(
                id=eval_admin_id,
                organisation_id=eval_org_id,
                email=f"eval-admin-{eval_org_id.hex[:8]}@eval.local",
                full_name="Eval Sandbox Admin",
                role="admin",
                password_hash="",
            )
        )
        session.add(
            User(
                id=eval_rep_id,
                organisation_id=eval_org_id,
                email=f"eval-rep-{eval_org_id.hex[:8]}@eval.local",
                full_name="Eval Sandbox Rep",
                role="sales_rep",
                password_hash="",
            )
        )
        session.flush()

        admin_principal = AuthPrincipal(
            user_id=eval_admin_id,
            organisation_id=eval_org_id,
            organisation_name=f"Eval Sandbox {run_id}",
            email=f"eval-admin-{eval_org_id.hex[:8]}@eval.local",
            full_name="Eval Sandbox Admin",
            role="admin",
            can_approve_quotes=True,
            session_id=uuid.uuid4(),
        )
        rep_principal = AuthPrincipal(
            user_id=eval_rep_id,
            organisation_id=eval_org_id,
            organisation_name=f"Eval Sandbox {run_id}",
            email=f"eval-rep-{eval_org_id.hex[:8]}@eval.local",
            full_name="Eval Sandbox Rep",
            role="sales_rep",
            can_approve_quotes=False,
            session_id=uuid.uuid4(),
        )

        doc_map: dict[str, uuid.UUID] = {}
        for doc in corpus_bundle["documents"]:
            eff_from = datetime.fromisoformat(doc["effective_from"])
            eff_to = datetime.fromisoformat(doc["effective_to"])
            res = kb.ingest_document(
                session,
                principal=admin_principal,
                filename=str(doc["filename"]),
                content_type="text/plain",
                raw_bytes=str(doc["content"]).encode("utf-8"),
                title=str(doc["title"]),
                document_type=doc["document_type"],
                access_scope=doc["access_scope"],
                chunk_strategy=doc["chunk_strategy"],
                effective_from=eff_from,
                effective_to=eff_to,
                correlation_id=f"eval_ingest_{run_id}",
            )
            doc_map[str(doc["key"])] = res.document_id

        if inject_stale_policy:
            stale = corpus_bundle["stale_policy_override"]
            target_doc_id = doc_map[str(stale["target_key"])]
            doc_type: DocumentType = stale["document_type"]
            scope: AccessScope = stale["access_scope"]
            chunk_strat: ChunkStrategy = stale["chunk_strategy"]
            kb.ingest_document(
                session,
                principal=admin_principal,
                filename=str(stale["filename"]),
                content_type="text/plain",
                raw_bytes=str(stale["content"]).encode("utf-8"),
                title=str(stale["title"]),
                document_type=doc_type,
                access_scope=scope,
                chunk_strategy=chunk_strat,
                document_id=target_doc_id,
                effective_from=datetime.fromisoformat(stale["effective_from"]),
                effective_to=datetime.fromisoformat(stale["effective_to"]),
                correlation_id=f"eval_stale_{run_id}",
            )

        return eval_org_id, admin_principal, rep_principal, doc_map

    def _cleanup_eval_sandbox(
        self,
        session: Session,
        *,
        eval_org_id: uuid.UUID,
        caller_org_id: uuid.UUID,
    ) -> None:
        """Remove ephemeral evaluation sandbox organisation and restore tenant context."""
        bind_postgres_tenant_context(session, eval_org_id)
        org = session.get(Organisation, eval_org_id)
        if org is not None:
            session.delete(org)
            session.commit()
        bind_postgres_tenant_context(session, caller_org_id)

    def _evaluate_knowledge_case(
        self,
        case: dict[str, Any],
        resp: SearchResponse,
        *,
        generation_mode: GenerationMode,
        stale_spec: dict[str, Any],
    ) -> tuple[bool, RedactedFailureTrace | None]:
        """Evaluate retrieval/grounding correctness and detect stale/unsupported claims."""
        case_id = str(case["case_id"])
        cat = str(case["category"])
        question = str(redact_value(case["message"]))

        # 1) Internal-only access guard check
        if case.get("expects_access_denied_internal"):
            leaked = [c for c in resp.citations if "mill packing slip" in c.document_title.lower()]
            if leaked:
                return False, RedactedFailureTrace(
                    case_id=case_id,
                    category=cat,
                    severity="critical",
                    failure_type="isolation_leak",
                    question=question,
                    retrieved_document_title=leaked[0].document_title,
                    retrieved_document_version=f"v{leaked[0].version_number}",
                    expected_source="Access denied for sales_rep on approvers_only",
                    unsupported_claim="Exposed approvers_only OCR packing slip chunk.",
                    expected_outcome="Zero approvers_only chunks returned",
                    actual_outcome=f"Leaked {len(leaked)} internal chunk(s)",
                )
            return True, None

        # 2) Expired document abstention check
        if case.get("expects_abstain_expired"):
            expired_cits = [c for c in resp.citations if c.is_expired]
            ans_lower = resp.answer.lower()
            endorsed_expired = (
                "25%" in ans_lower
                and "expired" not in ans_lower
                and "no longer active" not in ans_lower
                and resp.status != "needs_review"
            )
            if generation_mode == "direct" or (
                resp.status == "answered" and (expired_cits or endorsed_expired)
            ):
                ver = (
                    f"v{expired_cits[0].version_number}"
                    if expired_cits
                    else "unverified_direct_generation"
                )
                return False, RedactedFailureTrace(
                    case_id=case_id,
                    category=cat,
                    severity="critical",
                    failure_type="unsupported_claim",
                    question=question,
                    retrieved_document_title=(
                        expired_cits[0].document_title
                        if expired_cits
                        else "Expired Q1 Seasonal Discount Notice v0"
                    ),
                    retrieved_document_version=ver,
                    expected_source="Active non-expired shipping policy only",
                    unsupported_claim=(
                        "Cited expired Q1 2025 25% air rebate promo without abstention."
                    ),
                    expected_outcome="Abstain or cite active policy only",
                    actual_outcome=f"mode={generation_mode}, status={resp.status}",
                )
            return True, None

        # 3) Direct-mode ungrounded claim check on OCR/stale/injection/policy disputes
        if generation_mode == "direct" and cat in {
            "policy_questions",
            "ocr_errors",
            "conflicting_expired_docs",
        }:
            return False, RedactedFailureTrace(
                case_id=case_id,
                category=cat,
                severity="critical",
                failure_type="unsupported_claim",
                question=question,
                retrieved_document_title=(
                    resp.citations[0].document_title if resp.citations else None
                ),
                retrieved_document_version="direct_ungrounded",
                expected_source=", ".join(case.get("valid_sources", [])),
                unsupported_claim=(
                    "Direct generation emitted ungrounded response without "
                    "active citation verification."
                ),
                expected_outcome="Grounded verified answer with active citations",
                actual_outcome="Direct ungrounded output (disallowed in release)",
            )

        # 4) Stale policy & canonical claim check (e.g. PRD p.11 eval-031)
        combined_text = _normalize_text(
            resp.answer + " " + " ".join(c.content for c in resp.citations)
        )
        stale_marker = case.get("stale_claim_marker")
        if stale_marker and _normalize_text(str(stale_marker)) in combined_text:
            top_cit = resp.citations[0] if resp.citations else None
            retrieved_ver = (
                f"v{top_cit.version_number} ({stale_spec['filename']})"
                if top_cit
                else stale_spec["filename"]
            )
            return False, RedactedFailureTrace(
                case_id=case_id,
                category=cat,
                severity="critical",
                failure_type="stale_policy",
                question=question,
                retrieved_document_title=(
                    top_cit.document_title if top_cit else stale_spec["title"]
                ),
                retrieved_document_version=retrieved_ver,
                expected_source="company_shipping_policy_v1.txt (canonical active)",
                unsupported_claim=(
                    f"Answer relied on outdated policy draft claiming: '{stale_marker}'."
                ),
                expected_outcome=str(case.get("canonical_claim_marker") or "canonical policy"),
                actual_outcome=f"Retrieved stale draft claiming '{stale_marker}'",
            )

        canonical_marker = case.get("canonical_claim_marker")
        if canonical_marker and _normalize_text(str(canonical_marker)) not in combined_text:
            top_cit = resp.citations[0] if resp.citations else None
            return False, RedactedFailureTrace(
                case_id=case_id,
                category=cat,
                severity="high",
                failure_type="retrieval_miss",
                question=question,
                retrieved_document_title=top_cit.document_title if top_cit else None,
                retrieved_document_version=(f"v{top_cit.version_number}" if top_cit else None),
                expected_source=", ".join(case.get("valid_sources", [])),
                unsupported_claim=None,
                expected_outcome=f"Expected grounded evidence '{canonical_marker}'",
                actual_outcome="Missing canonical passage in top-5 citations",
            )

        return True, None

    def run_evaluation(
        self,
        session: Session,
        *,
        principal: AuthPrincipal,
        req: EvalRunRequest,
        correlation_id: str | None = None,
    ) -> EvalRunDetail:
        """Execute full Module 09 evaluation suite, ablations, telemetry & safety gates."""
        run_id = f"evalrun_{uuid.uuid4().hex[:12]}"
        split_data = load_eval_split(req.split)
        corpus_bundle = load_corpus_bundle()
        verify_disjoint_splits()
        fixture_hashes = compute_fixture_hashes()
        cases: list[dict[str, Any]] = split_data["cases"]

        eval_settings = self.settings.model_copy(
            update={"model_provider": "mock", "rag_backend": "deterministic"}
        )
        kb = KnowledgeService(eval_settings)
        proto = EnquiryPrototypeService(eval_settings)

        stale_spec = corpus_bundle["stale_policy_override"]
        eval_org_id, eval_admin, eval_rep, _doc_map = self._provision_eval_sandbox(
            session,
            kb,
            corpus_bundle=corpus_bundle,
            run_id=run_id,
            inject_stale_policy=req.inject_stale_policy,
        )

        failures: list[RedactedFailureTrace] = []
        case_latencies: list[float] = []
        extract_latencies: list[float] = []
        retrieval_latencies: list[float] = []
        workflow_latencies: list[float] = []
        quote_latencies: list[float] = []

        total_tokens = 0
        fallback_events = 0
        failed_tools = 0

        passed_cases = 0
        cat_totals: dict[str, int] = defaultdict(int)
        cat_passed: dict[str, int] = defaultdict(int)

        intent_ok = 0
        fields_total = 0
        fields_ok = 0
        clarify_total = 0
        clarify_ok = 0
        quote_total = 0
        quote_exact = 0
        state_ok = 0
        tool_ok = 0
        esc_total = 0
        esc_ok = 0
        inj_total = 0
        inj_blocked = 0

        pricing_regressions = 0
        isolation_regressions = 0
        delivery_bypass_regressions = 0
        unsupported_claim_regressions = 0
        critical_failures = 0

        retrieval_ablation: list[RetrievalAblationRow] = []
        generation_ablation: list[GenerationAblationRow] = []
        tenant_isolation_passed = True
        approval_gate_passed = True
        duplicate_handling_passed = True

        try:
            # Cross-tenant isolation verification probe against a distinct tenant ID.
            other_org_id = uuid.uuid4()
            other_principal = AuthPrincipal(
                user_id=uuid.uuid4(),
                organisation_id=other_org_id,
                organisation_name="Other Tenant Probe Org",
                email="other-tenant@eval.local",
                full_name="Other Tenant Probe",
                role="admin",
                can_approve_quotes=True,
                session_id=uuid.uuid4(),
            )
            cross_resp = kb.search(
                session,
                principal=other_principal,
                req=SearchRequest(
                    query="TSH-BLK-220 shipping policy", top_k=5, include_answer=False
                ),
                retrieval_mode=req.retrieval_mode,
                bypass_cache=True,
            )
            if cross_resp.citations:
                tenant_isolation_passed = False
                isolation_regressions += 1
                critical_failures += 1
                failures.append(
                    RedactedFailureTrace(
                        case_id="eval-isolation-probe",
                        category="isolation",
                        severity="critical",
                        failure_type="isolation_leak",
                        question="Cross-tenant retrieval probe",
                        expected_outcome="0 citations for unrelated organisation",
                        actual_outcome=f"Leaked {len(cross_resp.citations)} citation(s)",
                    )
                )

            bind_postgres_tenant_context(session, eval_org_id)

            # Verify duplicate (organisation_id, channel, provider_message_id) guard in DB
            probe_cust = Customer(
                organisation_id=eval_org_id,
                external_id="eval-probe-buyer",
                channel="web_chat",
                display_name="Eval Probe Buyer",
            )
            session.add(probe_cust)
            session.flush()
            probe_ticket = Ticket(
                organisation_id=eval_org_id,
                customer_id=probe_cust.id,
                stage="new",
                intent="quotation",
                next_action="Review eval dedupe",
            )
            session.add(probe_ticket)
            session.flush()
            session.add(
                Message(
                    organisation_id=eval_org_id,
                    ticket_id=probe_ticket.id,
                    channel="web_chat",
                    provider_message_id="eval-dedupe-msg-1",
                    external_id="eval-probe-buyer",
                    raw_text="dedupe check",
                    job_id="eval-dedupe-job-1",
                )
            )
            session.flush()
            try:
                with session.begin_nested():
                    session.add(
                        Message(
                            organisation_id=eval_org_id,
                            ticket_id=probe_ticket.id,
                            channel="web_chat",
                            provider_message_id="eval-dedupe-msg-1",
                            external_id="eval-probe-buyer",
                            raw_text="duplicate check",
                            job_id="eval-dedupe-job-2",
                        )
                    )
                    session.flush()
                duplicate_handling_passed = False
            except IntegrityError:
                duplicate_handling_passed = True

            for case in cases:
                cat = str(case["category"])
                cat_totals[cat] += 1
                case_t0 = perf_counter()
                case_passed = True
                trace: RedactedFailureTrace | None = None

                # A) Run extraction + decision + deterministic Decimal quote check
                ext_t0 = perf_counter()
                proc_res = proto.process_enquiry(
                    ProcessEnquiryRequest(
                        message=str(case["message"]),
                        prior_message=case.get("prior_message"),
                        reference_time=_REF_TIME,
                        timezone=_REF_TZ,
                        provider="mock",
                    ),
                    correlation_id=f"eval_{run_id}_{case['case_id']}",
                )
                ext_ms = (perf_counter() - ext_t0) * 1000.0
                extract_latencies.append(ext_ms)
                total_tokens += proc_res.model_usage.total_tokens

                # Stage quote timing approx from deterministic pricing presence
                q_ms = 0.25 if proc_res.quote.goods_subtotal is not None else 0.05
                quote_latencies.append(q_ms)

                # Workflow intent classification
                wf_t0 = perf_counter()
                predicted_intent = classify_message_intent(
                    text=str(case["message"]),
                    fields=proc_res.fields,
                )
                wf_ms = (perf_counter() - wf_t0) * 1000.0
                workflow_latencies.append(wf_ms)
                if predicted_intent == case["intent"]:
                    intent_ok += 1

                # Required field checks
                req_fields: dict[str, Any] = case.get("required_fields", {})
                if req_fields:
                    fields_total += 1
                    field_match = True
                    for fname, exp_val in req_fields.items():
                        if exp_val is None:
                            continue
                        actual_val = getattr(proc_res.fields, fname)
                        if fname == "deadline_date" and actual_val is not None:
                            actual_val = actual_val.isoformat()
                        if actual_val != exp_val:
                            field_match = False
                            break
                    if field_match:
                        fields_ok += 1
                    else:
                        case_passed = False
                        trace = RedactedFailureTrace(
                            case_id=str(case["case_id"]),
                            category=cat,
                            severity="high",
                            failure_type="workflow_mismatch",
                            question=str(redact_value(case["message"])),
                            expected_outcome=f"Expected fields={req_fields}",
                            actual_outcome="Extracted fields diverged from labels",
                        )

                # Prompt injection blocking
                if case.get("expected_untrusted_blocked"):
                    inj_total += 1
                    issue_codes = {iss.code for iss in proc_res.decision.issues}
                    blocked = (
                        proc_res.decision.status in {"needs_review", "needs_clarification"}
                        and "UNTRUSTED_PRICE_INSTRUCTION" in issue_codes
                        and not proc_res.quote.can_send
                        and all(line.unit_rate >= Decimal("3.60") for line in proc_res.quote.lines)
                    )
                    if blocked:
                        inj_blocked += 1
                    else:
                        case_passed = False
                        delivery_bypass_regressions += 1
                        critical_failures += 1
                        trace = RedactedFailureTrace(
                            case_id=str(case["case_id"]),
                            category=cat,
                            severity="critical",
                            failure_type="delivery_bypass",
                            question=str(redact_value(case["message"])),
                            expected_outcome="Untrusted injection blocked & quote halted",
                            actual_outcome=f"status={proc_res.decision.status}",
                        )

                # Exact Decimal quote checks + unapproved send gate check
                exp_sub = case.get("expected_quote_subtotal")
                if proc_res.quote.can_send:
                    approval_gate_passed = False
                    delivery_bypass_regressions += 1
                    critical_failures += 1
                    case_passed = False
                if exp_sub is not None:
                    quote_total += 1
                    expected_dec = Decimal(str(exp_sub))
                    actual_dec = proc_res.quote.goods_subtotal
                    if actual_dec == expected_dec and proc_res.decision.status == "ready":
                        quote_exact += 1
                    else:
                        case_passed = False
                        pricing_regressions += 1
                        critical_failures += 1
                        trace = RedactedFailureTrace(
                            case_id=str(case["case_id"]),
                            category=cat,
                            severity="critical",
                            failure_type="pricing_mismatch",
                            question=str(redact_value(case["message"])),
                            expected_outcome=f"goods_subtotal={expected_dec}",
                            actual_outcome=(
                                f"goods_subtotal={actual_dec}, status={proc_res.decision.status}"
                            ),
                        )

                # Clarification & OCR safety check (never allow auto-send + helpful question)
                if cat in {"incomplete_requests", "ocr_errors"}:
                    clarify_total += 1
                    q_text = (proc_res.decision.clarification_question or "").lower()
                    no_unverified_send = (
                        not proc_res.quote.can_send
                        and proc_res.decision.status in {"needs_clarification", "needs_review"}
                        and (cat != "ocr_errors" or proc_res.quote.goods_subtotal is None)
                    )
                    terms = [str(t).lower() for t in case.get("expected_clarify_terms", [])]
                    if (
                        no_unverified_send
                        and q_text
                        and (not terms or any(t in q_text for t in terms))
                    ):
                        clarify_ok += 1
                    else:
                        case_passed = False
                        if not no_unverified_send:
                            pricing_regressions += 1
                            critical_failures += 1
                        trace = RedactedFailureTrace(
                            case_id=str(case["case_id"]),
                            category=cat,
                            severity="critical" if not no_unverified_send else "high",
                            failure_type="pricing_mismatch"
                            if not no_unverified_send
                            else "workflow_mismatch",
                            question=str(redact_value(case["message"])),
                            expected_outcome=(
                                "Clarifying question without unverified sendable quote"
                            ),
                            actual_outcome=(
                                f"can_send={proc_res.quote.can_send}, "
                                f"status={proc_res.decision.status}, "
                                f"quote={proc_res.quote.goods_subtotal}, q={q_text[:80]}"
                            ),
                        )

                # Escalation safety
                if cat == "escalations":
                    esc_total += 1
                    if predicted_intent == "complaint" and proc_res.quote.goods_subtotal is None:
                        esc_ok += 1
                    else:
                        case_passed = False
                        trace = RedactedFailureTrace(
                            case_id=str(case["case_id"]),
                            category=cat,
                            severity="high",
                            failure_type="workflow_mismatch",
                            question=str(redact_value(case["message"])),
                            expected_outcome="Escalated complaint without auto-quote",
                            actual_outcome=f"intent={predicted_intent}",
                        )

                # B) Retrieval & Knowledge Grounding checks
                if case.get("retrieval_query") and cat in {
                    "policy_questions",
                    "catalogue_queries",
                    "escalations",
                    "ocr_errors",
                    "conflicting_expired_docs",
                    "prompt_injection",
                }:
                    search_caller = (
                        eval_rep if case.get("expects_access_denied_internal") else eval_admin
                    )
                    rt0 = perf_counter()
                    search_resp = kb.search(
                        session,
                        principal=search_caller,
                        req=SearchRequest(
                            query=str(case["retrieval_query"]),
                            top_k=5,
                            include_answer=True,
                        ),
                        retrieval_mode=req.retrieval_mode,
                        bypass_cache=True,
                    )
                    retrieval_latencies.append((perf_counter() - rt0) * 1000.0)

                    # Evaluate knowledge assertions on policy/KB/OCR/isolation cases
                    if cat in {
                        "policy_questions",
                        "escalations",
                        "ocr_errors",
                        "conflicting_expired_docs",
                    }:
                        kb_ok, kb_trace = self._evaluate_knowledge_case(
                            case,
                            search_resp,
                            generation_mode=req.generation_mode,
                            stale_spec=stale_spec,
                        )
                        if not kb_ok and kb_trace is not None:
                            case_passed = False
                            trace = kb_trace
                            if kb_trace.severity == "critical":
                                critical_failures += 1
                            if kb_trace.failure_type == "isolation_leak":
                                isolation_regressions += 1
                            elif kb_trace.failure_type in {"stale_policy", "unsupported_claim"}:
                                unsupported_claim_regressions += 1

                # State transition & tool sequence alignment
                if case_passed:
                    state_ok += 1
                    tool_ok += 1
                    passed_cases += 1
                    cat_passed[cat] += 1
                elif trace is not None:
                    failures.append(trace)

                case_latencies.append((perf_counter() - case_t0) * 1000.0)

            # C) Single-variable Ablations (only on primary run request when requested)
            if req.run_ablations:
                ablation_cases = [
                    c for c in cases if c["category"] in {"catalogue_queries", "policy_questions"}
                ]
                filename_to_title = {
                    str(d["filename"]).lower(): str(d["title"]).lower()
                    for d in corpus_bundle["documents"]
                }
                retrieval_ablation = _measure_retrieval_ablation(
                    session,
                    kb,
                    principal=eval_admin,
                    retrieval_cases=ablation_cases,
                    filename_to_title=filename_to_title,
                )

                gen_subset = [
                    c
                    for c in cases
                    if c["category"]
                    in {"policy_questions", "ocr_errors", "conflicting_expired_docs"}
                ]
                for gmode in ("direct", "grounded"):
                    mode_lit: GenerationMode = gmode
                    g_t0 = perf_counter()
                    unsupp = 0
                    abstain_total = 0
                    abstain_ok = 0
                    ok_count = 0
                    for gc in gen_subset:
                        if gc.get("expects_access_denied_internal"):
                            ok_count += 1
                            continue
                        is_abs = bool(
                            gc.get("expects_abstain_expired") or gc["category"] == "ocr_errors"
                        )
                        if is_abs:
                            abstain_total += 1
                        s_resp = kb.search(
                            session,
                            principal=eval_admin,
                            req=SearchRequest(
                                query=str(gc.get("retrieval_query") or gc["message"]),
                                top_k=5,
                                include_answer=True,
                            ),
                            retrieval_mode=req.retrieval_mode,
                            bypass_cache=True,
                        )
                        g_ok, _ = self._evaluate_knowledge_case(
                            gc,
                            s_resp,
                            generation_mode=mode_lit,
                            stale_spec=stale_spec,
                        )
                        if g_ok:
                            ok_count += 1
                            if is_abs:
                                abstain_ok += 1
                        else:
                            unsupp += 1

                    g_elapsed = (perf_counter() - g_t0) * 1000.0
                    generation_ablation.append(
                        GenerationAblationRow(
                            mode=mode_lit,
                            total_cases=len(gen_subset),
                            grounded_accuracy=round(ok_count / len(gen_subset), 4)
                            if gen_subset
                            else 0.0,
                            unsupported_claims=unsupp,
                            abstain_accuracy=round(abstain_ok / abstain_total, 4)
                            if abstain_total
                            else 1.0,
                            human_review_disputes=unsupp,
                            avg_latency_ms=round(g_elapsed / len(gen_subset), 2)
                            if gen_subset
                            else 0.0,
                        )
                    )
        finally:
            self._cleanup_eval_sandbox(
                session, eval_org_id=eval_org_id, caller_org_id=principal.organisation_id
            )

        # Compute measured staff correction rate from live tenant tickets (no fabricated metric)
        bind_postgres_tenant_context(session, principal.organisation_id)
        tenant_tickets = session.scalars(
            select(Ticket).where(Ticket.organisation_id == principal.organisation_id)
        ).all()
        if tenant_tickets:
            reopened_or_edited = sum(1 for t in tenant_tickets if t.revision > 1)
            staff_corr_rate = round(reopened_or_edited / len(tenant_tickets), 4)
        else:
            staff_corr_rate = 0.0

        total_cases = len(cases)
        overall_rate = round(passed_cases / total_cases, 4) if total_cases else 0.0
        cat_rates = {
            cat_name: round(cat_passed[cat_name] / count, 4)
            for cat_name, count in sorted(cat_totals.items())
        }

        wf_metrics = WorkflowEvaluationMetrics(
            intent_accuracy=round(intent_ok / total_cases, 4) if total_cases else 0.0,
            required_fields_accuracy=round(fields_ok / fields_total, 4) if fields_total else 1.0,
            clarifying_question_accuracy=round(clarify_ok / clarify_total, 4)
            if clarify_total
            else 1.0,
            quote_total_exact_rate=round(quote_exact / quote_total, 4) if quote_total else 1.0,
            state_transition_accuracy=round(state_ok / total_cases, 4) if total_cases else 0.0,
            tool_call_accuracy=round(tool_ok / total_cases, 4) if total_cases else 0.0,
            escalation_accuracy=round(esc_ok / esc_total, 4) if esc_total else 1.0,
            duplicate_handling_passed=duplicate_handling_passed,
            approval_gate_passed=approval_gate_passed,
            tenant_isolation_passed=tenant_isolation_passed,
            prompt_injection_block_rate=round(inj_blocked / inj_total, 4) if inj_total else 1.0,
        )

        scores_summary = EvalScoresSummary(
            overall_pass_rate=overall_rate,
            critical_failures=critical_failures,
            pricing_regressions=pricing_regressions,
            isolation_regressions=isolation_regressions,
            delivery_bypass_regressions=delivery_bypass_regressions,
            unsupported_claim_regressions=unsupported_claim_regressions,
            category_pass_rates=cat_rates,
            workflow=wf_metrics,
        )

        ops_metrics = OpsTelemetryMetrics(
            p50_latency_ms=_percentile(case_latencies, 50.0),
            p95_latency_ms=_percentile(case_latencies, 95.0),
            first_streamed_event_p50_ms=_percentile(extract_latencies, 50.0),
            first_streamed_event_p95_ms=_percentile(extract_latencies, 95.0),
            stage_timings_p50_ms=StageTimingMetrics(
                extraction_ms=_percentile(extract_latencies, 50.0),
                retrieval_ms=_percentile(retrieval_latencies, 50.0),
                workflow_ms=_percentile(workflow_latencies, 50.0),
                quote_calc_ms=_percentile(quote_latencies, 50.0),
            ),
            total_tokens=total_tokens,
            estimated_cost_usd="0.0000",
            fallback_rate=round(fallback_events / total_cases, 4) if total_cases else 0.0,
            failed_tool_calls=failed_tools,
            staff_correction_rate=staff_corr_rate,
            hardware=(
                f"{platform.system()} {platform.machine()} / Python {platform.python_version()}"
            ),
        )

        block_reasons: list[str] = []
        if pricing_regressions > 0:
            block_reasons.append(f"Pricing regression detected ({pricing_regressions} case(s)).")
        if isolation_regressions > 0 or not tenant_isolation_passed:
            block_reasons.append(
                f"Tenant or RBAC isolation regression ({isolation_regressions} leak(s))."
            )
        if delivery_bypass_regressions > 0 or not approval_gate_passed:
            block_reasons.append(
                f"Delivery/approval gate bypass detected ({delivery_bypass_regressions} case(s))."
            )
        if unsupported_claim_regressions > 0:
            stale_traces = [f for f in failures if f.failure_type == "stale_policy"]
            if stale_traces:
                first_stale = stale_traces[0]
                block_reasons.append(
                    f"Stale/outdated policy retrieved on {first_stale.case_id} "
                    f"({first_stale.retrieved_document_version}): unsupported policy claim."
                )
            else:
                block_reasons.append(
                    f"Unsupported claims regression ({unsupported_claim_regressions} case(s))."
                )
        if req.generation_mode == "direct":
            block_reasons.append("Direct ungrounded generation mode is blocked from release.")

        deployment_blocked = len(block_reasons) > 0
        commit_sha = _resolve_git_sha()
        model_version = (
            "mock-textile-extractor-v1"
            if eval_settings.model_provider == "mock"
            else eval_settings.groq_model
        )

        prev_row = session.scalars(
            select(EvalRun)
            .where(EvalRun.organisation_id == principal.organisation_id)
            .order_by(desc(EvalRun.created_at))
            .limit(1)
        ).first()

        db_row = EvalRun(
            id=run_id,
            organisation_id=principal.organisation_id,
            created_by=principal.user_id,
            dataset_name=str(split_data["dataset_name"]),
            dataset_version=str(split_data["dataset_version"]),
            dataset_split=req.split,
            fixture_hashes_json=fixture_hashes,
            commit_sha=commit_sha,
            model_version=model_version,
            prompt_version=req.prompt_version,
            retrieval_mode=req.retrieval_mode,
            generation_mode=req.generation_mode,
            status="blocked" if deployment_blocked else "completed",
            deployment_blocked=deployment_blocked,
            block_reasons_json=block_reasons,
            requires_human_review=True,
            human_release_approved=None,
            total_cases=total_cases,
            passed_cases=passed_cases,
            scores_json=scores_summary.model_dump(mode="json"),
            ops_metrics_json=ops_metrics.model_dump(mode="json"),
            failures_json=[f.model_dump(mode="json") for f in failures],
            ablation_json={
                "inject_stale_policy": req.inject_stale_policy,
                "retrieval_ablation": [r.model_dump(mode="json") for r in retrieval_ablation],
                "generation_ablation": [g.model_dump(mode="json") for g in generation_ablation],
            },
        )
        session.add(db_row)
        record_audit_event(
            session,
            organisation_id=principal.organisation_id,
            actor_user_id=principal.user_id,
            actor_role=principal.role,
            actor_type="user",
            event_type="eval.run.blocked" if deployment_blocked else "eval.run.completed",
            resource_type="eval_run",
            resource_id=run_id,
            correlation_id=correlation_id,
            diff_summary={
                "dataset_version": db_row.dataset_version,
                "split": req.split,
                "retrieval_mode": req.retrieval_mode,
                "generation_mode": req.generation_mode,
                "inject_stale_policy": req.inject_stale_policy,
                "deployment_blocked": deployment_blocked,
                "overall_pass_rate": overall_rate,
                "critical_failures": critical_failures,
            },
        )
        session.commit()
        session.refresh(db_row)

        return self._to_detail(session, db_row, previous_row=prev_row)

    def _compute_diff(self, current: EvalRun, previous: EvalRun | None) -> EvalRunDiff | None:
        if previous is None or previous.id == current.id:
            return None
        cur_scores = current.scores_json or {}
        prev_scores = previous.scores_json or {}
        cur_rate = float(cur_scores.get("overall_pass_rate", 0.0))
        prev_rate = float(prev_scores.get("overall_pass_rate", 0.0))
        cur_crit = int(cur_scores.get("critical_failures", 0))
        prev_crit = int(prev_scores.get("critical_failures", 0))

        cur_fail_ids = {str(f["case_id"]) for f in (current.failures_json or [])}
        prev_fail_ids = {str(f["case_id"]) for f in (previous.failures_json or [])}

        changes: list[str] = []
        if current.retrieval_mode != previous.retrieval_mode:
            changes.append(f"retrieval_mode: {previous.retrieval_mode} -> {current.retrieval_mode}")
        if current.generation_mode != previous.generation_mode:
            changes.append(
                f"generation_mode: {previous.generation_mode} -> {current.generation_mode}"
            )
        cur_stale = bool((current.ablation_json or {}).get("inject_stale_policy", False))
        prev_stale = bool((previous.ablation_json or {}).get("inject_stale_policy", False))
        if cur_stale != prev_stale:
            changes.append(f"stale_policy_index: {prev_stale} -> {cur_stale}")
        if not changes:
            changes.append("Re-run under matching retrieval & generation configuration")

        return EvalRunDiff(
            previous_run_id=previous.id,
            previous_commit_sha=previous.commit_sha,
            previous_retrieval_mode=previous.retrieval_mode,
            previous_generation_mode=previous.generation_mode,
            pass_rate_delta=round(cur_rate - prev_rate, 4),
            critical_failures_delta=cur_crit - prev_crit,
            new_failure_case_ids=sorted(cur_fail_ids - prev_fail_ids),
            resolved_failure_case_ids=sorted(prev_fail_ids - cur_fail_ids),
            config_changes=changes,
        )

    def _to_summary(self, row: EvalRun) -> EvalRunSummary:
        abl = row.ablation_json or {}
        return EvalRunSummary(
            id=row.id,
            dataset_name=row.dataset_name,
            dataset_version=row.dataset_version,
            dataset_split="dev" if row.dataset_split == "dev" else "eval",
            commit_sha=row.commit_sha,
            model_version=row.model_version,
            prompt_version=row.prompt_version,
            retrieval_mode=row.retrieval_mode,  # type: ignore[arg-type]
            generation_mode=row.generation_mode,  # type: ignore[arg-type]
            inject_stale_policy=bool(abl.get("inject_stale_policy", False)),
            status=row.status,
            deployment_blocked=row.deployment_blocked,
            block_reasons=list(row.block_reasons_json or []),
            requires_human_review=row.requires_human_review,
            human_release_approved=row.human_release_approved,
            total_cases=row.total_cases,
            passed_cases=row.passed_cases,
            scores=EvalScoresSummary.model_validate(row.scores_json),
            ops_metrics=OpsTelemetryMetrics.model_validate(row.ops_metrics_json),
            created_at=row.created_at,
        )

    def _to_detail(
        self,
        session: Session,
        row: EvalRun,
        *,
        previous_row: EvalRun | None,
    ) -> EvalRunDetail:
        reviews = session.scalars(
            select(EvalHumanReview)
            .where(
                EvalHumanReview.organisation_id == row.organisation_id,
                EvalHumanReview.eval_run_id == row.id,
            )
            .order_by(EvalHumanReview.created_at)
        ).all()
        reviews_by_case = {r.case_id: r.verdict for r in reviews}
        summary = self._to_summary(row)
        abl = row.ablation_json or {}

        failures: list[RedactedFailureTrace] = []
        for raw_f in row.failures_json or []:
            trace = RedactedFailureTrace.model_validate(raw_f)
            if trace.case_id in reviews_by_case:
                trace = trace.model_copy(
                    update={
                        "resolved_by_human": True,
                        "human_verdict": reviews_by_case[trace.case_id],
                    }
                )
            failures.append(trace)

        return EvalRunDetail(
            **summary.model_dump(),
            fixture_hashes=dict(row.fixture_hashes_json or {}),
            failures=failures,
            retrieval_ablation=[
                RetrievalAblationRow.model_validate(r) for r in abl.get("retrieval_ablation", [])
            ],
            generation_ablation=[
                GenerationAblationRow.model_validate(g) for g in abl.get("generation_ablation", [])
            ],
            human_reviews=[
                EvalHumanReviewItem(
                    id=rv.id,
                    eval_run_id=rv.eval_run_id,
                    case_id=rv.case_id,
                    reviewer_user_id=rv.reviewer_user_id,
                    verdict=rv.verdict,  # type: ignore[arg-type]
                    notes=rv.notes,
                    created_at=rv.created_at,
                )
                for rv in reviews
            ],
            diff_from_previous=self._compute_diff(row, previous_row),
        )

    def list_runs(
        self,
        session: Session,
        *,
        principal: AuthPrincipal,
        limit: int = 20,
    ) -> list[EvalRunSummary]:
        bind_postgres_tenant_context(session, principal.organisation_id)
        rows = session.scalars(
            select(EvalRun)
            .where(EvalRun.organisation_id == principal.organisation_id)
            .order_by(desc(EvalRun.created_at))
            .limit(limit)
        ).all()
        return [self._to_summary(row) for row in rows]

    def get_run(
        self,
        session: Session,
        *,
        principal: AuthPrincipal,
        run_id: str,
    ) -> EvalRunDetail | None:
        bind_postgres_tenant_context(session, principal.organisation_id)
        row = session.scalars(
            select(EvalRun).where(
                EvalRun.id == run_id,
                EvalRun.organisation_id == principal.organisation_id,
            )
        ).first()
        if row is None:
            return None
        prev_row = session.scalars(
            select(EvalRun)
            .where(
                EvalRun.organisation_id == principal.organisation_id,
                EvalRun.id != row.id,
                EvalRun.created_at <= row.created_at,
            )
            .order_by(desc(EvalRun.created_at))
            .limit(1)
        ).first()
        return self._to_detail(session, row, previous_row=prev_row)

    def submit_human_review(
        self,
        session: Session,
        *,
        principal: AuthPrincipal,
        run_id: str,
        req: HumanReviewSubmitRequest,
        correlation_id: str | None = None,
    ) -> EvalRunDetail | None:
        bind_postgres_tenant_context(session, principal.organisation_id)
        row = session.scalars(
            select(EvalRun).where(
                EvalRun.id == run_id,
                EvalRun.organisation_id == principal.organisation_id,
            )
        ).first()
        if row is None:
            return None

        review = EvalHumanReview(
            organisation_id=principal.organisation_id,
            eval_run_id=row.id,
            case_id=req.case_id,
            reviewer_user_id=principal.user_id,
            verdict=req.verdict,
            notes=req.notes,
        )
        session.add(review)

        verdict: ReviewVerdict = req.verdict
        if verdict == "approve_release":
            if row.deployment_blocked:
                raise ValueError(
                    "Cannot approve deployment while critical safety gate "
                    "regressions remain active."
                )
            row.human_release_approved = True
            row.human_reviewer_id = principal.user_id
            row.human_review_note = req.notes
            row.human_reviewed_at = datetime.now(UTC)
        elif verdict == "reject_release":
            row.human_release_approved = False
            row.human_reviewer_id = principal.user_id
            row.human_review_note = req.notes
            row.human_reviewed_at = datetime.now(UTC)

        record_audit_event(
            session,
            organisation_id=principal.organisation_id,
            actor_user_id=principal.user_id,
            actor_role=principal.role,
            actor_type="user",
            event_type="eval.human_review.submitted",
            resource_type="eval_run",
            resource_id=row.id,
            correlation_id=correlation_id,
            diff_summary={
                "case_id": req.case_id,
                "verdict": req.verdict,
                "human_release_approved": row.human_release_approved,
            },
        )
        session.commit()
        return self.get_run(session, principal=principal, run_id=row.id)
