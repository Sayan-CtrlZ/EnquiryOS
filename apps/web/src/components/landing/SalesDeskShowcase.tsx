import { useRef, type ReactNode } from "react";
import {
  motion,
  useReducedMotion,
  useScroll,
  useSpring,
  useTransform,
  type MotionValue,
} from "motion/react";

const SMOOTH_EASE: [number, number, number, number] = [0.22, 1, 0.36, 1];
const clamp = (v: number, lo = 0, hi = 1) => Math.min(hi, Math.max(lo, v));
const smoothstep = (t: number) => {
  const c = clamp(t);
  return c * c * (3 - 2 * c);
};

interface CurvedMetricCardProps {
  children: ReactNode;
  /** -1 enters from the left, +1 enters from the right */
  side: -1 | 1;
  /** Normalized scroll range [start, end] on the sticky track */
  range: [number, number];
  progress: MotionValue<number>;
  reducedMotion: boolean;
}

/**
 * Sweeps a PeakChart card inward along a shallow curved 3D arc (perspective
 * tilt, subtle skew/arc bend, blur-to-focus) before settling flat side-by-side.
 */
function CurvedMetricCard({
  children,
  side,
  range,
  progress,
  reducedMotion,
}: CurvedMetricCardProps) {
  const [start, end] = range;
  const span = Math.max(0.001, end - start);

  const x = useTransform(progress, (p) => {
    const t = smoothstep((p - start) / span);
    return (1 - t) * side * 230;
  });

  // Parabolic arc lifts gently as each card curves inward and settles flush at 0
  const y = useTransform(progress, (p) => {
    const t = smoothstep((p - start) / span);
    const arcLift = Math.sin(Math.PI * t) * -28;
    return (1 - t) * 105 + arcLift;
  });

  const rotateY = useTransform(progress, (p) => {
    const t = smoothstep((p - start) / span);
    return (1 - t) * -side * 34;
  });

  const rotateX = useTransform(progress, (p) => {
    const t = smoothstep((p - start) / span);
    return (1 - t) * 12;
  });

  const rotateZ = useTransform(progress, (p) => {
    const t = smoothstep((p - start) / span);
    return (1 - t) * side * 10;
  });

  const skewY = useTransform(progress, (p) => {
    const t = smoothstep((p - start) / span);
    return (1 - t) * side * 4.5;
  });

  const scale = useTransform(progress, (p) => {
    const t = smoothstep((p - start) / span);
    return 0.86 + t * 0.14;
  });

  const opacity = useTransform(progress, (p) => {
    return smoothstep((p - start) / (span * 0.78));
  });

  const filter = useTransform(progress, (p) => {
    const t = smoothstep((p - start) / span);
    const px = (1 - t) * 8;
    return px < 0.08 ? "none" : `blur(${px.toFixed(2)}px)`;
  });

  const pointerEvents = useTransform(progress, (p) => {
    return (p - start) / span > 0.55 ? "auto" : "none";
  });

  return (
    <motion.div
      data-sales-card={side < 0 ? "left" : "right"}
      style={
        reducedMotion
          ? undefined
          : {
              transformPerspective: 1400,
              x,
              y,
              rotateX,
              rotateY,
              rotateZ,
              skewY,
              scale,
              opacity,
              filter,
              pointerEvents,
            }
      }
      className="will-change-transform"
    >
      {children}
    </motion.div>
  );
}

interface SalesDeskShowcaseProps {
  leftCard: ReactNode;
  rightCard: ReactNode;
}

/**
 * Scroll-linked showcase for the two monochrome PeakChart cards:
 * both cards curve inward from the left and right with 3D perspective before
 * settling smoothly flat into their resting layout.
 */
export function SalesDeskShowcase({
  leftCard,
  rightCard,
}: SalesDeskShowcaseProps) {
  const prefersReducedMotion = Boolean(useReducedMotion());
  const trackRef = useRef<HTMLElement | null>(null);

  const { scrollYProgress } = useScroll({
    target: trackRef,
    offset: ["start 64px", "end end"],
  });

  const smoothProgress = useSpring(scrollYProgress, {
    stiffness: 54,
    damping: 22,
    mass: 0.64,
    restDelta: 0.0005,
  });

  return (
    <section
      ref={trackRef}
      className="relative bg-black lg:h-[230vh]"
    >
      {/* Desktop: Sticky Curved Convergence Stage */}
      <div className="hidden lg:sticky lg:top-16 lg:flex lg:min-h-[calc(100svh-4rem)] lg:flex-col lg:items-center lg:justify-center lg:overflow-x-clip">
        <div className="mx-auto flex w-full max-w-7xl flex-col items-center px-8 py-12">
          <motion.div
            initial={prefersReducedMotion ? false : { opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, amount: "some" }}
            transition={{ duration: 0.5, ease: SMOOTH_EASE }}
            className="mx-auto flex max-w-2xl flex-col items-center text-center"
          >
            <h2 className="text-3xl font-semibold tracking-tight text-white sm:text-4xl">
              See What Moves Your Sales Desk
            </h2>
            <p className="mt-3 text-sm leading-relaxed text-zinc-400 sm:text-base">
              Switch periods or hover either curve to inspect illustrative buyer demand and target turnaround goals.
            </p>
          </motion.div>

          <div className="relative mt-12 flex items-center justify-center gap-14">
            <CurvedMetricCard
              side={-1}
              range={[0.02, 0.68]}
              progress={smoothProgress}
              reducedMotion={prefersReducedMotion}
            >
              {leftCard}
            </CurvedMetricCard>

            <CurvedMetricCard
              side={1}
              range={[0.12, 0.78]}
              progress={smoothProgress}
              reducedMotion={prefersReducedMotion}
            >
              {rightCard}
            </CurvedMetricCard>
          </div>
        </div>
      </div>

      {/* Mobile & Tablet: Alternating Curved Reveal Stack */}
      <div className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:hidden">
        <div className="mx-auto flex max-w-2xl flex-col items-center text-center">
          <h2 className="text-3xl font-semibold tracking-tight text-white sm:text-4xl">
            See What Moves Your Sales Desk
          </h2>
          <p className="mt-3 text-sm leading-relaxed text-zinc-400 sm:text-base">
            Switch periods or hover either curve to inspect illustrative buyer demand and target turnaround goals.
          </p>
        </div>

        <div className="mt-12 flex flex-col items-center gap-10">
          <motion.div
            initial={
              prefersReducedMotion
                ? false
                : {
                    opacity: 0,
                    x: -44,
                    y: 28,
                    rotateY: 22,
                    rotateZ: -6,
                    transformPerspective: 1000,
                    filter: "blur(6px)",
                  }
            }
            whileInView={{
              opacity: 1,
              x: 0,
              y: 0,
              rotateY: 0,
              rotateZ: 0,
              filter: "blur(0px)",
            }}
            viewport={{ once: false, amount: 0.25 }}
            transition={{ duration: 0.75, ease: SMOOTH_EASE }}
          >
            {leftCard}
          </motion.div>

          <motion.div
            initial={
              prefersReducedMotion
                ? false
                : {
                    opacity: 0,
                    x: 44,
                    y: 28,
                    rotateY: -22,
                    rotateZ: 6,
                    transformPerspective: 1000,
                    filter: "blur(6px)",
                  }
            }
            whileInView={{
              opacity: 1,
              x: 0,
              y: 0,
              rotateY: 0,
              rotateZ: 0,
              filter: "blur(0px)",
            }}
            viewport={{ once: false, amount: 0.25 }}
            transition={{ duration: 0.75, ease: SMOOTH_EASE }}
          >
            {rightCard}
          </motion.div>
        </div>
      </div>
    </section>
  );
}
