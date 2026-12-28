import { useEffect, useState } from "react";
import { Cookie, ShieldCheck, SlidersHorizontal, Trash2, X } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import {
  clearBrowserDataCache,
  getBrowserCacheCount,
  getConsent,
  saveConsent,
  subscribeConsent,
  type CookieConsentState,
} from "../services/workspaceCache";

interface CookieConsentBannerProps {
  forceOpen: boolean;
  onClose: () => void;
  onConsentSaved?: (consent: CookieConsentState) => void;
}

export function CookieConsentBanner({
  forceOpen,
  onClose,
  onConsentSaved,
}: CookieConsentBannerProps) {
  const [consent, setConsent] = useState<CookieConsentState>(() => getConsent());
  const [showCustomize, setShowCustomize] = useState<boolean>(false);
  const [allowPreferences, setAllowPreferences] = useState<boolean>(() =>
    consent.decided ? consent.preferences : true,
  );
  const [allowBrowserCache, setAllowBrowserCache] = useState<boolean>(() =>
    consent.decided ? consent.browserCache : true,
  );
  const [clearedNotice, setClearedNotice] = useState<string | null>(null);

  useEffect(() => {
    return subscribeConsent(() => {
      const next = getConsent();
      setConsent(next);
      setAllowPreferences(next.decided ? next.preferences : true);
      setAllowBrowserCache(next.decided ? next.browserCache : true);
    });
  }, []);

  const visible = forceOpen || !consent.decided;
  if (!visible) return null;

  function applyAndClose(next: { preferences: boolean; browserCache: boolean }) {
    const saved = saveConsent(next);
    setConsent(saved);
    setShowCustomize(false);
    setClearedNotice(null);
    onConsentSaved?.(saved);
    onClose();
  }

  function handleClearCacheNow() {
    const cleared = clearBrowserDataCache();
    setClearedNotice(
      cleared > 0
        ? `Cleared ${cleared} cached workspace item${cleared === 1 ? "" : "s"}.`
        : "No persistent workspace cache items stored.",
    );
  }

  const cachedCount = forceOpen || showCustomize ? getBrowserCacheCount() : 0;

  return (
    <aside
      aria-label="Cookie and browser cache preferences"
      className="fixed inset-x-4 bottom-4 z-40 mx-auto max-w-md rounded-xl border bg-card/95 p-4 text-card-foreground shadow-xl backdrop-blur-md sm:inset-x-auto sm:right-4 sm:w-[calc(100vw-2rem)]"
    >
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-center gap-2">
          <Cookie className="h-4 w-4 shrink-0 text-foreground" />
          <h2 className="text-sm font-semibold text-foreground">
            Cookies & Workspace Cache
          </h2>
        </div>
        {consent.decided ? (
          <Button
            type="button"
            variant="ghost"
            size="icon-xs"
            onClick={() => {
              setClearedNotice(null);
              onClose();
            }}
            aria-label="Close cookie preferences"
          >
            <X className="h-3.5 w-3.5" />
          </Button>
        ) : null}
      </div>

      <p className="mt-2 text-xs leading-relaxed text-muted-foreground">
        EnquiryOS uses an essential HTTP-only session cookie for sign-in security. Allow
        optional preference cookies and scoped browser caching to keep tabs instant and
        remember filters across reloads. Restricted audit logs and sensitive files stay
        in memory only.
      </p>

      {showCustomize ? (
        <div className="mt-3 space-y-2.5 rounded-lg border bg-muted/30 p-3 text-xs">
          <div className="flex items-center justify-between gap-2">
            <div>
              <p className="font-medium text-foreground">Essential Auth Session</p>
              <p className="text-[11px] text-muted-foreground">
                Sign-in cookie and in-tab memory state.
              </p>
            </div>
            <Badge variant="outline" className="gap-1 text-[10px]">
              <ShieldCheck className="h-3 w-3" />
              <span>Required</span>
            </Badge>
          </div>

          <label className="flex cursor-pointer items-start justify-between gap-3 border-t pt-2.5">
            <div>
              <p className="font-medium text-foreground">Preference Cookies</p>
              <p className="text-[11px] text-muted-foreground">
                Remember active tab, filter selections, and dark/light mode.
              </p>
            </div>
            <Checkbox
              checked={allowPreferences}
              onCheckedChange={(v) => setAllowPreferences(v === true)}
              aria-label="Allow preference cookies"
            />
          </label>

          <label className="flex cursor-pointer items-start justify-between gap-3 border-t pt-2.5">
            <div>
              <p className="font-medium text-foreground">Scoped Browser Cache</p>
              <p className="text-[11px] text-muted-foreground">
                Cache non-sensitive overview, pipeline, and catalog summaries ({cachedCount} stored).
              </p>
            </div>
            <Checkbox
              checked={allowBrowserCache}
              onCheckedChange={(v) => setAllowBrowserCache(v === true)}
              aria-label="Allow scoped browser cache"
            />
          </label>

          <div className="flex flex-wrap items-center justify-between gap-2 border-t pt-2">
            <Button
              type="button"
              variant="ghost"
              size="xs"
              onClick={handleClearCacheNow}
            >
              <Trash2 className="h-3 w-3" />
              <span>Clear Cached Data</span>
            </Button>
            {clearedNotice ? (
              <span className="text-[11px] text-muted-foreground">{clearedNotice}</span>
            ) : null}
          </div>
        </div>
      ) : null}

      <div className="mt-3.5 flex flex-wrap items-center justify-between gap-2">
        <Button
          type="button"
          variant="ghost"
          size="xs"
          onClick={() => setShowCustomize((prev) => !prev)}
        >
          <SlidersHorizontal className="h-3 w-3" />
          <span>{showCustomize ? "Hide Options" : "Customize"}</span>
        </Button>

        <div className="flex flex-wrap items-center gap-2">
          <Button
            type="button"
            variant="outline"
            size="xs"
            onClick={() => applyAndClose({ preferences: false, browserCache: false })}
          >
            Essential Only
          </Button>
          {showCustomize ? (
            <Button
              type="button"
              size="xs"
              onClick={() =>
                applyAndClose({
                  preferences: allowPreferences,
                  browserCache: allowBrowserCache,
                })
              }
            >
              Save Preferences
            </Button>
          ) : (
            <Button
              type="button"
              size="xs"
              onClick={() => applyAndClose({ preferences: true, browserCache: true })}
            >
              Accept All
            </Button>
          )}
        </div>
      </div>
    </aside>
  );
}
