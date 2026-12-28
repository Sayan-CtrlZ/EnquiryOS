"use client";

import React, { useId, useState } from "react";
import { motion, useReducedMotion } from "motion/react";
import { CheckCircle2, FileText, Lock, ShieldCheck } from "lucide-react";
import {
  GmailColorIcon,
  PdfColorIcon,
  SheetsColorIcon,
  VoiceColorIcon,
  WebChatColorIcon,
  WhatsAppColorIcon,
} from "@/components/ui/brand-icons";
import { EnquiryOSIcon } from "@/components/brand/enquiryos-logo";

function cn(...classes: Array<string | false | null | undefined>) {
  return classes.filter(Boolean).join(" ");
}

export type ShowcaseTheme = "auto" | "light" | "dark";
export type ChannelToolId =
  | "gmail"
  | "whatsapp"
  | "webchat"
  | "voice"
  | "catalog"
  | "policies";
export type FeatureCardId = "inbox" | "extraction" | "rag" | "approval";

export interface ChannelBreakdownItem {
  id: string;
  label: string;
  value: number;
  color: string;
}

export interface ExtractionStatusItem {
  id: string;
  label: string;
  count: number;
  percent: number;
  color: string;
}

export interface RetainerSolutionShowcaseProps
  extends React.HTMLAttributes<HTMLElement> {
  /** Small uppercase eyebrow badge label */
  eyebrow?: string;
  /** Main display headline (supports \n line breaks) */
  heading?: string;
  /** Supporting subtitle copy below the headline */
  subtitle?: string;
  /** Central hub brand name */
  hubLabel?: string;
  /** Toggle animated light-beam pulses along SVG connector paths */
  animateBeams?: boolean;
  /** Color theme override; "auto" follows Tailwind dark: classes */
  theme?: ShowcaseTheme;
  /** Controlled active integration node */
  activeTool?: ChannelToolId | null;
  /** Callback fired when an integration node is selected */
  onToolSelect?: (tool: ChannelToolId | null) => void;
  /** Optional custom channel metrics for Card 1 */
  channelMetrics?: ChannelBreakdownItem[];
  /** Sample open enquiries count displayed in Card 1 */
  openEnquiries?: number;
  /** Sample quote total displayed in Card 4 */
  quoteTotal?: string;
  /** Reminder notice displayed in Card 4 */
  reminderText?: string;
  /** Sample buyer thread name displayed in Card 4 */
  buyerName?: string;
  /** Optional custom field extraction status breakdown for Card 2 */
  extractionStatuses?: ExtractionStatusItem[];
  /** Optional citation snippet displayed in Card 3 (RAG Policy Agent) */
  ragQuote?: string;
  /** Citation source label displayed in Card 3 */
  ragSource?: string;
}

const DEFAULT_CHANNEL_METRICS: ChannelBreakdownItem[] = [
  { id: "whatsapp", label: "WhatsApp", value: 14, color: "#7DA9F7" },
  { id: "gmail", label: "Gmail", value: 9, color: "#B884EB" },
  { id: "webchat", label: "Web Chat", value: 6, color: "#EE9777" },
  { id: "voice", label: "Voice", value: 4, color: "#E9CC65" },
];

const DEFAULT_EXTRACTION_STATUSES: ExtractionStatusItem[] = [
  { id: "product", label: "Product & GSM", count: 5, percent: 92, color: "#72A4F5" },
  { id: "sizes", label: "Size split", count: 2, percent: 84, color: "#B986EB" },
  { id: "stock", label: "Stock check", count: 500, percent: 100, color: "#4AD69D" },
  { id: "rates", label: "Tier rate", count: 1, percent: 78, color: "#E68D6A" },
];

const SMOOTH_EASE: [number, number, number, number] = [0.22, 1, 0.36, 1];

/* -------------------------------------------------------------------------- */
/* Channel & Input Brand Marks (Official Colors)                              */
/* -------------------------------------------------------------------------- */

function ChannelBadge({
  Icon,
  label,
}: {
  Icon: React.ComponentType<{ className?: string }>;
  label: string;
}) {
  return (
    <span className="inline-flex items-center gap-2.5 select-none">
      <Icon className="size-4.5 shrink-0" />
      <span className="text-[14.5px] font-medium tracking-[-0.02em] leading-none">
        {label}
      </span>
    </span>
  );
}

/** Half-filled droplet icon matching reference Card 1 */
function InboxDropletIcon({ className }: { className?: string }) {
  return (
    <svg
      width="17"
      height="17"
      viewBox="0 0 18 18"
      fill="none"
      aria-hidden="true"
      className={cn("shrink-0", className)}
    >
      <path
        d="M9 2.2C9 2.2 4 7.7 4 11.2C4 14 6.24 16.2 9 16.2C11.76 16.2 14 14 14 11.2C14 7.7 9 2.2 9 2.2Z"
        stroke="currentColor"
        strokeOpacity="0.32"
        strokeWidth="1.35"
        strokeLinejoin="round"
      />
      <path
        d="M5.15 11.7H12.85C12.55 13.65 10.95 15.1 9 15.1C7.05 15.1 5.45 13.65 5.15 11.7Z"
        fill="currentColor"
      />
    </svg>
  );
}

/** Clipboard with solid inner pencil icon matching reference Card 2 */
function ExtractionClipboardIcon({ className }: { className?: string }) {
  return (
    <svg
      width="17"
      height="17"
      viewBox="0 0 18 18"
      fill="none"
      aria-hidden="true"
      className={cn("shrink-0", className)}
    >
      <rect
        x="2.6"
        y="3.2"
        width="12.8"
        height="12.6"
        rx="2.6"
        stroke="currentColor"
        strokeOpacity="0.32"
        strokeWidth="1.3"
      />
      <path
        d="M6.8 3.2V2.4C6.8 2.07 7.07 1.8 7.4 1.8H10.6C10.93 1.8 11.2 2.07 11.2 2.4V3.2"
        stroke="currentColor"
        strokeOpacity="0.38"
        strokeWidth="1.25"
        strokeLinecap="round"
      />
      <path
        d="M10.95 6.35L12.15 7.55L7.95 11.75L6.2 12.25L6.7 10.5L10.95 6.35Z"
        fill="currentColor"
      />
    </svg>
  );
}

/** 2x2 grid icon with top-left solid square matching reference Card 4 */
function ApprovalGridIcon({ className }: { className?: string }) {
  return (
    <svg
      width="16"
      height="16"
      viewBox="0 0 18 18"
      fill="none"
      aria-hidden="true"
      className={cn("shrink-0", className)}
    >
      <rect x="2.2" y="2.2" width="5.6" height="5.6" rx="1.4" fill="currentColor" />
      <rect
        x="10.2"
        y="2.2"
        width="5.6"
        height="5.6"
        rx="1.4"
        stroke="currentColor"
        strokeOpacity="0.32"
        strokeWidth="1.3"
      />
      <rect
        x="2.2"
        y="10.2"
        width="5.6"
        height="5.6"
        rx="1.4"
        stroke="currentColor"
        strokeOpacity="0.32"
        strokeWidth="1.3"
      />
      <rect
        x="10.2"
        y="10.2"
        width="5.6"
        height="5.6"
        rx="1.4"
        stroke="currentColor"
        strokeOpacity="0.32"
        strokeWidth="1.3"
      />
    </svg>
  );
}

/* -------------------------------------------------------------------------- */
/* Main Component                                                             */
/* -------------------------------------------------------------------------- */

export const RetainerSolutionShowcase = React.forwardRef<
  HTMLElement,
  RetainerSolutionShowcaseProps
>(function RetainerSolutionShowcase(
  {
    eyebrow = "FEATURES & AGENTS",
    heading = "Connect every buyer channel,\nquote with verified rules",
    subtitle = "QuoteKnit brings messages, voice notes, catalogs, and policies into one hub — powered by extraction, hybrid RAG, and human-approved pricing.",
    hubLabel = "QuoteKnit",
    animateBeams = true,
    theme = "dark",
    activeTool: controlledTool,
    onToolSelect,
    channelMetrics = DEFAULT_CHANNEL_METRICS,
    openEnquiries = 33,
    quoteTotal = "$2,100",
    reminderText = "2-day follow-up armed",
    buyerName = "Al-Noor Apparel",
    extractionStatuses = DEFAULT_EXTRACTION_STATUSES,
    ragQuote = "Standard air dispatch for GCC orders leaves within 5 business days after approval.",
    ragSource = "Shipping_Policy_v1.pdf · p.2",
    className,
    ...rest
  },
  ref,
) {
  const uid = useId().replace(/:/g, "");
  const prefersReducedMotion = useReducedMotion();
  const shouldAnimate = animateBeams && !prefersReducedMotion;

  const [internalTool, setInternalTool] = useState<ChannelToolId | null>(null);
  const [hoveredTool, setHoveredTool] = useState<ChannelToolId | null>(null);
  const [hoveredCard, setHoveredCard] = useState<FeatureCardId | null>(null);
  const [hoveredChannelId, setHoveredChannelId] = useState<string | null>(null);
  const [hoveredStatusId, setHoveredStatusId] = useState<string | null>(null);

  const selectedTool =
    controlledTool !== undefined ? controlledTool : internalTool;
  const activeHighlightTool = hoveredTool ?? selectedTool;

  const handleToolClick = (tool: ChannelToolId) => {
    const next = selectedTool === tool ? null : tool;
    if (controlledTool === undefined) {
      setInternalTool(next);
    }
    onToolSelect?.(next);
  };

  const totalChannels = Math.max(
    1,
    channelMetrics.reduce((acc, item) => acc + Math.max(0, item.value), 0),
  );

  const headingLines = heading.split("\n");

  const isForcedDark = theme === "dark";
  const isForcedLight = theme === "light";

  const themeClass = (
    lightCls: string,
    darkCls: string,
    autoDarkCls: string,
  ) => {
    if (isForcedDark) return darkCls;
    if (isForcedLight) return lightCls;
    return `${lightCls} ${autoDarkCls}`;
  };

  const lineStrokeClass = themeClass(
    "stroke-[#DCDCE3]",
    "stroke-zinc-800",
    "dark:stroke-zinc-800",
  );
  const activeLineStrokeClass = themeClass(
    "stroke-[#18181F]",
    "stroke-zinc-200",
    "dark:stroke-zinc-200",
  );
  const nodeFillClass = themeClass(
    "fill-white stroke-[#CFCFD9]",
    "fill-black stroke-zinc-600",
    "dark:fill-black dark:stroke-zinc-600",
  );

  const toolCardBase = cn(
    "group relative z-10 flex h-[54px] w-full items-center justify-center rounded-[12px] border px-2.5 sm:px-4 transition-colors transition-shadow duration-200 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-offset-2",
    themeClass(
      "bg-white border-[#EBEBF0] text-[#1E1E24] shadow-[0_4px_14px_-4px_rgba(15,23,42,0.06)] hover:border-[#D4D4DE] focus-visible:ring-zinc-900",
      "bg-[#070709] border-white/[0.1] text-zinc-100 shadow-[inset_0_1px_0_rgba(255,255,255,0.06),0_6px_18px_-6px_rgba(0,0,0,0.8)] hover:border-white/[0.22] focus-visible:ring-zinc-200",
      "dark:bg-[#070709] dark:border-white/[0.1] dark:text-zinc-100 dark:hover:border-white/[0.22] dark:focus-visible:ring-zinc-200",
    ),
  );

  const toolCardSelected = themeClass(
    "border-[#18181F]/30 ring-2 ring-[#18181F]/10",
    "border-white/40 ring-2 ring-white/10 bg-[#0d0d11]",
    "dark:border-white/40 dark:ring-white/10 dark:bg-[#0d0d11]",
  );

  const getMeshStyle = (rgba: string): React.CSSProperties => ({
    backgroundImage: `linear-gradient(to right, ${rgba} 1px, transparent 1px), linear-gradient(to bottom, ${rgba} 1px, transparent 1px)`,
    backgroundSize: "5px 5px",
    maskImage:
      "linear-gradient(to bottom, transparent 0%, rgba(0,0,0,0.35) 30%, rgba(0,0,0,0.95) 100%)",
    WebkitMaskImage:
      "linear-gradient(to bottom, transparent 0%, rgba(0,0,0,0.35) 30%, rgba(0,0,0,0.95) 100%)",
  });

  const revealInitial = (y = 16, x = 0, scale = 1) =>
    prefersReducedMotion ? false : { opacity: 0, y, x, scale };

  const revealInView = { opacity: 1, y: 0, x: 0, scale: 1 };

  const pathRevealInitial = prefersReducedMotion
    ? false
    : { pathLength: 0, opacity: 0 };

  const pathRevealInView = { pathLength: 1, opacity: 1 };

  const viewOnce = { once: true, amount: "some" as const };

  const isLeftActive =
    activeHighlightTool === "gmail" ||
    activeHighlightTool === "whatsapp" ||
    activeHighlightTool === "webchat";
  const isRightActive =
    activeHighlightTool === "voice" ||
    activeHighlightTool === "catalog" ||
    activeHighlightTool === "policies";

  return (
    <section
      ref={ref}
      aria-labelledby={`${uid}-heading`}
      className={cn(
        "relative mx-auto w-full max-w-[1260px] overflow-hidden rounded-[28px] border px-5 py-10 sm:px-8 sm:py-12 lg:px-11 lg:py-14 font-sans antialiased transition-colors duration-200",
        themeClass(
          "bg-[#F6F6F8] border-[#EBEBF0] text-[#18181F] shadow-[0_18px_50px_-24px_rgba(15,23,42,0.12)]",
          "bg-black border-white/[0.08] text-zinc-100 shadow-[0_28px_80px_-24px_rgba(0,0,0,0.95)]",
          "dark:bg-black dark:border-white/[0.08] dark:text-zinc-100 dark:shadow-[0_28px_80px_-24px_rgba(0,0,0,0.95)]",
        ),
        className,
      )}
      {...rest}
    >
      {/* Subtle top specular rim */}
      <div
        aria-hidden="true"
        className={cn(
          "pointer-events-none absolute inset-x-0 top-0 h-px",
          themeClass(
            "bg-gradient-to-r from-transparent via-white to-transparent",
            "bg-gradient-to-r from-transparent via-white/18 to-transparent",
            "dark:bg-gradient-to-r dark:from-transparent dark:via-white/18 dark:to-transparent",
          ),
        )}
      />

      {/* Beat 1: Header Block */}
      <header className="mx-auto flex max-w-[700px] flex-col items-center text-center">
        {eyebrow && (
          <motion.div
            initial={revealInitial(10, 0, 0.94)}
            whileInView={revealInView}
            viewport={viewOnce}
            transition={{ duration: 0.45, ease: SMOOTH_EASE }}
            className={cn(
              "inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-[10px] font-semibold uppercase tracking-[0.09em]",
              themeClass(
                "bg-white border-[#ECECF1] text-[#555562] shadow-[0_2px_8px_rgba(15,23,42,0.05)]",
                "bg-white/[0.04] border-white/[0.12] text-zinc-300",
                "dark:bg-white/[0.04] dark:border-white/[0.12] dark:text-zinc-300",
              ),
            )}
          >
            <span
              aria-hidden="true"
              className={cn(
                "inline-flex h-3 w-3 items-center justify-center rounded-full",
                themeClass("bg-[#EAEAF0]", "bg-white/10", "dark:bg-white/10"),
              )}
            >
              <span
                className={cn(
                  "h-1.5 w-1.5 rounded-full",
                  themeClass("bg-[#18181F]", "bg-white", "dark:bg-white"),
                )}
              />
            </span>
            <span>{eyebrow}</span>
          </motion.div>
        )}

        <h2
          id={`${uid}-heading`}
          className={cn(
            "mt-4 text-[28px] font-semibold leading-[1.12] tracking-[-0.032em] sm:text-[38px] lg:text-[44px]",
            themeClass("text-[#18181F]", "text-white", "dark:text-white"),
          )}
        >
          {headingLines.map((line, idx) => (
            <motion.span
              key={idx}
              className="block"
              initial={
                prefersReducedMotion
                  ? false
                  : { opacity: 0, y: 16, filter: "blur(6px)" }
              }
              whileInView={{ opacity: 1, y: 0, filter: "blur(0px)" }}
              viewport={viewOnce}
              transition={{
                duration: 0.55,
                delay: 0.06 + idx * 0.08,
                ease: SMOOTH_EASE,
              }}
            >
              {line}
            </motion.span>
          ))}
        </h2>

        {subtitle && (
          <motion.p
            initial={revealInitial(12)}
            whileInView={revealInView}
            viewport={viewOnce}
            transition={{ duration: 0.5, delay: 0.18, ease: SMOOTH_EASE }}
            className={cn(
              "mt-3.5 max-w-[540px] text-[13.5px] leading-[1.55] sm:text-[15px]",
              themeClass("text-[#6E6E7A]", "text-zinc-400", "dark:text-zinc-400"),
            )}
          >
            {subtitle}
          </motion.p>
        )}
      </header>

      {/* Beat 2: 6-Node Integration Hub + Animated Beam Connectors */}
      <div className="relative mt-10 sm:mt-12">
        {/* Desktop XL SVG Connector Lines (6 nodes -> Hub -> 4 cards) */}
        <svg
          aria-hidden="true"
          viewBox="0 0 1168 296"
          fill="none"
          preserveAspectRatio="none"
          className="pointer-events-none absolute inset-x-0 top-0 hidden h-[296px] w-full xl:block"
        >
          {/* Left Top (Gmail) -> Left Junction */}
          <motion.path
            d="M 192 27 L 260 27 Q 274 27 274 41 L 274 106"
            initial={pathRevealInitial}
            whileInView={pathRevealInView}
            viewport={viewOnce}
            transition={{ duration: 0.55, delay: 0.25, ease: SMOOTH_EASE }}
            className={cn(
              "transition-colors duration-200",
              activeHighlightTool === "gmail"
                ? activeLineStrokeClass
                : lineStrokeClass,
            )}
            strokeWidth={activeHighlightTool === "gmail" ? 1.55 : 1.15}
          />
          {/* Left Mid (WhatsApp) -> Left Junction */}
          <motion.path
            d="M 192 106 L 274 106"
            initial={pathRevealInitial}
            whileInView={pathRevealInView}
            viewport={viewOnce}
            transition={{ duration: 0.45, delay: 0.3, ease: SMOOTH_EASE }}
            className={cn(
              "transition-colors duration-200",
              activeHighlightTool === "whatsapp"
                ? activeLineStrokeClass
                : lineStrokeClass,
            )}
            strokeWidth={activeHighlightTool === "whatsapp" ? 1.55 : 1.15}
          />
          {/* Left Bottom (Web Chat) -> Left Junction */}
          <motion.path
            d="M 192 185 L 260 185 Q 274 185 274 171 L 274 106"
            initial={pathRevealInitial}
            whileInView={pathRevealInView}
            viewport={viewOnce}
            transition={{ duration: 0.55, delay: 0.35, ease: SMOOTH_EASE }}
            className={cn(
              "transition-colors duration-200",
              activeHighlightTool === "webchat"
                ? activeLineStrokeClass
                : lineStrokeClass,
            )}
            strokeWidth={activeHighlightTool === "webchat" ? 1.55 : 1.15}
          />
          {/* Left Junction -> Center Hub */}
          <motion.path
            d="M 274 106 L 472 106"
            initial={pathRevealInitial}
            whileInView={pathRevealInView}
            viewport={viewOnce}
            transition={{ duration: 0.4, delay: 0.42, ease: SMOOTH_EASE }}
            className={cn(
              "transition-colors duration-200",
              isLeftActive ? activeLineStrokeClass : lineStrokeClass,
            )}
            strokeWidth={isLeftActive ? 1.55 : 1.15}
          />

          {/* Right Top (Voice Notes) -> Right Junction */}
          <motion.path
            d="M 976 27 L 908 27 Q 894 27 894 41 L 894 106"
            initial={pathRevealInitial}
            whileInView={pathRevealInView}
            viewport={viewOnce}
            transition={{ duration: 0.55, delay: 0.25, ease: SMOOTH_EASE }}
            className={cn(
              "transition-colors duration-200",
              activeHighlightTool === "voice"
                ? activeLineStrokeClass
                : lineStrokeClass,
            )}
            strokeWidth={activeHighlightTool === "voice" ? 1.55 : 1.15}
          />
          {/* Right Mid (Catalog CSV) -> Right Junction */}
          <motion.path
            d="M 976 106 L 894 106"
            initial={pathRevealInitial}
            whileInView={pathRevealInView}
            viewport={viewOnce}
            transition={{ duration: 0.45, delay: 0.3, ease: SMOOTH_EASE }}
            className={cn(
              "transition-colors duration-200",
              activeHighlightTool === "catalog"
                ? activeLineStrokeClass
                : lineStrokeClass,
            )}
            strokeWidth={activeHighlightTool === "catalog" ? 1.55 : 1.15}
          />
          {/* Right Bottom (PDF Policies) -> Right Junction */}
          <motion.path
            d="M 976 185 L 908 185 Q 894 185 894 171 L 894 106"
            initial={pathRevealInitial}
            whileInView={pathRevealInView}
            viewport={viewOnce}
            transition={{ duration: 0.55, delay: 0.35, ease: SMOOTH_EASE }}
            className={cn(
              "transition-colors duration-200",
              activeHighlightTool === "policies"
                ? activeLineStrokeClass
                : lineStrokeClass,
            )}
            strokeWidth={activeHighlightTool === "policies" ? 1.55 : 1.15}
          />
          {/* Right Junction -> Center Hub */}
          <motion.path
            d="M 894 106 L 696 106"
            initial={pathRevealInitial}
            whileInView={pathRevealInView}
            viewport={viewOnce}
            transition={{ duration: 0.4, delay: 0.42, ease: SMOOTH_EASE }}
            className={cn(
              "transition-colors duration-200",
              isRightActive ? activeLineStrokeClass : lineStrokeClass,
            )}
            strokeWidth={isRightActive ? 1.55 : 1.15}
          />

          {/* Center Hub -> Bottom Distribution Bus */}
          <motion.path
            d="M 584 140 L 584 240"
            initial={pathRevealInitial}
            whileInView={pathRevealInView}
            viewport={viewOnce}
            transition={{ duration: 0.4, delay: 0.45, ease: SMOOTH_EASE }}
            className={cn(
              "transition-colors duration-200",
              hoveredCard || activeHighlightTool
                ? activeLineStrokeClass
                : lineStrokeClass,
            )}
            strokeWidth={hoveredCard || activeHighlightTool ? 1.45 : 1.15}
          />

          {/* Bottom Bus -> Card 1 (Unified Inbox) */}
          <motion.path
            d="M 584 240 L 153 240 Q 139 240 139 254 L 139 296"
            initial={pathRevealInitial}
            whileInView={pathRevealInView}
            viewport={viewOnce}
            transition={{ duration: 0.55, delay: 0.52, ease: SMOOTH_EASE }}
            className={cn(
              "transition-colors duration-200",
              hoveredCard === "inbox" ? activeLineStrokeClass : lineStrokeClass,
            )}
            strokeWidth={hoveredCard === "inbox" ? 1.55 : 1.15}
          />
          {/* Bottom Bus -> Card 2 (Extraction & Pricing) */}
          <motion.path
            d="M 584 240 L 450 240 Q 436 240 436 254 L 436 296"
            initial={pathRevealInitial}
            whileInView={pathRevealInView}
            viewport={viewOnce}
            transition={{ duration: 0.5, delay: 0.54, ease: SMOOTH_EASE }}
            className={cn(
              "transition-colors duration-200",
              hoveredCard === "extraction"
                ? activeLineStrokeClass
                : lineStrokeClass,
            )}
            strokeWidth={hoveredCard === "extraction" ? 1.55 : 1.15}
          />
          {/* Bottom Bus -> Card 3 (RAG Policy Agent) */}
          <motion.path
            d="M 584 240 L 719 240 Q 733 240 733 254 L 733 296"
            initial={pathRevealInitial}
            whileInView={pathRevealInView}
            viewport={viewOnce}
            transition={{ duration: 0.5, delay: 0.54, ease: SMOOTH_EASE }}
            className={cn(
              "transition-colors duration-200",
              hoveredCard === "rag" ? activeLineStrokeClass : lineStrokeClass,
            )}
            strokeWidth={hoveredCard === "rag" ? 1.55 : 1.15}
          />
          {/* Bottom Bus -> Card 4 (Approval & Follow-Ups) */}
          <motion.path
            d="M 584 240 L 1016 240 Q 1030 240 1030 254 L 1030 296"
            initial={pathRevealInitial}
            whileInView={pathRevealInView}
            viewport={viewOnce}
            transition={{ duration: 0.55, delay: 0.52, ease: SMOOTH_EASE }}
            className={cn(
              "transition-colors duration-200",
              hoveredCard === "approval"
                ? activeLineStrokeClass
                : lineStrokeClass,
            )}
            strokeWidth={hoveredCard === "approval" ? 1.55 : 1.15}
          />

          {/* Continuous Animated Colored Data Beams */}
          {shouldAnimate && (
            <>
              <motion.path
                d="M 192 27 L 260 27 Q 274 27 274 41 L 274 106 L 472 106"
                stroke="#EA4335"
                strokeWidth="1.9"
                strokeLinecap="round"
                initial={{ pathLength: 0.14, pathOffset: 0, opacity: 0 }}
                animate={{
                  pathOffset: [0, 1],
                  opacity: [0, 0.95, 0.95, 0],
                }}
                transition={{
                  duration: 2.6,
                  delay: 0.7,
                  repeat: Infinity,
                  repeatDelay: 1.5,
                  ease: "easeInOut",
                }}
              />
              <motion.path
                d="M 192 106 L 472 106"
                stroke="#25D366"
                strokeWidth="1.9"
                strokeLinecap="round"
                initial={{ pathLength: 0.18, pathOffset: 0, opacity: 0 }}
                animate={{
                  pathOffset: [0, 1],
                  opacity: [0, 0.95, 0.95, 0],
                }}
                transition={{
                  duration: 2.4,
                  delay: 1.35,
                  repeat: Infinity,
                  repeatDelay: 1.6,
                  ease: "easeInOut",
                }}
              />
              <motion.path
                d="M 192 185 L 260 185 Q 274 185 274 171 L 274 106 L 472 106"
                stroke="#38BDF8"
                strokeWidth="1.9"
                strokeLinecap="round"
                initial={{ pathLength: 0.14, pathOffset: 0, opacity: 0 }}
                animate={{
                  pathOffset: [0, 1],
                  opacity: [0, 0.95, 0.95, 0],
                }}
                transition={{
                  duration: 2.6,
                  delay: 2.0,
                  repeat: Infinity,
                  repeatDelay: 1.5,
                  ease: "easeInOut",
                }}
              />
              <motion.path
                d="M 976 27 L 908 27 Q 894 27 894 41 L 894 106 L 696 106"
                stroke="#8B5CF6"
                strokeWidth="1.9"
                strokeLinecap="round"
                initial={{ pathLength: 0.14, pathOffset: 0, opacity: 0 }}
                animate={{
                  pathOffset: [0, 1],
                  opacity: [0, 0.95, 0.95, 0],
                }}
                transition={{
                  duration: 2.6,
                  delay: 1.0,
                  repeat: Infinity,
                  repeatDelay: 1.5,
                  ease: "easeInOut",
                }}
              />
              <motion.path
                d="M 976 106 L 696 106"
                stroke="#0F9D58"
                strokeWidth="1.9"
                strokeLinecap="round"
                initial={{ pathLength: 0.18, pathOffset: 0, opacity: 0 }}
                animate={{
                  pathOffset: [0, 1],
                  opacity: [0, 0.95, 0.95, 0],
                }}
                transition={{
                  duration: 2.4,
                  delay: 1.7,
                  repeat: Infinity,
                  repeatDelay: 1.6,
                  ease: "easeInOut",
                }}
              />
              <motion.path
                d="M 976 185 L 908 185 Q 894 185 894 171 L 894 106 L 696 106"
                stroke="#EF4444"
                strokeWidth="1.9"
                strokeLinecap="round"
                initial={{ pathLength: 0.14, pathOffset: 0, opacity: 0 }}
                animate={{
                  pathOffset: [0, 1],
                  opacity: [0, 0.95, 0.95, 0],
                }}
                transition={{
                  duration: 2.6,
                  delay: 2.35,
                  repeat: Infinity,
                  repeatDelay: 1.5,
                  ease: "easeInOut",
                }}
              />

              {/* Outgoing hub pulses to the 4 agent/feature cards */}
              <motion.path
                d="M 584 140 L 584 240 L 153 240 Q 139 240 139 254 L 139 296"
                stroke="#B884EB"
                strokeWidth="1.9"
                strokeLinecap="round"
                initial={{ pathLength: 0.14, pathOffset: 0, opacity: 0 }}
                animate={{
                  pathOffset: [0, 1],
                  opacity: [0, 0.9, 0.9, 0],
                }}
                transition={{
                  duration: 2.4,
                  delay: 2.6,
                  repeat: Infinity,
                  repeatDelay: 1.8,
                  ease: "easeInOut",
                }}
              />
              <motion.path
                d="M 584 140 L 584 240 L 450 240 Q 436 240 436 254 L 436 296"
                stroke="#72A4F5"
                strokeWidth="1.9"
                strokeLinecap="round"
                initial={{ pathLength: 0.16, pathOffset: 0, opacity: 0 }}
                animate={{
                  pathOffset: [0, 1],
                  opacity: [0, 0.9, 0.9, 0],
                }}
                transition={{
                  duration: 2.1,
                  delay: 2.95,
                  repeat: Infinity,
                  repeatDelay: 2.0,
                  ease: "easeInOut",
                }}
              />
              <motion.path
                d="M 584 140 L 584 240 L 719 240 Q 733 240 733 254 L 733 296"
                stroke="#34D399"
                strokeWidth="1.9"
                strokeLinecap="round"
                initial={{ pathLength: 0.16, pathOffset: 0, opacity: 0 }}
                animate={{
                  pathOffset: [0, 1],
                  opacity: [0, 0.95, 0.95, 0],
                }}
                transition={{
                  duration: 2.1,
                  delay: 3.15,
                  repeat: Infinity,
                  repeatDelay: 2.0,
                  ease: "easeInOut",
                }}
              />
              <motion.path
                d="M 584 140 L 584 240 L 1016 240 Q 1030 240 1030 254 L 1030 296"
                stroke="#E68D6A"
                strokeWidth="1.9"
                strokeLinecap="round"
                initial={{ pathLength: 0.14, pathOffset: 0, opacity: 0 }}
                animate={{
                  pathOffset: [0, 1],
                  opacity: [0, 0.9, 0.9, 0],
                }}
                transition={{
                  duration: 2.4,
                  delay: 3.4,
                  repeat: Infinity,
                  repeatDelay: 1.8,
                  ease: "easeInOut",
                }}
              />
            </>
          )}

          {/* Junction Nodes */}
          <motion.circle
            cx="274"
            cy="106"
            r="3.2"
            initial={prefersReducedMotion ? false : { opacity: 0, scale: 0 }}
            whileInView={{ opacity: 1, scale: 1 }}
            viewport={viewOnce}
            transition={{ duration: 0.3, delay: 0.48, ease: SMOOTH_EASE }}
            className={nodeFillClass}
            strokeWidth="1.2"
          />
          <motion.circle
            cx="894"
            cy="106"
            r="3.2"
            initial={prefersReducedMotion ? false : { opacity: 0, scale: 0 }}
            whileInView={{ opacity: 1, scale: 1 }}
            viewport={viewOnce}
            transition={{ duration: 0.3, delay: 0.48, ease: SMOOTH_EASE }}
            className={nodeFillClass}
            strokeWidth="1.2"
          />
          <motion.circle
            cx="584"
            cy="240"
            r="3.2"
            initial={prefersReducedMotion ? false : { opacity: 0, scale: 0 }}
            whileInView={{ opacity: 1, scale: 1 }}
            viewport={viewOnce}
            transition={{ duration: 0.3, delay: 0.56, ease: SMOOTH_EASE }}
            className={nodeFillClass}
            strokeWidth="1.2"
          />
        </svg>

        {/* Top Integration Row: 3 Left | Center Hub | 3 Right */}
        <div className="relative z-10 grid grid-cols-1 items-center gap-4 md:grid-cols-[192px_1fr_192px] md:gap-4 xl:h-[212px] xl:gap-0">
          {/* Left Stack: Buyer Channels */}
          <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-3 md:flex md:flex-col md:justify-between md:gap-[25px]">
            <motion.div
              initial={revealInitial(0, -16)}
              whileInView={revealInView}
              viewport={viewOnce}
              transition={{ duration: 0.45, delay: 0.2, ease: SMOOTH_EASE }}
            >
              <button
                type="button"
                aria-pressed={selectedTool === "gmail"}
                onClick={() => handleToolClick("gmail")}
                onMouseEnter={() => setHoveredTool("gmail")}
                onMouseLeave={() => setHoveredTool(null)}
                className={cn(
                  toolCardBase,
                  selectedTool === "gmail" && toolCardSelected,
                )}
              >
                <ChannelBadge Icon={GmailColorIcon} label="Gmail" />
              </button>
            </motion.div>

            <motion.div
              initial={revealInitial(0, -16)}
              whileInView={revealInView}
              viewport={viewOnce}
              transition={{ duration: 0.45, delay: 0.26, ease: SMOOTH_EASE }}
            >
              <button
                type="button"
                aria-pressed={selectedTool === "whatsapp"}
                onClick={() => handleToolClick("whatsapp")}
                onMouseEnter={() => setHoveredTool("whatsapp")}
                onMouseLeave={() => setHoveredTool(null)}
                className={cn(
                  toolCardBase,
                  selectedTool === "whatsapp" && toolCardSelected,
                )}
              >
                <ChannelBadge Icon={WhatsAppColorIcon} label="WhatsApp" />
              </button>
            </motion.div>

            <motion.div
              initial={revealInitial(0, -16)}
              whileInView={revealInView}
              viewport={viewOnce}
              transition={{ duration: 0.45, delay: 0.32, ease: SMOOTH_EASE }}
              className="col-span-2 sm:col-span-1"
            >
              <button
                type="button"
                aria-pressed={selectedTool === "webchat"}
                onClick={() => handleToolClick("webchat")}
                onMouseEnter={() => setHoveredTool("webchat")}
                onMouseLeave={() => setHoveredTool(null)}
                className={cn(
                  toolCardBase,
                  selectedTool === "webchat" && toolCardSelected,
                )}
              >
                <ChannelBadge Icon={WebChatColorIcon} label="Web Chat" />
              </button>
            </motion.div>
          </div>

          {/* Center Hub Pill: QuoteKnit */}
          <div className="flex items-center justify-center py-3 md:py-0">
            <motion.div
              initial={revealInitial(8, 0, 0.9)}
              whileInView={revealInView}
              viewport={viewOnce}
              transition={{ duration: 0.5, delay: 0.16, ease: SMOOTH_EASE }}
            >
              <motion.div
                animate={
                  activeHighlightTool && !prefersReducedMotion
                    ? { scale: 1.03 }
                    : { scale: 1 }
                }
                transition={{ duration: 0.22, ease: SMOOTH_EASE }}
                className={cn(
                  "rounded-full p-[6px] transition-shadow duration-300",
                  themeClass(
                    "bg-white/95 border border-white shadow-[0_18px_36px_-8px_rgba(15,23,42,0.22)]",
                    "bg-white/[0.06] border border-white/[0.18] shadow-[0_0_50px_rgba(255,255,255,0.12),0_18px_36px_-8px_rgba(0,0,0,0.85)]",
                    "dark:bg-white/[0.06] dark:border-white/[0.18] dark:shadow-[0_0_50px_rgba(255,255,255,0.12)]",
                  ),
                )}
              >
                <div
                  className={cn(
                    "flex items-center justify-center gap-3 rounded-full px-7 py-3.5",
                    "bg-gradient-to-b from-[#232329] via-[#121216] to-[#08080a] text-white",
                    "shadow-[inset_0_1px_1px_rgba(255,255,255,0.28),inset_0_-2px_6px_rgba(0,0,0,0.75)]",
                  )}
                >
                  <EnquiryOSIcon className="size-5.5 text-white" />
                  <span className="text-[19px] font-semibold tracking-[-0.025em] leading-none">
                    {hubLabel}
                  </span>
                </div>
              </motion.div>
            </motion.div>
          </div>

          {/* Right Stack: Inputs & Knowledge Sources */}
          <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-3 md:flex md:flex-col md:justify-between md:gap-[25px]">
            <motion.div
              initial={revealInitial(0, 16)}
              whileInView={revealInView}
              viewport={viewOnce}
              transition={{ duration: 0.45, delay: 0.2, ease: SMOOTH_EASE }}
            >
              <button
                type="button"
                aria-pressed={selectedTool === "voice"}
                onClick={() => handleToolClick("voice")}
                onMouseEnter={() => setHoveredTool("voice")}
                onMouseLeave={() => setHoveredTool(null)}
                className={cn(
                  toolCardBase,
                  selectedTool === "voice" && toolCardSelected,
                )}
              >
                <ChannelBadge Icon={VoiceColorIcon} label="Voice Notes" />
              </button>
            </motion.div>

            <motion.div
              initial={revealInitial(0, 16)}
              whileInView={revealInView}
              viewport={viewOnce}
              transition={{ duration: 0.45, delay: 0.26, ease: SMOOTH_EASE }}
            >
              <button
                type="button"
                aria-pressed={selectedTool === "catalog"}
                onClick={() => handleToolClick("catalog")}
                onMouseEnter={() => setHoveredTool("catalog")}
                onMouseLeave={() => setHoveredTool(null)}
                className={cn(
                  toolCardBase,
                  selectedTool === "catalog" && toolCardSelected,
                )}
              >
                <ChannelBadge Icon={SheetsColorIcon} label="Catalog CSV" />
              </button>
            </motion.div>

            <motion.div
              initial={revealInitial(0, 16)}
              whileInView={revealInView}
              viewport={viewOnce}
              transition={{ duration: 0.45, delay: 0.32, ease: SMOOTH_EASE }}
              className="col-span-2 sm:col-span-1"
            >
              <button
                type="button"
                aria-pressed={selectedTool === "policies"}
                onClick={() => handleToolClick("policies")}
                onMouseEnter={() => setHoveredTool("policies")}
                onMouseLeave={() => setHoveredTool(null)}
                className={cn(
                  toolCardBase,
                  selectedTool === "policies" && toolCardSelected,
                )}
              >
                <ChannelBadge Icon={PdfColorIcon} label="PDF Policies" />
              </button>
            </motion.div>
          </div>
        </div>

        {/* Beat 3: Bottom 4 Agent & Feature Cards */}
        <div className="mt-8 grid grid-cols-1 gap-5 md:grid-cols-2 xl:mt-[84px] xl:grid-cols-4">
          {/* ============================================================== */}
          {/* CARD 1: Unified Inbox (Lavender)                               */}
          {/* ============================================================== */}
          <motion.article
            initial={revealInitial(24, 0, 0.98)}
            whileInView={revealInView}
            viewport={viewOnce}
            transition={{ duration: 0.55, delay: 0.38, ease: SMOOTH_EASE }}
            onMouseEnter={() => setHoveredCard("inbox")}
            onMouseLeave={() => setHoveredCard(null)}
            className={cn(
              "group relative flex h-[404px] flex-col overflow-hidden rounded-[20px] border transition-shadow duration-300",
              themeClass(
                "border-white bg-gradient-to-b from-[#F7F1FC] via-[#F2E9F9] to-[#E9DDF5]",
                "border-white/[0.1] bg-gradient-to-b from-[#1e1529] via-[#120d19] to-[#07050a] shadow-[0_18px_40px_-14px_rgba(0,0,0,0.9)] hover:border-purple-300/25",
                "dark:border-white/[0.1] dark:bg-gradient-to-b dark:from-[#1e1529] dark:via-[#120d19] dark:to-[#07050a]",
              ),
            )}
          >
            <div
              aria-hidden="true"
              className="pointer-events-none absolute inset-0"
              style={getMeshStyle("rgba(165, 130, 225, 0.1)")}
            />

            <div className="relative z-10 px-5 pt-6">
              <div className="flex items-center gap-2">
                <InboxDropletIcon
                  className={themeClass(
                    "text-[#23232B]",
                    "text-purple-200",
                    "dark:text-purple-200",
                  )}
                />
                <h3
                  className={cn(
                    "text-[15.5px] font-semibold tracking-[-0.02em]",
                    themeClass("text-[#18181F]", "text-white", "dark:text-white"),
                  )}
                >
                  Unified Inbox
                </h3>
              </div>
              <p
                className={cn(
                  "mt-2 text-[12.5px] leading-[1.48]",
                  themeClass("text-[#5F5E6B]", "text-zinc-400", "dark:text-zinc-400"),
                )}
              >
                Every Gmail, WhatsApp, chat, and voice request arrives in one
                thread.
              </p>
            </div>

            <div className="relative z-10 mt-auto h-[264px] w-full">
              <div
                className={cn(
                  "absolute bottom-5 left-4 right-4 z-10 rounded-[16px] border p-[4px]",
                  themeClass(
                    "bg-white/45 border-white/80",
                    "bg-white/[0.04] border-white/[0.08]",
                    "dark:bg-white/[0.04] dark:border-white/[0.08]",
                  ),
                )}
              >
                <div
                  className={cn(
                    "rounded-[12px] border px-3.5 py-4",
                    themeClass(
                      "bg-white/95 border-[#EFEAF6]",
                      "bg-[#09090d]/95 border-white/[0.08]",
                      "dark:bg-[#09090d]/95 dark:border-white/[0.08]",
                    ),
                  )}
                >
                  <div className="text-[11px] font-medium text-zinc-300">
                    Channels
                  </div>

                  <motion.div
                    initial={prefersReducedMotion ? false : { scaleX: 0 }}
                    whileInView={{ scaleX: 1 }}
                    viewport={viewOnce}
                    transition={{
                      duration: 0.65,
                      delay: 0.55,
                      ease: SMOOTH_EASE,
                    }}
                    style={{ transformOrigin: "left center" }}
                    className="isolate mt-3 flex h-[16px] w-full overflow-hidden rounded-[4px] bg-white/[0.06]"
                  >
                    {channelMetrics.map((seg, idx) => {
                      const widthPct =
                        (Math.max(0, seg.value) / totalChannels) * 100;
                      const dimmed =
                        hoveredChannelId !== null && hoveredChannelId !== seg.id;
                      return (
                        <div
                          key={seg.id}
                          onMouseEnter={() => setHoveredChannelId(seg.id)}
                          onMouseLeave={() => setHoveredChannelId(null)}
                          style={{
                            width: `${widthPct}%`,
                            backgroundColor: seg.color,
                          }}
                          className={cn(
                            "relative h-full cursor-pointer transition-opacity duration-200",
                            idx === 0 && "z-20 rounded-r-full",
                            idx === 1 && "-ml-2 pl-2 z-10",
                            dimmed ? "opacity-35" : "opacity-100",
                          )}
                          title={`${seg.label}: ${seg.value}`}
                        />
                      );
                    })}
                  </motion.div>

                  <div className="mt-4 grid grid-cols-4 gap-1.5">
                    {channelMetrics.map((metric) => {
                      const active = hoveredChannelId === metric.id;
                      return (
                        <div
                          key={metric.id}
                          onMouseEnter={() => setHoveredChannelId(metric.id)}
                          onMouseLeave={() => setHoveredChannelId(null)}
                          className="cursor-pointer"
                        >
                          <div
                            className={cn(
                              "text-[20px] font-light leading-none tracking-[-0.03em] tabular-nums transition-colors duration-200",
                              active ? "text-white" : "text-zinc-200",
                            )}
                          >
                            {metric.value}
                          </div>
                          <div className="mt-1.5 truncate text-[9px] leading-tight text-zinc-400">
                            {metric.label}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </div>
              </div>

              <motion.div
                initial={revealInitial(16, 0, 0.96)}
                whileInView={revealInView}
                viewport={viewOnce}
                transition={{ duration: 0.5, delay: 0.52, ease: SMOOTH_EASE }}
                className="absolute right-4 top-5 z-30 w-[128px]"
              >
                <div className="rounded-[14px] border border-white/[0.14] bg-black/85 px-3.5 py-3 shadow-[0_16px_36px_-8px_rgba(0,0,0,0.85)] backdrop-blur-xl transition-transform duration-200 group-hover:-translate-y-1">
                  <div className="text-[9.5px] font-medium text-zinc-300">
                    Open RFQs
                  </div>
                  <div className="mt-1.5 flex items-baseline gap-1">
                    <span className="text-[32px] font-light leading-none tracking-[-0.045em] text-white tabular-nums">
                      {openEnquiries}
                    </span>
                  </div>
                  <div className="mt-2 text-[9px] text-zinc-400">
                    Sample view
                  </div>
                </div>
              </motion.div>
            </div>
          </motion.article>

          {/* ============================================================== */}
          {/* CARD 2: Extraction & Pricing (Sky Blue)                        */}
          {/* ============================================================== */}
          <motion.article
            initial={revealInitial(24, 0, 0.98)}
            whileInView={revealInView}
            viewport={viewOnce}
            transition={{ duration: 0.55, delay: 0.45, ease: SMOOTH_EASE }}
            onMouseEnter={() => setHoveredCard("extraction")}
            onMouseLeave={() => setHoveredCard(null)}
            className={cn(
              "group relative flex h-[404px] flex-col overflow-hidden rounded-[20px] border transition-shadow duration-300",
              themeClass(
                "border-white bg-gradient-to-b from-[#EDF6FE] via-[#E5F1FC] to-[#DCEAFB]",
                "border-white/[0.1] bg-gradient-to-b from-[#112036] via-[#0b1421] to-[#06090f] shadow-[0_18px_40px_-14px_rgba(0,0,0,0.9)] hover:border-sky-300/25",
                "dark:border-white/[0.1] dark:bg-gradient-to-b dark:from-[#112036] dark:via-[#0b1421] dark:to-[#06090f]",
              ),
            )}
          >
            <div
              aria-hidden="true"
              className="pointer-events-none absolute inset-0"
              style={getMeshStyle("rgba(90, 150, 235, 0.1)")}
            />

            <div className="relative z-10 px-5 pt-6">
              <div className="flex items-center gap-2">
                <ExtractionClipboardIcon
                  className={themeClass(
                    "text-[#23232B]",
                    "text-sky-200",
                    "dark:text-sky-200",
                  )}
                />
                <h3
                  className={cn(
                    "text-[15.5px] font-semibold tracking-[-0.02em]",
                    themeClass("text-[#18181F]", "text-white", "dark:text-white"),
                  )}
                >
                  Spec &amp; Quote Agent
                </h3>
              </div>
              <p
                className={cn(
                  "mt-2 text-[12.5px] leading-[1.48]",
                  themeClass("text-[#5F5E6B]", "text-zinc-400", "dark:text-zinc-400"),
                )}
              >
                Pulls specs, sizes, and deadlines — checks catalog rates and
                stock.
              </p>
            </div>

            <div className="relative z-10 mt-auto h-[264px] w-full">
              <div className="absolute inset-x-0 bottom-0 z-10 h-[76px] border-t border-white/[0.08] bg-black/55 px-4 pt-2 text-[9.5px] text-zinc-400">
                <div className="divide-y divide-white/[0.06]">
                  <div className="flex items-center justify-between py-2">
                    <span className="truncate pr-2 font-medium text-zinc-200">
                      Cotton T-Shirt · 220 GSM
                    </span>
                    <span className="shrink-0 text-sky-300">Matched</span>
                  </div>
                  <div className="flex items-center justify-between py-2">
                    <span className="truncate pr-2 font-medium text-zinc-200">
                      200 M · 300 L · $4.20/pc
                    </span>
                    <span className="shrink-0 text-emerald-300">In stock</span>
                  </div>
                </div>
              </div>

              <motion.div
                initial={revealInitial(16, 0, 0.96)}
                whileInView={revealInView}
                viewport={viewOnce}
                transition={{ duration: 0.5, delay: 0.58, ease: SMOOTH_EASE }}
                className="absolute inset-x-4 top-2 z-30"
              >
                <div className="rounded-[14px] border border-white/[0.14] bg-[#0a0c12]/95 px-4 py-3 shadow-[0_16px_36px_-8px_rgba(0,0,0,0.85)] backdrop-blur-md transition-transform duration-200 group-hover:-translate-y-1">
                  <div className="text-[11px] font-semibold tracking-[-0.015em] text-zinc-100">
                    Fields verified
                  </div>
                  <div className="mt-2 space-y-1.5">
                    {extractionStatuses.map((status, idx) => {
                      const isDimmed =
                        hoveredStatusId !== null && hoveredStatusId !== status.id;
                      return (
                        <div
                          key={status.id}
                          onMouseEnter={() => setHoveredStatusId(status.id)}
                          onMouseLeave={() => setHoveredStatusId(null)}
                          className={cn(
                            "cursor-pointer transition-opacity duration-150",
                            isDimmed ? "opacity-45" : "opacity-100",
                          )}
                        >
                          <div className="text-[9px] font-medium leading-none text-zinc-300">
                            {status.label}
                          </div>
                          <div className="mt-1.5 flex items-center gap-2">
                            <div className="h-[4.5px] flex-1 overflow-hidden rounded-full bg-white/[0.08]">
                              <motion.div
                                initial={
                                  prefersReducedMotion
                                    ? { width: `${status.percent}%` }
                                    : { width: "0%" }
                                }
                                whileInView={{ width: `${status.percent}%` }}
                                viewport={viewOnce}
                                transition={{
                                  duration: 0.7,
                                  delay: 0.62 + idx * 0.08,
                                  ease: SMOOTH_EASE,
                                }}
                                style={{ backgroundColor: status.color }}
                                className="h-full rounded-full"
                              />
                            </div>
                            <span className="w-6 text-right text-[8.5px] font-medium text-zinc-400 tabular-nums">
                              {status.count}
                            </span>
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </div>
              </motion.div>
            </div>
          </motion.article>

          {/* ============================================================== */}
          {/* CARD 3: RAG Policy Agent (Emerald / Teal — NEW 4th card)       */}
          {/* ============================================================== */}
          <motion.article
            initial={revealInitial(24, 0, 0.98)}
            whileInView={revealInView}
            viewport={viewOnce}
            transition={{ duration: 0.55, delay: 0.52, ease: SMOOTH_EASE }}
            onMouseEnter={() => setHoveredCard("rag")}
            onMouseLeave={() => setHoveredCard(null)}
            className={cn(
              "group relative flex h-[404px] flex-col overflow-hidden rounded-[20px] border transition-shadow duration-300",
              themeClass(
                "border-white bg-gradient-to-b from-[#ECFAF4] via-[#E2F5EC] to-[#D4EFE3]",
                "border-white/[0.1] bg-gradient-to-b from-[#0d241c] via-[#081712] to-[#050b09] shadow-[0_18px_40px_-14px_rgba(0,0,0,0.9)] hover:border-emerald-300/25",
                "dark:border-white/[0.1] dark:bg-gradient-to-b dark:from-[#0d241c] dark:via-[#081712] dark:to-[#050b09]",
              ),
            )}
          >
            <div
              aria-hidden="true"
              className="pointer-events-none absolute inset-0"
              style={getMeshStyle("rgba(60, 195, 145, 0.1)")}
            />

            <div className="relative z-10 px-5 pt-6">
              <div className="flex items-center gap-2">
                <ShieldCheck
                  className={cn(
                    "size-[17px] shrink-0",
                    themeClass(
                      "text-[#23232B]",
                      "text-emerald-300",
                      "dark:text-emerald-300",
                    ),
                  )}
                />
                <h3
                  className={cn(
                    "text-[15.5px] font-semibold tracking-[-0.02em]",
                    themeClass("text-[#18181F]", "text-white", "dark:text-white"),
                  )}
                >
                  RAG Policy Agent
                </h3>
              </div>
              <p
                className={cn(
                  "mt-2 text-[12.5px] leading-[1.48]",
                  themeClass("text-[#5F5E6B]", "text-zinc-400", "dark:text-zinc-400"),
                )}
              >
                Answers shipping, MOQ, and terms using hybrid search with page
                citations.
              </p>
            </div>

            <div className="relative z-10 mt-auto h-[264px] w-full">
              {/* Background Indexed Sources List */}
              <div className="absolute inset-x-0 bottom-0 z-10 h-[126px] border-t border-white/[0.08] bg-black/55 px-4 pt-3 text-[9.5px] text-zinc-400">
                <div className="flex items-center justify-between text-[7.5px] font-medium uppercase tracking-[0.06em] opacity-65">
                  <span>Indexed Sources</span>
                  <span>Mode</span>
                </div>
                <div className="mt-2 divide-y divide-white/[0.06]">
                  <div className="flex items-center justify-between py-2">
                    <span className="inline-flex items-center gap-1.5 text-zinc-200">
                      <PdfColorIcon className="size-3.5" />
                      <span>Shipping_Policy_v1.pdf</span>
                    </span>
                    <span className="text-emerald-300">Cited</span>
                  </div>
                  <div className="flex items-center justify-between py-2">
                    <span className="inline-flex items-center gap-1.5 text-zinc-200">
                      <PdfColorIcon className="size-3.5" />
                      <span>MOQ_Terms_2027.pdf</span>
                    </span>
                    <span className="text-zinc-400">Indexed</span>
                  </div>
                  <div className="flex items-center justify-between py-2">
                    <span className="inline-flex items-center gap-1.5 text-zinc-200">
                      <FileText className="size-3.5 text-emerald-300" />
                      <span>Sample_Policy.txt</span>
                    </span>
                    <span className="text-zinc-400">Ready</span>
                  </div>
                </div>
              </div>

              {/* Floating Grounded Citation Popover */}
              <motion.div
                initial={revealInitial(16, 0, 0.96)}
                whileInView={revealInView}
                viewport={viewOnce}
                transition={{ duration: 0.5, delay: 0.64, ease: SMOOTH_EASE }}
                className="absolute left-4 right-4 top-2 z-30"
              >
                <div className="rounded-[14px] border border-emerald-400/20 bg-[#060f0c]/95 px-3.5 py-3 shadow-[0_16px_36px_-8px_rgba(0,0,0,0.85)] backdrop-blur-xl transition-transform duration-200 group-hover:-translate-y-1">
                  <div className="flex items-center justify-between gap-2">
                    <span className="inline-flex items-center gap-1.5 text-[9.5px] font-medium text-emerald-300">
                      <CheckCircle2 className="size-3" />
                      <span>Grounded answer</span>
                    </span>
                    <span className="text-[8.5px] text-zinc-500">
                      Vector + BM25
                    </span>
                  </div>
                  <p className="mt-2 text-[10.5px] leading-[1.42] text-zinc-200">
                    “{ragQuote}”
                  </p>
                  <div className="mt-2.5 inline-flex items-center gap-1.5 rounded-full border border-white/[0.1] bg-white/[0.04] px-2 py-0.5 text-[8.5px] text-zinc-300">
                    <PdfColorIcon className="size-3" />
                    <span className="truncate">{ragSource}</span>
                  </div>
                </div>
              </motion.div>
            </div>
          </motion.article>

          {/* ============================================================== */}
          {/* CARD 4: Approval & Follow-Ups (Peach / Apricot)                */}
          {/* ============================================================== */}
          <motion.article
            initial={revealInitial(24, 0, 0.98)}
            whileInView={revealInView}
            viewport={viewOnce}
            transition={{ duration: 0.55, delay: 0.59, ease: SMOOTH_EASE }}
            onMouseEnter={() => setHoveredCard("approval")}
            onMouseLeave={() => setHoveredCard(null)}
            className={cn(
              "group relative flex h-[404px] flex-col overflow-hidden rounded-[20px] border transition-shadow duration-300",
              themeClass(
                "border-white bg-gradient-to-b from-[#FDF2EA] via-[#FBECE2] to-[#F8E4D8]",
                "border-white/[0.1] bg-gradient-to-b from-[#281b15] via-[#17100c] to-[#080605] shadow-[0_18px_40px_-14px_rgba(0,0,0,0.9)] hover:border-orange-300/25",
                "dark:border-white/[0.1] dark:bg-gradient-to-b dark:from-[#281b15] dark:via-[#17100c] dark:to-[#080605]",
              ),
            )}
          >
            <div
              aria-hidden="true"
              className="pointer-events-none absolute inset-0"
              style={getMeshStyle("rgba(215, 130, 80, 0.1)")}
            />

            <div className="relative z-10 px-5 pt-6">
              <div className="flex items-center gap-2">
                <ApprovalGridIcon
                  className={themeClass(
                    "text-[#23232B]",
                    "text-orange-200",
                    "dark:text-orange-200",
                  )}
                />
                <h3
                  className={cn(
                    "text-[15.5px] font-semibold tracking-[-0.02em]",
                    themeClass("text-[#18181F]", "text-white", "dark:text-white"),
                  )}
                >
                  Approval &amp; Follow-Ups
                </h3>
              </div>
              <p
                className={cn(
                  "mt-2 text-[12.5px] leading-[1.48]",
                  themeClass("text-[#5F5E6B]", "text-zinc-400", "dark:text-zinc-400"),
                )}
              >
                Human sign-off before sending, plus automatic 2-day reminders.
              </p>
            </div>

            <div className="relative z-10 mt-auto h-[264px] w-full">
              <div className="absolute bottom-0 left-4 right-4 top-2 z-10 rounded-t-[16px] border-x border-t border-white/[0.08] bg-white/[0.04] p-[4px] pb-0">
                <div className="flex h-full w-full flex-col justify-between rounded-t-[12px] border-x border-t border-white/[0.08] bg-[#090808]/95 px-3.5 pt-3 pb-4">
                  <div className="flex items-center justify-between gap-2">
                    <span className="truncate text-[10.5px] font-semibold tracking-[-0.015em] text-zinc-100">
                      {buyerName}
                    </span>
                    <span className="shrink-0 rounded-full border border-emerald-400/20 bg-emerald-400/10 px-2 py-0.5 text-[8px] font-medium text-emerald-300">
                      In stock
                    </span>
                  </div>

                  <div className="mt-auto space-y-2.5 pt-28">
                    <div className="flex items-center justify-between border-b border-white/[0.06] pb-2 text-[9px]">
                      <span className="text-zinc-400">Line items</span>
                      <span className="font-medium text-zinc-200 tabular-nums">
                        500 pcs (200 M · 300 L)
                      </span>
                    </div>
                    <div className="flex items-center gap-1.5 text-[9px] leading-snug text-zinc-400">
                      <Lock className="size-3 shrink-0 text-orange-300" />
                      <span>Approver sign-off unlocks outbound delivery</span>
                    </div>
                  </div>
                </div>
              </div>

              <motion.div
                initial={revealInitial(16, 0, 0.96)}
                whileInView={revealInView}
                viewport={viewOnce}
                transition={{ duration: 0.5, delay: 0.7, ease: SMOOTH_EASE }}
                className="absolute left-7 right-7 top-[46px] z-30"
              >
                <div className="rounded-[14px] border border-white/[0.14] bg-black/92 px-4 py-3 shadow-[0_16px_36px_-8px_rgba(0,0,0,0.85)] backdrop-blur-xl transition-transform duration-200 group-hover:-translate-y-1">
                  <div className="text-[9.5px] font-medium text-zinc-300">
                    Quote Total
                  </div>
                  <div className="mt-1 flex items-baseline gap-1.5">
                    <span className="text-[28px] font-light leading-none tracking-[-0.04em] text-white tabular-nums">
                      {quoteTotal}
                    </span>
                    <span className="text-[11px] text-zinc-400">USD</span>
                  </div>
                  <div className="mt-2 flex items-center gap-1.5">
                    <span
                      aria-hidden="true"
                      className="inline-flex h-3.5 w-3.5 shrink-0 items-center justify-center rounded-full bg-[#E86A42] text-[8.5px] font-bold leading-none text-white"
                    >
                      !
                    </span>
                    <span className="text-[9px] leading-normal text-zinc-300">
                      {reminderText}
                    </span>
                  </div>
                </div>
              </motion.div>
            </div>
          </motion.article>
        </div>
      </div>
    </section>
  );
});

RetainerSolutionShowcase.displayName = "RetainerSolutionShowcase";

export {
  RetainerSolutionShowcase as component,
  RetainerSolutionShowcase as Component,
};
export default RetainerSolutionShowcase;
