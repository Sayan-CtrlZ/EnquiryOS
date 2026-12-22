import { useCallback, useEffect, useState } from "react";
import {
  AlertCircle,
  AlertTriangle,
  BookOpen,
  CheckCircle2,
  FileText,
  RefreshCw,
  Search,
  Upload,
} from "lucide-react";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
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
  ApiRequestError,
  fetchChunkExcerpt,
  fetchDocuments,
  fetchIngestionJobs,
  searchKnowledge,
  uploadDocument,
} from "../services/api";
import {
  KnowledgeDocsSkeleton,
  KnowledgeSearchSkeleton,
} from "./WorkspaceSkeletons";
import { Skeleton } from "@/components/ui/skeleton";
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
  AccessScope,
  AuthSessionResponse,
  ChunkExcerptResponse,
  ChunkStrategy,
  DocumentSummary,
  DocumentType,
  IngestionJobSummary,
  ModelProvider,
  SearchCitation,
  SearchResponse,
} from "../types/enquiry";

interface KnowledgeWorkspaceProps {
  databaseReady: boolean;
  provider: ModelProvider;
  session: AuthSessionResponse;
  onAuthInvalid: () => void;
}

const SAMPLE_POLICY_CONTENT = `# International Shipping Policy
Orders under 100 pieces qualify for international shipping via air express courier only, subject to standard export clearance and prepaid courier charges. Orders of 100 pieces or more qualify for consolidated air or sea freight scheduling.

# Sample Approval & Lead Times
Standard stock garments dispatch within 5 business days after written operations approval and deposit confirmation. Custom prints add 7 to 10 business days to lead time.

# Payment & Currency Terms
All goods-only quotations are issued in USD excluding freight, customs duty, and VAT unless an explicit approved shipping rider is attached.
`;

export function KnowledgeWorkspace({
  databaseReady,
  provider,
  session,
  onAuthInvalid,
}: KnowledgeWorkspaceProps) {
  const scope = getScope(session);
  const initialDocs = getCachedEntry<DocumentSummary[]>(scope, "knowledge:docs", {
    allowBrowser: "session",
  });
  const initialJobs = getCachedEntry<IngestionJobSummary[]>(scope, "knowledge:jobs", {
    allowBrowser: "session",
  });
  const savedQuery = getTabState<string>(
    scope,
    "knowledge:lastQuery",
    "Do orders under 100 pieces qualify for international shipping?",
  );
  const initialSearch = getCachedEntry<SearchResponse>(
    scope,
    `knowledge:search:${savedQuery.trim()}`,
    { allowBrowser: "none" },
  );

  const [documents, setDocuments] = useState<DocumentSummary[]>(
    () => initialDocs?.data ?? [],
  );
  const [jobs, setJobs] = useState<IngestionJobSummary[]>(
    () => initialJobs?.data ?? [],
  );
  const [title, setTitle] = useState<string>("International Shipping Policy");
  const [docType, setDocType] = useState<DocumentType>("policy");
  const [accessScope, setAccessScope] = useState<AccessScope>("all_staff");
  const [chunkStrategy, setChunkStrategy] = useState<ChunkStrategy>("section");
  const [targetDocId, setTargetDocId] = useState<string>("new");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);

  const [query, setQueryState] = useState<string>(savedQuery);
  const [searchResult, setSearchResult] = useState<SearchResponse | null>(
    () => initialSearch?.data ?? null,
  );
  const [expandedExcerpt, setExpandedExcerpt] = useState<ChunkExcerptResponse | null>(null);

  function setQuery(val: string) {
    setQueryState(val);
    setTabState(scope, "knowledge:lastQuery", val);
  }

  const [statusNotice, setStatusNotice] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [isBusy, setIsBusy] = useState<boolean>(false);
  const [isLoadingDocs, setIsLoadingDocs] = useState<boolean>(
    () => databaseReady && (!initialDocs || !initialJobs),
  );
  const [isSearching, setIsSearching] = useState<boolean>(false);

  const loadDocs = useCallback(
    async (force = false) => {
      if (!databaseReady) return;
      const docsPlan = getFetchPlan<DocumentSummary[]>(scope, "knowledge:docs", force, {
        allowBrowser: "session",
      });
      const jobsPlan = getFetchPlan<IngestionJobSummary[]>(
        scope,
        "knowledge:jobs",
        force,
        { allowBrowser: "session" },
      );

      if (docsPlan.cached) {
        const cachedDocs = docsPlan.cached.data;
        setDocuments((prev) =>
          fingerprintData(prev) === docsPlan.cached?.fingerprint ? prev : cachedDocs,
        );
      }
      if (jobsPlan.cached) {
        const cachedJobs = jobsPlan.cached.data;
        setJobs((prev) =>
          fingerprintData(prev) === jobsPlan.cached?.fingerprint ? prev : cachedJobs,
        );
      }

      if (docsPlan.skipNetwork && jobsPlan.skipNetwork) {
        setIsLoadingDocs(false);
        return;
      }

      if (!docsPlan.silentBackground && !jobsPlan.silentBackground) {
        setIsLoadingDocs(true);
      }
      try {
        const [list, jobList] = await Promise.all([
          docsPlan.skipNetwork && docsPlan.cached
            ? Promise.resolve(docsPlan.cached.data)
            : fetchDocuments(),
          jobsPlan.skipNetwork && jobsPlan.cached
            ? Promise.resolve(jobsPlan.cached.data)
            : fetchIngestionJobs(),
        ]);
        const docsFp = setCachedEntry(scope, "knowledge:docs", list, {
          persistBrowser: "session",
        });
        const jobsFp = setCachedEntry(scope, "knowledge:jobs", jobList, {
          persistBrowser: "session",
        });
        if (!docsPlan.cached || docsFp !== docsPlan.cached.fingerprint || force) {
          setDocuments(list);
        }
        if (!jobsPlan.cached || jobsFp !== jobsPlan.cached.fingerprint || force) {
          setJobs(jobList);
        }
      } catch (err) {
        if (err instanceof ApiRequestError && err.status === 401) {
          onAuthInvalid();
          return;
        }
        if (!docsPlan.cached) {
          setErrorMsg(err instanceof Error ? err.message : "Failed to load documents.");
        }
      } finally {
        setIsLoadingDocs(false);
      }
    },
    [databaseReady, onAuthInvalid, scope],
  );

  useEffect(() => {
    void loadDocs();
  }, [loadDocs]);

  async function submitFile(fileToSend: File, docTitle: string) {
    setIsBusy(true);
    setErrorMsg(null);
    setStatusNotice(null);
    try {
      const res = await uploadDocument({
        file: fileToSend,
        title: docTitle,
        document_type: docType,
        access_scope: accessScope,
        chunk_strategy: chunkStrategy,
        document_id: targetDocId === "new" ? null : targetDocId,
      });
      setStatusNotice(
        `Indexed "${res.title}" v${res.version_number} (${res.chunk_count} chunks · ${res.embedded_chunk_count} embedded · ${res.reused_chunk_count} reused).`,
      );
      setSelectedFile(null);
      await loadDocs(true);
    } catch (err) {
      if (err instanceof ApiRequestError && err.status === 401) {
        onAuthInvalid();
        return;
      }
      setErrorMsg(err instanceof Error ? err.message : "Upload failed.");
    } finally {
      setIsBusy(false);
    }
  }

  async function handleUpload(e: React.FormEvent) {
    e.preventDefault();
    if (!selectedFile) {
      setErrorMsg("Choose a PDF, txt, or csv file first.");
      return;
    }
    await submitFile(selectedFile, title || selectedFile.name);
  }

  async function handleUploadSample() {
    const file = new File(
      [SAMPLE_POLICY_CONTENT],
      "company_shipping_policy_v1.txt",
      { type: "text/plain" },
    );
    await submitFile(file, "Company Shipping Policy");
  }

  async function handleSearch(e?: React.FormEvent) {
    if (e) e.preventDefault();
    if (!query.trim()) return;
    setIsBusy(true);
    setIsSearching(true);
    setErrorMsg(null);
    setExpandedExcerpt(null);
    try {
      const res = await searchKnowledge({
        query: query.trim(),
        top_k: 5,
        provider,
      });
      setCachedEntry(scope, `knowledge:search:${query.trim()}`, res, {
        persistBrowser: "none",
      });
      setSearchResult(res);
    } catch (err) {
      if (err instanceof ApiRequestError && err.status === 401) {
        onAuthInvalid();
        return;
      }
      setErrorMsg(err instanceof Error ? err.message : "Knowledge search failed.");
    } finally {
      setIsBusy(false);
      setIsSearching(false);
    }
  }

  async function handleInspectCitation(citation: SearchCitation) {
    setErrorMsg(null);
    try {
      const excerpt = await fetchChunkExcerpt(citation.document_id, citation.chunk_id);
      setExpandedExcerpt(excerpt);
    } catch (err) {
      if (err instanceof ApiRequestError && err.status === 401) {
        onAuthInvalid();
        return;
      }
      setErrorMsg(err instanceof Error ? err.message : "Failed to load excerpt.");
    }
  }

  const canUploadApprovers =
    session.membership.role === "approver" || session.membership.role === "admin";
  const canUploadAdmin = session.membership.role === "admin";

  return (
    <div className="grid w-full flex-1 grid-cols-1 lg:grid-cols-12">
      {/* Left Pane: Upload Company Documents & Indexed Versions */}
      <section className="flex flex-col gap-6 border-b p-5 lg:col-span-5 lg:border-r lg:border-b-0 lg:p-8">
        <form onSubmit={(e) => void handleUpload(e)} className="space-y-4">
          <div className="flex items-center justify-between gap-2">
            <h2 className="text-sm font-semibold text-foreground">
              Upload Policy, FAQ, or Catalogue
            </h2>
            <Button
              type="button"
              variant="link"
              size="xs"
              disabled={isBusy}
              onClick={() => void handleUploadSample()}
              className="h-auto px-0 text-xs text-muted-foreground hover:text-foreground"
            >
              Index Sample Policy
            </Button>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div className="space-y-1.5 sm:col-span-2">
              <Label htmlFor="doc-title" className="text-xs text-muted-foreground">
                Document Title
              </Label>
              <Input
                id="doc-title"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="International Shipping Policy"
              />
            </div>

            <div className="space-y-1.5">
              <Label className="text-xs text-muted-foreground">Type</Label>
              <Select value={docType} onValueChange={(v) => setDocType(v as DocumentType)}>
                <SelectTrigger className="w-full text-xs">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="policy" className="text-xs">Policy</SelectItem>
                  <SelectItem value="shipping_rule" className="text-xs">Shipping Rule</SelectItem>
                  <SelectItem value="faq" className="text-xs">FAQ</SelectItem>
                  <SelectItem value="catalogue" className="text-xs">Catalogue</SelectItem>
                  <SelectItem value="other" className="text-xs">Other</SelectItem>
                </SelectContent>
              </Select>
            </div>

            <div className="space-y-1.5">
              <Label className="text-xs text-muted-foreground">Chunk Strategy</Label>
              <Select
                value={chunkStrategy}
                onValueChange={(v) => setChunkStrategy(v as ChunkStrategy)}
              >
                <SelectTrigger className="w-full text-xs">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="section" className="text-xs">Section-based</SelectItem>
                  <SelectItem value="fixed_400" className="text-xs">400-token / 50 overlap</SelectItem>
                </SelectContent>
              </Select>
            </div>

            <div className="space-y-1.5">
              <Label className="text-xs text-muted-foreground">Version Target</Label>
              <Select value={targetDocId} onValueChange={setTargetDocId}>
                <SelectTrigger className="w-full text-xs">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="new" className="text-xs">Create New Document</SelectItem>
                  {documents.map((d) => (
                    <SelectItem key={d.id} value={d.id} className="text-xs">
                      Update: {d.title}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>

            <div className="space-y-1.5">
              <Label className="text-xs text-muted-foreground">Access Scope</Label>
              <Select value={accessScope} onValueChange={(v) => setAccessScope(v as AccessScope)}>
                <SelectTrigger className="w-full text-xs">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="all_staff" className="text-xs">All Staff</SelectItem>
                  {canUploadApprovers ? (
                    <SelectItem value="approvers_only" className="text-xs">
                      Approvers Only
                    </SelectItem>
                  ) : null}
                  {canUploadAdmin ? (
                    <SelectItem value="admin_only" className="text-xs">Admins Only</SelectItem>
                  ) : null}
                </SelectContent>
              </Select>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <Input
              id="doc-file"
              type="file"
              accept=".pdf,.txt,.csv"
              onChange={(e) => setSelectedFile(e.target.files?.[0] ?? null)}
              className="flex-1 text-xs"
            />
            <Button type="submit" disabled={isBusy || !selectedFile}>
              <Upload className="h-3.5 w-3.5" />
              <span>Upload & Index</span>
            </Button>
          </div>
        </form>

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

        <div className="space-y-3 border-t pt-5">
          <div className="flex items-center justify-between gap-2">
            <h2 className="text-sm font-semibold text-foreground">
              Indexed Documents ({databaseReady && isLoadingDocs && documents.length === 0 ? "…" : documents.length})
            </h2>
            <Button
              type="button"
              variant="outline"
              size="icon-sm"
              onClick={() => void loadDocs(true)}
              aria-label="Refresh documents"
            >
              <RefreshCw className="h-3.5 w-3.5" />
            </Button>
          </div>

          <div className="space-y-2.5">
            {databaseReady && isLoadingDocs && documents.length === 0 ? (
              <KnowledgeDocsSkeleton />
            ) : documents.length === 0 ? (
              <p className="rounded-xl border border-dashed p-4 text-center text-xs text-muted-foreground">
                No company documents indexed yet. Upload a PDF/TXT/CSV or click Index Sample Policy.
              </p>
            ) : (
              documents.map((doc) => {
                const latest = doc.versions[doc.versions.length - 1];
                return (
                  <div key={doc.id} className="space-y-1.5 rounded-xl border p-3.5 text-xs">
                    <div className="flex items-center justify-between gap-2">
                      <span className="flex items-center gap-1.5 font-medium text-foreground">
                        <FileText className="h-3.5 w-3.5 text-muted-foreground" />
                        <span>{doc.title}</span>
                      </span>
                      <Badge variant="outline" className="text-[11px]">
                        {doc.versions.length}v · {doc.document_type}
                      </Badge>
                    </div>
                    {latest ? (
                      <p className="font-mono-tabular text-[11px] text-muted-foreground">
                        Active v{latest.version_number} ({latest.status}) · {latest.chunk_count} chunks
                        · {latest.embedded_chunk_count} fresh · {latest.reused_chunk_count} reused
                      </p>
                    ) : null}
                  </div>
                );
              })
            )}
          </div>
        </div>

        <div className="space-y-2 border-t pt-5">
          <h3 className="text-xs font-semibold tracking-wide text-muted-foreground uppercase">
            Ingestion Jobs & Failures ({databaseReady && isLoadingDocs && jobs.length === 0 ? "…" : jobs.length})
          </h3>
          {databaseReady && isLoadingDocs && jobs.length === 0 ? (
            <div className="space-y-1.5" aria-busy="true" aria-label="Loading ingestion jobs">
              {[0, 1].map((idx) => (
                <div key={idx} className="flex items-center justify-between rounded-lg border p-2.5">
                  <Skeleton className="h-3.5 w-36" />
                  <Skeleton className="h-4 w-20 rounded-full" />
                </div>
              ))}
            </div>
          ) : jobs.length === 0 ? (
            <p className="text-xs text-muted-foreground">No indexing jobs recorded yet.</p>
          ) : (
            <div className="space-y-1.5">
              {jobs.slice(0, 6).map((jb) => (
                <div key={jb.id} className="rounded-lg border p-2.5 text-xs">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono-tabular text-[11px]">{jb.id}</span>
                    <Badge
                      variant={jb.status === "failed" ? "destructive" : "outline"}
                      className="text-[10px]"
                    >
                      {jb.status} · {jb.progress_pct}%
                    </Badge>
                  </div>
                  {jb.error_summary ? (
                    <p className="mt-1 text-rose-600 dark:text-rose-400">{jb.error_summary}</p>
                  ) : null}
                </div>
              ))}
            </div>
          )}
        </div>
      </section>

      {/* Right Pane: Hybrid Search, Verification Status & Click-to-View Citations */}
      <section className="flex flex-col gap-6 p-5 lg:col-span-7 lg:p-8">
        <form onSubmit={(e) => void handleSearch(e)} className="space-y-3 border-b pb-5">
          <div className="flex items-center justify-between gap-2">
            <h2 className="flex items-center gap-2 text-sm font-semibold text-foreground">
              <BookOpen className="h-4 w-4" />
              <span>Ask Company Documents (Hybrid pgvector + BM25 + RRF)</span>
            </h2>
          </div>

          <div className="flex flex-wrap gap-2.5">
            <Input
              id="rag-query"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Ask a shipping, payment, or specification policy question..."
              className="flex-1 text-sm"
            />
            <Button type="submit" disabled={isBusy || !query.trim()}>
              <Search className="h-3.5 w-3.5" />
              <span>Search Knowledge</span>
            </Button>
          </div>
        </form>

        <div
          className={`h-1 w-full rounded-full transition-opacity duration-150 ${
            isSearching && Boolean(searchResult) ? "skeleton-shimmer opacity-100" : "opacity-0"
          }`}
          aria-hidden="true"
        />

        {isSearching && !searchResult ? (
          <KnowledgeSearchSkeleton />
        ) : searchResult ? (
          <div
            className={`space-y-6 transition-opacity duration-150 ${
              isSearching ? "opacity-65" : "opacity-100"
            }`}
          >
            <div className="space-y-3 rounded-xl border bg-muted/20 p-5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Badge
                    variant={searchResult.status === "answered" ? "default" : "secondary"}
                  >
                    {searchResult.status === "answered" ? "Answered" : "Needs Review"}
                  </Badge>
                  {searchResult.needs_review_reason ? (
                    <span className="font-mono-tabular text-xs text-muted-foreground">
                      reason: {searchResult.needs_review_reason}
                    </span>
                  ) : null}
                </div>
                <span className="font-mono-tabular text-[11px] text-muted-foreground">
                  {searchResult.embedding_model} ({searchResult.embedding_dim}d) ·{" "}
                  {searchResult.candidates_considered} passages · {searchResult.elapsed_ms} ms
                  {searchResult.cache_hit ? " · Cache Hit" : ""}
                </span>
              </div>

              {searchResult.warning ? (
                <Alert>
                  <AlertTriangle className="h-4 w-4" />
                  <AlertDescription className="text-xs">
                    {searchResult.warning}
                  </AlertDescription>
                </Alert>
              ) : null}

              <p className="text-sm leading-relaxed text-foreground">
                {searchResult.answer}
              </p>
            </div>

            {expandedExcerpt ? (
              <div className="space-y-2 rounded-xl border bg-muted/40 p-4 text-xs">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-foreground">
                    Source Excerpt: {expandedExcerpt.document_title} v
                    {expandedExcerpt.version_number} (
                    {expandedExcerpt.row_reference ||
                      (expandedExcerpt.page_number
                        ? `Page ${expandedExcerpt.page_number}`
                        : expandedExcerpt.section_id)}
                    )
                  </span>
                  <span className="font-mono-tabular text-[11px] text-muted-foreground">
                    sha256:{expandedExcerpt.content_hash.slice(0, 12)}
                  </span>
                </div>
                <p className="whitespace-pre-wrap text-sm text-foreground">
                  {expandedExcerpt.content}
                </p>
              </div>
            ) : null}

            <div className="space-y-2.5">
              <h3 className="text-xs font-semibold tracking-wide text-muted-foreground uppercase">
                Retrieved Passage Citations ({searchResult.citations.length})
              </h3>
              <div className="space-y-2">
                {searchResult.citations.map((cit) => (
                  <button
                    key={cit.chunk_id}
                    type="button"
                    onClick={() => void handleInspectCitation(cit)}
                    className={`w-full rounded-xl border p-4 text-left transition ${
                      expandedExcerpt?.id === cit.chunk_id
                        ? "border-foreground bg-muted/50"
                        : "hover:bg-muted/30"
                    }`}
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                      <span className="font-medium text-foreground">
                        {cit.document_title} · v{cit.version_number} ·{" "}
                        {cit.row_reference || (cit.page_number ? `p.${cit.page_number}` : cit.section_id)}
                      </span>
                      <div className="flex items-center gap-1.5 font-mono-tabular text-[11px] text-muted-foreground">
                        {cit.ocr_uncertain ? <Badge variant="secondary">OCR uncertain</Badge> : null}
                        {cit.is_expired ? <Badge variant="secondary">Expired</Badge> : null}
                        <span>rerank {cit.rerank_score.toFixed(2)}</span>
                        <span>· rrf {cit.rrf_score.toFixed(4)}</span>
                      </div>
                    </div>
                    <p className="mt-1.5 text-xs text-muted-foreground">
                      {cit.excerpt}
                    </p>
                  </button>
                ))}
              </div>
            </div>
          </div>
        ) : (
          <div className="flex flex-1 items-center justify-center rounded-xl border border-dashed p-10 text-center text-sm text-muted-foreground">
            Upload a policy, FAQ, or CSV table on the left, then search to see grounded answers
            and clickable citations.
          </div>
        )}
      </section>
    </div>
  );
}
