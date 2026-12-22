"""Unit tests for Module 08 4k-token budget packer, Redis TTL scoping & tool loop guard."""

import uuid

import pytest
from apps.api.config import Settings
from apps.api.memory.budget import (
    EVIDENCE_LIMIT,
    INSTRUCTIONS_LIMIT,
    MESSAGES_LIMIT,
    STATE_LIMIT,
    TOTAL_INPUT_LIMIT,
    BudgetItem,
    ContextBudgetError,
    estimate_tokens,
    pack_prompt_budget,
)
from apps.api.memory.redis_store import RedisMemoryStore, reset_redis_stores_for_tests
from apps.api.workflow.tools import ToolValidationError, WorkflowToolExecutor
from db.base import Base
from db.session import create_db_engine, create_session_factory
from sqlalchemy.orm import Session


def test_budget_packer_enforces_4000_slot_limits_and_preserves_critical_constraints() -> None:
    reset_redis_stores_for_tests()
    long_filler = " ".join(f"background_word_{i}" for i in range(400))
    state_items = [
        BudgetItem(
            key="qty",
            text="CRITICAL: corrected total_units=600 (M=250, L=350)",
            is_critical=True,
            priority=100,
        ),
        BudgetItem(
            key="deadline",
            text="CRITICAL: deadline_date=2027-01-15 Asia/Dubai",
            is_critical=True,
            priority=95,
        ),
        BudgetItem(
            key="verbose_notes",
            text=f"Optional historical prose: {long_filler}",
            is_critical=False,
            priority=10,
        ),
    ]
    messages = [
        (f"m{i}", f"[msg:m{i}] Buyer message turn {i}: checking textile lead times {i}.")
        for i in range(120)
    ]
    evidence_items = [
        BudgetItem(
            key="neg_rule",
            text="CRITICAL RULE: Orders under 100 pieces cannot use consolidated sea freight.",
            is_critical=True,
            priority=100,
        ),
        BudgetItem(
            key="extra_doc",
            text=f"Extra catalog spec notes: {long_filler} {long_filler} {long_filler}",
            is_critical=False,
            priority=20,
        ),
    ]

    full_raw = "\n".join(line for _, line in messages)
    packed = pack_prompt_budget(
        instructions_text="System prompt with schema and untrusted fence rules.",
        state_items=state_items,
        rolling_summary_text="Summary: buyer revised total from 500 to 600.",
        recent_messages=messages,
        evidence_items=evidence_items,
        full_history_raw_text=full_raw,
    )

    alloc = packed.allocation
    assert alloc.instructions_used <= INSTRUCTIONS_LIMIT
    assert alloc.state_used <= STATE_LIMIT
    assert alloc.messages_used <= MESSAGES_LIMIT
    assert alloc.evidence_used <= EVIDENCE_LIMIT
    assert alloc.total_used <= TOTAL_INPUT_LIMIT
    assert alloc.tokens_saved > 0
    assert alloc.critical_constraints_preserved is True
    assert "total_units=600" in packed.state_text
    assert "deadline_date=2027-01-15" in packed.state_text
    assert "cannot use consolidated sea freight" in packed.evidence_text


def test_budget_packer_refuses_silent_truncation_of_critical_constraints() -> None:
    oversized_critical = " ".join(f"critical_constraint_{i}" for i in range(900))
    assert estimate_tokens(oversized_critical) > STATE_LIMIT

    with pytest.raises(ContextBudgetError, match="refusing silent truncation"):
        pack_prompt_budget(
            instructions_text="Extract structured fields.",
            state_items=[
                BudgetItem(
                    key="overflow_constraint",
                    text=oversized_critical,
                    is_critical=True,
                    priority=100,
                )
            ],
            rolling_summary_text="",
            recent_messages=[],
            evidence_items=[],
            full_history_raw_text="",
        )


def test_redis_memory_store_isolates_tenants_and_invalidates_customer_keys() -> None:
    settings = Settings(redis_url="redis://127.0.0.1:1/0")
    store = RedisMemoryStore(settings.redis_url)
    org_a = uuid.uuid4()
    org_b = uuid.uuid4()
    cust_a = uuid.uuid4()

    store.set_cache_entry(org_a, "customer", f"{cust_a}:prefs", {"packaging": "polybags"})
    store.set_cache_entry(org_b, "customer", f"{cust_a}:prefs", {"packaging": "bulk carton"})
    store.set_run_progress(org_a, "run_1", {"status": "paused_approval"})

    assert store.get_cache_entry(org_a, "customer", f"{cust_a}:prefs") == {
        "packaging": "polybags"
    }
    assert store.get_cache_entry(org_b, "customer", f"{cust_a}:prefs") == {
        "packaging": "bulk carton"
    }
    assert store.get_run_progress(org_a, "run_1") == {"status": "paused_approval"}

    removed = store.invalidate_customer(org_a, cust_a)
    assert removed >= 1
    assert store.get_cache_entry(org_a, "customer", f"{cust_a}:prefs") is None
    assert store.get_cache_entry(org_b, "customer", f"{cust_a}:prefs") == {
        "packaging": "bulk carton"
    }


def test_tool_executor_halts_repeated_identical_calls_and_tracks_error_count(
    tmp_path: object,
) -> None:
    from pathlib import Path

    assert isinstance(tmp_path, Path)
    db_url = f"sqlite:///{tmp_path / 'loop.db'}"
    engine = create_db_engine(db_url)
    Base.metadata.create_all(engine)
    sf = create_session_factory(engine)
    try:
        with sf() as session:
            assert isinstance(session, Session)
            ex = WorkflowToolExecutor(
                organisation_id=uuid.uuid4(),
                workflow_run_id="run_loop_1",
                ticket_id=uuid.uuid4(),
                correlation_id="corr-loop",
                max_tool_calls=6,
                max_identical_calls=2,
            )
            ex.record_external_tool(session, tool_name="search_knowledge", raw_args={"q": "ship"})
            ex.record_external_tool(session, tool_name="search_knowledge", raw_args={"q": "ship"})
            with pytest.raises(ToolValidationError) as exc:
                ex.record_external_tool(
                    session, tool_name="search_knowledge", raw_args={"q": "ship"}
                )
            assert exc.value.code == "TOOL_LOOP_DETECTED"
            assert ex.error_count == 1
    finally:
        engine.dispose()
