import { useId, useRef, useState } from "react";
import {
  motion,
  useMotionValueEvent,
  useReducedMotion,
  useScroll,
  useSpring,
  useTransform,
  type MotionValue,
} from "motion/react";
import { ProgressiveFluxLoader } from "@/components/ui/progressive-flux-loader";

interface ChecklistStep {
  id: string;
  title: string;
  detail: string;
  guardrail: string;
  owner: string;
}

const CHECKLIST_STEPS: ChecklistStep[] = [
  {
    id: "capture",
    title: "Capture & edit extracted fields",
    detail:
      "Review incoming messages and confirm every parsed SKU, fabric weight, quantity, and deadline.",
    guardrail: "Every business record stays scoped to its organisation.",
    owner: "All roles",
  },
  {
    id: "clarify",
    title: "Draft clarifying questions",
    detail:
      "Flag missing sizes, GSM, or unclear dates and draft a short reply before any price is prepared.",
    guardrail: "Missing or conflicting inputs block auto-quoting.",
    owner: "All roles",
  },
  {
    id: "calculate",
    title: "Prepare quotes with decimal math",
    detail:
      "Pull approved unit rates, tier breaks, discounts, and warehouse stock directly from your records.",
    guardrail: "No prices or stock counts are ever parsed from model output.",
    owner: "All roles",
  },
  {
    id: "approve",
    title: "Lock outbound delivery for sign-off",
    detail:
      "Hold every quotation draft until an authorized approver reviews and signs off on that exact revision.",
    guardrail: "Editing any quantity invalidates prior approval automatically.",
    owner: "Approver",
  },
  {
    id: "knowledge",
    title: "Manage catalogs & policy PDFs",
    detail:
      "Maintain rate sheets, CSV catalogs, and shipping rules used to ground answers with page citations.",
    guardrail: "Uploaded files stay untrusted data and cannot change roles.",
    owner: "Admin",
  },
  {
    id: "audit",
    title: "Trace audits & stop duplicate sends",
    detail:
      "Track every login, edit, approval, and delivery attempt with strict channel deduplication.",
    guardrail: "Outbound retries reconcile idempotency keys before resending.",
    owner: "Approver & Admin",
  },
];

const clamp = (v: number, lo = 0, hi = 1) => Math.min(hi, Math.max(lo, v));
const smooth = (t: number) => {
  const c = clamp(t);
  return c * c * (3 - 2 * c);
};

interface ConveyorCardProps {
  step: ChecklistStep;
  index: number;
  activeFloat: MotionValue<number>;
  reducedMotion: boolean;
  beamClass: string;
}

/**
 * Single blended checklist card riding the scroll conveyor: emerges from
 * below-center, illuminates with a moving-light conic border and draws its
 * checkmark at center focus, then strikes through and dissolves upward.
 */
function ConveyorCard({
  step,
  index,
  activeFloat,
  reducedMotion,
  beamClass,
}: ConveyorCardProps) {
  // Signed distance from center spotlight: >0 approaching, 0 active, <0 exiting upward.
  const y = useTransform(activeFloat, (af) => {
    const d = index - af;
    return d * 174;
  });

  const scale = useTransform(activeFloat, (af) => {
    const ad = Math.abs(index - af);
    return 1 - Math.min(1, ad * 0.055);
  });

  const opacity = useTransform(activeFloat, (af) => {
    const d = index - af;
    if (d >= 0) {
      // Approaching from below center
      return smooth(1 - (d - 0.15) / 1.45);
    }
    // Departing upward toward top fade
    return smooth(1 - (-d - 0.08) / 1.32);
  });

  const filter = useTransform(activeFloat, (af) => {
    const ad = Math.abs(index - af);
    const px = Math.min(6, Math.max(0, (ad - 0.25) * 4.2));
    return `blur(${px.toFixed(2)}px)`;
  });

  // Checkmark draws as card reaches center (d: +0.42 -> -0.02)
  const checkPath = useTransform(activeFloat, (af) => {
    const d = index - af;
    return smooth((0.42 - d) / 0.44);
  });

  const fillScale = useTransform(activeFloat, (af) => {
    const d = index - af;
    return smooth((0.45 - d) / 0.34);
  });

  // Strike-through sweeps across title as the finished card drifts upward (d: -0.18 -> -0.72)
  const strikeScaleX = useTransform(activeFloat, (af) => {
    const d = index - af;
    return smooth((-d - 0.18) / 0.54);
  });

  const titleOpacity = useTransform(activeFloat, (af) => {
    const d = index - af;
    if (d >= -0.18) return 1;
    return 1 - smooth((-d - 0.18) / 0.7) * 0.45;
  });

  // Moving-light conic border shines brightest right at center focus
  const beamOpacity = useTransform(activeFloat, (af) => {
    const ad = Math.abs(index - af);
    return smooth(1 - ad / 0.95);
  });

  return (
    <motion.div
      data-checklist-step={step.id}
      style={
        reducedMotion
          ? { opacity: 1 }
          : { y, scale, opacity, filter }
      }
      className="absolute inset-x-0 top-1/2 -translate-y-1/2 will-change-transform"
    >
      <div className="relative overflow-hidden rounded-3xl bg-[#050507]/90 px-8 py-7 shadow-[0_24px_60px_-20px_rgba(0,0,0,0.95)]">
        {/* Button-style moving-light conic border overlay (no static harsh wireframe) */}
        <motion.div
          aria-hidden="true"
          style={reducedMotion ? { opacity: 0.7 } : { opacity: beamOpacity }}
          className={`pointer-events-none absolute inset-0 rounded-3xl ${beamClass}`}
        />

        <div className="relative z-10 flex items-start gap-5">
          {/* Circular checkmark fill + SVG stroke draw */}
          <div className="relative mt-0.5 flex size-8 shrink-0 items-center justify-center rounded-full bg-white/[0.08]">
            <motion.span
              aria-hidden="true"
              style={reducedMotion ? { scale: 1 } : { scale: fillScale }}
              className="absolute inset-0 rounded-full bg-white"
            />
            <svg
              viewBox="0 0 20 20"
              className="relative z-10 size-4.5"
              fill="none"
              aria-hidden="true"
            >
              <motion.path
                d="M5 10.5L8.4 13.8L15 6.8"
                stroke="#000000"
                strokeWidth="2.5"
                strokeLinecap="round"
                strokeLinejoin="round"
                style={
                  reducedMotion ? { pathLength: 1 } : { pathLength: checkPath }
                }
              />
            </svg>
          </div>

          <div className="min-w-0 flex-1">
            <div className="flex items-baseline justify-between gap-4">
              <motion.h3
                style={reducedMotion ? undefined : { opacity: titleOpacity }}
                className="relative inline-block text-lg font-semibold tracking-tight text-white xl:text-xl"
              >
                <span>{step.title}</span>
                {/* Sweeping strike-through line as card rises above center */}
                <motion.span
                  aria-hidden="true"
                  style={
                    reducedMotion
                      ? { scaleX: 0 }
                      : { scaleX: strikeScaleX }
                  }
                  className="pointer-events-none absolute inset-x-0 top-1/2 h-[1.5px] origin-left bg-zinc-400"
                />
              </motion.h3>
              <span className="shrink-0 text-sm text-zinc-500">
                {step.owner}
              </span>
            </div>
            <p className="mt-2.5 text-[15px] leading-relaxed text-zinc-400">
              {step.detail}
            </p>
          </div>
        </div>
      </div>
    </motion.div>
  );
}

/**
 * Scroll-scrubbed checklist conveyor on pitch black: cards arrive smoothly
 * from below-center, spotlight with a moving-light conic border and checkmark
 * draw, then strike through and dissolve softly upward into black.
 */
export function RolesGuardrailsSection() {
  const prefersReducedMotion = Boolean(useReducedMotion());
  const uid = useId().replace(/[^a-zA-Z0-9]/g, "");
  const beamClass = `cl-beam-${uid}`;
  const trackRef = useRef<HTMLDivElement | null>(null);
  const [percent, setPercent] = useState<number>(
    prefersReducedMotion ? 100 : 0,
  );
  const lastPctRef = useRef<number>(prefersReducedMotion ? 100 : 0);

  const { scrollYProgress } = useScroll({
    target: trackRef,
    offset: ["start 64px", "end end"],
  });

  const smoothProgress = useSpring(scrollYProgress, {
    stiffness: 65,
    damping: 22,
    mass: 0.5,
    restDelta: 0.0005,
  });

  // Finish the last card at 0.84 so it holds calmly before scrolling to pricing
  const activeFloat = useTransform(
    smoothProgress,
    [0, 0.84, 1],
    [0, CHECKLIST_STEPS.length - 1, CHECKLIST_STEPS.length - 1],
  );

  useMotionValueEvent(smoothProgress, "change", (latest) => {
    if (prefersReducedMotion) return;
    const normalized = Math.min(1, latest / 0.84);
    const next = Math.min(100, Math.max(0, Math.round(normalized * 1000) / 10));
    if (Math.abs(next - lastPctRef.current) >= 0.4 || next === 0 || next === 100) {
      lastPctRef.current = next;
      setPercent(next);
    }
  });

  const beamCss = `
    @property --cl-angle-${uid} {
      syntax: "<angle>";
      initial-value: 0deg;
      inherits: false;
    }

    .${beamClass} {
      border: 1px solid transparent;
      background:
        linear-gradient(#050507, #050507) padding-box,
        conic-gradient(
          from var(--cl-angle-${uid}),
          rgba(255, 255, 255, 0.04) 0%,
          rgba(255, 255, 255, 0.04) 34%,
          rgba(228, 228, 231, 0.55) 46%,
          #ffffff 50%,
          rgba(228, 228, 231, 0.4) 55%,
          rgba(255, 255, 255, 0.04) 68%,
          rgba(255, 255, 255, 0.04) 100%
        ) border-box;
      -webkit-mask:
        linear-gradient(#fff 0 0) content-box,
        linear-gradient(#fff 0 0);
      -webkit-mask-composite: xor;
      mask-composite: exclude;
      animation: cl-spin-${uid} 4.2s linear infinite;
    }

    @keyframes cl-spin-${uid} {
      to {
        --cl-angle-${uid}: 360deg;
      }
    }

    @media (prefers-reduced-motion: reduce) {
      .${beamClass} {
        animation: none !important;
      }
    }
  `;

  return (
    <section
      id="security"
      ref={trackRef}
      className="relative scroll-mt-16 bg-black lg:h-[400vh]"
    >
      <style>{beamCss}</style>

      {/* Desktop: Sticky Blended Conveyor Stage */}
      <div className="hidden lg:sticky lg:top-16 lg:flex lg:min-h-[calc(100svh-4rem)] lg:items-center lg:overflow-hidden">
        <div className="mx-auto grid w-full max-w-7xl grid-cols-12 items-center gap-10 px-8 py-10">
          {/* Left: Clean Heading + Monochrome ProgressiveFluxLoader */}
          <div className="col-span-5 flex flex-col items-start justify-center">
            <h2 className="text-4xl leading-[1.12] font-semibold tracking-tight text-white xl:text-[42px]">
              Clear Team Roles.
              <br />
              Rules That Do Not Bend.
            </h2>

            <ProgressiveFluxLoader
              value={percent}
              showLabel={false}
              gradient="linear-gradient(90deg, #52525b 0%, #d4d4d8 42%, #ffffff 70%, #e4e4e7 100%)"
              barShadow="0 0 18px rgba(255, 255, 255, 0.3), 0 0 32px rgba(255, 255, 255, 0.14), inset 0 1px 0 rgba(255, 255, 255, 0.65), inset 0 -2px 3px rgba(0, 0, 0, 0.55)"
              className="mx-0 mt-9 max-w-md items-start"
              barClassName="h-4 bg-white/[0.08] shadow-[inset_0_2px_4px_rgba(0,0,0,0.85),inset_0_-1px_0_rgba(255,255,255,0.06)]"
            />
          </div>

          {/* Right: Blended Pitch-Black Conveyor Window */}
          <div className="relative col-span-7 flex h-[600px] items-center justify-center">
            {/* Soft center ambient glow */}
            <div
              aria-hidden="true"
              className="pointer-events-none absolute inset-x-10 top-1/2 h-44 -translate-y-1/2 rounded-full bg-white/[0.035] blur-3xl"
            />
            <div
              className="relative h-full w-full overflow-hidden"
              style={{
                maskImage:
                  "linear-gradient(to bottom, transparent 0%, black 22%, black 78%, transparent 100%)",
                WebkitMaskImage:
                  "linear-gradient(to bottom, transparent 0%, black 22%, black 78%, transparent 100%)",
              }}
            >
              {CHECKLIST_STEPS.map((step, index) => (
                <ConveyorCard
                  key={step.id}
                  step={step}
                  index={index}
                  activeFloat={activeFloat}
                  reducedMotion={prefersReducedMotion}
                  beamClass={beamClass}
                />
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* Mobile & Tablet: Soft Moving-Light Reveal Stack */}
      <div className="mx-auto max-w-2xl px-4 py-16 sm:px-6 lg:hidden">
        <h2 className="text-3xl font-semibold tracking-tight text-white">
          Clear Team Roles. Rules That Do Not Bend.
        </h2>
        <p className="mt-3 text-sm leading-relaxed text-zinc-400">
          Every check settles into place as you scroll through QuoteKnit’s
          safeguards.
        </p>

        <div className="mt-8 space-y-4">
          {CHECKLIST_STEPS.map((step, idx) => (
            <motion.div
              key={step.id}
              initial={
                prefersReducedMotion
                  ? false
                  : { opacity: 0, y: 18 }
              }
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true, amount: "some" }}
              transition={{
                duration: 0.45,
                delay: Math.min(idx * 0.04, 0.16),
                ease: [0.22, 1, 0.36, 1],
              }}
              className="relative overflow-hidden rounded-3xl bg-[#050507] p-5 sm:p-6"
            >
              <div
                aria-hidden="true"
                className={`pointer-events-none absolute inset-0 rounded-3xl opacity-55 ${beamClass}`}
              />
              <div className="relative z-10 flex items-start gap-3.5 sm:gap-4">
                <div className="mt-0.5 flex size-7 shrink-0 items-center justify-center rounded-full bg-white">
                  <svg
                    viewBox="0 0 20 20"
                    className="size-4"
                    fill="none"
                    aria-hidden="true"
                  >
                    <motion.path
                      d="M5 10.5L8.4 13.8L15 6.8"
                      stroke="#000000"
                      strokeWidth="2.4"
                      strokeLinecap="round"
                      strokeLinejoin="round"
                      initial={
                        prefersReducedMotion ? false : { pathLength: 0 }
                      }
                      whileInView={{ pathLength: 1 }}
                      viewport={{ once: true, amount: "some" }}
                      transition={{
                        duration: 0.55,
                        ease: [0.22, 1, 0.36, 1],
                      }}
                    />
                  </svg>
                </div>
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1">
                    <h3 className="text-base font-semibold text-white">
                      {step.title}
                    </h3>
                    <span className="shrink-0 text-xs text-zinc-500">
                      {step.owner}
                    </span>
                  </div>
                  <p className="mt-2 text-sm leading-relaxed text-zinc-400">
                    {step.detail}
                  </p>
                </div>
              </div>
            </motion.div>
          ))}
        </div>
      </div>
    </section>
  );
}
