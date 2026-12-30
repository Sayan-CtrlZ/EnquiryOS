import { useCallback, useEffect, useId, useRef, useState } from "react";
import {
  AnimatePresence,
  motion,
  useInView,
  useMotionValueEvent,
  useReducedMotion,
  useScroll,
  useSpring,
  useTransform,
  type Variants,
} from "motion/react";
import {
  ArrowRight,
  ChevronRight,
  LockKeyhole,
  RotateCcw,
} from "lucide-react";
import {
  GmailColorIcon,
  WebChatColorIcon,
  WhatsAppColorIcon,
} from "@/components/ui/brand-icons";
import { ProgressiveFluxLoader } from "@/components/ui/progressive-flux-loader";

type ActionPhase = "idle" | "pressing" | "dots" | "opened";

interface PreviewExample {
  id: string;
  title: string;
  buyer: string;
  accent: string;
  Icon: React.ComponentType<{ className?: string }>;
  message: string;
  finding: string;
  action: string;
  result: string;
  source?: string;
  status: string;
  /** 3x3 binary dot-matrix icon pattern shown when the action pill morphs. */
  dotPattern: number[];
}

const EXAMPLES: PreviewExample[] = [
  {
    id: "missing-sizes",
    title: "Missing sizes",
    buyer: "Al-Noor Apparel",
    accent: "#25D366",
    Icon: WhatsAppColorIcon,
    message: "Can we get 500 black cotton T-shirts, 220 GSM, delivered to Dubai?",
    finding: "The total is clear, but the size breakdown is missing.",
    action: "Preview clarification",
    result:
      "Could you confirm how many shirts you need in each size? We will check availability for each one.",
    status: "Awaiting size details",
    dotPattern: [1, 1, 1, 0, 0, 1, 0, 1, 0],
  },
  {
    id: "order-revision",
    title: "Order revision",
    buyer: "Horizon Retail",
    accent: "#EA4335",
    Icon: GmailColorIcon,
    message:
      "One change to our order. Please switch the split to 150 medium and 350 large.",
    finding:
      "The quantities changed after approval. The previous quote is on hold.",
    action: "Review changes",
    result:
      "Medium changes from 200 to 150. Large changes from 300 to 350. Check stock again before submitting the revised quote.",
    status: "New approval required",
    dotPattern: [0, 1, 1, 1, 0, 1, 1, 1, 0],
  },
  {
    id: "delivery-question",
    title: "Delivery question",
    buyer: "Purchasing Desk",
    accent: "#38BDF8",
    Icon: WebChatColorIcon,
    message: "Can you guarantee delivery to Dubai within five business days?",
    finding:
      "The shipping policy covers dispatch. It does not guarantee an arrival date.",
    action: "View policy excerpt",
    result:
      "Standard air dispatch for GCC orders leaves within 5 business days after approval.",
    source: "Shipping_Policy_v1.pdf · Page 2",
    status: "Delivery date unconfirmed",
    dotPattern: [1, 1, 0, 1, 1, 1, 1, 0, 1],
  },
];

// Exact 104x220 viewBox coordinates matching the 3 left selector buttons into the right panel.
const CONNECTOR_PATHS = [
  "M 0 32 C 52 32, 52 110, 104 110",
  "M 0 110 C 46 110, 58 110, 104 110",
  "M 0 188 C 52 188, 52 110, 104 110",
] as const;

const PORT_Y = [32, 110, 188] as const;

const SMOOTH_EASE: [number, number, number, number] = [0.22, 1, 0.36, 1];
const SCENE_DURATION_MS = 3400;
const clamp = (v: number, lo = 0, hi = 1) => Math.min(hi, Math.max(lo, v));
const smoothstep = (t: number) => {
  const c = clamp(t);
  return c * c * (3 - 2 * c);
};

const STAGE_CONTAINER_VARIANTS: Variants = {
  hidden: { opacity: 0 },
  visible: {
    opacity: 1,
    transition: {
      staggerChildren: 0.085,
      delayChildren: 0.04,
    },
  },
  exit: {
    opacity: 0,
    x: -14,
    filter: "blur(6px)",
    transition: { duration: 0.2, ease: SMOOTH_EASE },
  },
};

const STAGE_ITEM_VARIANTS: Variants = {
  hidden: {
    opacity: 0,
    x: 18,
    y: 12,
    filter: "blur(8px)",
    clipPath: "inset(0% 0% 35% 0%)",
  },
  visible: {
    opacity: 1,
    x: 0,
    y: 0,
    filter: "blur(0px)",
    clipPath: "inset(0% 0% 0% 0%)",
    transition: {
      type: "spring",
      stiffness: 310,
      damping: 26,
      mass: 0.85,
    },
  },
};

/**
 * Curved tailless pointer inspired by modern macOS / design-tool cursors.
 * Drawn with a rounded silhouette and no rear stem.
 */
function CurvedMacCursor({
  x,
  y,
  clicking,
  visible,
  rippleKey,
}: {
  x: number;
  y: number;
  clicking: boolean;
  visible: boolean;
  rippleKey: number;
}) {
  return (
    <motion.div
      aria-hidden="true"
      data-testid="tour-cursor"
      initial={false}
      animate={{
        x,
        y,
        opacity: visible ? 1 : 0,
        scale: clicking ? 0.84 : 1,
      }}
      transition={{
        x: { duration: 0.46, ease: SMOOTH_EASE },
        y: { duration: 0.46, ease: SMOOTH_EASE },
        scale: { duration: 0.12, ease: SMOOTH_EASE },
        opacity: { duration: 0.25 },
      }}
      className="pointer-events-none absolute -top-1 -left-1 z-40 hidden will-change-transform lg:block"
    >
      {/* Click ripple expanding from cursor tip */}
      {rippleKey > 0 ? (
        <motion.span
          key={rippleKey}
          initial={{ scale: 0.15, opacity: 0.55 }}
          animate={{ scale: 2.2, opacity: 0 }}
          transition={{ duration: 0.48, ease: "easeOut" }}
          className="pointer-events-none absolute -top-2.5 -left-2.5 size-7 rounded-full border border-white/80 bg-white/15"
        />
      ) : null}

      <svg
        width="24"
        height="24"
        viewBox="0 0 24 24"
        fill="none"
        className="drop-shadow-[0_6px_16px_rgba(0,0,0,0.85)]"
      >
        <path
          d="M4.2 3.8C3.95 2.55 5.15 1.72 6.22 2.32L19.8 9.85C20.92 10.48 20.68 12.16 19.44 12.46L13.5 13.86C12.92 14.0 12.46 14.44 12.26 15.0L9.92 20.52C9.42 21.7 7.72 21.56 7.38 20.32L4.2 3.8Z"
          fill="#FFFFFF"
          stroke="#09090B"
          strokeWidth="1.35"
          strokeLinejoin="round"
        />
      </svg>
    </motion.div>
  );
}

/**
 * Replit Canvas-inspired original action control:
 *   idle     -> full white pill button with arrow
 *   pressing -> crisp tactile press + ripple
 *   dots     -> compresses into a rounded square of 9 animated dots (3x3 icon pattern)
 *   opened   -> dot pattern glides left while the status label opens beside it
 */
function MorphActionControl({
  example,
  phase,
  reduced,
  actionRef,
  onTrigger,
  onReset,
}: {
  example: PreviewExample;
  phase: ActionPhase;
  reduced: boolean;
  actionRef: React.RefObject<HTMLDivElement | null>;
  onTrigger: () => void;
  onReset: () => void;
}) {
  const isMorphed = phase === "dots" || phase === "opened";
  const isOpened = phase === "opened";

  return (
    <div ref={actionRef} className="inline-flex">
      {phase === "idle" || phase === "pressing" ? (
        <motion.button
          key={`btn-${example.id}`}
          type="button"
          layoutId={reduced ? undefined : "morph-action-shell"}
          onClick={onTrigger}
          animate={
            phase === "pressing" && !reduced ? { scale: 0.92 } : { scale: 1 }
          }
          transition={{ duration: 0.16, ease: SMOOTH_EASE }}
          className="group relative inline-flex h-11 items-center gap-3 overflow-hidden rounded-full bg-white px-5 text-sm font-semibold text-black shadow-[0_12px_32px_-12px_rgba(255,255,255,0.35)] transition-colors hover:bg-zinc-200 focus-visible:ring-2 focus-visible:ring-white focus-visible:outline-none"
        >
          {phase === "pressing" && !reduced ? (
            <motion.span
              aria-hidden="true"
              initial={{ scale: 0.2, opacity: 0.45 }}
              animate={{ scale: 2.8, opacity: 0 }}
              transition={{ duration: 0.38, ease: "easeOut" }}
              className="pointer-events-none absolute top-1/2 left-1/2 size-12 -translate-x-1/2 -translate-y-1/2 rounded-full bg-black/25"
            />
          ) : null}
          <span className="relative z-10">{example.action}</span>
          <ArrowRight
            size={16}
            className="relative z-10 motion-safe:transition-transform motion-safe:group-hover:translate-x-1"
          />
        </motion.button>
      ) : (
        <motion.div
          key={`morph-${example.id}`}
          layoutId={reduced ? undefined : "morph-action-shell"}
          transition={{ duration: 0.48, ease: SMOOTH_EASE }}
          className="inline-flex h-11 items-center rounded-full border border-white/15 bg-white/[0.06] p-1.5 backdrop-blur-md"
        >
          <motion.span
            layout
            transition={{ duration: 0.48, ease: SMOOTH_EASE }}
            className="grid size-8 shrink-0 grid-cols-3 grid-rows-3 place-items-center rounded-full bg-white p-[7px] shadow-[0_0_24px_rgba(255,255,255,0.22)]"
            aria-hidden="true"
          >
            {example.dotPattern.map((active, i) => (
              <motion.span
                key={`${example.id}-dot-${i}`}
                initial={reduced ? false : { scale: 0.2, opacity: 0.3 }}
                animate={{
                  scale: active ? 1 : 0.48,
                  opacity: active ? 1 : 0.22,
                  backgroundColor:
                    isMorphed && active && (i === 1 || i === 4)
                      ? example.accent
                      : "#09090b",
                }}
                transition={{
                  duration: 0.34,
                  delay: reduced ? 0 : i * 0.025,
                  ease: SMOOTH_EASE,
                }}
                className="size-[4px] rounded-full"
              />
            ))}
          </motion.span>

          <AnimatePresence initial={false}>
            {isOpened ? (
              <motion.div
                key="status-open"
                initial={
                  reduced
                    ? false
                    : { width: 0, opacity: 0, filter: "blur(4px)" }
                }
                animate={{ width: "auto", opacity: 1, filter: "blur(0px)" }}
                exit={{ width: 0, opacity: 0 }}
                transition={{ duration: 0.46, ease: SMOOTH_EASE }}
                className="flex items-center gap-3 overflow-hidden whitespace-nowrap"
              >
                <span className="pl-3 text-sm font-medium text-white">
                  {example.status}
                </span>
                <button
                  type="button"
                  onClick={onReset}
                  aria-label="Reset preview"
                  className="mr-1 inline-flex size-7 shrink-0 items-center justify-center rounded-full bg-white/[0.08] text-zinc-300 transition hover:bg-white/20 hover:text-white"
                >
                  <RotateCcw size={13} />
                </button>
              </motion.div>
            ) : null}
          </AnimatePresence>
        </motion.div>
      )}
    </div>
  );
}

/**
 * Always-playing interactive preview showcasing QuoteKnit's 3 edge cases:
 * a curved tailless Mac-style cursor glides across and clicks each left card,
 * pulses the interconnecting SVG curve, then clicks the action pill to morph
 * it into a 3x3 dot-pattern icon and open the response drawer.
 */
export function EnquiryPreview() {
  const uid = useId().replace(/[^a-zA-Z0-9]/g, "");
  const beamFilterId = `wire-glow-${uid}`;
  const cardBeamClass = `ep-beam-${uid}`;

  const sectionRef = useRef<HTMLElement | null>(null);
  const stageBoundsRef = useRef<HTMLDivElement | null>(null);
  const cardRefs = useRef<Array<HTMLButtonElement | null>>([]);
  const actionRef = useRef<HTMLDivElement | null>(null);
  const actionRowRef = useRef<HTMLDivElement | null>(null);

  const inView = useInView(sectionRef, { amount: 0.12 });
  const prefersReducedMotion = Boolean(useReducedMotion());

  const [isDesktop, setIsDesktop] = useState<boolean>(() =>
    typeof window !== "undefined"
      ? window.matchMedia("(min-width: 1024px)").matches
      : true,
  );
  const [scrollReady, setScrollReady] = useState<boolean>(prefersReducedMotion);

  useEffect(() => {
    if (typeof window === "undefined") return;
    const mq = window.matchMedia("(min-width: 1024px)");
    const sync = () => setIsDesktop(mq.matches);
    sync();
    mq.addEventListener("change", sync);
    return () => mq.removeEventListener("change", sync);
  }, []);

  // Pinned scroll track on desktop: master card -> title -> scenario cards -> right stage -> hold
  const { scrollYProgress } = useScroll({
    target: sectionRef,
    offset: ["start 64px", "end end"],
  });

  const smoothScroll = useSpring(scrollYProgress, {
    stiffness: 56,
    damping: 22,
    mass: 0.62,
    restDelta: 0.0005,
  });

  useMotionValueEvent(smoothScroll, "change", (latest) => {
    if (prefersReducedMotion) return;
    const ready = latest >= 0.64;
    setScrollReady((prev) => (prev === ready ? prev : ready));
  });

  // Start the live cursor/progress tour once all elements have revealed on desktop (or immediately in view on mobile)
  const tourActive = inView && !prefersReducedMotion && (!isDesktop || scrollReady);

  // Sequential reveal MotionValues for desktop pinned stage
  const frameOpacity = useTransform(smoothScroll, (p) => 0.35 + smoothstep(p / 0.16) * 0.65);
  const frameScale = useTransform(smoothScroll, (p) => 0.96 + smoothstep(p / 0.16) * 0.04);
  const frameY = useTransform(smoothScroll, (p) => (1 - smoothstep(p / 0.16)) * 24);

  const headingOpacity = useTransform(smoothScroll, (p) => smoothstep((p - 0.12) / 0.16));
  const headingY = useTransform(smoothScroll, (p) => (1 - smoothstep((p - 0.12) / 0.16)) * 20);
  const headingFilter = useTransform(smoothScroll, (p) => {
    const px = (1 - smoothstep((p - 0.12) / 0.16)) * 6;
    return px < 0.08 ? "none" : `blur(${px.toFixed(2)}px)`;
  });

  const row0Opacity = useTransform(smoothScroll, (p) => smoothstep((p - 0.25) / 0.14));
  const row0X = useTransform(smoothScroll, (p) => (1 - smoothstep((p - 0.25) / 0.14)) * -24);
  const row0Filter = useTransform(smoothScroll, (p) => {
    const px = (1 - smoothstep((p - 0.25) / 0.14)) * 5;
    return px < 0.08 ? "none" : `blur(${px.toFixed(2)}px)`;
  });

  const row1Opacity = useTransform(smoothScroll, (p) => smoothstep((p - 0.35) / 0.14));
  const row1X = useTransform(smoothScroll, (p) => (1 - smoothstep((p - 0.35) / 0.14)) * -24);
  const row1Filter = useTransform(smoothScroll, (p) => {
    const px = (1 - smoothstep((p - 0.35) / 0.14)) * 5;
    return px < 0.08 ? "none" : `blur(${px.toFixed(2)}px)`;
  });

  const row2Opacity = useTransform(smoothScroll, (p) => smoothstep((p - 0.45) / 0.14));
  const row2X = useTransform(smoothScroll, (p) => (1 - smoothstep((p - 0.45) / 0.14)) * -24);
  const row2Filter = useTransform(smoothScroll, (p) => {
    const px = (1 - smoothstep((p - 0.45) / 0.14)) * 5;
    return px < 0.08 ? "none" : `blur(${px.toFixed(2)}px)`;
  });

  const rowMotion = [
    { opacity: row0Opacity, x: row0X, filter: row0Filter },
    { opacity: row1Opacity, x: row1X, filter: row1Filter },
    { opacity: row2Opacity, x: row2X, filter: row2Filter },
  ];

  const rightOpacity = useTransform(smoothScroll, (p) => smoothstep((p - 0.54) / 0.16));
  const rightX = useTransform(smoothScroll, (p) => (1 - smoothstep((p - 0.54) / 0.16)) * 28);
  const rightScale = useTransform(smoothScroll, (p) => 0.95 + smoothstep((p - 0.54) / 0.16) * 0.05);
  const rightFilter = useTransform(smoothScroll, (p) => {
    const px = (1 - smoothstep((p - 0.54) / 0.16)) * 7;
    return px < 0.08 ? "none" : `blur(${px.toFixed(2)}px)`;
  });

  const [selected, setSelected] = useState(0);
  const [phase, setPhase] = useState<ActionPhase>(
    prefersReducedMotion ? "opened" : "idle",
  );
  const [pulseKey, setPulseKey] = useState(0);
  const [beatKey, setBeatKey] = useState(0);
  const [leftPressIndex, setLeftPressIndex] = useState<number | null>(null);
  const [cursorState, setCursorState] = useState({
    x: 160,
    y: 260,
    clicking: false,
    visible: false,
    rippleKey: 0,
  });

  const timersRef = useRef<number[]>([]);
  const cycleRef = useRef<number | null>(null);
  const currentIndexRef = useRef(0);

  const clearSequence = useCallback(() => {
    for (const id of timersRef.current) {
      window.clearTimeout(id);
    }
    timersRef.current = [];
  }, []);

  const schedule = useCallback((fn: () => void, ms: number) => {
    const id = window.setTimeout(fn, ms);
    timersRef.current.push(id);
  }, []);

  const measureCenter = useCallback(
    (el: HTMLElement | null, xRatio = 0.5, yRatio = 0.55) => {
      const container = stageBoundsRef.current;
      if (!el || !container) return null;
      const cRect = container.getBoundingClientRect();
      const eRect = el.getBoundingClientRect();
      return {
        x: eRect.left - cRect.left + eRect.width * xRatio,
        y: eRect.top - cRect.top + eRect.height * yRatio,
      };
    },
    [],
  );

  // Full choreographed beat: cursor glides to left card -> clicks -> glides to button -> clicks -> morphs
  const playBeat = useCallback(
    (index: number) => {
      clearSequence();
      currentIndexRef.current = index;
      setBeatKey((k) => k + 1);

      if (prefersReducedMotion) {
        setSelected(index);
        setPhase("opened");
        return;
      }

      // Step 1: Glide cursor toward the target left scenario card
      const cardPt = measureCenter(cardRefs.current[index], 0.44, 0.56);
      if (cardPt) {
        setCursorState((prev) => ({
          ...prev,
          x: cardPt.x,
          y: cardPt.y,
          visible: true,
          clicking: false,
        }));
      }

      // Step 2: Click the left card
      schedule(() => {
        setCursorState((prev) => ({
          ...prev,
          clicking: true,
          rippleKey: prev.rippleKey + 1,
        }));
        setLeftPressIndex(index);
        setSelected(index);
        setPhase("idle");
        setPulseKey((k) => k + 1);
      }, 460);

      schedule(() => {
        setCursorState((prev) => ({ ...prev, clicking: false }));
        setLeftPressIndex(null);
      }, 640);

      // Step 3: Glide cursor straight onto the white action pill
      schedule(() => {
        const btnPt = measureCenter(actionRef.current, 0.52, 0.54);
        if (btnPt) {
          setCursorState((prev) => ({
            ...prev,
            x: btnPt.x,
            y: btnPt.y,
            visible: true,
            clicking: false,
          }));
        }
      }, 800);

      // Step 4: Click the white button -> press -> 3x3 dot pattern -> open status label & drawer
      schedule(() => {
        setCursorState((prev) => ({
          ...prev,
          clicking: true,
          rippleKey: prev.rippleKey + 1,
        }));
        setPhase("pressing");
      }, 1280);

      schedule(() => {
        setCursorState((prev) => ({ ...prev, clicking: false }));
        setPhase("dots");
      }, 1460);

      schedule(() => {
        setPhase("opened");
        // Park cursor cleanly in the open space to the right of the action row
        const parkPt = measureCenter(actionRowRef.current, 0.9, 0.5);
        if (parkPt) {
          setCursorState((prev) => ({
            ...prev,
            x: parkPt.x,
            y: parkPt.y,
          }));
        }
      }, 1860);
    },
    [clearSequence, measureCenter, prefersReducedMotion, schedule],
  );

  // Always play continuously while visible (never permanently paused)
  const startLoopFrom = useCallback(
    (index: number) => {
      if (cycleRef.current !== null) {
        window.clearInterval(cycleRef.current);
        cycleRef.current = null;
      }
      playBeat(index);
      if (prefersReducedMotion) return;
      cycleRef.current = window.setInterval(() => {
        const next = (currentIndexRef.current + 1) % EXAMPLES.length;
        playBeat(next);
      }, SCENE_DURATION_MS);
    },
    [playBeat, prefersReducedMotion],
  );

  useEffect(() => {
    if (!tourActive) {
      if (cycleRef.current !== null) {
        window.clearInterval(cycleRef.current);
        cycleRef.current = null;
      }
      clearSequence();
      setCursorState((prev) => ({ ...prev, visible: false }));
      return;
    }

    startLoopFrom(currentIndexRef.current);
    return () => {
      if (cycleRef.current !== null) {
        window.clearInterval(cycleRef.current);
        cycleRef.current = null;
      }
      clearSequence();
    };
  }, [tourActive, startLoopFrom, clearSequence]);

  const example = EXAMPLES[selected];
  const isResultVisible = phase === "opened";

  const borderBeamCss = `
    @property --ep-angle-${uid} {
      syntax: "<angle>";
      initial-value: 0deg;
      inherits: false;
    }

    .${cardBeamClass} {
      border: 1px solid transparent;
      background:
        linear-gradient(#010102, #010102) padding-box,
        conic-gradient(
          from var(--ep-angle-${uid}),
          rgba(255, 255, 255, 0.2) 0%,
          rgba(255, 255, 255, 0.2) 38%,
          var(--ep-accent, #ffffff) 48%,
          #ffffff 50%,
          rgba(255, 255, 255, 0.44) 56%,
          rgba(255, 255, 255, 0.2) 66%,
          rgba(255, 255, 255, 0.2) 100%
        ) border-box;
      -webkit-mask:
        linear-gradient(#fff 0 0) content-box,
        linear-gradient(#fff 0 0);
      -webkit-mask-composite: xor;
      mask-composite: exclude;
      animation: ep-spin-${uid} 5.4s linear infinite;
    }

    @keyframes ep-spin-${uid} {
      to {
        --ep-angle-${uid}: 360deg;
      }
    }

    @media (prefers-reduced-motion: reduce) {
      .${cardBeamClass} {
        animation: none !important;
      }
    }
  `;

  function handleUserSelect(index: number) {
    startLoopFrom(index);
  }

  function handleUserAction() {
    clearSequence();
    if (prefersReducedMotion) {
      setPhase("opened");
      return;
    }
    setPhase("pressing");
    schedule(() => setPhase("dots"), 200);
    schedule(() => setPhase("opened"), 700);
  }

  function handleUserReset() {
    clearSequence();
    setPhase("idle");
  }

  return (
    <section
      ref={sectionRef}
      aria-labelledby="preview-heading"
      className="relative bg-black lg:h-[260vh]"
    >
      <style>{borderBeamCss}</style>

      <div className="mx-auto flex max-w-7xl items-center px-4 py-14 sm:px-8 sm:py-16 lg:sticky lg:top-16 lg:min-h-[calc(100svh-4rem)] lg:py-8">
        <motion.div
          style={
            !prefersReducedMotion && isDesktop
              ? { opacity: frameOpacity, scale: frameScale, y: frameY }
              : undefined
          }
          className="relative w-full overflow-hidden rounded-[2rem] border border-white/[0.15] bg-[linear-gradient(180deg,rgba(8,8,10,0.98)_0%,rgba(4,4,6,0.99)_55%,rgba(2,2,3,1)_100%)] px-4 py-7 shadow-[inset_0_1px_0_rgba(255,255,255,0.1),0_32px_90px_-30px_rgba(0,0,0,0.98)] will-change-transform sm:px-10 sm:py-12 lg:px-14 lg:py-14"
        >
          {/* Restrained top ambience so the stage stays deep pitch obsidian */}
          <div
            aria-hidden="true"
            className="pointer-events-none absolute inset-x-16 -top-24 h-48 rounded-full bg-white/[0.025] blur-3xl"
          />

          <div
            ref={stageBoundsRef}
            className="relative z-10 grid w-full grid-cols-1 items-center gap-10 lg:grid-cols-[minmax(0,340px)_104px_minmax(0,1fr)] lg:gap-0"
          >
        {/* Tailless curved Mac-style cursor clicking through the 3 scenarios */}
        {!prefersReducedMotion ? (
          <CurvedMacCursor
            x={cursorState.x}
            y={cursorState.y}
            clicking={cursorState.clicking}
            visible={cursorState.visible}
            rippleKey={cursorState.rippleKey}
          />
        ) : null}

        {/* Left: Heading + Scenario Cards */}
        <div>
          <motion.div
            style={
              !prefersReducedMotion && isDesktop
                ? {
                    opacity: headingOpacity,
                    y: headingY,
                    filter: headingFilter,
                  }
                : undefined
            }
            className="will-change-transform"
          >
            <h2
              id="preview-heading"
              className="text-3xl font-semibold tracking-tight text-white sm:text-4xl"
            >
              When the details change
            </h2>
            <p className="mt-4 max-w-md text-sm leading-7 text-zinc-400 sm:text-base">
              A buyer can change an order in a single message. Watch each check
              trigger before anything leaves your inbox.
            </p>
          </motion.div>

          <div
            role="group"
            aria-label="Sample enquiries"
            className="relative mt-7 flex flex-col gap-2.5"
          >
            {EXAMPLES.map(({ id, title, accent, Icon }, index) => {
              const active = selected === index;
              const pressing = leftPressIndex === index;
              return (
                <motion.div
                  key={id}
                  style={
                    !prefersReducedMotion && isDesktop
                      ? rowMotion[index]
                      : undefined
                  }
                  className="will-change-transform"
                >
                <motion.button
                  ref={(node) => {
                    cardRefs.current[index] = node;
                  }}
                  type="button"
                  aria-pressed={active}
                  onClick={() => handleUserSelect(index)}
                  animate={
                    pressing && !prefersReducedMotion
                      ? { scale: 0.96, x: isDesktop ? 4 : 0 }
                      : { scale: 1, x: active && isDesktop && !prefersReducedMotion ? 4 : 0 }
                  }
                  whileHover={prefersReducedMotion || !isDesktop ? undefined : { x: 4 }}
                  transition={{ type: "spring", stiffness: 360, damping: 28 }}
                  className="relative flex w-full items-center gap-4 overflow-hidden rounded-2xl px-4 py-4 text-left text-sm font-medium text-zinc-400 transition-colors hover:text-white aria-pressed:text-white"
                >
                  {active ? (
                    <motion.span
                      layoutId={
                        prefersReducedMotion ? undefined : "enquiry-selection"
                      }
                      transition={{
                        type: "spring",
                        stiffness: 340,
                        damping: 32,
                      }}
                      className="absolute inset-0 rounded-2xl border border-white/[0.18] bg-white/[0.08] shadow-[inset_0_1px_1px_#ffffff22]"
                    />
                  ) : null}

                  {pressing && !prefersReducedMotion ? (
                    <motion.span
                      aria-hidden="true"
                      initial={{ scale: 0.15, opacity: 0.45 }}
                      animate={{ scale: 3.4, opacity: 0 }}
                      transition={{ duration: 0.48, ease: "easeOut" }}
                      style={{ backgroundColor: accent }}
                      className="pointer-events-none absolute top-1/2 left-8 size-10 -translate-x-1/2 -translate-y-1/2 rounded-full"
                    />
                  ) : null}

                  <Icon className="relative z-10 size-5 shrink-0" />
                  <span className="relative z-10">{title}</span>
                  <ChevronRight
                    className={`relative z-10 ml-auto size-4 transition-transform ${
                      active ? "translate-x-0.5 text-white" : ""
                    }`}
                    aria-hidden="true"
                  />
                </motion.button>
                </motion.div>
              );
            })}

            {/* Interconnecting SVG wires anchored directly to the 3 scenario cards */}
            <motion.div
              style={
                !prefersReducedMotion && isDesktop
                  ? { opacity: rightOpacity, filter: rightFilter }
                  : undefined
              }
              className="pointer-events-none absolute top-0 left-full hidden h-[176px] w-[104px] lg:block"
            >
              <svg
                aria-hidden="true"
                viewBox="0 0 104 220"
                fill="none"
                className="h-full w-full overflow-visible"
              >
                <defs>
                  <filter
                    id={beamFilterId}
                    x="-25%"
                    y="-25%"
                    width="150%"
                    height="150%"
                  >
                    <feGaussianBlur stdDeviation="3.2" result="blur" />
                    <feMerge>
                      <feMergeNode in="blur" />
                      <feMergeNode in="SourceGraphic" />
                    </feMerge>
                  </filter>
                </defs>

                {/* Base conduits: high-contrast opaque silver wires */}
                {CONNECTOR_PATHS.map((d, idx) => {
                  const active = selected === idx;
                  return (
                    <path
                      key={d}
                      d={d}
                      stroke={
                        active
                          ? "rgba(255,255,255,0.92)"
                          : "rgba(255,255,255,0.4)"
                      }
                      strokeWidth={active ? 2.2 : 1.75}
                      strokeLinecap="round"
                      style={
                        active ? { filter: `url(#${beamFilterId})` } : undefined
                      }
                      className="transition-all duration-300"
                    />
                  );
                })}

                {/* Traveling dual-layer accent glow + white filament beam */}
                {!prefersReducedMotion ? (
                  <>
                    <motion.path
                      key={`beam-glow-${selected}-${pulseKey}`}
                      d={CONNECTOR_PATHS[selected]}
                      stroke={example.accent}
                      strokeWidth="5.2"
                      strokeLinecap="round"
                      filter={`url(#${beamFilterId})`}
                      initial={{ pathLength: 0.28, pathOffset: 0, opacity: 0 }}
                      animate={{
                        pathOffset: [0, 0.92],
                        opacity: [0, 0.85, 0.85, 0],
                      }}
                      transition={{ duration: 0.68, ease: SMOOTH_EASE }}
                    />
                    <motion.path
                      key={`beam-core-${selected}-${pulseKey}`}
                      d={CONNECTOR_PATHS[selected]}
                      stroke="#FFFFFF"
                      strokeWidth="2.6"
                      strokeLinecap="round"
                      initial={{ pathLength: 0.18, pathOffset: 0, opacity: 0 }}
                      animate={{
                        pathOffset: [0, 0.96],
                        opacity: [0, 1, 1, 0],
                      }}
                      transition={{ duration: 0.62, ease: SMOOTH_EASE }}
                    />
                  </>
                ) : null}

                {/* Left scenario port dots */}
                {PORT_Y.map((cy, idx) => {
                  const active = selected === idx;
                  return (
                    <g key={cy}>
                      {active && !prefersReducedMotion ? (
                        <motion.circle
                          key={`port-ring-${idx}-${pulseKey}`}
                          cx="0"
                          cy={cy}
                          r="4"
                          stroke={example.accent}
                          strokeWidth="2"
                          fill="none"
                          initial={{ scale: 0.8, opacity: 0.95 }}
                          animate={{ scale: 2.6, opacity: 0 }}
                          transition={{ duration: 0.65, ease: "easeOut" }}
                          style={{ transformOrigin: `0px ${cy}px` }}
                        />
                      ) : null}
                      <circle
                        cx="0"
                        cy={cy}
                        r={active ? 4.4 : 3.2}
                        fill={active ? "#FFFFFF" : "#18181B"}
                        stroke={
                          active
                            ? example.accent
                            : "rgba(255,255,255,0.68)"
                        }
                        strokeWidth="1.6"
                        className="transition-all duration-300"
                      />
                    </g>
                  );
                })}

                {/* Right junction node dot + arrival shockwave ring */}
                {!prefersReducedMotion ? (
                  <motion.circle
                    key={`hub-ring-${selected}-${pulseKey}`}
                    cx="104"
                    cy="110"
                    r="5"
                    stroke={example.accent}
                    strokeWidth="2.2"
                    fill="none"
                    initial={{ scale: 0.6, opacity: 0 }}
                    animate={{
                      scale: [0.6, 2.8],
                      opacity: [0, 0.9, 0],
                    }}
                    transition={{
                      duration: 0.62,
                      delay: 0.42,
                      ease: "easeOut",
                    }}
                    style={{ transformOrigin: "104px 110px" }}
                  />
                ) : null}
                <circle
                  cx="104"
                  cy="110"
                  r="4.8"
                  fill="#FFFFFF"
                  stroke={example.accent}
                  strokeWidth="1.8"
                  style={{ filter: `url(#${beamFilterId})` }}
                />
              </svg>
            </motion.div>
          </div>

          {/* Monochrome glowing flux progress bar synced to the active tour beat */}
          <motion.div
            style={
              !prefersReducedMotion && isDesktop
                ? { opacity: rightOpacity, filter: rightFilter }
                : undefined
            }
            className="mt-6"
          >
            {!tourActive ? (
              <ProgressiveFluxLoader
                value={prefersReducedMotion ? 100 : 0}
                showLabel={false}
                ariaLabel="Tour progress"
                gradient="linear-gradient(90deg, #52525b 0%, #d4d4d8 42%, #ffffff 70%, #e4e4e7 100%)"
                barShadow="0 0 18px rgba(255, 255, 255, 0.3), 0 0 32px rgba(255, 255, 255, 0.14), inset 0 1px 0 rgba(255, 255, 255, 0.65), inset 0 -2px 3px rgba(0, 0, 0, 0.55)"
                className="mx-0 max-w-none items-start"
                barClassName="h-2.5 bg-white/[0.08] shadow-[inset_0_2px_4px_rgba(0,0,0,0.85),inset_0_-1px_0_rgba(255,255,255,0.06)]"
              />
            ) : (
              <ProgressiveFluxLoader
                key={`tour-flux-${beatKey}`}
                duration={SCENE_DURATION_MS / 1000}
                loop={false}
                showLabel={false}
                ariaLabel="Tour progress"
                gradient="linear-gradient(90deg, #52525b 0%, #d4d4d8 42%, #ffffff 70%, #e4e4e7 100%)"
                barShadow="0 0 18px rgba(255, 255, 255, 0.3), 0 0 32px rgba(255, 255, 255, 0.14), inset 0 1px 0 rgba(255, 255, 255, 0.65), inset 0 -2px 3px rgba(0, 0, 0, 0.55)"
                className="mx-0 max-w-none items-start"
                barClassName="h-2.5 bg-white/[0.08] shadow-[inset_0_2px_4px_rgba(0,0,0,0.85),inset_0_-1px_0_rgba(255,255,255,0.06)]"
              />
            )}
          </motion.div>
        </div>

        {/* Middle grid spacer reserving exact 104px for the anchored SVG wires */}
        <div aria-hidden="true" className="hidden lg:block" />

        {/* Right: Taller Smoked-Glass Stage with Border Beam & Choreographed Reveals */}
        <motion.div
          style={
            !prefersReducedMotion && isDesktop
              ? {
                  opacity: rightOpacity,
                  x: rightX,
                  scale: rightScale,
                  filter: rightFilter,
                }
              : undefined
          }
          className="relative will-change-transform"
        >
          <div
            aria-hidden="true"
            className="pointer-events-none absolute inset-6 rounded-full bg-white/[0.025] blur-3xl"
          />
          <div
            style={{ "--ep-accent": example.accent } as React.CSSProperties}
            className="liquid-glass glass-panel relative flex min-h-[360px] flex-col justify-between overflow-hidden rounded-3xl bg-[#010102] p-5 shadow-[0_24px_60px_-24px_rgba(0,0,0,0.98)] sm:min-h-[470px] sm:p-11"
          >
            {/* Rotating conic border beam shifting softly to active channel color */}
            <div
              aria-hidden="true"
              className={`pointer-events-none absolute inset-0 rounded-3xl opacity-85 ${cardBeamClass}`}
            />

            {/* Arrival impact glow pulsing at the left entry port when wire fires */}
            {!prefersReducedMotion ? (
              <motion.span
                key={`impact-${selected}-${pulseKey}`}
                aria-hidden="true"
                initial={{ opacity: 0, scale: 0.6 }}
                animate={{
                  opacity: [0, 0.34, 0],
                  scale: [0.6, 1.35, 1.65],
                }}
                transition={{
                  duration: 0.9,
                  delay: 0.38,
                  ease: SMOOTH_EASE,
                }}
                style={{
                  background: `radial-gradient(circle, ${example.accent} 0%, transparent 70%)`,
                }}
                className="pointer-events-none absolute top-1/2 -left-16 size-56 -translate-y-1/2 rounded-full blur-2xl"
              />
            ) : null}

            <div className="relative z-10 flex items-center justify-between gap-2 text-xs text-zinc-400">
              <span>Sample inbox</span>
              <span className="inline-flex items-center gap-1.5">
                <LockKeyhole size={13} /> Preview only
              </span>
            </div>

            <div className="relative z-10 my-auto py-8" aria-live="polite" aria-atomic="true">
              <AnimatePresence mode="wait">
                <motion.div
                  key={example.id}
                  variants={prefersReducedMotion ? undefined : STAGE_CONTAINER_VARIANTS}
                  initial={prefersReducedMotion ? false : "hidden"}
                  animate="visible"
                  exit={prefersReducedMotion ? undefined : "exit"}
                >
                  <motion.div
                    variants={prefersReducedMotion ? undefined : STAGE_ITEM_VARIANTS}
                    className="flex items-center gap-3 text-sm font-semibold text-white"
                  >
                    <span className="inline-flex size-8 items-center justify-center rounded-xl bg-white/[0.06] ring-1 ring-white/10">
                      <example.Icon className="size-4.5" />
                    </span>
                    <span className="text-[15px]">{example.buyer}</span>
                  </motion.div>

                  <motion.blockquote
                    variants={prefersReducedMotion ? undefined : STAGE_ITEM_VARIANTS}
                    className="mt-5 text-xl leading-[1.32] font-medium tracking-tight text-white sm:mt-6 sm:text-[28px]"
                  >
                    “{example.message}”
                  </motion.blockquote>

                  <motion.p
                    variants={prefersReducedMotion ? undefined : STAGE_ITEM_VARIANTS}
                    className="mt-7 flex items-start gap-3 text-[15px] leading-6 text-zinc-300"
                  >
                    <svg
                      viewBox="0 0 20 20"
                      className="mt-1 size-4.5 shrink-0"
                      fill="none"
                      aria-hidden="true"
                    >
                      <motion.path
                        d="M4.5 10.5L8.2 14.2L15.5 6.2"
                        stroke={example.accent}
                        strokeWidth="2.3"
                        strokeLinecap="round"
                        strokeLinejoin="round"
                        initial={prefersReducedMotion ? false : { pathLength: 0 }}
                        animate={{ pathLength: 1 }}
                        transition={{
                          duration: 0.45,
                          delay: 0.24,
                          ease: SMOOTH_EASE,
                        }}
                      />
                    </svg>
                    <span>{example.finding}</span>
                  </motion.p>
                </motion.div>
              </AnimatePresence>
            </div>

            <div className="relative z-10">
              <div ref={actionRowRef} className="flex min-h-[44px] items-center">
                <MorphActionControl
                  example={example}
                  phase={phase}
                  reduced={prefersReducedMotion}
                  actionRef={actionRef}
                  onTrigger={handleUserAction}
                  onReset={handleUserReset}
                />
              </div>

              <div className="min-h-[82px]">
                <AnimatePresence initial={false}>
                  {isResultVisible ? (
                    <motion.div
                      key={`res-${example.id}`}
                      initial={
                        prefersReducedMotion
                          ? false
                          : { opacity: 0, y: 12, filter: "blur(6px)" }
                      }
                      animate={{
                        opacity: 1,
                        y: 0,
                        filter: "blur(0px)",
                      }}
                      exit={
                        prefersReducedMotion
                          ? undefined
                          : { opacity: 0, y: -6, filter: "blur(4px)" }
                      }
                      transition={{ duration: 0.36, ease: SMOOTH_EASE }}
                    >
                      <div className="relative mt-5 flex gap-4 pt-1">
                        <motion.span
                          aria-hidden="true"
                          initial={
                            prefersReducedMotion ? false : { scaleY: 0 }
                          }
                          animate={{ scaleY: 1 }}
                          transition={{ duration: 0.38, ease: SMOOTH_EASE }}
                          style={{ backgroundColor: example.accent }}
                          className="ml-5 w-[2px] shrink-0 origin-top rounded-full opacity-80"
                        />
                        <motion.div
                          initial={
                            prefersReducedMotion ? false : { opacity: 0, x: -6 }
                          }
                          animate={{ opacity: 1, x: 0 }}
                          transition={{
                            duration: 0.36,
                            delay: 0.08,
                            ease: SMOOTH_EASE,
                          }}
                          className="pb-1 text-[15px] leading-6 text-zinc-200"
                        >
                          <p>{example.result}</p>
                          {example.source ? (
                            <p className="mt-2 text-xs text-zinc-400">
                              {example.source}
                            </p>
                          ) : null}
                        </motion.div>
                      </div>
                    </motion.div>
                  ) : null}
                </AnimatePresence>
              </div>
            </div>
          </div>
        </motion.div>
          </div>
        </motion.div>
      </div>
    </section>
  );
}
