import type { AuthSessionResponse } from "../types/enquiry";

export type ActiveWorkspaceView =
  | "overview"
  | "tickets"
  | "pipeline"
  | "products"
  | "knowledge"
  | "quality"
  | "intent"
  | "scale"
  | "pilot"
  | "governance"
  | "prototype";

export interface CookieConsentState {
  decided: boolean;
  preferences: boolean;
  browserCache: boolean;
  updatedAt: string | null;
}

export interface UiPreferences {
  activeView?: ActiveWorkspaceView;
  pipelineViewMode?: "table" | "board";
  pipelineStageFilter?: string;
  overviewBucket?: string;
  overviewOwner?: string;
  overviewChannel?: string;
  ticketStageFilter?: string;
  theme?: "dark" | "light";
}

interface CacheEntry<T> {
  data: T;
  fetchedAt: number;
  epoch: number;
  fingerprint: string;
}

export const DEFAULT_CACHE_FRESH_MS = 60_000;
const PERSISTENT_CACHE_TTL_MS = 5 * 60_000;

const CONSENT_COOKIE_NAME = "enquiryos_consent";
const CONSENT_STORAGE_KEY = "enquiryos-consent:v1";
const PREFS_COOKIE_NAME = "enquiryos_ui_prefs";
const PREFS_STORAGE_KEY = "enquiryos-ui-prefs:v1";
const THEME_STORAGE_KEY = "enquiryos-theme";
const BROWSER_CACHE_PREFIX = "enquiryos_cache:v1:";
const COOKIE_MAX_AGE_SECONDS = 180 * 24 * 60 * 60;

const DEFAULT_CONSENT: CookieConsentState = {
  decided: false,
  preferences: false,
  browserCache: false,
  updatedAt: null,
};

const memoryDataCache = new Map<string, CacheEntry<unknown>>();
const memoryTabState = new Map<string, unknown>();
const consentListeners = new Set<() => void>();

let mutationEpoch = 0;

const VALID_VIEWS = new Set<ActiveWorkspaceView>([
  "overview",
  "tickets",
  "pipeline",
  "products",
  "knowledge",
  "quality",
  "intent",
  "scale",
  "pilot",
  "governance",
  "prototype",
]);

function readCookie(name: string): string | null {
  if (typeof document === "undefined") return null;
  const target = `${encodeURIComponent(name)}=`;
  const parts = document.cookie ? document.cookie.split("; ") : [];
  for (const part of parts) {
    if (part.startsWith(target)) {
      return decodeURIComponent(part.slice(target.length));
    }
  }
  return null;
}

function writeCookie(name: string, value: string, maxAgeSeconds = COOKIE_MAX_AGE_SECONDS) {
  if (typeof document === "undefined") return;
  const secure =
    typeof window !== "undefined" && window.location.protocol === "https:"
      ? "; Secure"
      : "";
  document.cookie = `${encodeURIComponent(name)}=${encodeURIComponent(value)}; Path=/; Max-Age=${maxAgeSeconds}; SameSite=Lax${secure}`;
}

function deleteCookie(name: string) {
  if (typeof document === "undefined") return;
  document.cookie = `${encodeURIComponent(name)}=; Path=/; Max-Age=0; SameSite=Lax`;
}

function safeJsonParse<T>(raw: string | null): T | null {
  if (!raw) return null;
  try {
    return JSON.parse(raw) as T;
  } catch {
    return null;
  }
}

export function fingerprintData(value: unknown): string {
  try {
    return JSON.stringify(value) ?? "";
  } catch {
    return String(Date.now());
  }
}

export function getConsent(): CookieConsentState {
  const fromCookie = safeJsonParse<Partial<CookieConsentState>>(
    readCookie(CONSENT_COOKIE_NAME),
  );
  if (fromCookie && typeof fromCookie.decided === "boolean") {
    return {
      decided: fromCookie.decided,
      preferences: Boolean(fromCookie.preferences),
      browserCache: Boolean(fromCookie.browserCache),
      updatedAt: fromCookie.updatedAt ?? null,
    };
  }

  try {
    const fromStorage = safeJsonParse<Partial<CookieConsentState>>(
      window.localStorage.getItem(CONSENT_STORAGE_KEY),
    );
    if (fromStorage && typeof fromStorage.decided === "boolean") {
      return {
        decided: fromStorage.decided,
        preferences: Boolean(fromStorage.preferences),
        browserCache: Boolean(fromStorage.browserCache),
        updatedAt: fromStorage.updatedAt ?? null,
      };
    }
  } catch {
    // Ignore storage read restrictions
  }

  return DEFAULT_CONSENT;
}

export function subscribeConsent(listener: () => void): () => void {
  consentListeners.add(listener);
  return () => {
    consentListeners.delete(listener);
  };
}

function emitConsentChange() {
  for (const listener of consentListeners) {
    listener();
  }
}

export function clearBrowserDataCache(): number {
  let cleared = 0;
  for (const store of [
    () => window.sessionStorage,
    () => window.localStorage,
  ]) {
    try {
      const storage = store();
      const keysToDelete: string[] = [];
      for (let i = 0; i < storage.length; i++) {
        const k = storage.key(i);
        if (k && k.startsWith(BROWSER_CACHE_PREFIX)) {
          keysToDelete.push(k);
        }
      }
      for (const k of keysToDelete) {
        storage.removeItem(k);
        cleared += 1;
      }
    } catch {
      // Ignore storage access errors
    }
  }
  return cleared;
}

export function clearPreferenceStorage() {
  deleteCookie(PREFS_COOKIE_NAME);
  try {
    window.localStorage.removeItem(PREFS_STORAGE_KEY);
    window.localStorage.removeItem(THEME_STORAGE_KEY);
  } catch {
    // Ignore storage access errors
  }
}

export function saveConsent(next: {
  preferences: boolean;
  browserCache: boolean;
}): CookieConsentState {
  const saved: CookieConsentState = {
    decided: true,
    preferences: next.preferences,
    browserCache: next.browserCache,
    updatedAt: new Date().toISOString(),
  };

  writeCookie(CONSENT_COOKIE_NAME, JSON.stringify(saved));
  try {
    window.localStorage.setItem(CONSENT_STORAGE_KEY, JSON.stringify(saved));
  } catch {
    // Ignore storage write errors
  }

  if (!saved.preferences) {
    clearPreferenceStorage();
  }
  if (!saved.browserCache) {
    clearBrowserDataCache();
  }

  emitConsentChange();
  return saved;
}

function readAllUiPreferences(): UiPreferences {
  if (!getConsent().preferences) return {};
  const fromCookie = safeJsonParse<UiPreferences>(readCookie(PREFS_COOKIE_NAME));
  if (fromCookie && typeof fromCookie === "object") {
    return fromCookie;
  }
  try {
    const fromStorage = safeJsonParse<UiPreferences>(
      window.localStorage.getItem(PREFS_STORAGE_KEY),
    );
    if (fromStorage && typeof fromStorage === "object") {
      return fromStorage;
    }
  } catch {
    // Ignore storage read errors
  }
  return {};
}

export function getCookiePref<K extends keyof UiPreferences>(
  key: K,
): UiPreferences[K] | undefined {
  const prefs = readAllUiPreferences();
  const value = prefs[key];
  if (key === "activeView" && value && !VALID_VIEWS.has(value as ActiveWorkspaceView)) {
    return undefined;
  }
  return value;
}

export function setCookiePref<K extends keyof UiPreferences>(
  key: K,
  value: UiPreferences[K],
) {
  if (!getConsent().preferences) return;
  const current = readAllUiPreferences();
  const updated: UiPreferences = { ...current, [key]: value };
  const serialized = JSON.stringify(updated);
  writeCookie(PREFS_COOKIE_NAME, serialized);
  try {
    window.localStorage.setItem(PREFS_STORAGE_KEY, serialized);
    if (key === "theme" && (value === "dark" || value === "light")) {
      window.localStorage.setItem(THEME_STORAGE_KEY, value);
    }
  } catch {
    // Ignore storage write errors
  }
}

export function getScope(session: AuthSessionResponse | null): string | null {
  if (!session) return null;
  return `${session.organisation.id}:${session.user.id}`;
}

export function getMutationEpoch(): number {
  return mutationEpoch;
}

export function bumpMutationEpoch() {
  mutationEpoch += 1;
}

function buildScopedKey(scope: string | null, key: string): string {
  return `${scope ?? "public"}::${key}`;
}

export function getCachedEntry<T>(
  scope: string | null,
  key: string,
  opts?: { allowBrowser?: "session" | "local" | "none"; maxAgeMs?: number },
): {
  data: T;
  fresh: boolean;
  fingerprint: string;
  fetchedAt: number;
} | null {
  if (scope === null && !key.startsWith("public:")) {
    return null;
  }

  const scopedKey = buildScopedKey(scope, key);
  const maxAgeMs = opts?.maxAgeMs ?? DEFAULT_CACHE_FRESH_MS;
  const inMem = memoryDataCache.get(scopedKey) as CacheEntry<T> | undefined;
  const now = Date.now();

  if (inMem) {
    const fresh =
      inMem.epoch === mutationEpoch && now - inMem.fetchedAt < maxAgeMs;
    return {
      data: inMem.data,
      fresh,
      fingerprint: inMem.fingerprint,
      fetchedAt: inMem.fetchedAt,
    };
  }

  const browserTier = opts?.allowBrowser ?? "none";
  if (browserTier === "none" || !getConsent().browserCache) {
    return null;
  }

  try {
    const storage =
      browserTier === "local" ? window.localStorage : window.sessionStorage;
    const raw = storage.getItem(`${BROWSER_CACHE_PREFIX}${scopedKey}`);
    const persisted = safeJsonParse<CacheEntry<T>>(raw);
    if (!persisted || now - persisted.fetchedAt > PERSISTENT_CACHE_TTL_MS) {
      if (raw) {
        storage.removeItem(`${BROWSER_CACHE_PREFIX}${scopedKey}`);
      }
      return null;
    }

    // Rehydrate memory cache from browser storage; force a quiet epoch check on reload
    memoryDataCache.set(scopedKey, persisted);
    return {
      data: persisted.data,
      fresh: now - persisted.fetchedAt < Math.min(maxAgeMs, 30_000) && persisted.epoch === mutationEpoch,
      fingerprint: persisted.fingerprint,
      fetchedAt: persisted.fetchedAt,
    };
  } catch {
    return null;
  }
}

export function setCachedEntry<T>(
  scope: string | null,
  key: string,
  data: T,
  opts?: { persistBrowser?: "session" | "local" | "none" },
): string {
  const fingerprint = fingerprintData(data);
  if (scope === null && !key.startsWith("public:")) {
    return fingerprint;
  }

  const scopedKey = buildScopedKey(scope, key);
  const entry: CacheEntry<T> = {
    data,
    fetchedAt: Date.now(),
    epoch: mutationEpoch,
    fingerprint,
  };
  memoryDataCache.set(scopedKey, entry);

  const tier = opts?.persistBrowser ?? "none";
  if (tier !== "none" && getConsent().browserCache) {
    try {
      const storage =
        tier === "local" ? window.localStorage : window.sessionStorage;
      storage.setItem(
        `${BROWSER_CACHE_PREFIX}${scopedKey}`,
        JSON.stringify(entry),
      );
    } catch {
      // Ignore quota / privacy storage failures gracefully
    }
  }

  return fingerprint;
}

export function getTabState<T>(
  scope: string | null,
  key: string,
  fallback: T,
  opts?: { cookieKey?: keyof UiPreferences },
): T {
  const scopedKey = buildScopedKey(scope, `tab:${key}`);
  if (memoryTabState.has(scopedKey)) {
    return memoryTabState.get(scopedKey) as T;
  }
  if (opts?.cookieKey) {
    const cookieVal = getCookiePref(opts.cookieKey);
    if (cookieVal !== undefined) {
      return cookieVal as T;
    }
  }
  return fallback;
}

export function setTabState<T>(
  scope: string | null,
  key: string,
  value: T,
  opts?: { cookieKey?: keyof UiPreferences },
) {
  const scopedKey = buildScopedKey(scope, `tab:${key}`);
  memoryTabState.set(scopedKey, value);
  if (opts?.cookieKey) {
    setCookiePref(opts.cookieKey, value as UiPreferences[typeof opts.cookieKey]);
  }
}

export function clearTenantCache() {
  for (const key of Array.from(memoryDataCache.keys())) {
    if (!key.startsWith("public::")) {
      memoryDataCache.delete(key);
    }
  }
  for (const key of Array.from(memoryTabState.keys())) {
    if (!key.startsWith("public::")) {
      memoryTabState.delete(key);
    }
  }
  clearBrowserDataCache();
  bumpMutationEpoch();
}

export function getFetchPlan<T>(
  scope: string | null,
  key: string,
  force: boolean,
  opts?: { allowBrowser?: "session" | "local" | "none"; maxAgeMs?: number },
): {
  cached: { data: T; fresh: boolean; fingerprint: string; fetchedAt: number } | null;
  skipNetwork: boolean;
  silentBackground: boolean;
} {
  const cached = getCachedEntry<T>(scope, key, opts);
  if (!force && cached && cached.fresh) {
    return { cached, skipNetwork: true, silentBackground: false };
  }
  if (!force && cached && !cached.fresh) {
    return { cached, skipNetwork: false, silentBackground: true };
  }
  return { cached, skipNetwork: false, silentBackground: false };
}

export function getBrowserCacheCount(): number {
  let count = 0;
  for (const store of [
    () => window.sessionStorage,
    () => window.localStorage,
  ]) {
    try {
      const storage = store();
      for (let i = 0; i < storage.length; i++) {
        if (storage.key(i)?.startsWith(BROWSER_CACHE_PREFIX)) {
          count += 1;
        }
      }
    } catch {
      // Ignore
    }
  }
  return count;
}
