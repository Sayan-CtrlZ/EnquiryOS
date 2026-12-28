import { useRef, type ReactNode } from "react";
import {
  motion,
  useReducedMotion,
  useScroll,
  useSpring,
  useTransform,
} from "motion/react";

/**
 * Razor-thin silver progress hairline pinned along the bottom of the sticky header.
 */
export function ScrollProgressBar() {
  const prefersReducedMotion = useReducedMotion();
  const { scrollYProgress } = useScroll();
  const scaleX = useSpring(scrollYProgress, {
    stiffness: 200,
    damping: 32,
    restDelta: 0.001,
  });

  if (prefersReducedMotion) return null;

  return (
    <motion.div
      aria-hidden="true"
      style={{ scaleX }}
      className="pointer-events-none absolute inset-x-0 bottom-0 h-px origin-left bg-gradient-to-r from-white/10 via-white/75 to-white/25"
    />
  );
}

interface ParallaxOffsetProps {
  children: ReactNode;
  className?: string;
  /** Offset in px when entering from bottom of viewport. */
  from?: number;
  /** Offset in px when exiting top of viewport. */
  to?: number;
  /** Optional subtle scale drift [start, mid, end]. */
  scaleRange?: [number, number, number];
}

/**
 * Frame-exact scroll-linked vertical parallax layer anchored symmetrically at
 * mid-viewport so sibling card rows stay razor-flush when centered for reading.
 */
export function ParallaxOffset({
  children,
  className,
  from = 24,
  to = -18,
  scaleRange,
}: ParallaxOffsetProps) {
  const ref = useRef<HTMLDivElement | null>(null);
  const prefersReducedMotion = useReducedMotion();
  const { scrollYProgress } = useScroll({
    target: ref,
    offset: ["start end", "end start"],
  });
  const y = useTransform(scrollYProgress, [0, 0.5, 1], [from, 0, to]);
  const scale = useTransform(
    scrollYProgress,
    [0, 0.5, 1],
    scaleRange ?? [1, 1, 1],
  );

  if (prefersReducedMotion) {
    return (
      <div className={className ? `relative ${className}` : "relative"}>
        {children}
      </div>
    );
  }

  return (
    <div ref={ref} className={className ? `relative ${className}` : "relative"}>
      <motion.div
        style={{ y, scale: scaleRange ? scale : undefined }}
        className="h-full w-full will-change-transform"
      >
        {children}
      </motion.div>
    </div>
  );
}

interface ParallaxImageProps {
  src: string;
  alt: string;
  className?: string;
  depth?: number;
  draggable?: boolean;
  loading?: "eager" | "lazy";
}

/**
 * Frame-exact editorial photo layer that drifts smoothly inside its parent
 * overflow-hidden frame as the user scrolls past.
 */
export function ParallaxImage({
  src,
  alt,
  className = "",
  depth = 22,
  draggable = false,
  loading = "lazy",
}: ParallaxImageProps) {
  const ref = useRef<HTMLDivElement | null>(null);
  const prefersReducedMotion = useReducedMotion();
  const { scrollYProgress } = useScroll({
    target: ref,
    offset: ["start end", "end start"],
  });
  const y = useTransform(scrollYProgress, [0, 1], [-depth, depth]);

  return (
    <div ref={ref} className="relative h-full w-full overflow-hidden">
      <motion.img
        src={src}
        alt={alt}
        loading={loading}
        draggable={draggable}
        style={prefersReducedMotion ? undefined : { y, scale: 1.14 }}
        className={`h-full w-full object-cover object-center will-change-transform ${className}`}
      />
    </div>
  );
}
