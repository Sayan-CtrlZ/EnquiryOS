"""Deterministic 4,000-token input prompt budget packer preserving critical constraints."""

import re
from dataclasses import dataclass

from apps.api.memory.schemas import TokenBudgetAllocation

INSTRUCTIONS_LIMIT = 700
STATE_LIMIT = 800
MESSAGES_LIMIT = 1000
EVIDENCE_LIMIT = 1500
TOTAL_INPUT_LIMIT = (
    INSTRUCTIONS_LIMIT + STATE_LIMIT + MESSAGES_LIMIT + EVIDENCE_LIMIT
)  # 4,000 tokens

_TOKEN_CHUNK_RE = re.compile(r"[A-Za-z0-9_]+|[^\sA-Za-z0-9_]")


class ContextBudgetError(ValueError):
    """Raised when non-truncatable critical constraints exceed their budget slot."""


def estimate_tokens(text: str) -> int:
    """Deterministic subword-approximating token counter for budget enforcement & accounting."""
    stripped = text.strip()
    if not stripped:
        return 0
    chunks = _TOKEN_CHUNK_RE.findall(stripped)
    if not chunks:
        return 1
    # Split long contiguous alphanumeric tokens (~4 chars/subword) while keeping punctuation 1:1
    total = 0
    for chunk in chunks:
        if len(chunk) <= 5 or not chunk.isalnum():
            total += 1
        else:
            total += (len(chunk) + 3) // 4
    return total


@dataclass(frozen=True)
class BudgetItem:
    """Labeled prompt fragment tagged with criticality for never-silent truncation."""

    key: str
    text: str
    is_critical: bool = False
    priority: int = 0  # higher stays first


@dataclass(frozen=True)
class PackedPromptBundle:
    """Budgeted 4-slot prompt segments plus exact token accounting."""

    instructions_text: str
    state_text: str
    messages_text: str
    evidence_text: str
    allocation: TokenBudgetAllocation

    def render_user_prompt(self) -> str:
        """Render the 3 data slots (state, messages, evidence) into one bounded prompt."""
        sections: list[str] = []
        if self.state_text:
            sections.append(
                f"<confirmed_ticket_state>\n{self.state_text}\n</confirmed_ticket_state>"
            )
        if self.messages_text:
            sections.append(
                f"<conversation_context>\n{self.messages_text}\n</conversation_context>"
            )
        if self.evidence_text:
            sections.append(f"<verified_evidence>\n{self.evidence_text}\n</verified_evidence>")
        return "\n\n".join(sections)


def _pack_lines_within_budget(
    items: list[BudgetItem],
    *,
    limit: int,
    section_name: str,
    preserve_critical: bool,
) -> tuple[str, int, bool]:
    """Pack critical items unconditionally; fill remaining budget with optional items."""
    critical_items = [item for item in items if item.is_critical and item.text.strip()]
    optional_items = sorted(
        [item for item in items if not item.is_critical and item.text.strip()],
        key=lambda x: (-x.priority, x.key),
    )

    critical_lines = [item.text.strip() for item in critical_items]
    critical_block = "\n".join(critical_lines)
    critical_tokens = estimate_tokens(critical_block)

    if critical_tokens > limit and preserve_critical:
        raise ContextBudgetError(
            f"Critical constraints in '{section_name}' ({critical_tokens} tokens) "
            f"exceed allocated budget ({limit} tokens); refusing silent truncation."
        )

    kept_lines: list[str] = list(critical_lines)
    truncated = False

    for opt in optional_items:
        candidate = "\n".join([*kept_lines, opt.text.strip()])
        if estimate_tokens(candidate) <= limit:
            kept_lines.append(opt.text.strip())
        else:
            truncated = True

    final_text = "\n".join(kept_lines)
    final_tokens = estimate_tokens(final_text)
    if final_tokens > limit and not preserve_critical:
        # Only non-critical overflow would reach here; trim tail cleanly word-by-word
        words = final_text.split()
        while words and estimate_tokens(" ".join(words)) > limit:
            words.pop()
        final_text = " ".join(words)
        final_tokens = estimate_tokens(final_text)
        truncated = True

    return final_text, final_tokens, truncated


def pack_prompt_budget(
    *,
    instructions_text: str,
    state_items: list[BudgetItem],
    rolling_summary_text: str,
    recent_messages: list[tuple[str, str]],  # (message_id, formatted_line) newest LAST
    evidence_items: list[BudgetItem],
    full_history_raw_text: str,
) -> PackedPromptBundle:
    """Pack a multi-turn ticket workflow prompt strictly inside 4,000 input tokens."""
    truncated_sections: list[str] = []

    instr_clean = instructions_text.strip()
    instr_tokens = estimate_tokens(instr_clean)
    if instr_tokens > INSTRUCTIONS_LIMIT:
        raise ContextBudgetError(
            f"System instructions ({instr_tokens} tokens) exceed {INSTRUCTIONS_LIMIT}-token cap."
        )

    state_text, state_tokens, state_truncated = _pack_lines_within_budget(
        state_items,
        limit=STATE_LIMIT,
        section_name="current_state",
        preserve_critical=True,
    )
    if state_truncated:
        truncated_sections.append("state_optional_metadata")

    # Messages slot (1,000 tokens): anchor summary (superseded facts) + newest verbatim messages
    summary_clean = rolling_summary_text.strip()
    if estimate_tokens(summary_clean) > MESSAGES_LIMIT // 2:
        # Compact summary tail to leave at least half the message window for recent turns
        summary_lines = summary_clean.splitlines()
        while (
            len(summary_lines) > 1
            and estimate_tokens("\n".join(summary_lines)) > MESSAGES_LIMIT // 2
        ):
            summary_lines.pop(0)
        summary_clean = "\n".join(summary_lines)
        truncated_sections.append("older_summary_lines")

    chosen_recent: list[str] = []
    omitted_turns = 0
    for _msg_id, line in reversed(recent_messages):
        line_clean = line.strip()
        if not line_clean:
            continue
        candidate_lines = ([summary_clean] if summary_clean else []) + [
            line_clean,
            *chosen_recent,
        ]
        if estimate_tokens("\n".join(candidate_lines)) <= MESSAGES_LIMIT:
            chosen_recent.insert(0, line_clean)
        else:
            omitted_turns += 1

    if omitted_turns > 0:
        truncated_sections.append(f"older_messages:{omitted_turns}")

    msg_parts: list[str] = []
    if summary_clean:
        msg_parts.append(summary_clean)
    if omitted_turns > 0:
        msg_parts.append(
            f"[{omitted_turns} earlier turn(s) omitted verbatim above; "
            "covered in summary & confirmed facts]"
        )
    msg_parts.extend(chosen_recent)
    messages_text = "\n".join(msg_parts)
    messages_tokens = estimate_tokens(messages_text)

    # Guard edge case where even notice pushed messages over 1,000
    while messages_tokens > MESSAGES_LIMIT and chosen_recent:
        chosen_recent.pop(0)
        omitted_turns += 1
        msg_parts = ([summary_clean] if summary_clean else []) + chosen_recent
        messages_text = "\n".join(msg_parts)
        messages_tokens = estimate_tokens(messages_text)

    evidence_text, evidence_tokens, evidence_truncated = _pack_lines_within_budget(
        evidence_items,
        limit=EVIDENCE_LIMIT,
        section_name="evidence",
        preserve_critical=True,
    )
    if evidence_truncated:
        truncated_sections.append("low_priority_evidence")

    total_used = instr_tokens + state_tokens + messages_tokens + evidence_tokens
    full_tokens = max(
        total_used,
        instr_tokens + state_tokens + estimate_tokens(full_history_raw_text) + evidence_tokens,
    )
    tokens_saved = max(0, full_tokens - total_used)
    reduction_pct = round((tokens_saved / full_tokens) * 100.0, 2) if full_tokens > 0 else 0.0

    return PackedPromptBundle(
        instructions_text=instr_clean,
        state_text=state_text,
        messages_text=messages_text,
        evidence_text=evidence_text,
        allocation=TokenBudgetAllocation(
            instructions_limit=INSTRUCTIONS_LIMIT,
            state_limit=STATE_LIMIT,
            messages_limit=MESSAGES_LIMIT,
            evidence_limit=EVIDENCE_LIMIT,
            total_limit=TOTAL_INPUT_LIMIT,
            instructions_used=instr_tokens,
            state_used=state_tokens,
            messages_used=messages_tokens,
            evidence_used=evidence_tokens,
            total_used=total_used,
            full_history_tokens=full_tokens,
            tokens_saved=tokens_saved,
            reduction_pct=reduction_pct,
            critical_constraints_preserved=True,
            truncated_sections=truncated_sections,
        ),
    )
