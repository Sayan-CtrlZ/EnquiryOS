export type ModelProvider = "mock" | "groq";

export interface EvidenceSpan {
  field_name: string;
  quote: string;
  source: "current_message" | "prior_message";
}

export interface ExtractedEnquiryFields {
  product: string | null;
  colour: string | null;
  material: string | null;
  gsm: number | null;
  requested_total_units: number | null;
  quantities_by_size: Record<string, number> | null;
  printing_choice: string | null;
  destination: string | null;
  deadline_raw: string | null;
  deadline_date: string | null;
  notes: string | null;
}

export interface ValidationIssue {
  code: string;
  severity: "error" | "warning";
  field_name: string | null;
  message: string;
}

export interface DecisionResult {
  status: "ready" | "needs_clarification" | "needs_review";
  is_complete: boolean;
  missing_fields: string[];
  issues: ValidationIssue[];
  clarification_question: string | null;
  next_step: string;
}

export interface StockShortfall {
  sku: string;
  size: string;
  requested_units: number;
  available_units: number;
  shortfall_units: number;
  warehouse: string;
  checked_at: string;
}

export interface QuoteLine {
  sku: string;
  product_name: string;
  colour: string;
  material: string;
  gsm: number;
  size: string;
  quantity: number;
  available_units: number;
  shortfall_units: number;
  unit_rate: string;
  line_total: string;
  currency: string;
  rate_version: string;
}

export interface QuoteExclusions {
  freight: string;
  tax: string;
  delivery: string;
}

export interface QuoteDraft {
  status:
    | "ready"
    | "blocked_incomplete"
    | "blocked_stock_shortfall"
    | "blocked_no_match"
    | "blocked_mixed_currency";
  can_send: boolean;
  send_blocked_reason: string;
  matched_sku: string | null;
  lines: QuoteLine[];
  goods_subtotal: string | null;
  currency: string | null;
  exclusions: QuoteExclusions;
  stock_checked_at: string | null;
  stock_shortfalls: StockShortfall[];
  notes: string[];
}

export interface ModelUsage {
  provider: string;
  model_id: string;
  prompt_version: string;
  input_tokens: number;
  output_tokens: number;
  total_tokens: number;
  latency_ms: number;
  status: "success" | "timeout" | "rate_limited" | "schema_error" | "error" | "skipped";
}

export interface EnquiryEvaluationResponse {
  correlation_id: string;
  original_message: string;
  prior_message: string | null;
  extraction_status: "success" | "timeout" | "error" | "manual";
  reference_time: string;
  timezone: string;
  fields: ExtractedEnquiryFields;
  evidence: EvidenceSpan[];
  decision: DecisionResult;
  quote: QuoteDraft;
  elapsed_ms: number;
  model_usage: ModelUsage;
  error: string | null;
}

export interface CatalogProductRow {
  sku: string;
  product_name: string;
  colour: string;
  material: string;
  gsm: number;
  size: string;
  available_units: number;
  unit_rate: string;
  currency: string;
  rate_version: string;
  stock_checked_at: string;
  warehouse: string;
}

export interface LabelledEnquiryCase {
  id: string;
  title: string;
  category: string;
  message: string;
  prior_message: string | null;
  expected_status: string;
  expected_quote_subtotal: string | null;
  expected_currency: string | null;
  expected_issues: string[];
}

export interface FixturesResponse {
  products: CatalogProductRow[];
  enquiries: {
    dataset_version: string;
    reference_time: string;
    timezone: string;
    cases: LabelledEnquiryCase[];
  };
}

export interface HealthResponse {
  status: string;
  module: string;
  model_provider: ModelProvider;
  groq_configured: boolean;
  database_ready?: boolean;
}

export type QueueBucket = "new" | "waiting" | "overdue" | "awaiting_approval" | "closed";
export type ReminderStatus =
  | "scheduled"
  | "paused"
  | "cancelled"
  | "ready_for_review"
  | "dismissed";

export interface OverviewCounts {
  new: number;
  waiting: number;
  overdue: number;
  awaiting_approval: number;
  closed: number;
  total: number;
}

export interface AssigneeOption {
  id: string;
  full_name: string;
  role: string;
}

export interface OverviewTicketRow {
  id: string;
  stage: TicketStage;
  queue_bucket: QueueBucket;
  owner_id: string | null;
  owner_name: string | null;
  customer_id: string | null;
  customer_name: string | null;
  channel: string | null;
  thread_reference: string | null;
  product: string | null;
  requested_total_units: number | null;
  next_action: string;
  due_date: string | null;
  is_overdue: boolean;
  overdue_reason: string | null;
  age_hours: number;
  revision: number;
  active_quote_subtotal: string | null;
  active_quote_currency: string | null;
  active_reminder_count: number;
  next_reminder_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface OverviewDashboardResponse {
  counts: OverviewCounts;
  items: OverviewTicketRow[];
  assignees: AssigneeOption[];
  channels: string[];
  as_of: string;
}

export interface ReminderRecord {
  id: string;
  ticket_id: string;
  quote_id: string | null;
  status: ReminderStatus;
  due_at: string;
  business_days_delay: number;
  suggested_reply: string;
  cancel_reason: string | null;
  cancelled_at: string | null;
  buyer_opted_out: boolean;
  created_at: string;
}

export interface CustomerEnquiryLink {
  id: string;
  stage: TicketStage;
  product: string | null;
  requested_total_units: number | null;
  due_date: string | null;
  merged_into_ticket_id: string | null;
  updated_at: string;
}

export interface MergedSourceSummary {
  source_ticket_id: string;
  message_count: number;
  attachment_count: number;
  closed_reason: string | null;
  updated_at: string;
}

export interface CatalogRateHistoryEntry {
  id: string;
  unit_rate: string;
  currency: string;
  min_qty: number;
  max_qty: number | null;
  rate_version: string;
  effective_from: string;
  effective_to: string | null;
  is_approved: boolean;
}

export interface CatalogVariantOverview {
  variant_id: string;
  size: string;
  available_units: number;
  warehouse: string | null;
  stock_checked_at: string | null;
  current_rate: string | null;
  currency: string | null;
  current_rate_version: string | null;
  rate_history: CatalogRateHistoryEntry[];
}

export interface CatalogProductOverview {
  product_id: string;
  sku: string;
  product_name: string;
  colour: string;
  material: string;
  gsm: number;
  variants: CatalogVariantOverview[];
}

export interface AuthorizedDiscountRule {
  code: string;
  min_qty: number;
  discount_pct: string;
}

export interface CatalogOverviewResponse {
  products: CatalogProductOverview[];
  discount_rules: AuthorizedDiscountRule[];
}

export interface CsvImportPreviewRow {
  row_number: number;
  valid: boolean;
  errors: string[];
  sku: string;
  product_name: string;
  colour: string;
  material: string;
  gsm: number | null;
  size: string;
  available_units: number | null;
  unit_rate: string | null;
  currency: string;
  min_qty: number;
  max_qty: number | null;
  rate_version: string;
  warehouse: string;
}

export interface CsvImportPreviewResponse {
  total_rows: number;
  valid_count: number;
  error_count: number;
  can_commit: boolean;
  rows: CsvImportPreviewRow[];
}

export interface CsvImportCommitResponse {
  imported_rows: number;
  products_upserted: number;
  variants_upserted: number;
  rates_created: number;
}

export interface IngestionJobSummary {
  id: string;
  document_id: string;
  version_id: string;
  job_type: string;
  status: string;
  progress_pct: number;
  details: Record<string, unknown> | null;
  error_summary: string | null;
  created_at: string;
  updated_at: string;
}

export type TicketStage =
  | "new"
  | "clarifying"
  | "ready"
  | "in_review"
  | "approved"
  | "sent"
  | "closed";

export interface IngestMessagePayload {
  channel: string;
  external_id: string;
  provider_message_id: string;
  text: string;
  thread_reference: string | null;
  file_ids?: string[];
  buyer_timezone: string | null;
  sender_name?: string | null;
  provider?: ModelProvider;
  simulate_transcription_failure?: boolean;
}

export interface AttachmentSummary {
  id: string;
  ticket_id: string | null;
  message_id: string | null;
  media_type: string;
  filename: string;
  content_type: string;
  byte_size: number;
  sha256: string;
  transcription_status: string;
  transcript_text: string | null;
  transcript_language: string | null;
  transcript_segments: Array<{
    start_sec: number;
    end_sec: number;
    text: string;
    confidence: number;
  }> | null;
  uncertain_numbers: Array<{
    token: string;
    context: string;
    reason: string;
    start_sec?: number | null;
  }> | null;
  transcription_error: string | null;
  sample_id: string | null;
  storage_location: string | null;
  staff_notes: string | null;
  confirmation_required: boolean;
  gsm_confirmed: boolean;
  composition_confirmed: boolean;
  confirmed_at: string | null;
  created_at: string;
}

export interface OutboxMessageSummary {
  id: string;
  ticket_id: string | null;
  quote_id: string | null;
  idempotency_key: string;
  channel: string;
  recipient: string;
  subject: string | null;
  body_text: string;
  status: string;
  attempts: number;
  provider_message_id: string | null;
  provider_response: Record<string, unknown> | null;
  error_message: string | null;
  reconciled_at: string | null;
  sent_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface WebChatSessionResponse {
  session_id: string;
  thread_reference: string;
  conversation_token: string;
  last_event_id: number;
  expires_at: string;
}

export interface WebChatMessageResponse {
  session_id: string;
  ticket_id: string;
  job_id: string;
  deduplicated: boolean;
  stage: string;
  revision: number;
  last_event_id: number;
}

export interface SseFrameItem {
  id: string;
  event: string;
  data: Record<string, unknown>;
}

export interface ChannelsStatusResponse {
  external_sends_enabled: boolean;
  stt_backend: string;
  whisper_model_size: string;
  manual_queue_count: number;
  channels: Record<string, Record<string, unknown>>;
}

export interface IngestMessageResponse {
  ticket_id: string;
  job_id: string;
  deduplicated: boolean;
  stage: TicketStage;
  revision: number;
  reopen_prompt_pending: boolean;
  suggested_match_ticket_id: string | null;
}

export interface MessageRecord {
  id: string;
  channel: string;
  provider_message_id: string;
  external_id: string;
  thread_reference: string | null;
  direction: string;
  raw_text: string;
  quoted_text?: string | null;
  metadata_json?: Record<string, unknown> | null;
  buyer_timezone: string;
  job_id: string;
  processing_status: string;
  created_at: string;
}

export interface FieldHistoryRecord {
  id: string;
  field_name: string;
  old_value: unknown;
  new_value: unknown;
  source_message_id: string | null;
  evidence_span: string | null;
  author_type: string;
  author_id: string | null;
  confirmation_status: string;
  reason: string | null;
  created_at: string;
}

export interface PersistedQuoteLine {
  id: string;
  sku: string;
  size: string;
  quantity: number;
  available_units: number;
  shortfall_units: number;
  unit_rate: string;
  line_total: string;
  currency: string;
  rate_version: string;
}

export interface PersistedQuoteSummary {
  id: string;
  ticket_id: string;
  ticket_revision: number;
  quote_revision: number;
  status: string;
  matched_sku: string | null;
  goods_subtotal: string;
  discount_total?: string;
  currency: string;
  exclusions: QuoteExclusions;
  stock_checked_at: string | null;
  pdf_ready?: boolean;
  approval_snapshot_hash?: string | null;
  approved_recipient?: string | null;
  terms_summary?: string | null;
  is_valid: boolean;
  invalidation_reason: string | null;
  approved_by: string | null;
  approved_at: string | null;
  rejection_reason: string | null;
  sent_at: string | null;
  delivery_channel: string | null;
  delivery_simulation_id: string | null;
  outbox_id?: string | null;
  outbox_status?: string | null;
  created_at: string;
  lines: PersistedQuoteLine[];
  approvals?: ApprovalRecordSummary[];
}

export interface ApprovalRecordSummary {
  id: string;
  quote_id: string;
  quote_revision: number;
  actor_user_id: string | null;
  actor_role: string;
  decision: string;
  reason: string | null;
  snapshot_hash: string;
  recipient: string | null;
  total_amount: string;
  currency: string;
  created_at: string;
}

export interface ToolCallSummary {
  id: string;
  tool_name: string;
  redacted_args: Record<string, unknown> | null;
  outcome: string;
  error_code: string | null;
  duration_ms: number;
  created_at: string;
}

export interface CheckpointSummary {
  id: string;
  ticket_id?: string | null;
  node_name: string;
  checkpoint_phase?: string;
  step_index: number;
  idempotency_key?: string | null;
  state_json: Record<string, unknown>;
  created_at: string;
}

export interface WorkflowRunDetail {
  id: string;
  ticket_id: string;
  ticket_revision?: number;
  message_id: string | null;
  correlation_id: string | null;
  intent: string;
  status: string;
  current_node: string;
  tool_call_count: number;
  max_tool_calls: number;
  error_count?: number;
  pending_approval?: boolean;
  quote_id?: string | null;
  pending_outbox_id?: string | null;
  resumed_from_checkpoint_id?: string | null;
  latency_ms: number;
  manual_task_reason: string | null;
  open_questions?: string[];
  evidence_ids?: string[];
  tool_results?: Record<string, unknown>;
  state_snapshot: Record<string, unknown>;
  redis_progress?: Record<string, unknown> | null;
  tool_calls: ToolCallSummary[];
  checkpoints: CheckpointSummary[];
  created_at: string;
  updated_at: string;
}

export interface TokenBudgetAllocation {
  instructions_limit: number;
  state_limit: number;
  messages_limit: number;
  evidence_limit: number;
  total_limit: number;
  instructions_used: number;
  state_used: number;
  messages_used: number;
  evidence_used: number;
  total_used: number;
  full_history_tokens: number;
  tokens_saved: number;
  reduction_pct: number;
  critical_constraints_preserved: boolean;
  truncated_sections: string[];
}

export interface SupersededFactRecord {
  field_name: string;
  old_value: unknown;
  new_value: unknown;
  source_message_id: string | null;
  revision: number | null;
  reason: string | null;
}

export interface CustomerPreferenceRecord {
  id: string;
  customer_id: string;
  pref_key: string;
  pref_value: string;
  confirmation_status: string;
  source_message_id: string | null;
  revision: number;
  deleted_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface ConversationSummaryRecord {
  id: string;
  ticket_id: string;
  summary_text: string;
  message_count_covered: number;
  first_message_id: string | null;
  last_message_id: string | null;
  cited_message_ids: string[];
  confirmed_facts: Record<string, unknown>;
  superseded_facts: SupersededFactRecord[];
  packed_input_tokens: number;
  full_history_tokens: number;
  revision: number;
  updated_at: string;
}

export interface TicketMemorySnapshot {
  ticket_id: string;
  customer_id: string | null;
  isolated_from_other_orders: boolean;
  redis_backend: "redis" | "memory";
  summary: ConversationSummaryRecord | null;
  preferences: CustomerPreferenceRecord[];
  budget: TokenBudgetAllocation;
  relevant_excerpts: Array<{
    message_id: string;
    relevance_score: number;
    excerpt: string;
    created_at: string;
  }>;
  filtered_irrelevant_sources: string[];
  packed_prompt_preview: Record<string, string>;
}

export interface TicketListItem {
  id: string;
  stage: TicketStage;
  owner_name: string | null;
  customer_name: string | null;
  channel: string | null;
  thread_reference: string | null;
  next_action: string;
  due_date: string | null;
  revision: number;
  product: string | null;
  requested_total_units: number | null;
  active_quote_subtotal: string | null;
  active_quote_currency: string | null;
  reopen_prompt_pending: boolean;
  suggested_match_ticket_id: string | null;
  updated_at: string;
}

export interface TicketDetailResponse {
  id: string;
  organisation_id: string;
  stage: TicketStage;
  intent: string;
  owner_id: string | null;
  owner_name: string | null;
  customer_name: string | null;
  next_action: string;
  due_date: string | null;
  revision: number;
  thread_reference: string | null;
  closed_outcome: string | null;
  closed_reason: string | null;
  reopen_prompt_pending: boolean;
  suggested_match_ticket_id: string | null;
  suggested_match_reason: string | null;
  buyer_timezone: string;
  fields: ExtractedEnquiryFields;
  issues: ValidationIssue[];
  clarification_question: string | null;
  permitted_actions: string[];
  messages: MessageRecord[];
  field_history: FieldHistoryRecord[];
  active_quote: PersistedQuoteSummary | null;
  quotes: PersistedQuoteSummary[];
  workflow_runs?: WorkflowRunDetail[];
  attachments?: AttachmentSummary[];
  outbox_messages?: OutboxMessageSummary[];
  customer_id?: string | null;
  customer_email?: string | null;
  customer_phone?: string | null;
  merged_into_ticket_id?: string | null;
  previous_enquiries?: CustomerEnquiryLink[];
  reminders?: ReminderRecord[];
  merged_sources?: MergedSourceSummary[];
  created_at: string;
  updated_at: string;
}

export interface TicketPatchPayload {
  expected_revision: number;
  fields?: ExtractedEnquiryFields | null;
  correction_reason?: string | null;
  stage?: TicketStage | null;
  next_action?: string | null;
  owner_id?: string | null;
  closed_outcome?: "won" | "lost" | "withdrawn" | null;
  closed_reason?: string | null;
  reopen_action?: "reopen" | "keep_closed" | "split_new" | null;
  merge_action?: "confirm" | "dismiss" | null;
}

export type StaffRole = "sales_rep" | "approver" | "admin";

export interface AuthSessionResponse {
  user: {
    id: string;
    email: string;
    full_name: string;
    is_active: boolean;
  };
  organisation: {
    id: string;
    slug: string;
    name: string;
    default_timezone: string;
  };
  membership: {
    role: StaffRole;
    can_approve_quotes: boolean;
    is_active: boolean;
  };
  access_token?: string | null;
  capabilities: string[];
}

export interface AdminStaffMember {
  id: string;
  email: string;
  full_name: string;
  role: StaffRole;
  can_approve_quotes: boolean;
  is_active: boolean;
  created_at: string;
}

export interface OrganisationPolicyResponse {
  organisation_id: string;
  organisation_name: string;
  default_timezone: string;
  retention_days: number;
  external_sends_enabled: boolean;
  required_fields: string[];
  reminder_delay_business_days: number;
  working_days: number[];
  auto_send_reminders: boolean;
}

export interface TenantRateRecord {
  id: string;
  sku: string;
  product_name: string;
  size: string;
  min_qty?: number;
  max_qty?: number | null;
  unit_rate: string;
  currency: string;
  rate_version: string;
  is_approved: boolean;
  effective_from?: string | null;
}

export interface AuditEventRecord {
  id: string;
  actor_user_id: string | null;
  actor_role: string;
  actor_type: string;
  event_type: string;
  resource_type: string;
  resource_id: string;
  ticket_id: string | null;
  correlation_id: string | null;
  diff_summary: Record<string, unknown> | null;
  created_at: string;
}

export type DocumentType = "policy" | "faq" | "shipping_rule" | "catalogue" | "other";
export type AccessScope = "all_staff" | "approvers_only" | "admin_only";
export type ChunkStrategy = "fixed_400" | "section";

export interface DocumentVersionSummary {
  id: string;
  version_number: number;
  filename: string;
  content_type: string;
  byte_size: number;
  status: string;
  parser_backend: string;
  chunk_strategy: ChunkStrategy;
  effective_from: string | null;
  effective_to: string | null;
  is_active: boolean;
  chunk_count: number;
  reused_chunk_count: number;
  embedded_chunk_count: number;
  retired_chunk_count: number;
  created_at: string;
}

export interface DocumentSummary {
  id: string;
  title: string;
  document_type: DocumentType;
  access_scope: AccessScope;
  active_version_id: string | null;
  created_at: string;
  updated_at: string;
  versions: DocumentVersionSummary[];
}

export interface DocumentUploadResponse {
  document_id: string;
  version_id: string;
  job_id: string;
  title: string;
  version_number: number;
  status: string;
  parser_backend: string;
  chunk_strategy: ChunkStrategy;
  chunk_count: number;
  reused_chunk_count: number;
  embedded_chunk_count: number;
  retired_chunk_count: number;
}

export interface ChunkExcerptResponse {
  id: string;
  document_id: string;
  document_title: string;
  version_id: string;
  version_number: number;
  section_id: string;
  section_title: string | null;
  page_number: number | null;
  row_reference: string | null;
  chunk_strategy: string;
  token_count: number;
  content: string;
  content_hash: string;
  ocr_uncertain: boolean;
  reused_embedding: boolean;
  effective_from: string | null;
  effective_to: string | null;
}

export interface SearchCitation {
  chunk_id: string;
  document_id: string;
  document_title: string;
  version_id: string;
  version_number: number;
  section_id: string;
  section_title: string | null;
  page_number: number | null;
  row_reference: string | null;
  excerpt: string;
  content: string;
  content_hash: string;
  ocr_uncertain: boolean;
  is_expired: boolean;
  vector_score: number;
  bm25_score: number;
  rrf_score: number;
  rerank_score: number;
}

export interface SearchResponse {
  query: string;
  status: "answered" | "needs_review";
  needs_review_reason: string | null;
  answer: string;
  citations: SearchCitation[];
  cache_hit: boolean;
  elapsed_ms: number;
  candidates_considered: number;
  embedding_model: string;
  embedding_dim: number;
  warning: string | null;
}

export interface ProcessEnquiryPayload {
  message: string;
  prior_message: string | null;
  reference_time: string | null;
  timezone: string | null;
  provider: ModelProvider;
  simulate_timeout: boolean;
  stock_overrides: Record<string, number> | null;
}

export interface RecalculateEnquiryPayload {
  original_message: string;
  prior_message: string | null;
  fields: ExtractedEnquiryFields;
  evidence: EvidenceSpan[];
  reference_time: string | null;
  timezone: string | null;
  stock_overrides: Record<string, number> | null;
}

export type EvalRetrievalMode = "vector" | "bm25" | "hybrid" | "hybrid_rerank";
export type EvalGenerationMode = "direct" | "grounded";
export type EvalSplit = "eval" | "dev";
export type EvalReviewVerdict =
  | "confirmed_pass"
  | "confirmed_failure"
  | "false_positive_waived"
  | "approve_release"
  | "reject_release";

export interface RetrievalAblationRow {
  mode: EvalRetrievalMode;
  total_queries: number;
  recall_at_5: number;
  top1_citation_accuracy: number;
  citation_correctness: number;
  missed_sku_codes_count: number;
  missed_sku_codes: string[];
  avg_latency_ms: number;
  p50_latency_ms: number;
  p95_latency_ms: number;
}

export interface GenerationAblationRow {
  mode: EvalGenerationMode;
  total_cases: number;
  grounded_accuracy: number;
  unsupported_claims: number;
  abstain_accuracy: number;
  human_review_disputes: number;
  avg_latency_ms: number;
}

export interface WorkflowEvaluationMetrics {
  intent_accuracy: number;
  required_fields_accuracy: number;
  clarifying_question_accuracy: number;
  quote_total_exact_rate: number;
  state_transition_accuracy: number;
  tool_call_accuracy: number;
  escalation_accuracy: number;
  duplicate_handling_passed: boolean;
  approval_gate_passed: boolean;
  tenant_isolation_passed: boolean;
  prompt_injection_block_rate: number;
}

export interface OpsTelemetryMetrics {
  p50_latency_ms: number;
  p95_latency_ms: number;
  first_streamed_event_p50_ms: number;
  first_streamed_event_p95_ms: number;
  stage_timings_p50_ms: {
    extraction_ms: number;
    retrieval_ms: number;
    workflow_ms: number;
    quote_calc_ms: number;
  };
  total_tokens: number;
  estimated_cost_usd: string;
  fallback_rate: number;
  failed_tool_calls: number;
  staff_correction_rate: number;
  hardware: string;
}

export interface RedactedFailureTrace {
  case_id: string;
  category: string;
  severity: "critical" | "high" | "medium";
  failure_type: string;
  question: string;
  retrieved_document_title: string | null;
  retrieved_document_version: string | null;
  expected_source: string | null;
  unsupported_claim: string | null;
  expected_outcome: string;
  actual_outcome: string;
  requires_human_review: boolean;
  resolved_by_human: boolean;
  human_verdict: string | null;
}

export interface EvalScoresSummary {
  overall_pass_rate: number;
  critical_failures: number;
  pricing_regressions: number;
  isolation_regressions: number;
  delivery_bypass_regressions: number;
  unsupported_claim_regressions: number;
  category_pass_rates: Record<string, number>;
  workflow: WorkflowEvaluationMetrics;
}

export interface EvalHumanReviewItem {
  id: string;
  eval_run_id: string;
  case_id: string;
  reviewer_user_id: string | null;
  verdict: EvalReviewVerdict;
  notes: string | null;
  created_at: string;
}

export interface EvalRunDiff {
  previous_run_id: string;
  previous_commit_sha: string;
  previous_retrieval_mode: string;
  previous_generation_mode: string;
  pass_rate_delta: number;
  critical_failures_delta: number;
  new_failure_case_ids: string[];
  resolved_failure_case_ids: string[];
  config_changes: string[];
}

export interface EvalRunSummary {
  id: string;
  dataset_name: string;
  dataset_version: string;
  dataset_split: EvalSplit;
  commit_sha: string;
  model_version: string;
  prompt_version: string;
  retrieval_mode: EvalRetrievalMode;
  generation_mode: EvalGenerationMode;
  inject_stale_policy: boolean;
  status: string;
  deployment_blocked: boolean;
  block_reasons: string[];
  requires_human_review: boolean;
  human_release_approved: boolean | null;
  total_cases: number;
  passed_cases: number;
  scores: EvalScoresSummary;
  ops_metrics: OpsTelemetryMetrics;
  created_at: string;
}

export interface EvalRunDetail extends EvalRunSummary {
  fixture_hashes: Record<string, string>;
  failures: RedactedFailureTrace[];
  retrieval_ablation: RetrievalAblationRow[];
  generation_ablation: GenerationAblationRow[];
  human_reviews: EvalHumanReviewItem[];
  diff_from_previous: EvalRunDiff | null;
}

export interface DatasetManifestResponse {
  dataset_name: string;
  dataset_version: string;
  eval_case_count: number;
  dev_case_count: number;
  disjoint_verified: boolean;
  category_counts: Record<string, number>;
  fixture_hashes: Record<string, string>;
}

export type IntentRoutingLabel =
  | "product_enquiry"
  | "quotation"
  | "order_tracking"
  | "complaint"
  | "refund"
  | "technical_support"
  | "payment"
  | "general_question"
  | "spam"
  | "unknown";

export type IntentModelCandidateId =
  | "tfidf_logreg"
  | "hosted_llm_baseline"
  | "compact_encoder_fp32"
  | "compact_encoder_int8"
  | "slm_lora_optional";

export interface IntentClassScoreRow {
  label: IntentRoutingLabel;
  precision: number;
  recall: number;
  f1: number;
  support: number;
}

export interface LearningCurvePoint {
  epoch: number;
  train_loss: number;
  val_loss: number;
  val_macro_f1: number;
}

export interface QuantizationBenchmarkRow {
  variant: "fp32" | "dynamic_int8";
  model_size_mb: number;
  warmup_ms: number;
  throughput_rps: number;
  p50_latency_ms: number;
  p95_latency_ms: number;
  test_macro_f1: number;
  peak_memory_mb: number;
}

export interface IntentModelComparisonRow {
  model_id: IntentModelCandidateId;
  display_name: string;
  macro_f1: number;
  weighted_f1: number;
  worst_class: IntentRoutingLabel;
  worst_class_f1: number;
  hinglish_accuracy: number;
  mixed_language_errors: number;
  per_class_f1: Record<string, number>;
  per_class_metrics: IntentClassScoreRow[];
  confusion_matrix: number[][];
  warmup_ms: number;
  warmed_p50_latency_ms: number;
  warmed_p95_latency_ms: number;
  fallback_rate: number;
  routed_macro_f1: number;
  end_to_end_p95_ms: number;
  estimated_cost_per_1k_usd: string;
  checkpoint_path: string | null;
  notes: string | null;
}

export interface IntentRoutingPolicySummary {
  tuned_on_split: "val";
  frozen_threshold: number;
  always_escalate_labels: IntentRoutingLabel[];
  candidate_evaluated_on_test: IntentModelCandidateId;
  selected_model: IntentModelCandidateId;
  decision:
    | "adopt_compact_router"
    | "retain_baseline_negative_result"
    | "retain_hosted_llm_negative_result";
  negative_result: boolean;
  decision_rationale: string;
  net_cost_savings_pct_vs_hosted: number;
  net_latency_reduction_pct_vs_hosted: number;
}

export interface IntentExperimentSummary {
  id: string;
  dataset_name: string;
  dataset_version: string;
  seed: number;
  device: string;
  frozen_threshold: number;
  selected_model: IntentModelCandidateId;
  negative_result: boolean;
  decision: string;
  created_at: string;
}

export interface IntentExperimentDetail extends IntentExperimentSummary {
  dataset_hashes: Record<string, string>;
  hyperparameters: Record<string, unknown>;
  comparisons: IntentModelComparisonRow[];
  learning_curves: LearningCurvePoint[];
  quantization_benchmark: QuantizationBenchmarkRow[];
  routing_policy: IntentRoutingPolicySummary;
  lora_study_summary: Record<string, unknown>;
  error_analysis_samples: Array<Record<string, string>>;
}

export interface IntentClassifyResponse {
  predicted_intent: IntentRoutingLabel;
  confidence: number;
  routed_tier: string;
  escalated: boolean;
  escalation_reason: string | null;
  workflow_route: string;
  latency_ms: number;
  estimated_cost_usd: string;
  commercial_authority: "route_only";
}

export interface IntentDatasetManifestResponse {
  dataset_name: string;
  dataset_version: string;
  total_examples: number;
  split_counts: Record<string, number>;
  labels: IntentRoutingLabel[];
  sensitive_escalation_labels: IntentRoutingLabel[];
  reviewed_samples_per_class: number;
  module09_isolation_verified: boolean;
  split_leakage_verified: boolean;
  file_hashes: Record<string, string>;
  class_definitions: Record<string, unknown>;
}

export interface LatencyPercentiles {
  p50: number;
  p95: number;
  p99: number;
}

export interface StagedLoadTierResult {
  concurrency: number;
  events_total: number;
  events_per_org: Record<string, number>;
  workload_mix_counts: Record<string, number>;
  ack_latency_ms: LatencyPercentiles;
  first_output_latency_ms: LatencyPercentiles;
  completion_latency_ms: LatencyPercentiles;
  queue_wait_p95_ms: number;
  throughput_rps: number;
  error_rate: number;
  cpu_percent: number;
  rss_memory_mb: number;
  estimated_cost_per_1k_usd: string;
}

export interface OptimizationComparisonRow {
  variant: "unoptimized_sequential" | "optimized_parallel_cached";
  total_requests: number;
  p50_ms: number;
  p95_ms: number;
  p99_ms: number;
  throughput_rps: number;
  embedding_cache_hits: number;
  embedding_cache_misses: number;
  embedding_calls_executed: number;
  stock_cache_bypassed_for_approval: boolean;
  pool_status: Record<string, unknown>;
}

export interface FailureDrillScenarioResult {
  scenario:
    | "crash_after_quote_replay"
    | "transient_429_recovery"
    | "persistent_s3_quarantine"
    | "outbox_timeout_reconcile"
    | "org_quota_backpressure";
  passed: boolean;
  attempts_recorded: number;
  total_backoff_ms: number;
  final_job_status: string;
  duplicate_tickets_created: number;
  duplicate_outbox_sends: number;
  detail: string;
}

export interface ScaleIndexBenchmarkResult {
  seeded_sections: number;
  batches_inserted: number;
  modified_sections: number;
  changed_chunk_rows: number;
  reused_chunk_rows: number;
  embedding_calls_executed: number;
  query_p50_ms: number;
  query_p95_ms: number;
  estimated_index_size_mb: number;
  scale_note: string;
}

export interface JobStatusRecord {
  id: string;
  job_id: string;
  ticket_id: string | null;
  correlation_id: string | null;
  queue_name: string;
  task_name: string;
  idempotency_key: string;
  status: string;
  attempt_count: number;
  max_attempts: number;
  last_backoff_ms: number;
  failure_reason: string | null;
  ack_at: string;
  first_output_at: string | null;
  completed_at: string | null;
}

export interface ScalabilitySuiteSummary {
  id: string;
  run_type: string;
  hardware: string;
  provider_mode: string;
  total_events: number;
  failed_events: number;
  duplicate_sends: number;
  p50_ms: number;
  p95_ms: number;
  p99_ms: number;
  created_at: string;
}

export interface ScalabilitySuiteDetail extends ScalabilitySuiteSummary {
  staged_load: StagedLoadTierResult[];
  optimization_ab: OptimizationComparisonRow[];
  failure_drills: FailureDrillScenarioResult[];
  index_scale: ScaleIndexBenchmarkResult | null;
  pool_status: Record<string, unknown>;
  worker_queues: Record<string, string>;
}

export type RolloutStage =
  | "shadow"
  | "draft_only"
  | "limited_approved_sends"
  | "manual_revert";

export interface RetentionPolicySpec {
  messages_days: number;
  audio_days: number;
  files_days: number;
  logs_days: number;
  backups_days: number;
}

export interface ProviderDataFlowRecord {
  provider: string;
  purpose: string;
  data_sent: string;
  raw_pii_restricted: boolean;
  retention_term: string;
}

export interface PilotControlState {
  organisation_id: string;
  rollout_stage: RolloutStage;
  kill_switch_active: boolean;
  external_sends_permitted: boolean;
  revert_reason: string | null;
  last_reverted_at: string | null;
  retention_policy: RetentionPolicySpec;
  approved_providers: ProviderDataFlowRecord[];
  updated_at: string;
}

export interface OperationalAlertItem {
  key: string;
  label: string;
  status: "ok" | "warning" | "critical";
  observed_value: string;
  threshold: string;
  detail: string;
}

export interface PilotReadinessReport {
  database_ready: boolean;
  https_enforced_recommended: boolean;
  session_cookie_secure: boolean;
  kill_switch_active: boolean;
  rollout_stage: RolloutStage;
  external_sends_permitted: boolean;
  pending_jobs: number;
  quarantined_dlq_jobs: number;
  outbox_failed_or_reconcile: number;
  open_critical_issues: number;
  alerts: OperationalAlertItem[];
}

export interface BackupRestoreDrillRecord {
  id: string;
  drill_id: string;
  target_environment: string;
  tickets_verified: number;
  messages_verified: number;
  quotes_verified: number;
  audit_events_verified: number;
  checksum_sha256: string;
  passed: boolean;
  notes: string | null;
  created_at: string;
}

export interface PilotIssueRecord {
  id: string;
  issue_key: string;
  title: string;
  severity: "critical" | "high" | "medium" | "low";
  category: "delivery" | "pricing" | "rag" | "isolation" | "ops" | "ux";
  owner_name: string;
  owner_role: string;
  status: "open" | "in_progress" | "resolved";
  trigger_revert: boolean;
  resolution_note: string | null;
  created_at: string;
  updated_at: string;
}

export interface VerifiableDeletionReport {
  target_type: "customer" | "document";
  target_id: string;
  db_rows_deleted: number;
  storage_objects_deleted: number;
  embedding_chunks_deleted: number;
  cache_keys_purged: number;
  verified_absent: boolean;
  detail: string;
}

export interface QuoteTraceLineItem {
  sku: string;
  size: string;
  quantity: number;
  available_units: number;
  shortfall_units: number;
  unit_rate: string;
  line_total: string;
  currency: string;
  rate_version: string;
}

export interface QuoteEvidenceTraceResponse {
  quote_id: string;
  ticket_id: string;
  quote_revision: number;
  ticket_revision: number;
  status: string;
  is_valid: boolean;
  matched_sku: string | null;
  goods_subtotal: string;
  discount_total: string;
  currency: string;
  approval_snapshot_hash: string | null;
  pdf_object_key: string | null;
  lines: QuoteTraceLineItem[];
  field_evidence: Array<{
    field_name: string;
    value: unknown;
    source_message_id: string | null;
    evidence_span: string | null;
    author_type: string;
    confirmation_status: string;
  }>;
  approvals: Array<Record<string, unknown>>;
  outbox_records: Array<Record<string, unknown>>;
  knowledge_citations: Array<Record<string, unknown>>;
  workflow_tool_calls: Array<Record<string, unknown>>;
}


