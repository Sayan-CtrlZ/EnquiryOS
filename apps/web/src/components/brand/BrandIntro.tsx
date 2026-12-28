import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import { useReducedMotion } from "motion/react";
import { EnquiryOSIcon } from "./enquiryos-logo";
import { LumaSpin } from "@/components/ui/luma-spin";
import "./brand-intro.css";

const SCROLL_KEYS = new Set([
  " ",
  "ArrowUp",
  "ArrowDown",
  "ArrowLeft",
  "ArrowRight",
  "PageUp",
  "PageDown",
  "Home",
  "End",
  "Tab",
]);

const REVEAL_START_FALLBACK_MS = 2200;
const COMPLETE_FALLBACK_MS = 2800;

function shouldPlayBrandIntro() {
  return (
    window.location.pathname === "/" &&
    !window.location.hash &&
    !window.matchMedia("(prefers-reduced-motion: reduce)").matches
  );
}

interface BrandIntroProps {
  onRevealStart?: () => void;
  onDone?: () => void;
}

export function BrandIntroGate({ children }: { children: ReactNode }) {
  const [playIntro] = useState(shouldPlayBrandIntro);
  const [appReady, setAppReady] = useState(!playIntro);
  const [introDone, setIntroDone] = useState(!playIntro);

  const handleRevealStart = useCallback(() => {
    setAppReady(true);
  }, []);

  const handleIntroDone = useCallback(() => {
    setAppReady(true);
    setIntroDone(true);
  }, []);

  return (
    <>
      {appReady && <div inert={!introDone || undefined}>{children}</div>}
      {!introDone && (
        <BrandIntro onRevealStart={handleRevealStart} onDone={handleIntroDone} />
      )}
    </>
  );
}

export function BrandIntro({ onRevealStart, onDone }: BrandIntroProps) {
  const reduced = useReducedMotion();
  const revealStartedRef = useRef(false);
  const doneRef = useRef(false);

  const triggerRevealStart = useCallback(() => {
    if (revealStartedRef.current) return;
    revealStartedRef.current = true;
    onRevealStart?.();
  }, [onRevealStart]);

  const triggerDone = useCallback(() => {
    if (doneRef.current) return;
    doneRef.current = true;
    triggerRevealStart();
    if (!window.location.hash && window.scrollY !== 0) {
      window.scrollTo({ top: 0, behavior: "instant" });
    }
    onDone?.();
  }, [onDone, triggerRevealStart]);

  useEffect(() => {
    if (reduced) {
      triggerDone();
      return;
    }

    const root = document.documentElement;
    root.classList.add("brand-intro-lock");
    if (!window.location.hash && window.scrollY !== 0) {
      window.scrollTo({ top: 0, behavior: "instant" });
    }

    const controller = new AbortController();
    const blockEvent = (event: Event) => {
      event.preventDefault();
    };
    const blockKey = (event: KeyboardEvent) => {
      if (SCROLL_KEYS.has(event.key)) {
        event.preventDefault();
      }
    };

    window.addEventListener("wheel", blockEvent, { passive: false, signal: controller.signal });
    window.addEventListener("touchmove", blockEvent, { passive: false, signal: controller.signal });
    window.addEventListener("keydown", blockKey, { signal: controller.signal });

    // Safety fallbacks if CSS animations are skipped or interrupted.
    const revealTimer = window.setTimeout(triggerRevealStart, REVEAL_START_FALLBACK_MS);
    const doneTimer = window.setTimeout(triggerDone, COMPLETE_FALLBACK_MS);

    return () => {
      controller.abort();
      window.clearTimeout(revealTimer);
      window.clearTimeout(doneTimer);
      root.classList.remove("brand-intro-lock");
    };
  }, [reduced, triggerDone, triggerRevealStart]);

  if (reduced) return null;

  return (
    <div
      aria-hidden="true"
      className="brand-intro fixed inset-0 z-[9999] grid place-items-center bg-black text-white motion-reduce:hidden"
      onAnimationStart={(event) => {
        if (event.target === event.currentTarget && event.animationName === "intro-reveal") {
          triggerRevealStart();
        }
      }}
      onAnimationEnd={(event) => {
        if (event.target === event.currentTarget && event.animationName === "intro-reveal") {
          triggerDone();
        }
      }}
    >
      <div className="relative grid place-items-center">
        <div className="brand-intro-orbit">
          <LumaSpin />
        </div>
        <EnquiryOSIcon className="brand-intro-mark absolute" size={80} strokeWidth={1.45} />
        <span className="brand-intro-name absolute top-full mt-6 text-2xl font-semibold tracking-tight">
          QuoteKnit
        </span>
      </div>
    </div>
  );
}
