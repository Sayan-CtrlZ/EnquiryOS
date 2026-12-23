import type {
  AccessScope,
  AdminStaffMember,
  AttachmentSummary,
  AuditEventRecord,
  AuthSessionResponse,
  BackupRestoreDrillRecord,
  CatalogOverviewResponse,
  ChannelsStatusResponse,
  ChunkExcerptResponse,
  ChunkStrategy,
  CsvImportCommitResponse,
  CsvImportPreviewResponse,
  CustomerPreferenceRecord,
  DatasetManifestResponse,
  DocumentSummary,
  DocumentType,
  DocumentUploadResponse,
  EnquiryEvaluationResponse,
  EvalGenerationMode,
  EvalRetrievalMode,
  EvalReviewVerdict,
  EvalRunDetail,
  EvalRunSummary,
  EvalSplit,
  FixturesResponse,
  IntentClassifyResponse,
  IntentDatasetManifestResponse,
  IntentExperimentDetail,
  IntentExperimentSummary,
  HealthResponse,
  IngestMessagePayload,
  IngestMessageResponse,
  IngestionJobSummary,
  JobStatusRecord,
  OrganisationPolicyResponse,
  OutboxMessageSummary,
  OverviewDashboardResponse,
  PersistedQuoteSummary,
  PilotControlState,
  PilotIssueRecord,
  PilotReadinessReport,
  ProcessEnquiryPayload,
  QuoteEvidenceTraceResponse,
  RecalculateEnquiryPayload,
  ReminderRecord,
  ReminderStatus,
  RolloutStage,
  ScalabilitySuiteDetail,
  ScalabilitySuiteSummary,
  SearchResponse,
  SseFrameItem,
  StaffRole,
  TenantRateRecord,
  TicketDetailResponse,
  TicketListItem,
  TicketMemorySnapshot,
  TicketPatchPayload,
  VerifiableDeletionReport,
  WebChatMessageResponse,
  WebChatSessionResponse,
  WorkflowRunDetail,
} from "../types/enquiry";
import { bumpMutationEpoch, clearTenantCache } from "./workspaceCache";

const READ_ONLY_POST_PATHS = new Set([
  "/v1/auth/login",
  "/v1/search",
  "/v1/prototype/process-enquiry",
  "/v1/prototype/recalculate",
  "/v1/admin/products/import/preview",
]);

const configuredApiBase = import.meta.env.VITE_API_BASE_URL?.toString().trim();
const API_BASE_URL = configuredApiBase
  ? configuredApiBase === "/"
    ? ""
    : configuredApiBase.replace(/\/+$/, "")
  : import.meta.env.PROD
    ? ""
    : "http://127.0.0.1:8000";

interface ApiErrorShape {
  error?: {
    code?: string;
    message?: string;
    correlation_id?: string;
  };
}

export class ApiRequestError extends Error {
  status: number;
  code?: string;

  constructor(message: string, status: number, code?: string) {
    super(message);
    this.name = "ApiRequestError";
    this.status = status;
    this.code = code;
  }
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const isMultipart = init?.body instanceof FormData;
  const baseHeaders: Record<string, string> = isMultipart
    ? {}
    : { "Content-Type": "application/json" };

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    credentials: "include",
    headers: {
      ...baseHeaders,
      ...(init?.headers ?? {}),
    },
  });

  const rawText = await response.text();
  let parsed: unknown = null;
  if (rawText) {
    try {
      parsed = JSON.parse(rawText);
    } catch {
      parsed = null;
    }
  }

  if (!response.ok) {
    if (response.status === 401 && path !== "/v1/auth/me" && path !== "/v1/auth/login") {
      clearTenantCache();
    }
    const errObj = (parsed as ApiErrorShape | null)?.error;
    const message =
      errObj?.message || `Request failed with HTTP ${response.status}`;
    const corr = errObj?.correlation_id ? ` [${errObj.correlation_id}]` : "";
    throw new ApiRequestError(`${message}${corr}`, response.status, errObj?.code);
  }

  const method = (init?.method ?? "GET").toUpperCase();
  if (path === "/v1/auth/logout") {
    clearTenantCache();
  } else if (
    method !== "GET" &&
    method !== "HEAD" &&
    !READ_ONLY_POST_PATHS.has(path)
  ) {
    bumpMutationEpoch();
  }

  return parsed as T;
}

export function fetchHealth(): Promise<HealthResponse> {
  return requestJson<HealthResponse>("/health");
}

export function fetchFixtures(): Promise<FixturesResponse> {
  return requestJson<FixturesResponse>("/v1/prototype/fixtures");
}

export function processEnquiry(
  payload: ProcessEnquiryPayload,
): Promise<EnquiryEvaluationResponse> {
  return requestJson<EnquiryEvaluationResponse>(
    "/v1/prototype/process-enquiry",
    {
      method: "POST",
      body: JSON.stringify(payload),
    },
  );
}

export function recalculateEnquiry(
  payload: RecalculateEnquiryPayload,
): Promise<EnquiryEvaluationResponse> {
  return requestJson<EnquiryEvaluationResponse>("/v1/prototype/recalculate", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function loginStaff(
  email: string,
  password: string,
): Promise<AuthSessionResponse> {
  return requestJson<AuthSessionResponse>("/v1/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
}

export function logoutStaff(): Promise<{ status: string }> {
  return requestJson<{ status: string }>("/v1/auth/logout", {
    method: "POST",
  });
}

export function fetchAuthMe(): Promise<AuthSessionResponse> {
  return requestJson<AuthSessionResponse>("/v1/auth/me");
}

export function ingestMessage(
  payload: IngestMessagePayload,
): Promise<IngestMessageResponse> {
  return requestJson<IngestMessageResponse>("/v1/messages", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function fetchTickets(stage?: string): Promise<TicketListItem[]> {
  const query = stage && stage !== "all" ? `?stage=${encodeURIComponent(stage)}` : "";
  return requestJson<TicketListItem[]>(`/v1/tickets${query}`);
}

export function fetchTicketDetail(ticketId: string): Promise<TicketDetailResponse> {
  return requestJson<TicketDetailResponse>(`/v1/tickets/${ticketId}`);
}

export function patchTicket(
  ticketId: string,
  payload: TicketPatchPayload,
): Promise<TicketDetailResponse> {
  return requestJson<TicketDetailResponse>(`/v1/tickets/${ticketId}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function createPersistedQuote(
  ticketId: string,
  ticketRevision: number,
): Promise<PersistedQuoteSummary> {
  return requestJson<PersistedQuoteSummary>("/v1/quotes", {
    method: "POST",
    body: JSON.stringify({ ticket_id: ticketId, ticket_revision: ticketRevision }),
  });
}

export function approvePersistedQuote(
  quoteId: string,
  quoteRevision: number,
  decision: "approve" | "reject",
  reason?: string,
): Promise<PersistedQuoteSummary> {
  return requestJson<PersistedQuoteSummary>(`/v1/quotes/${quoteId}/approve`, {
    method: "POST",
    body: JSON.stringify({
      quote_revision: quoteRevision,
      decision,
      reason: reason ?? null,
    }),
  });
}

export function sendPersistedQuote(
  quoteId: string,
  quoteRevision: number,
  channel = "simulated_email",
  simulateTimeout = false,
): Promise<PersistedQuoteSummary> {
  return requestJson<PersistedQuoteSummary>(`/v1/quotes/${quoteId}/send`, {
    method: "POST",
    body: JSON.stringify({
      quote_revision: quoteRevision,
      channel,
      simulate_timeout: simulateTimeout,
    }),
  });
}

export function fetchAdminUsers(): Promise<AdminStaffMember[]> {
  return requestJson<AdminStaffMember[]>("/v1/admin/users");
}

export function createAdminUser(payload: {
  email: string;
  full_name: string;
  password: string;
  role: StaffRole;
  can_approve_quotes?: boolean;
}): Promise<AdminStaffMember> {
  return requestJson<AdminStaffMember>("/v1/admin/users", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function updateAdminUser(
  userId: string,
  payload: {
    role?: StaffRole;
    can_approve_quotes?: boolean;
    is_active?: boolean;
  },
): Promise<AdminStaffMember> {
  return requestJson<AdminStaffMember>(`/v1/admin/users/${userId}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function fetchPolicies(): Promise<OrganisationPolicyResponse> {
  return requestJson<OrganisationPolicyResponse>("/v1/admin/policies");
}

export function updatePolicies(payload: {
  default_timezone?: string;
  retention_days?: number;
  external_sends_enabled?: boolean;
  required_fields?: string[];
  reminder_delay_business_days?: number;
  working_days?: number[];
}): Promise<OrganisationPolicyResponse> {
  return requestJson<OrganisationPolicyResponse>("/v1/admin/policies", {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function fetchTenantRates(): Promise<TenantRateRecord[]> {
  return requestJson<TenantRateRecord[]>("/v1/rates");
}

export function fetchAuditEvents(): Promise<AuditEventRecord[]> {
  return requestJson<AuditEventRecord[]>("/v1/audit-events");
}

export function fetchDocuments(): Promise<DocumentSummary[]> {
  return requestJson<DocumentSummary[]>("/v1/documents");
}

export function uploadDocument(params: {
  file: File;
  title: string;
  document_type: DocumentType;
  access_scope: AccessScope;
  chunk_strategy: ChunkStrategy;
  document_id?: string | null;
  effective_to?: string | null;
}): Promise<DocumentUploadResponse> {
  const form = new FormData();
  form.append("file", params.file);
  form.append("title", params.title);
  form.append("document_type", params.document_type);
  form.append("access_scope", params.access_scope);
  form.append("chunk_strategy", params.chunk_strategy);
  if (params.document_id) {
    form.append("document_id", params.document_id);
  }
  if (params.effective_to) {
    form.append("effective_to", params.effective_to);
  }
  return requestJson<DocumentUploadResponse>("/v1/documents", {
    method: "POST",
    body: form,
  });
}

export function fetchChunkExcerpt(
  documentId: string,
  chunkId: string,
): Promise<ChunkExcerptResponse> {
  return requestJson<ChunkExcerptResponse>(
    `/v1/documents/${documentId}/chunks/${chunkId}`,
  );
}

export function searchKnowledge(params: {
  query: string;
  document_type?: DocumentType | null;
  top_k?: number;
  provider?: "mock" | "groq";
}): Promise<SearchResponse> {
  return requestJson<SearchResponse>("/v1/search", {
    method: "POST",
    body: JSON.stringify({
      query: params.query,
      document_type: params.document_type ?? null,
      top_k: params.top_k ?? 5,
      include_answer: true,
      provider: params.provider,
    }),
  });
}

export async function fetchQuotePdfBlobUrl(quoteId: string): Promise<string> {
  const response = await fetch(`${API_BASE_URL}/v1/quotes/${quoteId}/pdf`, {
    credentials: "include",
  });
  if (!response.ok) {
    throw new ApiRequestError(
      `PDF download failed with HTTP ${response.status}`,
      response.status,
    );
  }
  const blob = await response.blob();
  return URL.createObjectURL(blob);
}

export function fetchChannelsStatus(): Promise<ChannelsStatusResponse> {
  return requestJson<ChannelsStatusResponse>("/v1/channels/status");
}

export function uploadAttachment(params: {
  file: File;
  ticket_id?: string | null;
  is_fabric_sample?: boolean;
  sample_id?: string | null;
  storage_location?: string | null;
  staff_notes?: string | null;
  simulate_transcription_failure?: boolean;
  mock_transcript?: string | null;
}): Promise<AttachmentSummary> {
  const form = new FormData();
  form.append("file", params.file);
  if (params.ticket_id) form.append("ticket_id", params.ticket_id);
  if (params.is_fabric_sample) form.append("is_fabric_sample", "true");
  if (params.sample_id) form.append("sample_id", params.sample_id);
  if (params.storage_location) form.append("storage_location", params.storage_location);
  if (params.staff_notes) form.append("staff_notes", params.staff_notes);
  if (params.simulate_transcription_failure) {
    form.append("simulate_transcription_failure", "true");
  }
  if (params.mock_transcript) form.append("mock_transcript", params.mock_transcript);
  return requestJson<AttachmentSummary>("/v1/attachments", {
    method: "POST",
    body: form,
  });
}

export async function fetchAttachmentBlobUrl(attachmentId: string): Promise<string> {
  const response = await fetch(`${API_BASE_URL}/v1/attachments/${attachmentId}/download`, {
    credentials: "include",
  });
  if (!response.ok) {
    throw new ApiRequestError(
      `Attachment download failed with HTTP ${response.status}`,
      response.status,
    );
  }
  const blob = await response.blob();
  return URL.createObjectURL(blob);
}

export function confirmFabricSample(
  attachmentId: string,
  payload: {
    sample_id?: string | null;
    storage_location?: string | null;
    staff_notes?: string | null;
    gsm_confirmed?: boolean;
    composition_confirmed?: boolean;
  },
): Promise<AttachmentSummary> {
  return requestJson<AttachmentSummary>(`/v1/attachments/${attachmentId}/sample`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function createWebChatSession(payload: {
  external_id: string;
  sender_name?: string | null;
  thread_reference?: string | null;
}): Promise<WebChatSessionResponse> {
  return requestJson<WebChatSessionResponse>("/v1/channels/webchat/session", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function sendWebChatMessage(
  conversationToken: string,
  payload: {
    provider_message_id: string;
    text: string;
    provider?: "mock" | "groq";
  },
): Promise<WebChatMessageResponse> {
  return requestJson<WebChatMessageResponse>("/v1/channels/webchat/messages", {
    method: "POST",
    headers: { "X-WebChat-Token": conversationToken },
    body: JSON.stringify(payload),
  });
}

export async function fetchWebChatStreamEvents(
  conversationToken: string,
  lastEventId: number,
): Promise<SseFrameItem[]> {
  const response = await fetch(
    `${API_BASE_URL}/v1/channels/webchat/stream?last_event_id=${lastEventId}`,
    {
      headers: { "X-WebChat-Token": conversationToken },
    },
  );
  if (!response.ok) {
    throw new ApiRequestError(
      `SSE stream request failed with HTTP ${response.status}`,
      response.status,
    );
  }
  const text = await response.text();
  const frames: SseFrameItem[] = [];
  for (const rawBlock of text.split(/\n\n+/)) {
    const block = rawBlock.trim();
    if (!block) continue;
    let id = "";
    let event = "message";
    let dataRaw = "{}";
    for (const line of block.split("\n")) {
      if (line.startsWith("id:")) id = line.slice(3).trim();
      else if (line.startsWith("event:")) event = line.slice(6).trim();
      else if (line.startsWith("data:")) dataRaw = line.slice(5).trim();
    }
    try {
      frames.push({ id, event, data: JSON.parse(dataRaw) as Record<string, unknown> });
    } catch {
      frames.push({ id, event, data: { raw: dataRaw } });
    }
  }
  return frames;
}

export function sendEmailInbound(payload: {
  from_email: string;
  from_name?: string | null;
  subject: string;
  message_id: string;
  gmail_thread_id?: string | null;
  body_text: string;
  headers?: Record<string, string>;
  attachment_ids?: string[];
  buyer_timezone?: string;
  provider?: "mock" | "groq";
}): Promise<{
  ignored: boolean;
  reason?: string | null;
  ticket_id?: string | null;
  job_id?: string | null;
  deduplicated: boolean;
  stage?: string | null;
  revision?: number | null;
  quoted_text_separated: boolean;
  suggested_match_ticket_id?: string | null;
}> {
  return requestJson("/v1/channels/email/inbound", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function dispatchOutbox(
  outboxId: string,
  simulateTimeout = false,
): Promise<OutboxMessageSummary> {
  return requestJson<OutboxMessageSummary>(`/v1/outbox/${outboxId}/dispatch`, {
    method: "POST",
    body: JSON.stringify({ simulate_timeout: simulateTimeout }),
  });
}

export function reconcileOutbox(
  outboxId: string,
  providerConfirmedSent: boolean,
  note?: string,
): Promise<OutboxMessageSummary> {
  return requestJson<OutboxMessageSummary>(`/v1/outbox/${outboxId}/reconcile`, {
    method: "POST",
    body: JSON.stringify({
      provider_confirmed_sent: providerConfirmedSent,
      note: note ?? null,
    }),
  });
}

export function markOutboxManualSent(
  outboxId: string,
  note?: string,
): Promise<OutboxMessageSummary> {
  return requestJson<OutboxMessageSummary>(`/v1/outbox/${outboxId}/manual-sent`, {
    method: "POST",
    body: JSON.stringify({ note: note ?? null }),
  });
}

export function fetchOverviewDashboard(params?: {
  bucket?: string;
  owner_id?: string;
  channel?: string;
  search?: string;
  date_from?: string;
  date_to?: string;
}): Promise<OverviewDashboardResponse> {
  const qs = new URLSearchParams();
  if (params?.bucket && params.bucket !== "all") qs.set("bucket", params.bucket);
  if (params?.owner_id && params.owner_id !== "all") qs.set("owner_id", params.owner_id);
  if (params?.channel && params.channel !== "all") qs.set("channel", params.channel);
  if (params?.search?.trim()) qs.set("search", params.search.trim());
  if (params?.date_from) qs.set("date_from", params.date_from);
  if (params?.date_to) qs.set("date_to", params.date_to);
  const suffix = qs.toString() ? `?${qs.toString()}` : "";
  return requestJson<OverviewDashboardResponse>(`/v1/dashboard/overview${suffix}`);
}

export function scheduleTicketReminder(
  ticketId: string,
  payload?: { business_days?: number; custom_note?: string; quote_id?: string },
): Promise<ReminderRecord> {
  return requestJson<ReminderRecord>(`/v1/tickets/${ticketId}/reminders`, {
    method: "POST",
    body: JSON.stringify(payload ?? {}),
  });
}

export function updateReminderStatus(
  reminderId: string,
  status: ReminderStatus,
  reason?: string,
): Promise<ReminderRecord> {
  return requestJson<ReminderRecord>(`/v1/reminders/${reminderId}`, {
    method: "PATCH",
    body: JSON.stringify({ status, reason: reason ?? null }),
  });
}

export function unmergeTicket(
  ticketId: string,
  sourceTicketId?: string,
  reason?: string,
): Promise<TicketDetailResponse> {
  return requestJson<TicketDetailResponse>(`/v1/tickets/${ticketId}/unmerge`, {
    method: "POST",
    body: JSON.stringify({
      source_ticket_id: sourceTicketId ?? null,
      reason: reason ?? null,
    }),
  });
}

export function fetchCatalogOverview(): Promise<CatalogOverviewResponse> {
  return requestJson<CatalogOverviewResponse>("/v1/catalog/overview");
}

export function previewCatalogCsv(csvContent: string): Promise<CsvImportPreviewResponse> {
  return requestJson<CsvImportPreviewResponse>("/v1/admin/products/import/preview", {
    method: "POST",
    body: JSON.stringify({ csv_content: csvContent }),
  });
}

export function commitCatalogCsv(csvContent: string): Promise<CsvImportCommitResponse> {
  return requestJson<CsvImportCommitResponse>("/v1/admin/products/import/commit", {
    method: "POST",
    body: JSON.stringify({ csv_content: csvContent }),
  });
}

export function fetchIngestionJobs(): Promise<IngestionJobSummary[]> {
  return requestJson<IngestionJobSummary[]>("/v1/jobs");
}

export function fetchTicketMemory(ticketId: string): Promise<TicketMemorySnapshot> {
  return requestJson<TicketMemorySnapshot>(`/v1/tickets/${ticketId}/memory`);
}

export function upsertCustomerPreference(
  customerId: string,
  payload: { pref_key: string; pref_value: string; confirmation_status?: "confirmed" | "pending" },
): Promise<CustomerPreferenceRecord> {
  return requestJson<CustomerPreferenceRecord>(`/v1/customers/${customerId}/preferences`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function deleteCustomerPreference(
  customerId: string,
  prefId: string,
): Promise<void> {
  return requestJson<void>(`/v1/customers/${customerId}/preferences/${prefId}`, {
    method: "DELETE",
  });
}

export function resumeWorkflowRun(runId: string): Promise<WorkflowRunDetail> {
  return requestJson<WorkflowRunDetail>(`/v1/workflows/${runId}/resume`, {
    method: "POST",
  });
}

export function fetchEvalDatasetInfo(): Promise<DatasetManifestResponse> {
  return requestJson<DatasetManifestResponse>("/v1/evals/dataset-info");
}

export function fetchEvalRuns(limit = 20): Promise<EvalRunSummary[]> {
  return requestJson<EvalRunSummary[]>(`/v1/evals?limit=${limit}`);
}

export function triggerEvalRun(payload: {
  split: EvalSplit;
  retrieval_mode: EvalRetrievalMode;
  generation_mode: EvalGenerationMode;
  run_ablations: boolean;
  inject_stale_policy: boolean;
}): Promise<EvalRunDetail> {
  return requestJson<EvalRunDetail>("/v1/evals", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function fetchEvalRunDetail(runId: string): Promise<EvalRunDetail> {
  return requestJson<EvalRunDetail>(`/v1/evals/${runId}`);
}

export function submitEvalReview(
  runId: string,
  payload: {
    case_id: string;
    verdict: EvalReviewVerdict;
    notes?: string;
  },
): Promise<EvalRunDetail> {
  return requestJson<EvalRunDetail>(`/v1/evals/${runId}/review`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function fetchIntentDatasetInfo(): Promise<IntentDatasetManifestResponse> {
  return requestJson<IntentDatasetManifestResponse>("/v1/intent-routing/dataset-info");
}

export function fetchIntentExperiments(limit = 20): Promise<IntentExperimentSummary[]> {
  return requestJson<IntentExperimentSummary[]>(`/v1/intent-routing/experiments?limit=${limit}`);
}

export function runIntentExperiment(payload: {
  seed?: number;
  train_compact_encoder?: boolean;
  run_quantization_benchmark?: boolean;
  run_lora_study?: boolean;
  encoder_epochs?: number;
  hosted_provider?: "mock" | "groq";
  force_negative_threshold?: number | null;
}): Promise<IntentExperimentDetail> {
  return requestJson<IntentExperimentDetail>("/v1/intent-routing/experiments", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function fetchIntentExperimentDetail(
  experimentId: string,
): Promise<IntentExperimentDetail> {
  return requestJson<IntentExperimentDetail>(`/v1/intent-routing/experiments/${experimentId}`);
}

export function classifyIntentRoute(payload: {
  message: string;
  experiment_run_id?: string | null;
}): Promise<IntentClassifyResponse> {
  return requestJson<IntentClassifyResponse>("/v1/intent-routing/classify", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function fetchScalabilityRuns(limit = 20): Promise<ScalabilitySuiteSummary[]> {
  return requestJson<ScalabilitySuiteSummary[]>(`/v1/scalability/runs?limit=${limit}`);
}

export function fetchScalabilityRunDetail(runId: string): Promise<ScalabilitySuiteDetail> {
  return requestJson<ScalabilitySuiteDetail>(`/v1/scalability/runs/${runId}`);
}

export function runScalabilitySuite(payload: {
  concurrencies?: number[];
  events_per_tier?: number;
  run_optimization_ab?: boolean;
  run_failure_drills?: boolean;
  run_index_scale_probe?: boolean;
  index_seed_sections?: number;
}): Promise<ScalabilitySuiteDetail> {
  return requestJson<ScalabilitySuiteDetail>("/v1/scalability/runs", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function fetchScalabilityJobs(
  status?: string,
  limit = 50,
): Promise<JobStatusRecord[]> {
  const qs = status
    ? `?status=${encodeURIComponent(status)}&limit=${limit}`
    : `?limit=${limit}`;
  return requestJson<JobStatusRecord[]>(`/v1/scalability/jobs${qs}`);
}

export function fetchPilotControls(): Promise<PilotControlState> {
  return requestJson<PilotControlState>("/v1/pilot/controls");
}

export function updatePilotControls(payload: {
  rollout_stage?: RolloutStage;
  kill_switch_active?: boolean;
  revert_reason?: string;
}): Promise<PilotControlState> {
  return requestJson<PilotControlState>("/v1/pilot/controls", {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function engagePilotKillSwitch(
  reason: string,
  revertToManual = true,
): Promise<PilotControlState> {
  return requestJson<PilotControlState>("/v1/pilot/kill-switch", {
    method: "POST",
    body: JSON.stringify({ reason, revert_to_manual: revertToManual }),
  });
}

export function fetchPilotReadiness(): Promise<PilotReadinessReport> {
  return requestJson<PilotReadinessReport>("/v1/pilot/readiness");
}

export function fetchBackupDrills(): Promise<BackupRestoreDrillRecord[]> {
  return requestJson<BackupRestoreDrillRecord[]>("/v1/pilot/backup-drills");
}

export function runBackupRestoreRehearsal(): Promise<BackupRestoreDrillRecord> {
  return requestJson<BackupRestoreDrillRecord>("/v1/pilot/backup-restore-rehearsal", {
    method: "POST",
  });
}

export function recoverQuarantinedJob(jobId: string): Promise<JobStatusRecord> {
  return requestJson<JobStatusRecord>(
    `/v1/pilot/jobs/${encodeURIComponent(jobId)}/recover`,
    { method: "POST" },
  );
}

export function fetchQuoteEvidenceTrace(
  quoteId: string,
): Promise<QuoteEvidenceTraceResponse> {
  return requestJson<QuoteEvidenceTraceResponse>(
    `/v1/pilot/quotes/${encodeURIComponent(quoteId)}/trace`,
  );
}

export function eraseTenantTarget(payload: {
  target_type: "customer" | "document";
  target_id: string;
  confirm: boolean;
}): Promise<VerifiableDeletionReport> {
  return requestJson<VerifiableDeletionReport>("/v1/pilot/erase", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function fetchPilotIssues(): Promise<PilotIssueRecord[]> {
  return requestJson<PilotIssueRecord[]>("/v1/pilot/issues");
}

export function createPilotIssue(payload: {
  issue_key: string;
  title: string;
  severity: "critical" | "high" | "medium" | "low";
  category: "delivery" | "pricing" | "rag" | "isolation" | "ops" | "ux";
  owner_name: string;
  owner_role?: string;
}): Promise<PilotIssueRecord> {
  return requestJson<PilotIssueRecord>("/v1/pilot/issues", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function updatePilotIssue(
  issueKey: string,
  payload: { status?: "open" | "in_progress" | "resolved"; resolution_note?: string },
): Promise<PilotIssueRecord> {
  return requestJson<PilotIssueRecord>(
    `/v1/pilot/issues/${encodeURIComponent(issueKey)}`,
    { method: "PATCH", body: JSON.stringify(payload) },
  );
}


