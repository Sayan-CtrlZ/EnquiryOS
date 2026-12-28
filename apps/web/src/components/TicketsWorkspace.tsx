import { useCallback, useEffect, useRef, useState } from "react";
import {
  AlertCircle,
  AlertTriangle,
  BellRing,
  CheckCircle2,
  CopyCheck,
  Database,
  FileDown,
  GitBranch,
  History,
  Mic,
  Paperclip,
  Play,
  Radio,
  RefreshCw,
  RotateCcw,
  Send,
  ShieldAlert,
  Trash2,
  Undo2,
  UserCheck,
  Workflow,
  XCircle,
} from "lucide-react";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { Textarea } from "@/components/ui/textarea";
import {
  ApiRequestError,
  approvePersistedQuote,
  confirmFabricSample,
  createPersistedQuote,
  createWebChatSession,
  deleteCustomerPreference,
  dispatchOutbox,
  fetchAttachmentBlobUrl,
  fetchQuotePdfBlobUrl,
  fetchTicketDetail,
  fetchTicketMemory,
  fetchTickets,
  fetchWebChatStreamEvents,
  ingestMessage,
  markOutboxManualSent,
  patchTicket,
  reconcileOutbox,
  resumeWorkflowRun,
  scheduleTicketReminder,
  sendEmailInbound,
  sendPersistedQuote,
  sendWebChatMessage,
  unmergeTicket,
  updateReminderStatus,
  uploadAttachment,
  upsertCustomerPreference,
} from "../services/api";
import { TicketDetailSkeleton, TicketQueueSkeleton } from "./WorkspaceSkeletons";
import {
  fingerprintData,
  getCachedEntry,
  getFetchPlan,
  getScope,
  getTabState,
  setCachedEntry,
  setTabState,
} from "../services/workspaceCache";
import type {
  AttachmentSummary,
  AuthSessionResponse,
  ExtractedEnquiryFields,
  ModelProvider,
  SseFrameItem,
  TicketDetailResponse,
  TicketListItem,
  TicketMemorySnapshot,
  WebChatSessionResponse,
} from "../types/enquiry";

interface TicketsWorkspaceProps {
  databaseReady: boolean;
  provider: ModelProvider;
  session: AuthSessionResponse;
  onAuthInvalid: () => void;
  initialTicketId?: string | null;
}

const STAGE_LABEL: Record<string, string> = {
  new: "New",
  clarifying: "Clarifying",
  ready: "Ready",
  in_review: "In Review",
  approved: "Approved",
  sent: "Sent",
  closed: "Closed",
};

function formatHistoryValue(val: unknown): string {
  if (val === null || val === undefined) return "null";
  if (typeof val === "object") return JSON.stringify(val);
  return String(val);
}

export function TicketsWorkspace({
  databaseReady,
  provider,
  session,
  onAuthInvalid,
  initialTicketId = null,
}: TicketsWorkspaceProps) {
  const scope = getScope(session);
  const [stageFilter, setStageFilterState] = useState<string>(() =>
    getTabState(scope, "tickets:stageFilter", "all", { cookieKey: "ticketStageFilter" }),
  );
  const [selectedTicketId, setSelectedTicketIdState] = useState<string | null>(
    () =>
      initialTicketId ??
      getTabState<string | null>(scope, "tickets:selectedId", null),
  );
  const queueBtnRefs = useRef<Array<HTMLButtonElement | null>>([]);

  function setStageFilter(val: string) {
    setStageFilterState(val);
    setTabState(scope, "tickets:stageFilter", val, { cookieKey: "ticketStageFilter" });
  }

  const setSelectedTicketId = useCallback(
    (id: string | null) => {
      setSelectedTicketIdState(id);
      if (id) {
        setTabState(scope, "tickets:selectedId", id);
      }
    },
    [scope],
  );
  const selectedTicketIdRef = useRef<string | null>(selectedTicketId);
  useEffect(() => {
    selectedTicketIdRef.current = selectedTicketId;
  }, [selectedTicketId]);

  useEffect(() => {
    if (initialTicketId) {
      setSelectedTicketIdState(initialTicketId);
      setTabState(scope, "tickets:selectedId", initialTicketId);
    }
  }, [initialTicketId, scope]);

  const queueCacheKey = `tickets:queue:${stageFilter}`;
  const initialQueueCache = getCachedEntry<TicketListItem[]>(scope, queueCacheKey, {
    allowBrowser: "session",
  });
  const initialDetailId =
    initialTicketId ??
    getTabState<string | null>(scope, "tickets:selectedId", null) ??
    initialQueueCache?.data[0]?.id ??
    null;
  const initialDetailCache = initialDetailId
    ? getCachedEntry<TicketDetailResponse>(scope, `tickets:detail:${initialDetailId}`, {
        allowBrowser: "none",
      })
    : null;
  const initialMemoryCache = initialDetailId
    ? getCachedEntry<TicketMemorySnapshot>(scope, `tickets:memory:${initialDetailId}`, {
        allowBrowser: "none",
      })
    : null;

  const [tickets, setTickets] = useState<TicketListItem[]>(
    () => initialQueueCache?.data ?? [],
  );
  const [detail, setDetail] = useState<TicketDetailResponse | null>(
    () => initialDetailCache?.data ?? null,
  );
  const [memory, setMemory] = useState<TicketMemorySnapshot | null>(
    () => initialMemoryCache?.data ?? null,
  );
  const [prefKeyInput, setPrefKeyInput] = useState<string>("packaging");
  const [prefValueInput, setPrefValueInput] = useState<string>("");
  const [editableFields, setEditableFields] = useState<ExtractedEnquiryFields | null>(
    () => initialDetailCache?.data.fields ?? null,
  );

  const [channel, setChannel] = useState<string>("web_chat");
  const [externalId, setExternalId] = useState<string>("buyer_dubai_01");
  const [threadReference, setThreadReference] = useState<string>("thread-dxb-001");
  const [providerMessageId, setProviderMessageId] = useState<string>(
    `msg-${Date.now()}`,
  );
  const [messageText, setMessageText] = useState<string>(
    "Can you quote 500 black cotton T-shirts, 220 GSM, 200 M, 300 L, plain, delivered to Dubai before 15 January 2027?",
  );

  const [pendingAttachments, setPendingAttachments] = useState<AttachmentSummary[]>([]);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [isFabricSample, setIsFabricSample] = useState<boolean>(false);
  const [sampleIdInput, setSampleIdInput] = useState<string>("");
  const [sampleLocationInput, setSampleLocationInput] = useState<string>("");
  const [simulateSttFail, setSimulateSttFail] = useState<boolean>(false);
  const [sendChannel, setSendChannel] = useState<string>("simulated_email");

  const [chatSession, setChatSession] = useState<WebChatSessionResponse | null>(null);
  const [sseFrames, setSseFrames] = useState<SseFrameItem[]>([]);
  const [showSsePanel, setShowSsePanel] = useState<boolean>(false);

  const [statusNotice, setStatusNotice] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [isBusy, setIsBusy] = useState<boolean>(false);
  const [isLoadingQueue, setIsLoadingQueue] = useState<boolean>(
    () => databaseReady && !initialQueueCache,
  );
  const [isLoadingDetail, setIsLoadingDetail] = useState<boolean>(
    () => Boolean(databaseReady && initialDetailId && !initialDetailCache),
  );
  const queueSeqRef = useRef<number>(0);
  const detailSeqRef = useRef<number>(0);

  const handleError = useCallback(
    (err: unknown, fallback: string) => {
      if (err instanceof ApiRequestError && err.status === 401) {
        onAuthInvalid();
        return;
      }
      setErrorMsg(err instanceof Error ? err.message : fallback);
    },
    [onAuthInvalid],
  );

  const loadQueue = useCallback(
    async (force = false) => {
      if (!databaseReady) return;
      const seq = ++queueSeqRef.current;
      const plan = getFetchPlan<TicketListItem[]>(scope, queueCacheKey, force, {
        allowBrowser: "session",
      });
      if (plan.cached) {
        const cachedList = plan.cached.data;
        setTickets((prev) =>
          fingerprintData(prev) === plan.cached?.fingerprint ? prev : cachedList,
        );
        if (cachedList.length > 0 && !selectedTicketIdRef.current) {
          setSelectedTicketId(cachedList[0].id);
        }
      }
      if (plan.skipNetwork) {
        setIsLoadingQueue(false);
        return;
      }
      if (!plan.silentBackground) {
        setIsLoadingQueue(true);
      }
      try {
        const list = await fetchTickets(stageFilter);
        if (seq !== queueSeqRef.current) return;
        const newFp = setCachedEntry(scope, queueCacheKey, list, {
          persistBrowser: "session",
        });
        if (!plan.cached || newFp !== plan.cached.fingerprint || force) {
          setTickets(list);
        }
        if (list.length > 0 && !selectedTicketIdRef.current) {
          setSelectedTicketId(list[0].id);
        }
      } catch (err) {
        if (seq !== queueSeqRef.current) return;
        if (!plan.cached) {
          handleError(err, "Failed to load tickets.");
        }
      } finally {
        if (seq === queueSeqRef.current) {
          setIsLoadingQueue(false);
        }
      }
    },
    [databaseReady, handleError, queueCacheKey, scope, setSelectedTicketId, stageFilter],
  );

  const loadDetail = useCallback(
    async (ticketId: string, force = false) => {
      const seq = ++detailSeqRef.current;
      const detailKey = `tickets:detail:${ticketId}`;
      const memKey = `tickets:memory:${ticketId}`;
      const plan = getFetchPlan<TicketDetailResponse>(scope, detailKey, force, {
        allowBrowser: "none",
      });
      const memPlan = getFetchPlan<TicketMemorySnapshot>(scope, memKey, force, {
        allowBrowser: "none",
      });
      if (plan.cached) {
        const cachedDetail = plan.cached.data;
        setDetail((prev) =>
          prev && fingerprintData(prev) === plan.cached?.fingerprint
            ? prev
            : cachedDetail,
        );
        setEditableFields(cachedDetail.fields);
      }
      if (memPlan.cached) {
        const cachedMem = memPlan.cached.data;
        setMemory((prev) =>
          prev && fingerprintData(prev) === memPlan.cached?.fingerprint ? prev : cachedMem,
        );
      }
      if (plan.skipNetwork && memPlan.skipNetwork) {
        setIsLoadingDetail(false);
        return;
      }
      if (!plan.silentBackground) {
        setIsLoadingDetail(true);
      }
      try {
        const [data, memData] = await Promise.all([
          plan.skipNetwork && plan.cached
            ? Promise.resolve(plan.cached.data)
            : fetchTicketDetail(ticketId),
          memPlan.skipNetwork && memPlan.cached
            ? Promise.resolve(memPlan.cached.data)
            : fetchTicketMemory(ticketId).catch(() => null),
        ]);
        if (seq !== detailSeqRef.current) return;
        const newFp = setCachedEntry(scope, detailKey, data, {
          persistBrowser: "none",
        });
        if (!plan.cached || newFp !== plan.cached.fingerprint || force) {
          setDetail(data);
          setEditableFields(data.fields);
        }
        if (memData) {
          const memFp = setCachedEntry(scope, memKey, memData, {
            persistBrowser: "none",
          });
          if (!memPlan.cached || memFp !== memPlan.cached.fingerprint || force) {
            setMemory(memData);
          }
        }
      } catch (err) {
        if (seq !== detailSeqRef.current) return;
        if (!plan.cached) {
          handleError(err, "Failed to load ticket detail.");
        }
      } finally {
        if (seq === detailSeqRef.current) {
          setIsLoadingDetail(false);
        }
      }
    },
    [handleError, scope],
  );

  useEffect(() => {
    void loadQueue();
  }, [loadQueue]);

  useEffect(() => {
    if (selectedTicketId && databaseReady) {
      void loadDetail(selectedTicketId);
    }
  }, [selectedTicketId, databaseReady, loadDetail]);

  async function handleUploadPendingMedia() {
    if (!selectedFile) return;
    setIsBusy(true);
    setErrorMsg(null);
    try {
      const att = await uploadAttachment({
        file: selectedFile,
        is_fabric_sample: isFabricSample,
        sample_id: sampleIdInput.trim() || null,
        storage_location: sampleLocationInput.trim() || null,
        simulate_transcription_failure: simulateSttFail,
      });
      setPendingAttachments((prev) => [...prev, att]);
      setSelectedFile(null);
      setStatusNotice(
        att.transcription_status === "completed"
          ? `Uploaded '${att.filename}' and transcribed (${att.transcript_language ?? "en"}).`
          : att.transcription_status === "failed"
            ? `Uploaded '${att.filename}'; STT failed — audio retained for manual review.`
            : `Uploaded '${att.filename}' (${att.media_type}).`,
      );
    } catch (err) {
      handleError(err, "Failed to upload attachment.");
    } finally {
      setIsBusy(false);
    }
  }

  async function handleIngest(reuseLastId: boolean) {
    setIsBusy(true);
    setErrorMsg(null);
    setStatusNotice(null);
    try {
      const msgId = reuseLastId ? providerMessageId : `msg-${Date.now()}`;
      if (!reuseLastId) {
        setProviderMessageId(msgId);
      }
      const fileIds = pendingAttachments.map((a) => a.id);

      if (channel === "email") {
        const emailRes = await sendEmailInbound({
          from_email: externalId,
          subject: "Forwarded / Inbound Fabric Enquiry",
          message_id: msgId,
          gmail_thread_id: threadReference.trim() || null,
          body_text: messageText,
          attachment_ids: fileIds,
          buyer_timezone: "Asia/Dubai",
          provider,
        });
        if (emailRes.ignored) {
          setStatusNotice(emailRes.reason || "Email ignored (auto-reply / loop guard).");
          setPendingAttachments([]);
          return;
        }
        setPendingAttachments([]);
        setStatusNotice(
          emailRes.deduplicated
            ? `Duplicate email ignored (${emailRes.job_id}).`
            : `Email ingested into ticket rev v${emailRes.revision} (${emailRes.stage}).`,
        );
        if (emailRes.ticket_id) {
          setSelectedTicketId(emailRes.ticket_id);
          await loadQueue();
          await loadDetail(emailRes.ticket_id);
        }
        return;
      }

      const res = await ingestMessage({
        channel,
        external_id: externalId,
        provider_message_id: msgId,
        thread_reference: threadReference.trim() || null,
        text: messageText,
        file_ids: fileIds,
        buyer_timezone: "Asia/Dubai",
        provider,
        simulate_transcription_failure: simulateSttFail,
      });
      setPendingAttachments([]);
      setStatusNotice(
        res.deduplicated
          ? `Duplicate event ignored cleanly — returned existing ticket (${res.job_id}).`
          : `Message ingested into ticket rev v${res.revision} (${res.stage}).`,
      );
      setSelectedTicketId(res.ticket_id);
      await loadQueue();
      await loadDetail(res.ticket_id);
    } catch (err) {
      handleError(err, "Failed to ingest message.");
    } finally {
      setIsBusy(false);
    }
  }

  async function handleStartWebChatSse() {
    setIsBusy(true);
    setErrorMsg(null);
    try {
      const sess = await createWebChatSession({
        external_id: externalId,
        thread_reference: threadReference.trim() || null,
      });
      setChatSession(sess);
      const frames = await fetchWebChatStreamEvents(sess.conversation_token, 0);
      setSseFrames(frames);
      setStatusNotice(`Scoped WebChat SSE session created (${sess.thread_reference}).`);
    } catch (err) {
      handleError(err, "Failed to start WebChat session.");
    } finally {
      setIsBusy(false);
    }
  }

  async function handleSendViaWebChatToken() {
    if (!chatSession) return;
    setIsBusy(true);
    setErrorMsg(null);
    try {
      const prevSeq = chatSession.last_event_id;
      const res = await sendWebChatMessage(chatSession.conversation_token, {
        provider_message_id: `wchat-${Date.now()}`,
        text: messageText,
        provider,
      });
      setChatSession({ ...chatSession, last_event_id: res.last_event_id });
      const newFrames = await fetchWebChatStreamEvents(chatSession.conversation_token, prevSeq);
      setSseFrames((prev) => [...prev, ...newFrames]);
      setSelectedTicketId(res.ticket_id);
      await loadQueue();
      await loadDetail(res.ticket_id);
    } catch (err) {
      handleError(err, "Failed to send WebChat message.");
    } finally {
      setIsBusy(false);
    }
  }

  async function handleReconnectSse() {
    if (!chatSession) return;
    setErrorMsg(null);
    try {
      const frames = await fetchWebChatStreamEvents(
        chatSession.conversation_token,
        chatSession.last_event_id,
      );
      if (frames.length > 0) {
        setSseFrames((prev) => [...prev, ...frames]);
      }
      setStatusNotice(
        `SSE reconnected from Last-Event-ID=${chatSession.last_event_id} (${frames.length} new event(s)).`,
      );
    } catch (err) {
      handleError(err, "Failed to reconnect SSE stream.");
    }
  }

  async function handleOpenAttachment(attachmentId: string) {
    setErrorMsg(null);
    try {
      const url = await fetchAttachmentBlobUrl(attachmentId);
      window.open(url, "_blank", "noopener,noreferrer");
    } catch (err) {
      handleError(err, "Failed to open attachment.");
    }
  }

  async function handleConfirmSample(attachmentId: string) {
    if (!detail) return;
    setIsBusy(true);
    setErrorMsg(null);
    try {
      await confirmFabricSample(attachmentId, {
        gsm_confirmed: true,
        composition_confirmed: true,
      });
      setStatusNotice("Fabric composition & GSM confirmed for sample.");
      await loadQueue();
      await loadDetail(detail.id);
    } catch (err) {
      handleError(err, "Failed to confirm sample.");
    } finally {
      setIsBusy(false);
    }
  }

  async function handleOutboxAction(
    outboxId: string,
    action: "dispatch" | "reconcile_sent" | "reconcile_unsent" | "manual_sent",
  ) {
    if (!detail) return;
    setIsBusy(true);
    setErrorMsg(null);
    try {
      if (action === "dispatch") {
        await dispatchOutbox(outboxId, false);
        setStatusNotice("Outbox dispatch executed.");
      } else if (action === "reconcile_sent") {
        await reconcileOutbox(outboxId, true, "Confirmed already sent by provider check");
        setStatusNotice("Reconciled as already delivered — no duplicate send.");
      } else if (action === "reconcile_unsent") {
        await reconcileOutbox(outboxId, false, "Confirmed absent on provider — ready to retry");
        setStatusNotice("Reconciled as not sent — cleared for safe retry.");
      } else {
        await markOutboxManualSent(outboxId);
        setStatusNotice("Marked manual queue item as delivered.");
      }
      await loadQueue();
      await loadDetail(detail.id);
    } catch (err) {
      handleError(err, "Outbox action failed.");
      await loadDetail(detail.id);
    } finally {
      setIsBusy(false);
    }
  }

  async function handleSaveEdits() {
    if (!detail || !editableFields) return;
    setIsBusy(true);
    setErrorMsg(null);
    setStatusNotice(null);
    try {
      const updated = await patchTicket(detail.id, {
        expected_revision: detail.revision,
        fields: editableFields,
        correction_reason: "Staff update via Ticket Workspace",
      });
      setDetail(updated);
      setEditableFields(updated.fields);
      setStatusNotice(`Saved ticket revision v${updated.revision}.`);
      await loadQueue();
    } catch (err) {
      handleError(err, "Failed to save edits.");
    } finally {
      setIsBusy(false);
    }
  }

  async function handleCreateQuote() {
    if (!detail) return;
    setIsBusy(true);
    setErrorMsg(null);
    setStatusNotice(null);
    try {
      const quote = await createPersistedQuote(detail.id, detail.revision);
      setStatusNotice(`Created quote v${quote.quote_revision} (${quote.currency} ${quote.goods_subtotal}).`);
      await loadQueue();
      await loadDetail(detail.id);
    } catch (err) {
      handleError(err, "Failed to create quote.");
    } finally {
      setIsBusy(false);
    }
  }

  async function handleApproveQuote(decision: "approve" | "reject") {
    if (!detail?.active_quote) return;
    setIsBusy(true);
    setErrorMsg(null);
    setStatusNotice(null);
    try {
      const quote = await approvePersistedQuote(
        detail.active_quote.id,
        detail.active_quote.quote_revision,
        decision,
        decision === "reject" ? "Needs rate or spec revision" : undefined,
      );
      setStatusNotice(`Quote v${quote.quote_revision} ${quote.status}.`);
      await loadQueue();
      await loadDetail(detail.id);
    } catch (err) {
      handleError(err, "Failed to update quote approval.");
      await loadQueue();
      await loadDetail(detail.id);
    } finally {
      setIsBusy(false);
    }
  }

  async function handleSendSimulated() {
    if (!detail?.active_quote) return;
    setIsBusy(true);
    setErrorMsg(null);
    setStatusNotice(null);
    try {
      const quote = await sendPersistedQuote(
        detail.active_quote.id,
        detail.active_quote.quote_revision,
        sendChannel,
      );
      setStatusNotice(
        quote.outbox_status === "manual_queue"
          ? `Provider offline — queued in manual send queue (${quote.outbox_id?.slice(0, 8)}).`
          : `Delivery recorded (${quote.delivery_simulation_id ?? "sim"}).`,
      );
      await loadQueue();
      await loadDetail(detail.id);
    } catch (err) {
      handleError(err, "Failed to send simulated quote.");
      await loadQueue();
      await loadDetail(detail.id);
    } finally {
      setIsBusy(false);
    }
  }

  async function handleDownloadPdf(quoteId: string) {
    setErrorMsg(null);
    try {
      const blobUrl = await fetchQuotePdfBlobUrl(quoteId);
      window.open(blobUrl, "_blank", "noopener,noreferrer");
    } catch (err) {
      handleError(err, "Failed to open quote PDF.");
    }
  }

  async function handleCloseTicket() {
    if (!detail) return;
    setIsBusy(true);
    setErrorMsg(null);
    try {
      const updated = await patchTicket(detail.id, {
        expected_revision: detail.revision,
        stage: "closed",
        closed_outcome: "won",
        closed_reason: "Completed in Module 02 workspace",
      });
      setDetail(updated);
      await loadQueue();
    } catch (err) {
      handleError(err, "Failed to close ticket.");
    } finally {
      setIsBusy(false);
    }
  }

  async function handleSavePreference(e: React.FormEvent) {
    e.preventDefault();
    if (!detail?.customer_id || !prefKeyInput.trim() || !prefValueInput.trim()) return;
    setIsBusy(true);
    setErrorMsg(null);
    setStatusNotice(null);
    try {
      await upsertCustomerPreference(detail.customer_id, {
        pref_key: prefKeyInput.trim(),
        pref_value: prefValueInput.trim(),
        confirmation_status: "confirmed",
      });
      setPrefValueInput("");
      setStatusNotice(`Saved customer preference '${prefKeyInput.trim()}'.`);
      await loadDetail(detail.id, true);
    } catch (err) {
      handleError(err, "Failed to save customer preference.");
    } finally {
      setIsBusy(false);
    }
  }

  async function handleDeletePreference(prefId: string) {
    if (!detail?.customer_id) return;
    setIsBusy(true);
    setErrorMsg(null);
    setStatusNotice(null);
    try {
      await deleteCustomerPreference(detail.customer_id, prefId);
      setStatusNotice("Removed remembered customer preference and cleared caches.");
      await loadDetail(detail.id, true);
    } catch (err) {
      handleError(err, "Failed to remove customer preference.");
    } finally {
      setIsBusy(false);
    }
  }

  async function handleResumeWorkflow(runId: string) {
    if (!detail) return;
    setIsBusy(true);
    setErrorMsg(null);
    setStatusNotice(null);
    try {
      const resumed = await resumeWorkflowRun(runId);
      setStatusNotice(
        `Resumed workflow ${resumed.id} from durable checkpoint (rev v${resumed.ticket_revision ?? detail.revision}).`,
      );
      await loadDetail(detail.id, true);
    } catch (err) {
      handleError(err, "Failed to resume workflow run.");
    } finally {
      setIsBusy(false);
    }
  }

  async function handleReopenOrSplit(action: "reopen" | "keep_closed" | "split_new") {
    if (!detail) return;
    setIsBusy(true);
    setErrorMsg(null);
    try {
      const updated = await patchTicket(detail.id, {
        expected_revision: detail.revision,
        reopen_action: action,
      });
      setDetail(updated);
      setEditableFields(updated.fields);
      await loadQueue();
    } catch (err) {
      handleError(err, "Action failed.");
    } finally {
      setIsBusy(false);
    }
  }

  async function handleMergeDecision(action: "confirm" | "dismiss") {
    if (!detail) return;
    setIsBusy(true);
    setErrorMsg(null);
    try {
      const updated = await patchTicket(detail.id, {
        expected_revision: detail.revision,
        merge_action: action,
      });
      setSelectedTicketId(updated.id);
      setDetail(updated);
      setEditableFields(updated.fields);
      await loadQueue();
    } catch (err) {
      handleError(err, "Merge action failed.");
    } finally {
      setIsBusy(false);
    }
  }

  async function handleScheduleReminder() {
    if (!detail) return;
    setIsBusy(true);
    setErrorMsg(null);
    try {
      const rem = await scheduleTicketReminder(detail.id);
      setStatusNotice(
        `Follow-up reminder scheduled for ${new Date(rem.due_at).toLocaleString()} (manual review draft only).`,
      );
      await loadDetail(detail.id);
    } catch (err) {
      handleError(err, "Failed to schedule reminder.");
    } finally {
      setIsBusy(false);
    }
  }

  async function handleReminderAction(
    reminderId: string,
    status: "paused" | "scheduled" | "cancelled",
  ) {
    if (!detail) return;
    setIsBusy(true);
    setErrorMsg(null);
    try {
      await updateReminderStatus(reminderId, status);
      setStatusNotice(`Reminder marked ${status}.`);
      await loadDetail(detail.id);
    } catch (err) {
      handleError(err, "Failed to update reminder.");
    } finally {
      setIsBusy(false);
    }
  }

  async function handleUndoMerge(sourceTicketId: string) {
    if (!detail) return;
    setIsBusy(true);
    setErrorMsg(null);
    try {
      const restored = await unmergeTicket(
        detail.id,
        sourceTicketId,
        "Mistaken merge undone by authorized staff",
      );
      setStatusNotice(
        `Unmerged ticket ${sourceTicketId.slice(0, 8)} cleanly and restored its messages.`,
      );
      setSelectedTicketId(restored.id);
      setDetail(restored);
      setEditableFields(restored.fields);
      await loadQueue();
    } catch (err) {
      handleError(err, "Failed to undo merge.");
    } finally {
      setIsBusy(false);
    }
  }

  if (!databaseReady) {
    return (
      <div className="flex flex-1 items-center justify-center p-8">
        <div className="max-w-lg space-y-3 rounded-xl border p-6 text-center">
          <h2 className="text-base font-semibold text-foreground">
            PostgreSQL Database Not Migrated Yet
          </h2>
          <p className="text-sm text-muted-foreground">
            Configure <span className="font-mono-tabular">DATABASE_URL</span> in{" "}
            <span className="font-mono-tabular">.env</span>, run{" "}
            <span className="font-mono-tabular">uv run alembic upgrade head</span>, and
            restart FastAPI to enable persistent Module 02 tickets.
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="grid w-full flex-1 grid-cols-1 lg:grid-cols-12">
      {/* Left Pane: Inbound Simulator & Ticket Queue */}
      <section className="flex flex-col gap-6 border-b p-5 lg:col-span-5 lg:border-r lg:border-b-0 lg:p-8">
        <div className="space-y-4">
          <div className="flex items-center justify-between gap-2">
            <h2 className="text-sm font-semibold text-foreground">
              Inbound Message Delivery
            </h2>
            <Button
              type="button"
              variant="link"
              size="xs"
              onClick={() =>
                setMessageText("Please update total quantity from 500 to 600 units")
              }
              className="h-auto px-0 text-xs text-muted-foreground hover:text-foreground"
            >
              Load 500 → 600 correction
            </Button>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label htmlFor="ingest-channel" className="text-xs text-muted-foreground">
                Channel
              </Label>
              <Select value={channel} onValueChange={setChannel}>
                <SelectTrigger id="ingest-channel" className="w-full font-mono-tabular text-xs">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="web_chat" className="text-xs">
                    web_chat (SSE + token)
                  </SelectItem>
                  <SelectItem value="email" className="text-xs">
                    email (Gmail adapter)
                  </SelectItem>
                  <SelectItem value="voice" className="text-xs">
                    voice (Whisper STT)
                  </SelectItem>
                  <SelectItem value="whatsapp" className="text-xs">
                    whatsapp (Business webhook)
                  </SelectItem>
                </SelectContent>
              </Select>
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="ingest-external-id" className="text-xs text-muted-foreground">
                Customer External ID
              </Label>
              <Input
                id="ingest-external-id"
                value={externalId}
                onChange={(e) => setExternalId(e.target.value)}
                className="font-mono-tabular text-xs"
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="ingest-thread-ref" className="text-xs text-muted-foreground">
                Thread Reference
              </Label>
              <Input
                id="ingest-thread-ref"
                value={threadReference}
                onChange={(e) => setThreadReference(e.target.value)}
                className="font-mono-tabular text-xs"
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="ingest-msg-id" className="text-xs text-muted-foreground">
                Provider Message ID
              </Label>
              <Input
                id="ingest-msg-id"
                value={providerMessageId}
                onChange={(e) => setProviderMessageId(e.target.value)}
                className="font-mono-tabular text-xs"
              />
            </div>
          </div>

          <Textarea
            id="ingest-text"
            rows={3}
            value={messageText}
            onChange={(e) => setMessageText(e.target.value)}
            placeholder="Inbound buyer message..."
            className="text-sm"
          />

          <div className="space-y-2.5 rounded-xl border bg-muted/20 p-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <label className="flex cursor-pointer items-center gap-2 text-xs text-muted-foreground">
                <Paperclip className="h-3.5 w-3.5" />
                <span>{selectedFile ? selectedFile.name : "Attach Audio / Photo / Sample"}</span>
                <input
                  type="file"
                  accept=".png,.jpg,.jpeg,.webp,.wav,.mp3,.m4a,.ogg,.webm,.pdf,.txt,.csv"
                  className="hidden"
                  onChange={(e) => setSelectedFile(e.target.files?.[0] ?? null)}
                />
              </label>
              <Button
                type="button"
                variant="outline"
                size="xs"
                disabled={isBusy || !selectedFile}
                onClick={() => void handleUploadPendingMedia()}
              >
                Upload & Attach
              </Button>
            </div>
            <div className="flex flex-wrap items-center gap-4 text-[11px] text-muted-foreground">
              <label className="flex cursor-pointer items-center gap-1.5">
                <Checkbox
                  checked={isFabricSample}
                  onCheckedChange={(checked) => setIsFabricSample(checked === true)}
                />
                <span>Physical fabric sample</span>
              </label>
              <label className="flex cursor-pointer items-center gap-1.5">
                <Checkbox
                  checked={simulateSttFail}
                  onCheckedChange={(checked) => setSimulateSttFail(checked === true)}
                />
                <span>Simulate STT failure</span>
              </label>
            </div>
            {isFabricSample ? (
              <div className="grid grid-cols-2 gap-2">
                <Input
                  placeholder="Sample ID (optional)"
                  value={sampleIdInput}
                  onChange={(e) => setSampleIdInput(e.target.value)}
                  className="h-8 text-xs"
                />
                <Input
                  placeholder="Shelf location"
                  value={sampleLocationInput}
                  onChange={(e) => setSampleLocationInput(e.target.value)}
                  className="h-8 text-xs"
                />
              </div>
            ) : null}
            {pendingAttachments.length > 0 ? (
              <div className="flex flex-wrap gap-1.5">
                {pendingAttachments.map((att) => (
                  <Badge key={att.id} variant="outline" className="font-mono-tabular text-[11px]">
                    {att.filename} ({att.media_type})
                  </Badge>
                ))}
              </div>
            ) : null}
          </div>

          <div className="flex flex-wrap items-center justify-between gap-2">
            {channel === "web_chat" ? (
              <Button
                type="button"
                variant="ghost"
                size="xs"
                onClick={() => setShowSsePanel((prev) => !prev)}
              >
                <Radio className="h-3.5 w-3.5" />
                <span>{showSsePanel ? "Hide WebChat SSE" : "WebChat SSE"}</span>
              </Button>
            ) : (
              <span />
            )}
            <div className="flex flex-wrap items-center gap-2">
              <Button
                type="button"
                variant="outline"
                disabled={isBusy}
                onClick={() => void handleIngest(true)}
              >
                <CopyCheck className="h-3.5 w-3.5" />
                <span>Replay Same ID</span>
              </Button>
              <Button
                type="button"
                disabled={isBusy || (!messageText.trim() && pendingAttachments.length === 0)}
                onClick={() => void handleIngest(false)}
              >
                <Play className="h-3.5 w-3.5" />
                <span>Deliver New Message</span>
              </Button>
            </div>
          </div>

          {showSsePanel && channel === "web_chat" ? (
            <div className="space-y-2 rounded-xl border p-3 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-medium text-foreground">
                  Scoped WebChat SSE Widget
                </span>
                <div className="flex gap-1.5">
                  <Button size="xs" variant="outline" disabled={isBusy} onClick={() => void handleStartWebChatSse()}>
                    New Session
                  </Button>
                  <Button size="xs" disabled={isBusy || !chatSession} onClick={() => void handleSendViaWebChatToken()}>
                    Send Chat
                  </Button>
                  <Button size="xs" variant="outline" disabled={isBusy || !chatSession} onClick={() => void handleReconnectSse()}>
                    Reconnect SSE
                  </Button>
                </div>
              </div>
              {chatSession ? (
                <p className="font-mono-tabular text-[11px] text-muted-foreground">
                  Thread: {chatSession.thread_reference} · Last-Event-ID: {chatSession.last_event_id}
                </p>
              ) : null}
              {sseFrames.length > 0 ? (
                <div className="max-h-28 space-y-1 overflow-y-auto rounded border bg-muted/30 p-2 font-mono-tabular text-[11px]">
                  {sseFrames.map((f, idx) => (
                    <div key={`${f.id}-${idx}`}>
                      id:{f.id || "-"} · {f.event} · {JSON.stringify(f.data)}
                    </div>
                  ))}
                </div>
              ) : null}
            </div>
          ) : null}
        </div>

        <div className="space-y-3 border-t pt-5">
          <div className="flex items-center justify-between gap-2">
            <h2 className="text-sm font-semibold text-foreground">
              Ticket Queue ({isLoadingQueue && tickets.length === 0 ? "…" : tickets.length})
            </h2>
            <div className="flex items-center gap-2">
              <Select value={stageFilter} onValueChange={setStageFilter}>
                <SelectTrigger size="sm" className="w-32 text-xs">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="all" className="text-xs">All stages</SelectItem>
                  {Object.entries(STAGE_LABEL).map(([val, label]) => (
                    <SelectItem key={val} value={val} className="text-xs">
                      {label}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
              <Button
                type="button"
                variant="outline"
                size="icon-sm"
                disabled={isLoadingQueue}
                onClick={() => void loadQueue(true)}
                aria-label="Refresh tickets"
              >
                <RefreshCw className={`h-3.5 w-3.5 ${isLoadingQueue ? "animate-spin" : ""}`} />
              </Button>
            </div>
          </div>

          <div
            className={`space-y-2 transition-opacity duration-150 ${
              isLoadingQueue && tickets.length > 0 ? "opacity-70" : "opacity-100"
            }`}
            role="listbox"
            aria-label="Ticket queue"
          >
            {isLoadingQueue && tickets.length === 0 ? (
              <TicketQueueSkeleton count={4} />
            ) : tickets.length === 0 ? (
              <p className="rounded-xl border border-dashed p-4 text-center text-xs text-muted-foreground">
                No tickets persisted yet. Deliver a buyer message above to create one.
              </p>
            ) : (
              tickets.map((t, idx) => (
                <button
                  key={t.id}
                  ref={(el) => {
                    queueBtnRefs.current[idx] = el;
                  }}
                  type="button"
                  role="option"
                  aria-selected={selectedTicketId === t.id}
                  onClick={() => setSelectedTicketId(t.id)}
                  onKeyDown={(e) => {
                    if (e.key === "ArrowDown") {
                      e.preventDefault();
                      const next = Math.min(tickets.length - 1, idx + 1);
                      setSelectedTicketId(tickets[next].id);
                      queueBtnRefs.current[next]?.focus();
                    } else if (e.key === "ArrowUp") {
                      e.preventDefault();
                      const prev = Math.max(0, idx - 1);
                      setSelectedTicketId(tickets[prev].id);
                      queueBtnRefs.current[prev]?.focus();
                    }
                  }}
                  className={`w-full rounded-xl border p-3.5 text-left transition ${
                    selectedTicketId === t.id
                      ? "border-foreground bg-muted/50"
                      : "hover:bg-muted/30"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-sm font-medium text-foreground">
                      {t.product || "Unclassified enquiry"}
                      {t.requested_total_units ? ` · ${t.requested_total_units} pcs` : ""}
                    </span>
                    <Badge variant="outline" className="text-[11px]">
                      {STAGE_LABEL[t.stage] ?? t.stage} · v{t.revision}
                    </Badge>
                  </div>
                  <p className="mt-1 truncate text-xs text-muted-foreground">
                    {t.next_action}
                  </p>
                  <div className="mt-2 flex items-center justify-between text-[11px] text-muted-foreground">
                    <span className="font-mono-tabular">
                      {t.customer_name || "Buyer"} {t.thread_reference ? `· ${t.thread_reference}` : ""}
                    </span>
                    {t.active_quote_subtotal ? (
                      <span className="font-mono-tabular font-medium text-foreground">
                        {t.active_quote_currency} {t.active_quote_subtotal}
                      </span>
                    ) : null}
                  </div>
                </button>
              ))
            )}
          </div>
        </div>
      </section>

      {/* Right Pane: Selected Ticket Detail, Field History & Quote Lifecycle */}
      <section className="flex flex-col gap-6 p-5 lg:col-span-7 lg:p-8">
        <div
          className={`h-1 w-full rounded-full transition-opacity duration-150 ${
            isLoadingDetail && Boolean(detail) ? "skeleton-shimmer opacity-100" : "opacity-0"
          }`}
          aria-hidden="true"
        />

        {errorMsg ? (
          <Alert variant="destructive">
            <AlertCircle className="h-4 w-4" />
            <AlertTitle className="text-xs font-semibold">Error</AlertTitle>
            <AlertDescription className="text-xs">{errorMsg}</AlertDescription>
          </Alert>
        ) : null}

        {statusNotice ? (
          <Alert>
            <CheckCircle2 className="h-4 w-4" />
            <AlertDescription className="text-xs">{statusNotice}</AlertDescription>
          </Alert>
        ) : null}

        {detail && editableFields ? (
          <div
            className={`space-y-6 transition-opacity duration-150 ${
              isLoadingDetail ? "opacity-70" : "opacity-100"
            }`}
          >
            <div className="flex flex-wrap items-center justify-between gap-3 border-b pb-4">
              <div>
                <div className="flex items-center gap-2">
                  <h2 className="text-base font-semibold text-foreground">
                    {detail.fields.product || "Enquiry Ticket"}
                  </h2>
                  <Badge variant="outline">
                    {STAGE_LABEL[detail.stage] ?? detail.stage}
                  </Badge>
                  <span className="font-mono-tabular text-xs text-muted-foreground">
                    rev v{detail.revision}
                  </span>
                </div>
                <p className="mt-1 text-xs text-muted-foreground">
                  {session.organisation.name} · Owner: {detail.owner_name || "Unassigned"} · Next: {detail.next_action}
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                {detail.stage === "ready" ? (
                  <Button type="button" size="sm" disabled={isBusy} onClick={() => void handleCreateQuote()}>
                    Create Quote
                  </Button>
                ) : null}
                {detail.stage === "in_review" && detail.active_quote ? (
                  detail.permitted_actions.includes("approve_quote") ? (
                    <>
                      <Button
                        type="button"
                        size="sm"
                        disabled={isBusy}
                        onClick={() => void handleApproveQuote("approve")}
                      >
                        Approve Quote
                      </Button>
                      <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        disabled={isBusy}
                        onClick={() => void handleApproveQuote("reject")}
                      >
                        <XCircle className="h-3.5 w-3.5" />
                        <span>Reject</span>
                      </Button>
                    </>
                  ) : (
                    <Badge variant="outline" className="text-xs">
                      Awaiting Approver Decision
                    </Badge>
                  )
                ) : null}
                {detail.stage === "approved" && detail.active_quote ? (
                  detail.permitted_actions.includes("send_quote") ? (
                    <div className="flex flex-wrap items-center gap-1.5">
                      <Select value={sendChannel} onValueChange={setSendChannel}>
                        <SelectTrigger size="sm" className="w-36 font-mono-tabular text-xs">
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          <SelectItem value="simulated_email" className="text-xs">
                            simulated_email
                          </SelectItem>
                          <SelectItem value="gmail" className="text-xs">
                            gmail (outbox/manual)
                          </SelectItem>
                          <SelectItem value="whatsapp" className="text-xs">
                            whatsapp (outbox/manual)
                          </SelectItem>
                        </SelectContent>
                      </Select>
                      <Button
                        type="button"
                        size="sm"
                        disabled={isBusy}
                        onClick={() => void handleSendSimulated()}
                      >
                        <Send className="h-3.5 w-3.5" />
                        <span>
                          {sendChannel === "simulated_email"
                            ? "Send (Simulator)"
                            : `Queue (${sendChannel})`}
                        </span>
                      </Button>
                    </div>
                  ) : (
                    <Badge variant="outline" className="text-xs">
                      Awaiting Authorized Dispatch
                    </Badge>
                  )
                ) : null}
                {detail.stage !== "closed" ? (
                  <>
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      disabled={isBusy}
                      onClick={() => void handleScheduleReminder()}
                    >
                      <BellRing className="h-3.5 w-3.5" />
                      <span>Schedule Reminder</span>
                    </Button>
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      disabled={isBusy}
                      onClick={() => void handleCloseTicket()}
                    >
                      Close
                    </Button>
                  </>
                ) : null}
              </div>
            </div>

            {detail.reopen_prompt_pending ? (
              <Alert>
                <ShieldAlert className="h-4 w-4" />
                <AlertTitle className="text-xs font-semibold">
                  New reply received on closed ticket
                </AlertTitle>
                <AlertDescription className="mt-2 flex flex-wrap items-center gap-2 text-xs">
                  <Button size="sm" onClick={() => void handleReopenOrSplit("reopen")}>
                    Reopen Ticket
                  </Button>
                  <Button size="sm" variant="outline" onClick={() => void handleReopenOrSplit("split_new")}>
                    Create New Enquiry
                  </Button>
                  <Button size="sm" variant="ghost" onClick={() => void handleReopenOrSplit("keep_closed")}>
                    Keep Closed
                  </Button>
                </AlertDescription>
              </Alert>
            ) : null}

            {detail.suggested_match_ticket_id ? (
              <Alert>
                <GitBranch className="h-4 w-4" />
                <AlertTitle className="text-xs font-semibold">
                  Possible Cross-Channel Match Detected (Not Auto-Merged)
                </AlertTitle>
                <AlertDescription className="mt-1 space-y-2 text-xs">
                  <p>{detail.suggested_match_reason}</p>
                  <div className="flex gap-2">
                    <Button size="sm" onClick={() => void handleMergeDecision("confirm")}>
                      Confirm Merge
                    </Button>
                    <Button size="sm" variant="outline" onClick={() => void handleMergeDecision("dismiss")}>
                      Keep Separate
                    </Button>
                  </div>
                </AlertDescription>
              </Alert>
            ) : null}

            {/* Validation & Multimodal Warnings */}
            {detail.issues && detail.issues.length > 0 ? (
              <div className="space-y-2">
                {detail.issues.map((issue, idx) => (
                  <Alert
                    key={`${issue.code}-${idx}`}
                    variant={issue.severity === "error" ? "destructive" : "default"}
                  >
                    <AlertTriangle className="h-4 w-4" />
                    <AlertDescription className="text-xs">
                      <span className="font-mono-tabular font-medium">{issue.code}:</span>{" "}
                      {issue.message}
                    </AlertDescription>
                  </Alert>
                ))}
              </div>
            ) : null}

            {/* Customer Contacts, Previous Enquiries & Undo Merge */}
            <div className="grid grid-cols-1 gap-4 rounded-xl border bg-muted/15 p-4 text-xs sm:grid-cols-2">
              <div className="space-y-1.5">
                <h3 className="flex items-center gap-1.5 font-semibold tracking-wide text-muted-foreground uppercase">
                  <UserCheck className="h-3.5 w-3.5" />
                  <span>Linked Buyer Profile</span>
                </h3>
                <p className="font-medium text-foreground">{detail.customer_name || "Buyer"}</p>
                {detail.customer_email ? (
                  <p className="font-mono-tabular text-muted-foreground">{detail.customer_email}</p>
                ) : null}
                {detail.customer_phone ? (
                  <p className="font-mono-tabular text-muted-foreground">{detail.customer_phone}</p>
                ) : null}
                {detail.merged_sources && detail.merged_sources.length > 0 ? (
                  <div className="space-y-1 pt-1">
                    {detail.merged_sources.map((ms) => (
                      <div
                        key={ms.source_ticket_id}
                        className="flex flex-wrap items-center justify-between gap-2 rounded border bg-background px-2.5 py-1.5"
                      >
                        <span className="font-mono-tabular text-[11px]">
                          Merged from {ms.source_ticket_id.slice(0, 8)} ({ms.message_count} msg)
                        </span>
                        <Button
                          type="button"
                          size="xs"
                          variant="outline"
                          disabled={isBusy}
                          onClick={() => void handleUndoMerge(ms.source_ticket_id)}
                        >
                          <Undo2 className="h-3 w-3" />
                          <span>Undo Merge</span>
                        </Button>
                      </div>
                    ))}
                  </div>
                ) : null}
              </div>

              <div className="space-y-1.5">
                <h3 className="font-semibold tracking-wide text-muted-foreground uppercase">
                  Previous Customer Enquiries ({detail.previous_enquiries?.length ?? 0})
                </h3>
                {detail.previous_enquiries && detail.previous_enquiries.length > 0 ? (
                  <div className="space-y-1">
                    {detail.previous_enquiries.slice(0, 4).map((pe) => (
                      <button
                        key={pe.id}
                        type="button"
                        onClick={() => setSelectedTicketId(pe.id)}
                        className="flex w-full items-center justify-between rounded border bg-background px-2.5 py-1 text-left hover:bg-muted/40"
                      >
                        <span className="truncate font-medium text-foreground">
                          {pe.product || pe.id.slice(0, 8)}
                          {pe.requested_total_units ? ` · ${pe.requested_total_units} pcs` : ""}
                        </span>
                        <Badge variant="outline" className="text-[10px]">
                          {pe.stage}
                        </Badge>
                      </button>
                    ))}
                  </div>
                ) : (
                  <p className="text-muted-foreground">No earlier enquiries for this buyer contact.</p>
                )}
              </div>
            </div>

            {/* Follow-Up Reminders (Staff Review Only — Auto-Send Disabled) */}
            {detail.reminders && detail.reminders.length > 0 ? (
              <div className="space-y-2 border-t pt-5">
                <h3 className="flex items-center gap-1.5 text-xs font-semibold tracking-wide text-muted-foreground uppercase">
                  <BellRing className="h-3.5 w-3.5" />
                  <span>Follow-Up Reminders ({detail.reminders.length})</span>
                </h3>
                <div className="space-y-2">
                  {detail.reminders.map((rem) => (
                    <div key={rem.id} className="space-y-2 rounded-xl border p-3.5 text-xs">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="font-mono-tabular font-medium text-foreground">
                          Due: {new Date(rem.due_at).toLocaleString()} ({rem.business_days_delay} business day(s))
                        </span>
                        <Badge
                          variant={rem.status === "cancelled" ? "secondary" : "outline"}
                          className="text-[11px]"
                        >
                          {rem.status}
                        </Badge>
                      </div>
                      <p className="rounded bg-muted/40 p-2 text-foreground">
                        Suggested reply: {rem.suggested_reply}
                      </p>
                      {rem.cancel_reason ? (
                        <p className="text-muted-foreground">
                          Cancel reason: {rem.cancel_reason}
                        </p>
                      ) : null}
                      {rem.status === "scheduled" || rem.status === "paused" ? (
                        <div className="flex flex-wrap gap-2">
                          <Button
                            type="button"
                            size="xs"
                            variant="outline"
                            disabled={isBusy}
                            onClick={() =>
                              void handleReminderAction(
                                rem.id,
                                rem.status === "paused" ? "scheduled" : "paused",
                              )
                            }
                          >
                            {rem.status === "paused" ? "Resume Reminder" : "Pause Reminder"}
                          </Button>
                          <Button
                            type="button"
                            size="xs"
                            variant="outline"
                            disabled={isBusy}
                            onClick={() => void handleReminderAction(rem.id, "cancelled")}
                          >
                            Cancel
                          </Button>
                        </div>
                      ) : null}
                    </div>
                  ))}
                </div>
              </div>
            ) : null}

            {/* Immutable Messages */}
            <div className="space-y-2">
              <h3 className="text-xs font-semibold tracking-wide text-muted-foreground uppercase">
                Immutable Messages ({detail.messages.length})
              </h3>
              <div className="space-y-2">
                {detail.messages.map((m) => (
                  <div key={m.id} className="rounded-xl border bg-muted/30 p-3.5 text-sm">
                    <div className="mb-1 flex items-center justify-between text-[11px] text-muted-foreground">
                      <span className="font-mono-tabular">
                        {m.channel} · {m.provider_message_id} · {m.processing_status}
                      </span>
                      <span className="font-mono-tabular">
                        {new Date(m.created_at).toLocaleString()}
                      </span>
                    </div>
                    <p className="whitespace-pre-wrap text-foreground">{m.raw_text}</p>
                    {m.quoted_text ? (
                      <details className="mt-2 text-xs text-muted-foreground">
                        <summary className="cursor-pointer select-none">
                          Show separated email quote / signature
                        </summary>
                        <pre className="mt-1 whitespace-pre-wrap rounded border bg-background p-2 font-sans text-[11px]">
                          {m.quoted_text}
                        </pre>
                      </details>
                    ) : null}
                  </div>
                ))}
              </div>
            </div>

            {/* Multimodal Attachments, Whisper Transcripts & Physical Samples */}
            {detail.attachments && detail.attachments.length > 0 ? (
              <div className="space-y-2 border-t pt-5">
                <h3 className="flex items-center gap-1.5 text-xs font-semibold tracking-wide text-muted-foreground uppercase">
                  <Mic className="h-3.5 w-3.5" />
                  <span>Attachments, Voice Transcripts & Samples ({detail.attachments.length})</span>
                </h3>
                <div className="space-y-2">
                  {detail.attachments.map((att) => (
                    <div key={att.id} className="space-y-2 rounded-xl border p-3.5 text-xs">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="font-mono-tabular font-medium text-foreground">
                          {att.filename} · {att.media_type} ({att.byte_size} bytes)
                        </span>
                        <div className="flex items-center gap-2">
                          <Badge variant="outline" className="text-[11px]">
                            {att.media_type === "audio"
                              ? `stt:${att.transcription_status}`
                              : att.confirmation_required
                                ? att.gsm_confirmed && att.composition_confirmed
                                  ? "sample_confirmed"
                                  : "confirmation_required"
                                : att.media_type}
                          </Badge>
                          <Button
                            type="button"
                            variant="outline"
                            size="xs"
                            onClick={() => void handleOpenAttachment(att.id)}
                          >
                            <FileDown className="h-3 w-3" />
                            <span>Open</span>
                          </Button>
                        </div>
                      </div>
                      {att.transcript_text ? (
                        <div className="space-y-1 rounded-lg bg-muted/40 p-2.5">
                          <p className="font-mono-tabular text-[11px] text-muted-foreground">
                            Transcript ({att.transcript_language ?? "en"}):
                          </p>
                          <p className="text-foreground">{att.transcript_text}</p>
                        </div>
                      ) : null}
                      {att.transcription_error ? (
                        <p className="text-rose-600 dark:text-rose-400">
                          {att.transcription_error}
                        </p>
                      ) : null}
                      {att.uncertain_numbers && att.uncertain_numbers.length > 0 ? (
                        <p className="text-amber-600 dark:text-amber-400">
                          Uncertain spoken numbers:{" "}
                          {att.uncertain_numbers.map((u) => u.token).join(", ")}
                        </p>
                      ) : null}
                      {att.confirmation_required ? (
                        <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                          <span className="text-muted-foreground">
                            {att.sample_id ? `Sample ${att.sample_id}` : "Reference photo"}
                            {att.storage_location ? ` · Loc: ${att.storage_location}` : ""}
                            {att.staff_notes ? ` · ${att.staff_notes}` : ""}
                          </span>
                          {!(att.gsm_confirmed && att.composition_confirmed) ? (
                            <Button
                              type="button"
                              size="xs"
                              disabled={isBusy}
                              onClick={() => void handleConfirmSample(att.id)}
                            >
                              Confirm Composition & GSM
                            </Button>
                          ) : null}
                        </div>
                      ) : null}
                    </div>
                  ))}
                </div>
              </div>
            ) : null}

            {/* Editable Fields + Save with Optimistic Lock */}
            <div className="space-y-3 border-t pt-5">
              <div className="flex items-center justify-between">
                <h3 className="text-xs font-semibold tracking-wide text-muted-foreground uppercase">
                  Confirmed Ticket Fields
                </h3>
                <Button type="button" size="sm" variant="outline" disabled={isBusy} onClick={() => void handleSaveEdits()}>
                  Save Changes (rev v{detail.revision})
                </Button>
              </div>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-4">
                <Input
                  value={editableFields.product ?? ""}
                  placeholder="Product"
                  onChange={(e) => setEditableFields({ ...editableFields, product: e.target.value || null })}
                />
                <Input
                  value={editableFields.colour ?? ""}
                  placeholder="Colour"
                  onChange={(e) => setEditableFields({ ...editableFields, colour: e.target.value || null })}
                />
                <Input
                  type="number"
                  value={editableFields.requested_total_units ?? ""}
                  placeholder="Total Units"
                  className="font-mono-tabular"
                  onChange={(e) => {
                    const n = Number.parseInt(e.target.value, 10);
                    setEditableFields({
                      ...editableFields,
                      requested_total_units: Number.isNaN(n) || n <= 0 ? null : n,
                    });
                  }}
                />
                <Input
                  value={editableFields.destination ?? ""}
                  placeholder="Destination"
                  onChange={(e) => setEditableFields({ ...editableFields, destination: e.target.value || null })}
                />
              </div>
            </div>

            {/* Field History */}
            <div className="space-y-2 border-t pt-5">
              <h3 className="flex items-center gap-1.5 text-xs font-semibold tracking-wide text-muted-foreground uppercase">
                <History className="h-3.5 w-3.5" />
                <span>Field History ({detail.field_history.length})</span>
              </h3>
              <div className="overflow-x-auto rounded-xl border">
                <Table className="text-xs">
                  <TableHeader className="bg-muted/40">
                    <TableRow>
                      <TableHead className="px-3">Field</TableHead>
                      <TableHead className="px-3">Change</TableHead>
                      <TableHead className="px-3">Author</TableHead>
                      <TableHead className="px-3">Status</TableHead>
                      <TableHead className="px-3">Evidence</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {detail.field_history.map((fh) => (
                      <TableRow key={fh.id}>
                        <TableCell className="font-mono-tabular px-3 font-medium">
                          {fh.field_name}
                        </TableCell>
                        <TableCell className="font-mono-tabular px-3">
                          <span className="text-muted-foreground">
                            {formatHistoryValue(fh.old_value)}
                          </span>{" "}
                          → <span className="font-semibold text-foreground">{formatHistoryValue(fh.new_value)}</span>
                        </TableCell>
                        <TableCell className="px-3 text-muted-foreground">{fh.author_type}</TableCell>
                        <TableCell className="px-3">{fh.confirmation_status}</TableCell>
                        <TableCell className="px-3 text-muted-foreground">
                          {fh.evidence_span || fh.reason || "—"}
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </div>
            </div>

            {/* Quotes, PDFs & Approval Snapshot Log */}
            {detail.quotes.length > 0 ? (
              <div className="space-y-2 border-t pt-5">
                <h3 className="text-xs font-semibold tracking-wide text-muted-foreground uppercase">
                  Quote Revisions ({detail.quotes.length})
                </h3>
                <div className="space-y-2">
                  {detail.quotes.map((q) => (
                    <div key={q.id} className="space-y-1.5 rounded-xl border p-3.5 text-xs">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="font-mono-tabular font-semibold">
                          Quote v{q.quote_revision} · {q.currency} {q.goods_subtotal}
                        </span>
                        <div className="flex items-center gap-2">
                          {q.pdf_ready ? (
                            <Button
                              type="button"
                              variant="outline"
                              size="xs"
                              onClick={() => void handleDownloadPdf(q.id)}
                            >
                              <FileDown className="h-3 w-3" />
                              <span>PDF</span>
                            </Button>
                          ) : null}
                          <Badge variant={q.is_valid ? "default" : "secondary"}>
                            {q.status}
                          </Badge>
                        </div>
                      </div>
                      {q.approval_snapshot_hash ? (
                        <p className="font-mono-tabular text-[11px] text-muted-foreground">
                          Snapshot: {q.approval_snapshot_hash.slice(0, 16)}… · Recipient:{" "}
                          {q.approved_recipient || "Buyer"}
                        </p>
                      ) : null}
                      {q.invalidation_reason ? (
                        <p className="text-rose-600 dark:text-rose-400">
                          Invalidated: {q.invalidation_reason}
                        </p>
                      ) : null}
                      {q.delivery_simulation_id ? (
                        <p className="font-mono-tabular text-muted-foreground">
                          Simulated delivery: {q.delivery_channel} ({q.delivery_simulation_id})
                        </p>
                      ) : null}
                    </div>
                  ))}
                </div>
              </div>
            ) : null}

            {/* Outbound Transactional Outbox & Manual Queue */}
            {detail.outbox_messages && detail.outbox_messages.length > 0 ? (
              <div className="space-y-2 border-t pt-5">
                <h3 className="flex items-center gap-1.5 text-xs font-semibold tracking-wide text-muted-foreground uppercase">
                  <Send className="h-3.5 w-3.5" />
                  <span>Outbound Outbox & Manual Queue ({detail.outbox_messages.length})</span>
                </h3>
                <div className="space-y-2">
                  {detail.outbox_messages.map((ob) => (
                    <div key={ob.id} className="space-y-2 rounded-xl border p-3.5 text-xs">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="font-mono-tabular font-medium text-foreground">
                          {ob.channel} → {ob.recipient}
                        </span>
                        <Badge variant="outline" className="text-[11px]">
                          {ob.status} · attempts: {ob.attempts}
                        </Badge>
                      </div>
                      <p className="font-mono-tabular text-[11px] text-muted-foreground">
                        Key: {ob.idempotency_key}
                        {ob.provider_message_id ? ` · Ref: ${ob.provider_message_id}` : ""}
                      </p>
                      {ob.error_message ? (
                        <p className="text-amber-600 dark:text-amber-400">{ob.error_message}</p>
                      ) : null}
                      {ob.status === "unknown_reconcile" &&
                      detail.permitted_actions.includes("send_quote") ? (
                        <div className="flex flex-wrap gap-2">
                          <Button
                            size="xs"
                            disabled={isBusy}
                            onClick={() => void handleOutboxAction(ob.id, "reconcile_sent")}
                          >
                            Reconcile (Already Sent)
                          </Button>
                          <Button
                            size="xs"
                            variant="outline"
                            disabled={isBusy}
                            onClick={() => void handleOutboxAction(ob.id, "reconcile_unsent")}
                          >
                            Reconcile (Not Sent)
                          </Button>
                        </div>
                      ) : null}
                      {ob.status === "manual_queue" &&
                      (session.membership.can_approve_quotes ||
                        session.membership.role === "admin") ? (
                        <div className="flex flex-wrap gap-2">
                          <Button
                            size="xs"
                            disabled={isBusy}
                            onClick={() => void handleOutboxAction(ob.id, "manual_sent")}
                          >
                            Mark Sent Manually
                          </Button>
                          <Button
                            size="xs"
                            variant="outline"
                            disabled={isBusy}
                            onClick={() => void handleOutboxAction(ob.id, "dispatch")}
                          >
                            Retry Provider
                          </Button>
                        </div>
                      ) : null}
                    </div>
                  ))}
                </div>
              </div>
            ) : null}

            {/* Context Memory, 4k Budget & Buyer Preferences */}
            {memory ? (
              <div className="space-y-3 border-t pt-5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h3 className="flex items-center gap-1.5 text-xs font-semibold tracking-wide text-muted-foreground uppercase">
                    <Database className="h-3.5 w-3.5" />
                    <span>Context Memory & 4k Prompt Budget</span>
                  </h3>
                  <Badge variant="outline" className="font-mono-tabular text-[11px]">
                    {memory.budget.total_used} / {memory.budget.total_limit} tok ·{" "}
                    {memory.budget.reduction_pct.toFixed(0)}% vs full ({memory.budget.full_history_tokens})
                  </Badge>
                </div>

                {memory.summary ? (
                  <div className="space-y-2 rounded-xl border bg-muted/15 p-3.5 text-xs">
                    <p className="text-foreground">{memory.summary.summary_text}</p>
                    <p className="font-mono-tabular text-[11px] text-muted-foreground">
                      Budget slots: instr {memory.budget.instructions_used}/
                      {memory.budget.instructions_limit} · state {memory.budget.state_used}/
                      {memory.budget.state_limit} · msgs {memory.budget.messages_used}/
                      {memory.budget.messages_limit} · evidence {memory.budget.evidence_used}/
                      {memory.budget.evidence_limit} · Redis tier: {memory.redis_backend}
                    </p>
                    {memory.summary.superseded_facts.length > 0 ? (
                      <div className="flex flex-wrap gap-1.5">
                        {memory.summary.superseded_facts.map((sf, idx) => (
                          <Badge key={`${sf.field_name}-${idx}`} variant="secondary" className="font-mono-tabular text-[10px]">
                            {sf.field_name}: {String(sf.old_value)} → {String(sf.new_value)}
                          </Badge>
                        ))}
                      </div>
                    ) : null}
                    {memory.filtered_irrelevant_sources.length > 0 ? (
                      <p className="font-mono-tabular text-[11px] text-muted-foreground">
                        Noise filtered: {memory.filtered_irrelevant_sources.join(", ")}
                      </p>
                    ) : null}
                  </div>
                ) : null}

                {detail.customer_id ? (
                  <div className="space-y-2 rounded-xl border p-3.5 text-xs">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-medium text-foreground">
                        Remembered Buyer Preferences ({memory.preferences.length})
                      </span>
                    </div>
                    {memory.preferences.length > 0 ? (
                      <div className="flex flex-wrap gap-1.5">
                        {memory.preferences.map((pref) => (
                          <div
                            key={pref.id}
                            className="inline-flex items-center gap-1.5 rounded-lg border bg-muted/30 px-2.5 py-1 font-mono-tabular text-[11px]"
                          >
                            <span>
                              {pref.pref_key}={pref.pref_value}
                            </span>
                            <button
                              type="button"
                              disabled={isBusy}
                              onClick={() => void handleDeletePreference(pref.id)}
                              aria-label={`Remove ${pref.pref_key}`}
                              className="text-muted-foreground hover:text-destructive"
                            >
                              <Trash2 className="h-3 w-3" />
                            </button>
                          </div>
                        ))}
                      </div>
                    ) : (
                      <p className="text-[11px] text-muted-foreground">
                        No saved buyer preferences yet.
                      </p>
                    )}
                    <form
                      onSubmit={(e) => void handleSavePreference(e)}
                      className="grid grid-cols-1 gap-2 pt-1 sm:grid-cols-12"
                    >
                      <Input
                        value={prefKeyInput}
                        onChange={(e) => setPrefKeyInput(e.target.value)}
                        placeholder="Key (e.g. packaging)"
                        className="h-8 text-xs sm:col-span-4"
                      />
                      <Input
                        value={prefValueInput}
                        onChange={(e) => setPrefValueInput(e.target.value)}
                        placeholder="Value (e.g. Individual polybags)"
                        className="h-8 text-xs sm:col-span-6"
                      />
                      <Button
                        type="submit"
                        size="xs"
                        variant="outline"
                        disabled={isBusy || !prefValueInput.trim()}
                        className="h-8 sm:col-span-2"
                      >
                        Save Pref
                      </Button>
                    </form>
                  </div>
                ) : null}
              </div>
            ) : null}

            {/* LangGraph Workflow Execution & Tool Calls */}
            {detail.workflow_runs && detail.workflow_runs.length > 0 ? (
              <div className="space-y-2 border-t pt-5">
                <h3 className="flex items-center gap-1.5 text-xs font-semibold tracking-wide text-muted-foreground uppercase">
                  <Workflow className="h-3.5 w-3.5" />
                  <span>Workflow Runs & Validated Tools ({detail.workflow_runs.length})</span>
                </h3>
                <div className="space-y-2">
                  {detail.workflow_runs.map((wf) => (
                    <div key={wf.id} className="space-y-1.5 rounded-xl border p-3.5 text-xs">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="font-mono-tabular font-medium text-foreground">
                          {wf.intent} · {wf.current_node} · {wf.checkpoints.length} ckpt
                        </span>
                        <div className="flex flex-wrap items-center gap-2">
                          {wf.pending_approval ? (
                            <Badge variant="secondary" className="text-[10px]">
                              pending_approval
                            </Badge>
                          ) : null}
                          <Badge variant="outline" className="text-[11px]">
                            {wf.status} · {wf.tool_call_count}/{wf.max_tool_calls} tools ·{" "}
                            {wf.latency_ms} ms
                          </Badge>
                          {wf.status.startsWith("paused_") ? (
                            <Button
                              type="button"
                              size="xs"
                              variant="outline"
                              disabled={isBusy}
                              onClick={() => void handleResumeWorkflow(wf.id)}
                            >
                              <RotateCcw className="h-3 w-3" />
                              <span>Resume</span>
                            </Button>
                          ) : null}
                        </div>
                      </div>
                      {wf.manual_task_reason ? (
                        <p className="text-amber-600 dark:text-amber-400">
                          Manual Task: {wf.manual_task_reason}
                        </p>
                      ) : null}
                      {wf.tool_calls.length > 0 ? (
                        <p className="font-mono-tabular text-[11px] text-muted-foreground">
                          Tools:{" "}
                          {wf.tool_calls
                            .map((tc) => `${tc.tool_name} (${tc.outcome}, ${tc.duration_ms}ms)`)
                            .join(" → ")}
                        </p>
                      ) : null}
                    </div>
                  ))}
                </div>
              </div>
            ) : null}
          </div>
        ) : databaseReady &&
          (isLoadingQueue ||
            isLoadingDetail ||
            (Boolean(selectedTicketId) && !errorMsg)) ? (
          <TicketDetailSkeleton />
        ) : (
          <div className="flex flex-1 items-center justify-center rounded-xl border border-dashed p-10 text-center text-sm text-muted-foreground">
            Select a ticket from the queue or deliver an inbound message on the left.
          </div>
        )}
      </section>
    </div>
  );
}
