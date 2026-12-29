import { useEffect, useRef, useState, type ReactNode, type RefObject } from "react";
import {
  motion,
  useMotionValueEvent,
  useReducedMotion,
  useScroll,
  useSpring,
  useTransform,
  type MotionValue,
} from "motion/react";
import { FolderPeekProvider } from "@/components/ui/glass-folder-cards";

interface FolderArcConfig {
  /** Horizontal entrance side: +1 = from right, -1 = from left */
  fromSide: 1 | -1;
  /** Gentle resting vertical offset forming a subtle semicircle arc (px) */
  arcY: number;
  /** Subtle outward tilt along the arc (deg) */
  arcRotate: number;
  /** Normalized scroll range [start, end] on the sticky track */
  range: [number, number];
}

// Alternating entrances: 1st from right, 2nd from left, 3rd from right, 4th from left.
// Resting offsets trace a continuous tangent semicircle arc where adjacent bottom
// corners meet evenly (12.7px / 12.0px / 12.7px gap, <=3px step) along one curve.
const ARC_CONFIGS: readonly FolderArcConfig[] = [
  { fromSide: 1, arcY: 32, arcRotate: -11, range: [0.0, 0.2] },
  { fromSide: -1, arcY: -12, arcRotate: -3.5, range: [0.19, 0.39] },
  { fromSide: 1, arcY: -12, arcRotate: 3.5, range: [0.38, 0.58] },
  { fromSide: -1, arcY: 32, arcRotate: 11, range: [0.58, 0.78] },
];

const SMOOTH_EASE: [number, number, number, number] = [0.22, 1, 0.36, 1];
const clamp = (v: number, lo = 0, hi = 1) => Math.min(hi, Math.max(lo, v));
const smoothstep = (t: number) => {
  const c = clamp(t);
  return c * c * (3 - 2 * c);
};

interface ArcFolderItemProps {
  children: ReactNode;
  config: FolderArcConfig;
  progress: MotionValue<number>;
  reducedMotion: boolean;
  slotRef?: RefObject<HTMLDivElement | null>;
}

function ArcFolderItem({
  children,
  config,
  progress,
  reducedMotion,
  slotRef,
}: ArcFolderItemProps) {
  const [start, end] = config.range;
  const span = Math.max(0.001, end - start);

  const x = useTransform(progress, (p) => {
    const t = smoothstep((p - start) / span);
    return (1 - t) * config.fromSide * 150;
  });

  const y = useTransform(progress, (p) => {
    const t = smoothstep((p - start) / span);
    return config.arcY + (1 - t) * 40;
  });

  const rotate = useTransform(progress, (p) => {
    const t = smoothstep((p - start) / span);
    return config.arcRotate + (1 - t) * config.fromSide * 8;
  });

  const scale = useTransform(progress, (p) => {
    const t = smoothstep((p - start) / span);
    return 0.9 + t * 0.1;
  });

  const opacity = useTransform(progress, (p) => {
    return smoothstep((p - start) / span);
  });

  const filter = useTransform(progress, (p) => {
    const t = smoothstep((p - start) / span);
    const px = (1 - t) * 8;
    return `blur(${px.toFixed(2)}px)`;
  });

  const pointerEvents = useTransform(progress, (p) => {
    return (p - start) / span > 0.55 ? "auto" : "none";
  });

  return (
    <motion.div
      ref={slotRef}
      data-folder-arc-item
      style={
        reducedMotion
          ? { y: config.arcY, rotate: config.arcRotate }
          : { x, y, rotate, scale, opacity, filter, pointerEvents }
      }
      className="relative z-10 grid w-full min-w-0 justify-items-center will-change-transform hover:z-30 focus-within:z-30"
    >
      {children}
    </motion.div>
  );
}

interface FolderArcSectionProps {
  items: ReactNode[];
  firstSlotRef?: RefObject<HTMLDivElement | null>;
  footer?: ReactNode;
}

/**
 * Scroll-scrubbed semicircle showcase for the 4 GlassFolder cards:
 * alternates entrances (right, left, right, left) as you scroll and settles
 * the row along a subtle shallow arc. Falls back to alternating reveals on
 * mobile/tablet.
 */
export function FolderArcSection({
  items,
  firstSlotRef,
  footer,
}: FolderArcSectionProps) {
  const prefersReducedMotion = Boolean(useReducedMotion());
  const trackRef = useRef<HTMLElement | null>(null);
  const [peeked, setPeeked] = useState<boolean[]>(() =>
    items.map(() => false),
  );
  const hasPeekedRef = useRef(false);
  const timersRef = useRef<number[]>([]);

  const clearPeekTimers = () => {
    for (const id of timersRef.current) {
      window.clearTimeout(id);
    }
    timersRef.current = [];
  };

  useEffect(() => {
    return () => clearPeekTimers();
  }, []);

  const { scrollYProgress } = useScroll({
    target: trackRef,
    offset: ["start 64px", "end end"],
  });

  const smoothProgress = useSpring(scrollYProgress, {
    stiffness: 56,
    damping: 22,
    mass: 0.62,
    restDelta: 0.0005,
  });

  // Once all 4 folders settle into the arc, trigger a brief self-peek wave and tuck back in
  useMotionValueEvent(smoothProgress, "change", (latest) => {
    if (prefersReducedMotion) return;

    if (latest < 0.62 && hasPeekedRef.current) {
      hasPeekedRef.current = false;
      clearPeekTimers();
      setPeeked(items.map(() => false));
      return;
    }

    if (latest >= 0.78 && !hasPeekedRef.current) {
      hasPeekedRef.current = true;
      clearPeekTimers();

      items.forEach((_, idx) => {
        const showId = window.setTimeout(() => {
          setPeeked((prev) => {
            const next = [...prev];
            next[idx] = true;
            return next;
          });
        }, idx * 110);

        const hideId = window.setTimeout(() => {
          setPeeked((prev) => {
            const next = [...prev];
            next[idx] = false;
            return next;
          });
        }, idx * 110 + 1050);

        timersRef.current.push(showId, hideId);
      });
    }
  });

  return (
    <section
      id="folders"
      ref={trackRef}
      className="relative scroll-mt-16 bg-black lg:h-[280vh]"
    >
      {/* Desktop: Sticky Alternating Scroll Reveal + Subtle Semicircle Arc */}
      <div className="hidden lg:sticky lg:top-16 lg:flex lg:min-h-[calc(100svh-4rem)] lg:flex-col lg:items-center lg:justify-center lg:overflow-x-clip">
        <div className="relative mx-auto flex w-full max-w-7xl flex-col items-center px-8 py-12">
          <div
            aria-hidden="true"
            className="pointer-events-none absolute inset-x-0 top-1/2 flex -translate-y-1/2 justify-center"
          >
            <div className="h-80 w-[780px] max-w-full rounded-full bg-white/[0.025] blur-3xl" />
          </div>

          <motion.div
            initial={prefersReducedMotion ? false : { opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, amount: "some" }}
            transition={{ duration: 0.5, ease: SMOOTH_EASE }}
            className="relative z-10 mx-auto flex max-w-2xl flex-col items-center text-center"
          >
            <h2 className="text-3xl font-semibold tracking-tight text-white sm:text-4xl">
              Every Document, Neatly Filed
            </h2>
            <p className="mt-3 text-sm leading-relaxed text-zinc-400 sm:text-base">
              Hover over a folder to preview it or tap to open it.
            </p>
          </motion.div>

          <div className="relative z-10 mt-14 grid w-full grid-cols-4 items-center justify-items-center gap-x-7 pt-10 pb-20">
            {items.map((item, idx) => (
              <ArcFolderItem
                key={idx}
                config={ARC_CONFIGS[idx] ?? ARC_CONFIGS[0]}
                progress={smoothProgress}
                reducedMotion={prefersReducedMotion}
                slotRef={idx === 0 ? firstSlotRef : undefined}
              >
                <FolderPeekProvider active={Boolean(peeked[idx])}>
                  {item}
                </FolderPeekProvider>
              </ArcFolderItem>
            ))}
          </div>

          {footer ? <div className="relative z-10 mt-2 text-center empty:hidden">{footer}</div> : null}
        </div>
      </div>

      {/* Mobile & Tablet: Alternating Right/Left Scroll Reveal Grid */}
      <div className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:hidden">
        <div className="mx-auto flex max-w-2xl flex-col items-center text-center">
          <h2 className="text-3xl font-semibold tracking-tight text-white sm:text-4xl">
            Every Document, Neatly Filed
          </h2>
          <p className="mt-3 text-sm leading-relaxed text-zinc-400 sm:text-base">
            Hover over a folder to preview it or tap to open it.
          </p>
        </div>

        <div className="mt-14 grid grid-cols-1 justify-items-center gap-x-5 gap-y-14 sm:grid-cols-2">
          {items.map((item, idx) => {
            const fromSide = ARC_CONFIGS[idx]?.fromSide ?? 1;
            return (
              <motion.div
                key={idx}
                initial={
                  prefersReducedMotion
                    ? false
                    : { opacity: 0, x: fromSide * 44, y: 20, filter: "blur(5px)" }
                }
                whileInView={{ opacity: 1, x: 0, y: 0, filter: "blur(0px)" }}
                viewport={{ once: false, amount: 0.25 }}
                transition={{ duration: 0.7, ease: SMOOTH_EASE }}
                className="grid w-full min-w-0 justify-items-center"
              >
                {item}
              </motion.div>
            );
          })}
        </div>

        {footer ? <div className="mt-10 text-center empty:hidden">{footer}</div> : null}
      </div>
    </section>
  );
}
