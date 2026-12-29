import { useRef, useState } from "react";
import {
  AnimatePresence,
  motion,
  useReducedMotion,
  useScroll,
  useSpring,
  useTransform,
  type MotionValue,
} from "motion/react";
import { ArrowUpRight } from "lucide-react";

interface DeploymentModesSectionProps {
  onSignInClick: () => void;
  comingSoon?: boolean;
  onComingSoonClick?: () => void;
}

type BillingCycle = "monthly" | "annual";

const REPO_URL = "https://github.com/Sayan-CtrlZ/EnquiryOS";
const SMOOTH_EASE: [number, number, number, number] = [0.22, 1, 0.36, 1];
const clamp = (v: number, lo = 0, hi = 1) => Math.min(hi, Math.max(lo, v));
const smoothstep = (t: number) => {
  const c = clamp(t);
  return c * c * (3 - 2 * c);
};

interface DeploymentOption {
  id: string;
  label: string;
  title: string;
  subtitle: string;
  monthlyPrice: string;
  annualPrice: string;
  priceSuffix: string;
  annualNote: string;
  monthlyNote: string;
  highlighted?: boolean;
  items: string[];
  cta: string;
  externalHref?: string;
}

const DEPLOYMENT_OPTIONS: DeploymentOption[] = [
  {
    id: "self-host",
    label: "Self-hosted repository",
    title: "Self-Hosted",
    subtitle:
      "Run QuoteKnit from the open-source repo on your own server or laptop with full control over catalogs and logs.",
    monthlyPrice: "$0",
    annualPrice: "$0",
    priceSuffix: "forever",
    monthlyNote: "MIT License · Source on GitHub",
    annualNote: "MIT License · Source on GitHub",
    items: [
      "Local Docker setup with PostgreSQL",
      "Bring your own API keys or local model",
      "Private product CSV & PDF storage",
      "Full source code access on GitHub",
    ],
    cta: "View repository",
    externalHref: REPO_URL,
  },
  {
    id: "pilot",
    label: "Cloud · Starter",
    title: "Guided Pilot",
    subtitle:
      "Managed cloud workspace to test enquiries, role checks, and quote drafting with one sales team.",
    monthlyPrice: "$49",
    annualPrice: "$39",
    priceSuffix: "/ mo",
    monthlyNote: "Demo price · Billed monthly",
    annualNote: "Demo price · $468 billed annually",
    highlighted: true,
    items: [
      "Managed cloud demo workspace & sample inbox",
      "Separate Sales Rep, Approver & Admin roles",
      "Deterministic rate & stock validation",
      "Audit trail on every edit and sign-off",
    ],
    cta: "Start demo pilot",
  },
  {
    id: "team",
    label: "Cloud · Full team",
    title: "Team Rollout",
    subtitle:
      "Production cloud setup connecting real buyer inboxes, rate sheets, and private policy libraries.",
    monthlyPrice: "$199",
    annualPrice: "$159",
    priceSuffix: "/ mo",
    monthlyNote: "Demo price · Billed monthly",
    annualNote: "Demo price · $1,908 billed annually",
    items: [
      "Dedicated Gmail & WhatsApp integration",
      "Private policy PDF indexing with citations",
      "Custom required fields & reminder intervals",
      "Isolated tenant database & retention rules",
    ],
    cta: "Sign in to explore",
  },
];

interface PricingCardBodyProps {
  option: DeploymentOption;
  billing: BillingCycle;
  reducedMotion: boolean;
  onActionClick: () => void;
  comingSoon?: boolean;
  compact?: boolean;
}

function PricingCardBody({
  option,
  billing,
  reducedMotion,
  onActionClick,
  comingSoon = false,
  compact = false,
}: PricingCardBodyProps) {
  const price = billing === "annual" ? option.annualPrice : option.monthlyPrice;
  const note = billing === "annual" ? option.annualNote : option.monthlyNote;

  return (
    <div
      className={`flex h-full flex-col justify-between rounded-3xl border ${
        compact ? "p-6 xl:p-7" : "p-7 sm:p-8"
      } ${
        option.highlighted
          ? "border-white/30 bg-white text-black shadow-[0_28px_80px_-20px_rgba(255,255,255,0.16)]"
          : "border-white/[0.1] bg-[#040406] text-white shadow-[0_28px_70px_-28px_rgba(0,0,0,0.95)]"
      }`}
    >
      <div>
        <div className="flex items-center justify-between gap-2 text-xs">
          <span
            className={
              option.highlighted ? "font-medium text-zinc-600" : "text-zinc-500"
            }
          >
            {option.label}
          </span>
          {option.highlighted ? (
            <span className="rounded-full bg-black/10 px-2.5 py-0.5 text-[11px] font-medium text-black">
              Popular
            </span>
          ) : null}
        </div>

        <h3 className="mt-3 text-2xl font-semibold tracking-tight">
          {option.title}
        </h3>

        {/* Animated Demo Price */}
        <div className="mt-3 flex items-baseline gap-1.5">
          <AnimatePresence mode="wait" initial={false}>
            <motion.span
              key={`${option.id}-${billing}`}
              initial={reducedMotion ? false : { opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              exit={reducedMotion ? undefined : { opacity: 0, y: -6 }}
              transition={{ duration: 0.18 }}
              className="text-4xl font-semibold tracking-tight tabular-nums"
            >
              {price}
            </motion.span>
          </AnimatePresence>
          <span
            className={`text-sm ${
              option.highlighted ? "text-zinc-600" : "text-zinc-400"
            }`}
          >
            {option.priceSuffix}
          </span>
        </div>
        <p
          className={`mt-1 text-xs ${
            option.highlighted ? "text-zinc-600" : "text-zinc-500"
          }`}
        >
          {note}
        </p>

        <p
          className={`mt-3.5 text-sm leading-relaxed ${
            option.highlighted ? "text-zinc-700" : "text-zinc-400"
          }`}
        >
          {option.subtitle}
        </p>

        <ul
          className={`mt-5 space-y-2.5 border-t pt-5 text-sm ${
            option.highlighted
              ? "border-black/10 text-zinc-800"
              : "border-white/[0.08] text-zinc-300"
          }`}
        >
          {option.items.map((item) => (
            <li key={item} className="flex items-start gap-2.5">
              <svg
                viewBox="0 0 20 20"
                className="mt-0.5 size-4 shrink-0"
                fill="none"
                aria-hidden="true"
              >
                <path
                  d="M4.5 10.5L8.2 14.2L15.5 6.2"
                  stroke={option.highlighted ? "#000000" : "#a1a1aa"}
                  strokeWidth="2.2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              </svg>
              <span>{item}</span>
            </li>
          ))}
        </ul>
      </div>

      {option.externalHref ? (
        <a
          href={option.externalHref}
          target="_blank"
          rel="noreferrer"
          className="mt-6 inline-flex w-full items-center justify-center gap-2 rounded-full border border-white/15 bg-white/[0.05] px-5 py-2.5 text-sm font-medium text-white transition hover:border-white/30 hover:bg-white/[0.1]"
        >
          <span>{option.cta}</span>
          <ArrowUpRight className="size-4" />
        </a>
      ) : (
        <button
          type="button"
          onClick={onActionClick}
          className={`mt-6 inline-flex w-full items-center justify-center gap-2 rounded-full px-5 py-2.5 text-sm font-semibold transition ${
            option.highlighted
              ? "bg-black text-white hover:bg-zinc-800"
              : "border border-white/15 bg-white/[0.05] text-white hover:border-white/30 hover:bg-white/[0.1]"
          }`}
        >
          <span>{comingSoon ? "Coming Soon" : option.cta}</span>
          <ArrowUpRight className="size-4" />
        </button>
      )}
    </div>
  );
}

interface DeckCardSlotProps {
  /** 0 = left (Self-Hosted), 1 = center (Guided Pilot), 2 = right (Team Rollout) */
  slot: 0 | 1 | 2;
  progress: MotionValue<number>;
  reducedMotion: boolean;
  children: React.ReactNode;
}

/**
 * Deck-deal scroll animation: center card rises into spotlight first, then
 * left and right cards fan outward from behind it like cards revealing each other.
 */
function DeckCardSlot({
  slot,
  progress,
  reducedMotion,
  children,
}: DeckCardSlotProps) {
  const isCenter = slot === 1;
  const fromDir = slot === 0 ? 1 : slot === 2 ? -1 : 0; // slide out from behind center
  const range: [number, number] = isCenter
    ? [0.0, 0.25]
    : slot === 0
      ? [0.22, 0.5]
      : [0.48, 0.76];
  const span = range[1] - range[0];

  const x = useTransform(progress, (p) => {
    if (isCenter) return 0;
    const t = smoothstep((p - range[0]) / span);
    return (1 - t) * fromDir * 290;
  });

  const y = useTransform(progress, (p) => {
    const t = smoothstep((p - range[0]) / span);
    return isCenter ? (1 - t) * 58 : (1 - t) * 24;
  });

  const rotateY = useTransform(progress, (p) => {
    if (isCenter) return 0;
    const t = smoothstep((p - range[0]) / span);
    return (1 - t) * fromDir * 22;
  });

  const rotateX = useTransform(progress, (p) => {
    if (!isCenter) return 0;
    const t = smoothstep((p - range[0]) / span);
    return (1 - t) * 12;
  });

  const rotateZ = useTransform(progress, (p) => {
    if (isCenter) return 0;
    const t = smoothstep((p - range[0]) / span);
    return (1 - t) * -fromDir * 7;
  });

  const scale = useTransform(progress, (p) => {
    const t = smoothstep((p - range[0]) / span);
    return isCenter ? 0.91 + t * 0.09 : 0.88 + t * 0.12;
  });

  const opacity = useTransform(progress, (p) => {
    const t = smoothstep((p - range[0]) / (span * 0.82));
    return isCenter ? 0.2 + t * 0.8 : t;
  });

  const filter = useTransform(progress, (p) => {
    const t = smoothstep((p - range[0]) / span);
    const px = (1 - t) * (isCenter ? 6 : 7);
    return px < 0.08 ? "none" : `blur(${px.toFixed(2)}px)`;
  });

  const pointerEvents = useTransform(progress, (p) => {
    if (isCenter) return "auto";
    return (p - range[0]) / span > 0.55 ? "auto" : "none";
  });

  return (
    <motion.div
      data-pricing-card={slot}
      style={
        reducedMotion
          ? undefined
          : {
              transformPerspective: 1300,
              x,
              y,
              rotateX,
              rotateY,
              rotateZ,
              scale,
              opacity,
              filter,
              pointerEvents,
            }
      }
      className={`relative will-change-transform ${isCenter ? "z-20" : "z-10"}`}
    >
      {children}
    </motion.div>
  );
}

/**
 * Monochrome pricing & hosting options pinned on desktop until all 3 cards
 * reveal sequentially out from behind the center Guided Pilot card. Clearly
 * labelled as illustrative demo pricing.
 */
export function DeploymentModesSection({
  onSignInClick,
  comingSoon = false,
  onComingSoonClick,
}: DeploymentModesSectionProps) {
  const handleActionClick = comingSoon ? (onComingSoonClick ?? onSignInClick) : onSignInClick;
  const prefersReducedMotion = Boolean(useReducedMotion());
  const [billing, setBilling] = useState<BillingCycle>("monthly");
  const trackRef = useRef<HTMLElement | null>(null);

  const { scrollYProgress } = useScroll({
    target: trackRef,
    offset: ["start 64px", "end end"],
  });

  const smoothProgress = useSpring(scrollYProgress, {
    stiffness: 52,
    damping: 22,
    mass: 0.65,
    restDelta: 0.0005,
  });

  const headerAndToggle = (compact: boolean) => (
    <div className="mx-auto flex max-w-2xl flex-col items-center text-center">
      <h2
        className={`font-semibold tracking-tight text-white ${
          compact ? "text-3xl xl:text-4xl" : "text-3xl sm:text-4xl"
        }`}
      >
        Self-Host Free, or Start in the Cloud
      </h2>
      <p className="mt-2.5 text-sm leading-relaxed text-zinc-400">
        Clone the MIT repository for free, or pick between two managed cloud
        tiers billed monthly or annually.
      </p>

      {/* Monthly / Annual Billing Toggle */}
      <div
        role="group"
        aria-label="Billing cycle"
        className={`${compact ? "mt-5" : "mt-7"} inline-flex items-center rounded-full border border-white/12 bg-white/[0.03] p-1`}
      >
        {(["monthly", "annual"] as const).map((cycle) => {
          const active = billing === cycle;
          return (
            <button
              key={cycle}
              type="button"
              aria-pressed={active}
              onClick={() => setBilling(cycle)}
              className={`relative rounded-full px-4 py-1.5 text-xs font-medium transition ${
                active ? "text-black" : "text-zinc-400 hover:text-white"
              }`}
            >
              {active ? (
                <motion.span
                  layoutId={
                    prefersReducedMotion
                      ? undefined
                      : compact
                        ? "billing-cycle-pill-desktop"
                        : "billing-cycle-pill-mobile"
                  }
                  transition={{ type: "spring", stiffness: 380, damping: 32 }}
                  className="absolute inset-0 rounded-full bg-white"
                />
              ) : null}
              <span className="relative z-10 inline-flex items-center gap-1.5">
                <span>{cycle === "monthly" ? "Monthly" : "Annual"}</span>
                {cycle === "annual" ? (
                  <span
                    className={`rounded-full px-1.5 py-0.5 text-[10px] font-semibold ${
                      active
                        ? "bg-black/10 text-black"
                        : "bg-emerald-400/15 text-emerald-300"
                    }`}
                  >
                    -20%
                  </span>
                ) : null}
              </span>
            </button>
          );
        })}
      </div>
    </div>
  );

  return (
    <section
      id="deployment"
      ref={trackRef}
      className="relative scroll-mt-16 bg-black lg:h-[270vh]"
    >
      {/* Desktop: Sticky Deck-Reveal Pricing Stage */}
      <div className="hidden lg:sticky lg:top-16 lg:flex lg:min-h-[calc(100svh-4rem)] lg:flex-col lg:items-center lg:justify-center lg:overflow-x-clip">
        <div className="mx-auto flex w-full max-w-7xl flex-col px-8 py-6">
          {headerAndToggle(true)}

          <div className="mt-7 grid grid-cols-3 items-stretch gap-5">
            {DEPLOYMENT_OPTIONS.map((option, idx) => (
              <DeckCardSlot
                key={option.id}
                slot={idx as 0 | 1 | 2}
                progress={smoothProgress}
                reducedMotion={prefersReducedMotion}
              >
                <PricingCardBody
                  option={option}
                  billing={billing}
                  reducedMotion={prefersReducedMotion}
                  onActionClick={handleActionClick}
                  comingSoon={comingSoon}
                  compact
                />
              </DeckCardSlot>
            ))}
          </div>

          <p className="mt-5 text-center text-xs text-zinc-500">
            Demo pricing only. Cloud billing is not active yet. Self-hosted
            stays free under the MIT License.
          </p>
        </div>
      </div>

      {/* Mobile & Tablet: Sequential Vertical Reveal Stack */}
      <div className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:hidden">
        {headerAndToggle(false)}

        <div className="mt-10 grid grid-cols-1 gap-5">
          {DEPLOYMENT_OPTIONS.map((option, idx) => (
            <motion.div
              key={option.id}
              initial={
                prefersReducedMotion
                  ? false
                  : { opacity: 0, y: 28, filter: "blur(5px)" }
              }
              whileInView={{ opacity: 1, y: 0, filter: "blur(0px)" }}
              viewport={{ once: false, amount: 0.2 }}
              transition={{
                duration: 0.65,
                delay: idx === 1 ? 0 : 0.06,
                ease: SMOOTH_EASE,
              }}
            >
              <PricingCardBody
                option={option}
                billing={billing}
                reducedMotion={prefersReducedMotion}
                onActionClick={handleActionClick}
                comingSoon={comingSoon}
              />
            </motion.div>
          ))}
        </div>

        <p className="mt-6 text-center text-xs text-zinc-500">
          Demo pricing only. Cloud billing is not active yet. Self-hosted stays
          free under the MIT License.
        </p>
      </div>
    </section>
  );
}
