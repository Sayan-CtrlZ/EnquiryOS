import { useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertCircle,
  AlertTriangle,
  ArrowLeft,
  Check,
  Copy,
  Lock,
  LogOut,
  Menu,
  Moon,
  Play,
  RefreshCw,
  Sun,
  X,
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
  SelectGroup,
  SelectItem,
  SelectLabel,
  SelectSeparator,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { EnquiryOSLogo } from "@/components/brand/enquiryos-logo";
import { CatalogDrawer } from "./components/CatalogDrawer";
import { CookieConsentBanner } from "./components/CookieConsentBanner";
import { ExtractedFieldsForm } from "./components/ExtractedFieldsForm";
import GatewayFlow from "./components/ui/gateway-flow";
import { LandingPage } from "./components/landing/LandingPage";
import { GovernanceWorkspace } from "./components/GovernanceWorkspace";
import { IntentRoutingWorkspace } from "./components/IntentRoutingWorkspace";
import { PilotWorkspace } from "./components/PilotWorkspace";
import { ScaleWorkspace } from "./components/ScaleWorkspace";
import { KnowledgeWorkspace } from "./components/KnowledgeWorkspace";
import { OriginalMessagePanel } from "./components/OriginalMessagePanel";
import { OverviewWorkspace } from "./components/OverviewWorkspace";
import { PipelineWorkspace } from "./components/PipelineWorkspace";
import { ProductsQuotesWorkspace } from "./components/ProductsQuotesWorkspace";
import { QualityWorkspace } from "./components/QualityWorkspace";
import { QuotePanel } from "./components/QuotePanel";
import { StatusBadge } from "./components/StatusBadge";
import { TicketsWorkspace } from "./components/TicketsWorkspace";
import { PrototypeResultSkeleton } from "./components/WorkspaceSkeletons";
import { Skeleton } from "@/components/ui/skeleton";
import {
  clearTenantCache,
  getCachedEntry,
  getConsent,
  getCookiePref,
  getScope,
  setCachedEntry,
  setCookiePref,
  setTabState,
  type ActiveWorkspaceView,
  type CookieConsentState,
} from "./services/workspaceCache";
import {
  ApiRequestError,
  fetchAuthMe,
  fetchFixtures,
  fetchHealth,
  loginStaff,
  logoutStaff,
  processEnquiry,
  recalculateEnquiry,
} from "./services/api";
import type {
  AuthSessionResponse,
  CatalogProductRow,
  EnquiryEvaluationResponse,
  EvidenceSpan,
  ExtractedEnquiryFields,
  FixturesResponse,
  HealthResponse,
  LabelledEnquiryCase,
  ModelProvider,
} from "./types/enquiry";

const DEFAULT_REFERENCE_TIME = "2026-12-22T10:00:00+04:00";
const DEFAULT_TIMEZONE = "Asia/Dubai";
const DEFAULT_MESSAGE =
  "Can you quote 500 black cotton T-shirts, 220 GSM, 200 M, 300 L, plain, delivered to Dubai before 15 January 2027?";
const DEFAULT_LOGIN_EMAIL = "lead@enquiryos.local";
const DEFAULT_LOGIN_PASSWORD = "enquiryos-dev-pass";

const DEMO_ACCOUNTS = [
  { email: "rep@enquiryos.local", role: "Sales Rep" },
  { email: "lead@enquiryos.local", role: "Approver" },
  { email: "admin@enquiryos.local", role: "Admin" },
] as const;

const VIEW_PATHS: Record<ActiveWorkspaceView, string> = {
  overview: "/overview",
  tickets: "/inbox",
  pipeline: "/pipeline",
  products: "/products",
  knowledge: "/knowledge",
  quality: "/quality",
  intent: "/intent",
  scale: "/scale",
  pilot: "/pilot",
  governance: "/governance",
  prototype: "/simulator",
};

function getViewFromPathname(pathname: string): ActiveWorkspaceView | null {
  const normalized = pathname.replace(/\/+$/, "").toLowerCase();
  if (!normalized || normalized === "/") return null;
  if (normalized === "/tickets") return "tickets";
  if (normalized === "/prototype") return "prototype";
  for (const [view, path] of Object.entries(VIEW_PATHS)) {
    if (path === normalized) {
      return view as ActiveWorkspaceView;
    }
  }
  return null;
}

export function App() {
  const [isDark, setIsDark] = useState<boolean>(() =>
    document.documentElement.classList.contains("dark"),
  );
  const [activeView, setActiveView] = useState<ActiveWorkspaceView>(() => {
    if (typeof window !== "undefined") {
      const fromPath = getViewFromPathname(window.location.pathname);
      if (fromPath) return fromPath;
    }
    return getCookiePref("activeView") ?? "overview";
  });
  const [focusedTicketId, setFocusedTicketId] = useState<string | null>(null);
  const [mobileMenuOpen, setMobileMenuOpen] = useState<boolean>(false);
  const [showSignInForm, setShowSignInForm] = useState<boolean>(() => {
    if (typeof window === "undefined") return false;
    const p = window.location.pathname.replace(/\/+$/, "").toLowerCase();
    return p === "/login" || p === "/signin" || getViewFromPathname(p) !== null;
  });

  const [session, setSession] = useState<AuthSessionResponse | null>(null);
  const [isAuthChecking, setIsAuthChecking] = useState<boolean>(true);
  const [loginEmail, setLoginEmail] = useState<string>(DEFAULT_LOGIN_EMAIL);
  const [loginPassword, setLoginPassword] = useState<string>(DEFAULT_LOGIN_PASSWORD);
  const [authError, setAuthError] = useState<string | null>(null);
  const [isSigningIn, setIsSigningIn] = useState<boolean>(false);

  const initialFixturesCache = getCachedEntry<FixturesResponse>(
    null,
    "public:fixtures:v1",
    { allowBrowser: "local", maxAgeMs: 5 * 60_000 },
  );
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [products, setProducts] = useState<CatalogProductRow[]>(
    () => initialFixturesCache?.data.products ?? [],
  );
  const [cases, setCases] = useState<LabelledEnquiryCase[]>(
    () => initialFixturesCache?.data.enquiries.cases ?? [],
  );
  const [selectedScenario, setSelectedScenario] = useState<string>("");

  const [message, setMessage] = useState<string>(DEFAULT_MESSAGE);
  const [priorMessage, setPriorMessage] = useState<string>("");
  const [showPriorContext, setShowPriorContext] = useState<boolean>(false);
  const [referenceTime, setReferenceTime] = useState<string>(
    () => initialFixturesCache?.data.enquiries.reference_time ?? DEFAULT_REFERENCE_TIME,
  );
  const [timezone, setTimezone] = useState<string>(
    () => initialFixturesCache?.data.enquiries.timezone ?? DEFAULT_TIMEZONE,
  );
  const [provider, setProvider] = useState<ModelProvider>("mock");
  const [simulateTimeout, setSimulateTimeout] = useState<boolean>(false);
  const [overrideLargeStock280, setOverrideLargeStock280] = useState<boolean>(false);

  const [evaluation, setEvaluation] = useState<EnquiryEvaluationResponse | null>(null);
  const [editableFields, setEditableFields] = useState<ExtractedEnquiryFields>({
    product: null,
    colour: null,
    material: null,
    gsm: null,
    requested_total_units: null,
    quantities_by_size: null,
    printing_choice: null,
    destination: null,
    deadline_raw: null,
    deadline_date: null,
    notes: null,
  });
  const [highlightedEvidence, setHighlightedEvidence] = useState<EvidenceSpan | null>(null);

  const [isProcessing, setIsProcessing] = useState<boolean>(false);
  const [isRecalculating, setIsRecalculating] = useState<boolean>(false);
  const [apiError, setApiError] = useState<string | null>(null);
  const [copiedQuestion, setCopiedQuestion] = useState<boolean>(false);

  function toggleTheme() {
    const nextDark = !isDark;
    setIsDark(nextDark);
    document.documentElement.classList.toggle("dark", nextDark);
    const themeVal = nextDark ? "dark" : "light";
    if (getConsent().preferences) {
      setCookiePref("theme", themeVal);
    }
  }

  function handleConsentSaved(nextConsent: CookieConsentState) {
    if (nextConsent.preferences) {
      setCookiePref("activeView", activeView);
      setCookiePref("theme", isDark ? "dark" : "light");
    }
  }

  const handleAuthInvalid = useCallback(() => {
    clearTenantCache();
    setSession(null);
    setMobileMenuOpen(false);
  }, []);

  const selectView = useCallback((nextView: ActiveWorkspaceView) => {
    setActiveView(nextView);
    setCookiePref("activeView", nextView);
    setMobileMenuOpen(false);
    if (nextView !== "tickets") {
      setFocusedTicketId(null);
    }
    if (typeof window !== "undefined") {
      const targetPath = VIEW_PATHS[nextView] ?? "/overview";
      if (window.location.pathname !== targetPath) {
        window.history.pushState({ view: nextView }, "", targetPath);
      }
      window.scrollTo({ top: 0, behavior: "auto" });
    }
  }, []);

  useEffect(() => {
    function handlePopState() {
      const p = window.location.pathname.replace(/\/+$/, "").toLowerCase();
      if (p === "/login" || p === "/signin") {
        setShowSignInForm(true);
      } else {
        const fromPath = getViewFromPathname(window.location.pathname);
        if (fromPath) {
          setActiveView(fromPath);
          setShowSignInForm(true);
        } else {
          setActiveView("overview");
          setShowSignInForm(false);
        }
      }
      setMobileMenuOpen(false);
    }
    window.addEventListener("popstate", handlePopState);
    return () => window.removeEventListener("popstate", handlePopState);
  }, []);

  const openSignIn = useCallback(() => {
    setShowSignInForm(true);
    setAuthError(null);
    if (typeof window !== "undefined") {
      if (window.location.pathname !== "/login") {
        window.history.pushState({ signIn: true }, "", "/login");
      }
      window.scrollTo({ top: 0, behavior: "auto" });
    }
  }, []);

  const openLanding = useCallback(() => {
    setShowSignInForm(false);
    setAuthError(null);
    if (typeof window !== "undefined") {
      if (window.location.pathname !== "/") {
        window.history.pushState({}, "", "/");
      }
      window.scrollTo({ top: 0, behavior: "auto" });
    }
  }, []);

  useEffect(() => {
    if (!mobileMenuOpen) return;
    function handleKeyDown(e: KeyboardEvent) {
      if (e.key === "Escape") {
        setMobileMenuOpen(false);
      }
    }
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [mobileMenuOpen]);

  useEffect(() => {
    let active = true;
    async function loadInitialData() {
      try {
        const cachedFixtures = getCachedEntry<FixturesResponse>(
          null,
          "public:fixtures:v1",
          { allowBrowser: "local", maxAgeMs: 5 * 60_000 },
        );
        const fixturesPromise =
          cachedFixtures && cachedFixtures.fresh
            ? Promise.resolve(cachedFixtures.data)
            : fetchFixtures();

        const [healthRes, fixturesRes, meRes] = await Promise.all([
          fetchHealth(),
          fixturesPromise,
          fetchAuthMe().catch((err) => {
            if (err instanceof ApiRequestError && err.status === 401) {
              return null;
            }
            return null;
          }),
        ]);
        if (!active) return;
        setHealth(healthRes);
        if (!meRes) {
          clearTenantCache();
        }
        setSession(meRes);
        setProvider(
          healthRes.model_provider === "groq" && healthRes.groq_configured
            ? "groq"
            : "mock",
        );
        if (!cachedFixtures || !cachedFixtures.fresh) {
          setCachedEntry(null, "public:fixtures:v1", fixturesRes, {
            persistBrowser: "local",
          });
        }
        setProducts(fixturesRes.products);
        setCases(fixturesRes.enquiries.cases);
        if (fixturesRes.enquiries.reference_time) {
          setReferenceTime(fixturesRes.enquiries.reference_time);
        }
        if (fixturesRes.enquiries.timezone) {
          setTimezone(fixturesRes.enquiries.timezone);
        }
      } catch (err) {
        if (!active) return;
        setApiError(
          err instanceof Error
            ? err.message
            : "Could not reach backend API.",
        );
      } finally {
        if (active) {
          setIsAuthChecking(false);
        }
      }
    }
    void loadInitialData();
    return () => {
      active = false;
    };
  }, []);

  async function handleSignIn(e: React.FormEvent) {
    e.preventDefault();
    setIsSigningIn(true);
    setAuthError(null);
    try {
      const authenticated = await loginStaff(loginEmail, loginPassword);
      setSession(authenticated);
      setMobileMenuOpen(false);
      const allowsPilot =
        authenticated.membership.role === "admin" ||
        authenticated.membership.role === "approver";
      const allowsGovernance =
        authenticated.capabilities.includes("audit:read") ||
        authenticated.capabilities.includes("admin:manage");
      const targetView =
        (activeView === "pilot" && !allowsPilot) ||
        (activeView === "governance" && !allowsGovernance)
          ? "overview"
          : activeView;
      selectView(targetView);
      if (!health?.database_ready) {
        fetchHealth().then(setHealth).catch(() => {});
      }
    } catch (err) {
      setAuthError(err instanceof Error ? err.message : "Sign-in failed.");
    } finally {
      setIsSigningIn(false);
    }
  }

  async function handleSignOut() {
    try {
      await logoutStaff();
    } catch {
      // Clear local session state even if session was already revoked
    }
    clearTenantCache();
    setSession(null);
    setMobileMenuOpen(false);
    setShowSignInForm(false);
    setLoginEmail(DEFAULT_LOGIN_EMAIL);
    setLoginPassword(DEFAULT_LOGIN_PASSWORD);
    setAuthError(null);
    setActiveView("overview");
    if (typeof window !== "undefined" && window.location.pathname !== "/") {
      window.history.pushState({}, "", "/");
    }
  }

  const canOpenGovernance = Boolean(
    session &&
      (session.capabilities.includes("audit:read") ||
        session.capabilities.includes("admin:manage")),
  );
  const canOpenPilot = Boolean(
    session &&
      (session.membership.role === "admin" || session.membership.role === "approver"),
  );

  const navItems = useMemo(
    () => [
      { id: "overview" as const, label: "Overview" },
      { id: "tickets" as const, label: "Inbox" },
      { id: "pipeline" as const, label: "Pipeline" },
      { id: "products" as const, label: "Products & Quotes" },
      { id: "knowledge" as const, label: "Knowledge" },
      { id: "quality" as const, label: "Quality & Evals" },
      { id: "intent" as const, label: "Intent Routing" },
      { id: "scale" as const, label: "Scale & Recovery" },
      ...(canOpenPilot ? [{ id: "pilot" as const, label: "Pilot & Ops" }] : []),
      ...(canOpenGovernance ? [{ id: "governance" as const, label: "Admin & Audit" }] : []),
      { id: "prototype" as const, label: "Enquiry Simulator" },
    ],
    [canOpenGovernance, canOpenPilot],
  );

  const resolvedActiveView: ActiveWorkspaceView =
    (activeView === "pilot" && !canOpenPilot) ||
    (activeView === "governance" && !canOpenGovernance)
      ? "overview"
      : activeView;

  const activeNavLabel =
    navItems.find((item) => item.id === resolvedActiveView)?.label ?? "Overview";

  const currentStockOverrides = overrideLargeStock280
    ? { "TSH-BLK-220:L": 280 }
    : null;

  async function runProcess(opts?: {
    nextMessage?: string;
    nextPrior?: string;
    nextTimeout?: boolean;
    nextOverrides?: Record<string, number> | null;
  }) {
    const msgToRun = opts?.nextMessage ?? message;
    const priorToRun = opts?.nextPrior ?? priorMessage;
    const timeoutToRun = opts?.nextTimeout ?? simulateTimeout;
    const overridesToRun =
      opts?.nextOverrides !== undefined
        ? opts?.nextOverrides
        : currentStockOverrides;

    setIsProcessing(true);
    setApiError(null);
    setHighlightedEvidence(null);
    try {
      const result = await processEnquiry({
        message: msgToRun,
        prior_message: priorToRun.trim() ? priorToRun : null,
        reference_time: referenceTime.trim() || null,
        timezone: timezone.trim() || null,
        provider,
        simulate_timeout: timeoutToRun,
        stock_overrides: overridesToRun,
      });
      setEvaluation(result);
      setEditableFields(result.fields);
    } catch (err) {
      setApiError(err instanceof Error ? err.message : "Failed to process enquiry.");
    } finally {
      setIsProcessing(false);
    }
  }

  async function handleRecalculate(nextFields: ExtractedEnquiryFields) {
    setIsRecalculating(true);
    setApiError(null);
    try {
      const result = await recalculateEnquiry({
        original_message: evaluation?.original_message ?? message,
        prior_message: evaluation?.prior_message ?? (priorMessage.trim() || null),
        fields: nextFields,
        evidence: evaluation?.evidence ?? [],
        reference_time: referenceTime.trim() || null,
        timezone: timezone.trim() || null,
        stock_overrides: currentStockOverrides,
      });
      setEvaluation(result);
      setEditableFields(result.fields);
    } catch (err) {
      setApiError(err instanceof Error ? err.message : "Recalculation failed.");
    } finally {
      setIsRecalculating(false);
    }
  }

  function applyScenario(value: string) {
    setSelectedScenario(value);
    const completeMsg =
      "Can you quote 500 black cotton T-shirts, 220 GSM, 200 M, 300 L, plain, delivered to Dubai before 15 January 2027?";

    if (value === "preset:complete") {
      setMessage(completeMsg);
      setPriorMessage("");
      setShowPriorContext(false);
      setSimulateTimeout(false);
      setOverrideLargeStock280(false);
      void runProcess({ nextMessage: completeMsg, nextPrior: "", nextTimeout: false, nextOverrides: null });
      return;
    }

    if (value === "preset:missing") {
      const msg =
        "Can you quote 500 black cotton T-shirts, 220 GSM, plain, delivered to Dubai before 15 January 2027?";
      setMessage(msg);
      setPriorMessage("");
      setShowPriorContext(false);
      setSimulateTimeout(false);
      setOverrideLargeStock280(false);
      void runProcess({ nextMessage: msg, nextPrior: "", nextTimeout: false, nextOverrides: null });
      return;
    }

    if (value === "preset:conflict") {
      const msg =
        "Can you quote 500 black cotton T-shirts, 220 GSM, 200 M, 330 L, plain, delivered to Dubai before 15 January 2027?";
      setMessage(msg);
      setPriorMessage("");
      setShowPriorContext(false);
      setSimulateTimeout(false);
      setOverrideLargeStock280(false);
      void runProcess({ nextMessage: msg, nextPrior: "", nextTimeout: false, nextOverrides: null });
      return;
    }

    if (value === "preset:stock") {
      setMessage(completeMsg);
      setPriorMessage("");
      setShowPriorContext(false);
      setSimulateTimeout(false);
      setOverrideLargeStock280(true);
      void runProcess({
        nextMessage: completeMsg,
        nextPrior: "",
        nextTimeout: false,
        nextOverrides: { "TSH-BLK-220:L": 280 },
      });
      return;
    }

    if (value === "preset:timeout") {
      setMessage(completeMsg);
      setPriorMessage("");
      setShowPriorContext(false);
      setSimulateTimeout(true);
      setOverrideLargeStock280(false);
      void runProcess({ nextMessage: completeMsg, nextPrior: "", nextTimeout: true, nextOverrides: null });
      return;
    }

    const chosen = cases.find((c) => `case:${c.id}` === value);
    if (chosen) {
      const prior = chosen.prior_message ?? "";
      setMessage(chosen.message);
      setPriorMessage(prior);
      setShowPriorContext(Boolean(prior));
      setSimulateTimeout(false);
      setOverrideLargeStock280(false);
      void runProcess({
        nextMessage: chosen.message,
        nextPrior: prior,
        nextTimeout: false,
        nextOverrides: null,
      });
    }
  }

  async function handleCopyQuestion(text: string) {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedQuestion(true);
      window.setTimeout(() => setCopiedQuestion(false), 1500);
    } catch {
      setCopiedQuestion(false);
    }
  }

  const badgeStatus = evaluation
    ? evaluation.extraction_status === "timeout"
      ? "timeout"
      : evaluation.extraction_status === "error"
        ? "error"
        : evaluation.decision.status
    : null;

  function openTicketInInbox(ticketId: string) {
    setTabState(getScope(session), "tickets:selectedId", ticketId);
    setFocusedTicketId(ticketId);
    selectView("tickets");
  }

  return (
    <div className="flex min-h-screen w-full flex-col bg-background text-foreground">
      {!session && !showSignInForm ? (
        <LandingPage onSignInClick={openSignIn} />
      ) : (
        <>
          <header className="sticky top-0 z-30 w-full border-b bg-background/95 backdrop-blur-xs">
        <div className="flex min-h-14 w-full items-center justify-between gap-2 px-4 py-2 lg:px-8">
          <EnquiryOSLogo size="sm" className="shrink-0" />

          {session ? (
            <nav
              aria-label="Primary workspace navigation"
              className="hidden min-w-0 flex-1 items-center overflow-x-auto rounded-xl border bg-muted/40 p-1 lg:flex"
            >
              {navItems.map((tab) => (
                <button
                  key={tab.id}
                  type="button"
                  onClick={() => selectView(tab.id)}
                  aria-current={resolvedActiveView === tab.id ? "page" : undefined}
                  className={`shrink-0 rounded-lg px-2.5 py-1 text-xs font-medium whitespace-nowrap transition ${
                    resolvedActiveView === tab.id
                      ? "bg-background text-foreground shadow-2xs"
                      : "text-muted-foreground hover:text-foreground"
                  }`}
                >
                  {tab.label}
                </button>
              ))}
            </nav>
          ) : null}

          <div className="flex shrink-0 items-center gap-2">
            {session ? (
              <>
                <div className="hidden items-center gap-2 sm:flex">
                  <span className="text-xs text-muted-foreground">
                    {session.user.full_name}
                  </span>
                  <Badge variant="outline" className="text-[11px]">
                    {session.membership.role}
                  </Badge>
                  <Button
                    type="button"
                    variant="outline"
                    size="icon-sm"
                    onClick={() => void handleSignOut()}
                    aria-label="Sign out"
                    title="Sign out"
                  >
                    <LogOut className="h-3.5 w-3.5" />
                  </Button>
                </div>

                {resolvedActiveView === "prototype" ? (
                  <div className="hidden lg:block">
                    <Select value={selectedScenario} onValueChange={applyScenario}>
                      <SelectTrigger size="sm" aria-label="Load sample scenario" className="w-64 text-xs xl:w-72">
                        <SelectValue placeholder="Load sample enquiry" />
                      </SelectTrigger>
                      <SelectContent align="end">
                        <SelectGroup>
                          <SelectLabel>Acceptance Scenarios</SelectLabel>
                          <SelectItem value="preset:complete" className="text-xs">
                            1. Complete Quote (USD 2,100)
                          </SelectItem>
                          <SelectItem value="preset:missing" className="text-xs">
                            2. Missing Size Split
                          </SelectItem>
                          <SelectItem value="preset:conflict" className="text-xs">
                            3. Total Conflict (330 L vs 500)
                          </SelectItem>
                          <SelectItem value="preset:stock" className="text-xs">
                            4. Stock Shortfall (280 L available)
                          </SelectItem>
                          <SelectItem value="preset:timeout" className="text-xs">
                            5. Model Timeout Fallback
                          </SelectItem>
                        </SelectGroup>
                        {cases.length > 0 ? (
                          <>
                            <SelectSeparator />
                            <SelectGroup>
                              <SelectLabel>Sample Enquiries ({cases.length})</SelectLabel>
                              {cases.map((c) => (
                                <SelectItem key={c.id} value={`case:${c.id}`} className="text-xs">
                                  {c.id}: {c.title}
                                </SelectItem>
                              ))}
                            </SelectGroup>
                          </>
                        ) : null}
                      </SelectContent>
                    </Select>
                  </div>
                ) : null}
              </>
            ) : null}

            <Button
              type="button"
              variant="outline"
              size="icon-sm"
              onClick={toggleTheme}
              aria-label={isDark ? "Switch to light mode" : "Switch to dark mode"}
              title={isDark ? "Switch to light mode" : "Switch to dark mode"}
            >
              {isDark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </Button>

            {session ? (
              <Button
                type="button"
                variant="outline"
                size="icon-sm"
                onClick={() => setMobileMenuOpen((prev) => !prev)}
                aria-expanded={mobileMenuOpen}
                aria-controls="mobile-workspace-menu"
                aria-label={mobileMenuOpen ? "Close menu" : `Open menu (${activeNavLabel})`}
                className="lg:hidden"
              >
                {mobileMenuOpen ? (
                  <X className="h-4 w-4" />
                ) : (
                  <Menu className="h-4 w-4" />
                )}
              </Button>
            ) : null}
          </div>
        </div>

        {session && resolvedActiveView === "prototype" ? (
          <div className="border-t px-4 py-2 lg:hidden">
            <Select value={selectedScenario} onValueChange={applyScenario}>
              <SelectTrigger size="sm" aria-label="Load sample scenario" className="w-full text-xs">
                <SelectValue placeholder="Load sample enquiry" />
              </SelectTrigger>
              <SelectContent align="start">
                <SelectGroup>
                  <SelectLabel>Acceptance Scenarios</SelectLabel>
                  <SelectItem value="preset:complete" className="text-xs">
                    1. Complete Quote (USD 2,100)
                  </SelectItem>
                  <SelectItem value="preset:missing" className="text-xs">
                    2. Missing Size Split
                  </SelectItem>
                  <SelectItem value="preset:conflict" className="text-xs">
                    3. Total Conflict (330 L vs 500)
                  </SelectItem>
                  <SelectItem value="preset:stock" className="text-xs">
                    4. Stock Shortfall (280 L available)
                  </SelectItem>
                  <SelectItem value="preset:timeout" className="text-xs">
                    5. Model Timeout Fallback
                  </SelectItem>
                </SelectGroup>
                {cases.length > 0 ? (
                  <>
                    <SelectSeparator />
                    <SelectGroup>
                      <SelectLabel>Sample Enquiries ({cases.length})</SelectLabel>
                      {cases.map((c) => (
                        <SelectItem key={c.id} value={`case:${c.id}`} className="text-xs">
                          {c.id}: {c.title}
                        </SelectItem>
                      ))}
                    </SelectGroup>
                  </>
                ) : null}
              </SelectContent>
            </Select>
          </div>
        ) : null}

        {session && mobileMenuOpen ? (
          <>
            <div
              className="fixed inset-0 top-14 z-20 bg-background/60 backdrop-blur-xs lg:hidden"
              onClick={() => setMobileMenuOpen(false)}
              aria-hidden="true"
            />
            <div
              id="mobile-workspace-menu"
              className="relative z-30 max-h-[calc(100dvh-3.5rem)] overflow-y-auto border-t bg-background px-4 py-3 shadow-lg lg:hidden"
            >
              <nav aria-label="Mobile workspace navigation" className="grid grid-cols-1 gap-1">
                {navItems.map((tab) => {
                  const isActive = resolvedActiveView === tab.id;
                  return (
                    <button
                      key={tab.id}
                      type="button"
                      onClick={() => selectView(tab.id)}
                      aria-current={isActive ? "page" : undefined}
                      className={`flex w-full items-center justify-between rounded-lg px-3 py-2.5 text-left text-sm transition ${
                        isActive
                          ? "bg-muted font-semibold text-foreground"
                          : "text-muted-foreground hover:bg-muted/50 hover:text-foreground"
                      }`}
                    >
                      <span>{tab.label}</span>
                      {isActive ? <Check className="h-4 w-4 text-foreground" /> : null}
                    </button>
                  );
                })}
              </nav>

              <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t pt-3">
                <div className="min-w-0">
                  <p className="truncate text-xs font-medium text-foreground">
                    {session.user.full_name}
                  </p>
                  <p className="truncate text-[11px] text-muted-foreground">
                    {session.user.email} · {session.membership.role}
                  </p>
                </div>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => void handleSignOut()}
                  className="gap-1.5 text-xs"
                >
                  <LogOut className="h-3.5 w-3.5" />
                  <span>Sign out</span>
                </Button>
              </div>
            </div>
          </>
        ) : null}
      </header>

      {isAuthChecking && !session ? (
        <div className="flex flex-1 items-center justify-center px-4 py-8 sm:p-6">
          <div className="w-full max-w-md space-y-5 rounded-xl border bg-card p-5 sm:p-7" aria-busy="true">
            <div className="flex flex-col items-center space-y-2">
              <Skeleton className="h-5 w-40" />
              <Skeleton className="h-3.5 w-64 max-w-full" />
            </div>
            <div className="space-y-3">
              <div className="space-y-1.5">
                <Skeleton className="mx-auto h-3 w-20" />
                <Skeleton className="h-9 w-full rounded-md" />
              </div>
              <div className="space-y-1.5">
                <Skeleton className="mx-auto h-3 w-20" />
                <Skeleton className="h-9 w-full rounded-md" />
              </div>
            </div>
            <Skeleton className="h-9 w-full rounded-md" />
          </div>
        </div>
      ) : !session ? (
        <div className="relative flex flex-1 flex-col items-center justify-center overflow-hidden px-4 py-8 sm:p-6">
          <div className="pointer-events-none absolute inset-0 z-0">
            <GatewayFlow mode={isDark ? "dark" : "light"} opacity={0.38} density={0.85} />
          </div>
          <form
            onSubmit={(e) => void handleSignIn(e)}
            className="relative z-10 w-full max-w-md space-y-5 rounded-2xl border bg-card/85 p-5 shadow-xl backdrop-blur-xl sm:p-7"
          >
            <div className="space-y-1.5 text-center">
              <div className="flex items-center justify-center gap-2">
                <Lock className="h-4 w-4 text-foreground" />
                <h2 className="text-base font-semibold text-foreground">
                  Workspace Sign-In
                </h2>
              </div>
              <p className="text-xs leading-relaxed text-muted-foreground">
                Sign in to access your workspace.
              </p>
            </div>

            {authError ? (
              <Alert variant="destructive" className="text-center">
                <AlertCircle className="h-4 w-4" />
                <AlertDescription className="text-center text-xs">
                  {authError}
                </AlertDescription>
              </Alert>
            ) : null}

            <div className="space-y-3">
              <div className="space-y-1.5">
                <Label
                  htmlFor="login-email"
                  className="block text-center text-xs text-muted-foreground"
                >
                  Staff Email
                </Label>
                <Input
                  id="login-email"
                  type="email"
                  autoComplete="username"
                  value={loginEmail}
                  onChange={(e) => setLoginEmail(e.target.value)}
                  className="text-center"
                  required
                />
              </div>
              <div className="space-y-1.5">
                <Label
                  htmlFor="login-password"
                  className="block text-center text-xs text-muted-foreground"
                >
                  Password
                </Label>
                <Input
                  id="login-password"
                  type="password"
                  autoComplete="current-password"
                  value={loginPassword}
                  onChange={(e) => setLoginPassword(e.target.value)}
                  className="text-center"
                  required
                />
              </div>
            </div>

            <Button type="submit" className="w-full" disabled={isSigningIn}>
              {isSigningIn ? "Signing in..." : "Sign In to Workspace"}
            </Button>

            <div className="space-y-1.5 text-center text-[11px] leading-relaxed text-muted-foreground">
              <p>Demo accounts:</p>
              <div className="flex flex-wrap items-center justify-center gap-x-2 gap-y-1">
                {DEMO_ACCOUNTS.map((acct, idx) => (
                  <span key={acct.email} className="inline-flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => {
                        setLoginEmail(acct.email);
                        setLoginPassword(DEFAULT_LOGIN_PASSWORD);
                        setAuthError(null);
                      }}
                      className={`underline-offset-2 transition hover:text-foreground hover:underline ${
                        loginEmail === acct.email
                          ? "font-semibold text-foreground underline"
                          : ""
                      }`}
                    >
                      {acct.email}
                    </button>
                    {idx < DEMO_ACCOUNTS.length - 1 ? <span aria-hidden="true">·</span> : null}
                  </span>
                ))}
              </div>
            </div>

            <div className="border-t pt-3 text-center">
              <button
                type="button"
                onClick={openLanding}
                className="inline-flex items-center gap-1.5 text-xs text-muted-foreground transition hover:text-foreground"
              >
                <ArrowLeft className="h-3.5 w-3.5" />
                <span>Back to home</span>
              </button>
            </div>
          </form>
        </div>
      ) : resolvedActiveView !== "prototype" ? (
        resolvedActiveView === "overview" ? (
          <OverviewWorkspace
            databaseReady={Boolean(health?.database_ready) || Boolean(session)}
            session={session}
            onAuthInvalid={handleAuthInvalid}
            onOpenTicket={openTicketInInbox}
          />
        ) : resolvedActiveView === "tickets" ? (
          <TicketsWorkspace
            databaseReady={Boolean(health?.database_ready) || Boolean(session)}
            provider={provider}
            session={session}
            onAuthInvalid={handleAuthInvalid}
            initialTicketId={focusedTicketId}
          />
        ) : resolvedActiveView === "pipeline" ? (
          <PipelineWorkspace
            databaseReady={Boolean(health?.database_ready) || Boolean(session)}
            session={session}
            onAuthInvalid={handleAuthInvalid}
            onOpenTicket={openTicketInInbox}
          />
        ) : resolvedActiveView === "products" ? (
          <ProductsQuotesWorkspace
            databaseReady={Boolean(health?.database_ready) || Boolean(session)}
            session={session}
            onAuthInvalid={handleAuthInvalid}
          />
        ) : resolvedActiveView === "knowledge" ? (
          <KnowledgeWorkspace
            databaseReady={Boolean(health?.database_ready) || Boolean(session)}
            provider={provider}
            session={session}
            onAuthInvalid={handleAuthInvalid}
          />
        ) : resolvedActiveView === "quality" ? (
          <QualityWorkspace
            session={session}
            onAuthInvalid={handleAuthInvalid}
          />
        ) : resolvedActiveView === "intent" ? (
          <IntentRoutingWorkspace
            session={session}
            onAuthInvalid={handleAuthInvalid}
          />
        ) : resolvedActiveView === "scale" ? (
          <ScaleWorkspace
            session={session}
            onAuthInvalid={handleAuthInvalid}
          />
        ) : resolvedActiveView === "pilot" && canOpenPilot ? (
          <PilotWorkspace
            session={session}
            onAuthInvalid={handleAuthInvalid}
          />
        ) : resolvedActiveView === "governance" && canOpenGovernance ? (
          <GovernanceWorkspace
            session={session}
            onAuthInvalid={handleAuthInvalid}
          />
        ) : (
          <OverviewWorkspace
            databaseReady={Boolean(health?.database_ready) || Boolean(session)}
            session={session}
            onAuthInvalid={handleAuthInvalid}
            onOpenTicket={openTicketInInbox}
          />
        )
      ) : (
      <main className="grid w-full flex-1 grid-cols-1 lg:grid-cols-12">
        {/* Left pane: Intake composer & original message */}
        <section className="flex flex-col gap-5 border-b p-5 lg:col-span-5 lg:border-r lg:border-b-0 lg:p-8">
          <div className="space-y-5">
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-sm font-semibold text-foreground">
                Buyer Enquiry
              </h2>
              <Button
                type="button"
                variant="link"
                size="xs"
                onClick={() => setShowPriorContext((prev) => !prev)}
                className="h-auto px-0 text-xs text-muted-foreground hover:text-foreground"
              >
                {showPriorContext ? "Remove prior message" : "+ Add prior message"}
              </Button>
            </div>

            {showPriorContext ? (
              <div className="space-y-1.5">
                <Label htmlFor="prior-message-input" className="text-xs text-muted-foreground">
                  Prior Message Context
                </Label>
                <Textarea
                  id="prior-message-input"
                  rows={2}
                  value={priorMessage}
                  onChange={(e) => setPriorMessage(e.target.value)}
                  placeholder="Initial buyer enquiry..."
                  className="text-sm"
                />
              </div>
            ) : null}

            <div className="space-y-1.5">
              <Label htmlFor="buyer-message-input" className="sr-only">
                Buyer Enquiry Message
              </Label>
              <Textarea
                id="buyer-message-input"
                rows={6}
                value={message}
                onChange={(e) => setMessage(e.target.value)}
                placeholder="Paste a buyer message..."
                className="min-h-36 text-sm leading-relaxed"
              />
            </div>

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label htmlFor="provider-select" className="text-xs text-muted-foreground">
                  Provider
                </Label>
                <Select
                  value={provider}
                  onValueChange={(value) => setProvider(value as ModelProvider)}
                >
                  <SelectTrigger id="provider-select" className="w-full text-xs">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="groq" disabled={health !== null && !health.groq_configured} className="text-xs">
                      Groq Live {health?.groq_configured ? "" : "(not configured)"}
                    </SelectItem>
                    <SelectItem value="mock" className="text-xs">
                      Demo Mode
                    </SelectItem>
                  </SelectContent>
                </Select>
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="timezone-input" className="text-xs text-muted-foreground">
                  Timezone
                </Label>
                <Input
                  id="timezone-input"
                  name="timezone"
                  type="text"
                  value={timezone}
                  onChange={(e) => setTimezone(e.target.value)}
                  className="font-mono-tabular text-xs"
                />
              </div>

              <div className="space-y-1.5 sm:col-span-2">
                <Label htmlFor="reference-time-input" className="text-xs text-muted-foreground">
                  Reference Time
                </Label>
                <Input
                  id="reference-time-input"
                  name="reference_time"
                  type="text"
                  value={referenceTime}
                  onChange={(e) => setReferenceTime(e.target.value)}
                  className="font-mono-tabular text-xs"
                />
              </div>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-4 border-t pt-4">
              <div className="flex flex-wrap items-center gap-4 text-xs">
                <Label htmlFor="stock-override-checkbox" className="cursor-pointer gap-2 text-xs font-normal text-muted-foreground">
                  <Checkbox
                    id="stock-override-checkbox"
                    checked={overrideLargeStock280}
                    onCheckedChange={(checked) => setOverrideLargeStock280(checked === true)}
                  />
                  <span>L stock = 280</span>
                </Label>

                <Label htmlFor="timeout-checkbox" className="cursor-pointer gap-2 text-xs font-normal text-muted-foreground">
                  <Checkbox
                    id="timeout-checkbox"
                    checked={simulateTimeout}
                    onCheckedChange={(checked) => setSimulateTimeout(checked === true)}
                  />
                  <span>Simulate timeout</span>
                </Label>
              </div>

              <Button
                type="button"
                onClick={() => void runProcess()}
                disabled={isProcessing || !message.trim()}
              >
                {isProcessing ? (
                  <RefreshCw className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <Play className="h-3.5 w-3.5" />
                )}
                <span>{isProcessing ? "Processing..." : "Process Enquiry"}</span>
              </Button>
            </div>

            {evaluation ? (
              <OriginalMessagePanel
                originalMessage={evaluation.original_message}
                priorMessage={evaluation.prior_message}
                highlightedEvidence={highlightedEvidence}
                extractionStatus={evaluation.extraction_status}
              />
            ) : null}
          </div>
        </section>

        {/* Right pane: Review, extracted fields & deterministic quote */}
        <section className="flex flex-col justify-between gap-6 p-5 lg:col-span-7 lg:p-8">
          {apiError ? (
            <Alert variant="destructive" className="mb-5">
              <AlertCircle className="h-4 w-4" />
              <AlertTitle className="text-xs font-semibold">Request Error</AlertTitle>
              <AlertDescription className="text-xs">{apiError}</AlertDescription>
            </Alert>
          ) : null}

          {evaluation ? (
            <div
              className={`flex flex-1 flex-col gap-6 transition-opacity duration-150 ${
                isProcessing ? "opacity-65" : "opacity-100"
              }`}
            >
              <div className="space-y-3 border-b pb-5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  {badgeStatus ? <StatusBadge status={badgeStatus} /> : null}
                </div>

                {evaluation.decision.issues.length > 0 ? (
                  <ul className="space-y-2 pt-1">
                    {evaluation.decision.issues.map((issue, idx) => (
                      <li
                        key={`${issue.code}-${idx}`}
                        className={`flex items-start gap-2.5 rounded-lg border px-3.5 py-2.5 text-xs ${
                          issue.severity === "error"
                            ? "border-rose-500/30 bg-rose-500/10 text-rose-800 dark:text-rose-200"
                            : "border-amber-500/30 bg-amber-500/10 text-amber-800 dark:text-amber-200"
                        }`}
                      >
                        <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                        <div>
                          <span className="font-medium">{issue.message}</span>
                        </div>
                      </li>
                    ))}
                  </ul>
                ) : null}

                {evaluation.decision.clarification_question ? (
                  <div className="rounded-lg border bg-muted/40 p-3.5">
                    <div className="mb-1 flex items-center justify-between gap-2">
                      <span className="text-xs font-medium text-muted-foreground">
                        Suggested Clarification
                      </span>
                      <Button
                        type="button"
                        variant="ghost"
                        size="xs"
                        onClick={() =>
                          void handleCopyQuestion(
                            evaluation.decision.clarification_question ?? "",
                          )
                        }
                      >
                        {copiedQuestion ? (
                          <Check className="h-3 w-3" />
                        ) : (
                          <Copy className="h-3 w-3" />
                        )}
                        <span>{copiedQuestion ? "Copied" : "Copy"}</span>
                      </Button>
                    </div>
                    <p className="text-sm text-foreground">
                      {evaluation.decision.clarification_question}
                    </p>
                  </div>
                ) : null}
              </div>

              <div className="border-b pb-6">
                <ExtractedFieldsForm
                  fields={editableFields}
                  evidence={evaluation.evidence}
                  isRecalculating={isRecalculating}
                  onChange={setEditableFields}
                  onRecalculate={(nextFields) => void handleRecalculate(nextFields)}
                  onHighlightEvidence={setHighlightedEvidence}
                />
              </div>

              <QuotePanel
                quote={evaluation.quote}
                decision={evaluation.decision}
              />
            </div>
          ) : isProcessing ? (
            <PrototypeResultSkeleton />
          ) : (
            <div className="flex flex-1 flex-col items-center justify-center rounded-lg border border-dashed p-10 text-center">
              <div className="max-w-md space-y-3">
                <h2 className="text-base font-semibold text-foreground">
                  Ready to review an enquiry
                </h2>
                <p className="text-sm text-muted-foreground">
                  Paste a buyer message or pick a sample scenario to generate a draft quote.
                </p>
                <div className="pt-1">
                  <Button
                    type="button"
                    onClick={() => applyScenario("preset:complete")}
                  >
                    <Play className="h-3.5 w-3.5" />
                    <span>Run Example Enquiry</span>
                  </Button>
                </div>
              </div>
            </div>
          )}

          <CatalogDrawer products={products} />
        </section>
      </main>
      )}
        </>
      )}

      <CookieConsentBanner
        forceOpen={false}
        onClose={() => {}}
        onConsentSaved={handleConsentSaved}
      />
    </div>
  );
}

export default App;
