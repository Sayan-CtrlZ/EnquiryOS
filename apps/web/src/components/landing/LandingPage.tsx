import { useEffect, useRef, useState } from "react";
import { motion, useReducedMotion, useScroll, useTransform } from "motion/react";
import {
  Menu,
  X,
} from "lucide-react";
import { BouncyAccordion } from "@/components/ui/be-ui-bouncy-accordion";
import {
  GmailColorIcon,
  PdfColorIcon,
  SheetsColorIcon,
  VoiceColorIcon,
  WebChatColorIcon,
  WhatsAppColorIcon,
} from "@/components/ui/brand-icons";
import { CardDeal, type DealCard } from "@/components/ui/card-deal";
import GlassFolder, { type ArtRecipe, type FolderFile } from "@/components/ui/glass-folder-cards";
import { PeakChart } from "@/components/ui/peak-chart";
import { RetainerSolutionShowcase, type ChannelToolId } from "@/components/ui/retainer-solution-showcase";
import { ShinyButton } from "@/components/ui/shiny-button";
import { EnquiryOSIcon } from "@/components/brand/enquiryos-logo";
import { FAQ_ITEMS } from "@/config/seo";
import { ParallaxOffset } from "./Parallax";
import { SilkShaderBackground } from "./SilkShaderBackground";
import { EnquiryPreview } from "./EnquiryPreview";
import { VoiceIntakeSection } from "./VoiceIntakeSection";
import { FolderArcSection } from "./FolderArcSection";
import { SalesDeskShowcase } from "./SalesDeskShowcase";
import { RolesGuardrailsSection } from "./RolesGuardrailsSection";
import { DeploymentModesSection } from "./DeploymentModesSection";
import { LandingFooter } from "./LandingFooter";

interface LandingPageProps {
  onSignInClick: () => void;
  onSignUpClick: () => void;
  comingSoon?: boolean;
  onComingSoonClick?: () => void;
}

const channelDetails: Record<ChannelToolId, string> = {
  gmail: "Gmail keeps replies with the original enquiry and filters out signatures and quoted email history.",
  whatsapp: "WhatsApp brings buyer messages and attachments into the inbox without creating duplicate tickets.",
  webchat: "Web chat captures product questions as they arrive, so your team can follow the conversation in one place.",
  voice: "Voice notes become transcripts. Your team can check the requested quantities and sizes before quoting.",
  catalog: "Catalog records supply the product variants, stock levels and price tiers used to prepare a quote.",
  policies: "Policy PDFs give your team a source and page number to check before answering a shipping or terms question.",
};

const CHANNEL_STRIP = [
  { label: "Gmail", Icon: GmailColorIcon },
  { label: "WhatsApp", Icon: WhatsAppColorIcon },
  { label: "Web Chat", Icon: WebChatColorIcon },
  { label: "Voice Notes", Icon: VoiceColorIcon },
  { label: "Catalog CSV", Icon: SheetsColorIcon },
  { label: "PDF Policies", Icon: PdfColorIcon },
] as const;

const HOW_IT_WORKS_DEAL_ITEMS = [
  {
    title: "Receive",
    line: "Every buyer email, WhatsApp chat, and voice note lands in one thread.",
  },
  {
    title: "Draft",
    line: "Sizes, fabric, and delivery dates are pulled straight into a clean quote.",
  },
  {
    title: "Approve",
    line: "Your team checks stock and rates, then signs off before anything leaves.",
  },
  {
    title: "Follow Up",
    line: "Approved quotes send safely and gentle reminders stop when buyers reply.",
  },
] as const;

const HOW_IT_WORKS_DEAL_CARDS: DealCard[] = HOW_IT_WORKS_DEAL_ITEMS.map((c) => ({
  label: `${c.title}: ${c.line}`,
  content: (
    <div className="h-full w-full rounded-[inherit] border border-white/[0.12] bg-[var(--deal-bg,#070709)] text-[var(--deal-ink,#ffffff)] [container-type:size]">
      <div className="flex h-full flex-col justify-between p-[6.5cqw]">
        <span className="text-[clamp(1.35rem,8.5cqw,2.75rem)] leading-none font-medium tracking-[-0.035em]">
          {c.title}
        </span>
        <span className="max-w-[92%] text-[clamp(0.8125rem,4.1cqw,1.25rem)] leading-[1.36] text-[var(--deal-mute,#a1a1aa)] sm:max-w-[78%]">
          {c.line}
        </span>
      </div>
    </div>
  ),
}));

const ENQUIRY_FOLDER_FILES: FolderFile[] = [
  { name: "WhatsApp · Al-Noor", meta: "500 pcs · 220 GSM", art: "obsidian" },
  { name: "Gmail · Horizon", meta: "200 M · 300 L" },
  { name: "Voice Note · Tariq", meta: "EN / HI · Dubai", art: "glacier" },
  { name: "Buyer_Specs.pdf", meta: "PDF · 1.2 MB" },
];

const QUOTE_FOLDER_FILES: FolderFile[] = [
  { name: "Quote #104 · Cotton", meta: "USD 2,100.00", art: "aurora" },
  { name: "Size Matrix · M & L", meta: "500 pcs verified" },
  { name: "Unit Rate · $4.20", meta: "Approved Tier", art: "glacier" },
  { name: "Quote_Draft_v1.pdf", meta: "PDF · Ready" },
];

const CATALOG_FOLDER_FILES: FolderFile[] = [
  { name: "Product_Catalog.csv", meta: "SKUs & Stock" },
  { name: "Dubai_Shipping.pdf", meta: "5-Day Dispatch", art: "obsidian" },
  { name: "Tier_Pricing_2027.csv", meta: "Rate Sheet v3" },
  { name: "Sample_Policy.txt", meta: "GSM Rules" },
];

const midnightArt: ArtRecipe = {
  style: "marble",
  colors: ["#020307", "#090f1b", "#142b50", "#04070d", "#102040", "#254c83", "#060d19"],
  scale: 0.7,
  warp: 3.4,
  angle: 2.1,
  gloss: 0.15,
  veins: 0.18,
};

const FOLLOW_UP_FOLDER_FILES: FolderFile[] = [
  { name: "Al-Noor · Quote #104", meta: "Awaiting reply", art: midnightArt },
  { name: "Horizon · Size split", meta: "Confirm quantities", art: "glacier" },
  { name: "Dubai · Dispatch", meta: "Check delivery date" },
  { name: "Sample request", meta: "Reminder scheduled", art: "obsidian" },
];

const SAMPLE_ENQUIRY_SERIES: Record<string, { data: number[]; labels: string[]; value: number }> = {
  Weekly: {
    data: [128, 152, 141, 226, 384, 262, 214],
    labels: ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
    value: 384,
  },
  Monthly: {
    data: [
      60, 75, 91, 110, 120, 122, 116, 106, 96, 89, 88, 95, 112, 150, 339,
      384, 400, 388, 318, 240, 182, 146, 126, 117, 115, 117, 121, 127, 134, 143,
    ],
    labels: Array.from({ length: 30 }, (_, i) => `Day ${i + 1}`),
    value: 400,
  },
  Yearly: {
    data: [92, 108, 104, 146, 171, 158, 214, 246, 231, 397, 322, 288],
    labels: ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
    value: 397,
  },
};

const TARGET_SPEED_SERIES: Record<string, { data: number[]; labels: string[]; value: number }> = {
  Weekly: {
    data: [14, 17, 16, 19, 25, 22, 24],
    labels: ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
    value: 25,
  },
  Monthly: {
    data: [12, 13, 15, 14, 17, 18, 20, 21, 23, 25, 24, 25],
    labels: Array.from({ length: 12 }, (_, i) => `Wk ${i + 1}`),
    value: 25,
  },
  Yearly: {
    data: [8, 11, 13, 15, 17, 19, 21, 22, 24, 25, 25, 25],
    labels: ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
    value: 25,
  },
};

export function LandingPage({
  onSignInClick,
  onSignUpClick,
  comingSoon = false,
  onComingSoonClick,
}: LandingPageProps) {
  const handleComingSoon = onComingSoonClick ?? onSignInClick;
  const prefersReducedMotion = useReducedMotion();
  const heroRef = useRef<HTMLElement | null>(null);
  const { scrollYProgress: heroScrollProgress } = useScroll({
    target: heroRef,
    offset: ["start start", "end start"],
  });
  const navOpacity = useTransform(heroScrollProgress, [0, 0.16], [0, 1]);
  const heroSceneY = useTransform(heroScrollProgress, [0, 1], [0, 120]);
  const heroSceneScale = useTransform(heroScrollProgress, [0, 1], [1, 1.06]);
  const heroSceneOpacity = useTransform(heroScrollProgress, [0, 1], [1, 0.2]);
  const heroCopyY = useTransform(heroScrollProgress, [0, 1], [0, -52]);
  const heroCopyOpacity = useTransform(heroScrollProgress, [0, 1], [1, 0.28]);
  const heroBeamY = useTransform(heroScrollProgress, [0, 1], [0, -90]);
  const heroEmblemY = useTransform(heroScrollProgress, [0, 1], [0, -76]);
  const heroEmblemScale = useTransform(heroScrollProgress, [0, 1], [1, 0.9]);

  const [channel, setChannel] = useState<ChannelToolId | null>(null);
  const [mobileNavOpen, setMobileNavOpen] = useState<boolean>(false);
  const [selectedFolderFile, setSelectedFolderFile] = useState<string | null>(null);
  const [enquiryPeriod, setEnquiryPeriod] = useState<string>("Monthly");
  const [speedPeriod, setSpeedPeriod] = useState<string>("Monthly");
  const folderSlot = useRef<HTMLDivElement>(null);
  const [folderWidth, setFolderWidth] = useState(280);

  useEffect(() => {
    const slot = folderSlot.current;
    if (!slot) return;
    const observer = new ResizeObserver(([entry]) => {
      const nextWidth = Math.floor(entry.contentRect.width);
      if (nextWidth > 0) setFolderWidth(Math.min(336, nextWidth));
    });
    observer.observe(slot);
    return () => observer.disconnect();
  }, []);

  const [isMobile, setIsMobile] = useState<boolean>(() =>
    typeof window !== "undefined" ? window.innerWidth < 768 : false,
  );
  const [peakWidth, setPeakWidth] = useState<number>(() => {
    if (typeof window === "undefined") return 392;
    return Math.min(392, Math.max(280, window.innerWidth - 32));
  });

  useEffect(() => {
    if (!mobileNavOpen) return;
    function onKeyDown(e: KeyboardEvent) {
      if (e.key === "Escape") setMobileNavOpen(false);
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [mobileNavOpen]);

  useEffect(() => {
    const html = document.documentElement;
    const body = document.body;
    const prevHtmlBg = html.style.backgroundColor;
    const prevBodyBg = body.style.backgroundColor;
    const prevColorScheme = html.style.colorScheme;
    html.style.backgroundColor = "#000000";
    body.style.backgroundColor = "#000000";
    html.style.colorScheme = "dark";
    return () => {
      html.style.backgroundColor = prevHtmlBg;
      body.style.backgroundColor = prevBodyBg;
      html.style.colorScheme = prevColorScheme;
    };
  }, []);

  useEffect(() => {
    function updateViewport() {
      const w = window.innerWidth;
      setIsMobile(w < 768);
      setPeakWidth(Math.min(392, Math.max(280, w - 32)));
    }
    updateViewport();
    window.addEventListener("resize", updateViewport);
    return () => window.removeEventListener("resize", updateViewport);
  }, []);

  function scrollToSection(id: string) {
    setMobileNavOpen(false);
    if (id === "top") {
      window.scrollTo({
        top: 0,
        behavior: prefersReducedMotion ? "auto" : "smooth",
      });
      return;
    }
    const el = document.getElementById(id);
    el?.scrollIntoView({
      behavior: prefersReducedMotion ? "auto" : "smooth",
      block: "start",
    });
  }

  function handleAnchorClick(event: React.MouseEvent<HTMLAnchorElement>, id: string) {
    event.preventDefault();
    scrollToSection(id);
  }

  return (
    <div className="landing-page min-h-screen w-full overflow-x-clip bg-black text-white selection:bg-white selection:text-black">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-[100] focus:rounded-full focus:bg-white focus:px-4 focus:py-2 focus:text-sm focus:font-semibold focus:text-black"
      >
        Skip to main content
      </a>

      {/* Minimal Frosted Header */}
      <header className="sticky top-0 z-40 -mb-16 w-full">
        <motion.div
          aria-hidden="true"
          style={{ opacity: mobileNavOpen || prefersReducedMotion ? 1 : navOpacity }}
          className="pointer-events-none absolute inset-x-0 top-0 -z-10 h-22 bg-black/65 backdrop-blur-lg [mask-image:linear-gradient(to_bottom,black_55%,transparent)]"
        />
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
          <a
            href="#top"
            onClick={(e) => handleAnchorClick(e, "top")}
            className="inline-flex items-center gap-2.5 text-left select-none"
          >
            <span className="inline-flex size-9 items-center justify-center rounded-md border border-white/15 bg-white text-black shadow-xs">
              <EnquiryOSIcon className="size-4" />
            </span>
            <span className="text-[15px] font-semibold tracking-tight text-white">
              QuoteKnit
            </span>
          </a>

          <nav
            aria-label="Landing sections"
            className="hidden items-center gap-7 text-[13px] text-zinc-400 md:flex"
          >
            <a
              href="#features"
              onClick={(e) => handleAnchorClick(e, "features")}
              className="transition hover:text-white"
            >
              Features
            </a>
            <a
              href="#voice"
              onClick={(e) => handleAnchorClick(e, "voice")}
              className="transition hover:text-white"
            >
              Voice
            </a>
            <a
              href="#folders"
              onClick={(e) => handleAnchorClick(e, "folders")}
              className="transition hover:text-white"
            >
              Folders
            </a>
            <a
              href="#how-it-works"
              onClick={(e) => handleAnchorClick(e, "how-it-works")}
              className="transition hover:text-white"
            >
              How It Works
            </a>
            <a
              href="#security"
              onClick={(e) => handleAnchorClick(e, "security")}
              className="transition hover:text-white"
            >
              Roles
            </a>
            <a
              href="#faq"
              onClick={(e) => handleAnchorClick(e, "faq")}
              className="transition hover:text-white"
            >
              FAQ
            </a>
          </nav>

          <div className="flex items-center gap-2.5">
            <button
              type="button"
              onClick={onSignInClick}
              className="hidden px-3 py-2 text-[13px] font-medium text-zinc-300 transition hover:text-white sm:inline-flex"
            >
              Sign In
            </button>
            <ShinyButton
              size="sm"
              className="inline-flex! min-h-10! items-center! justify-center! px-3! py-2! text-xs! md:min-h-0! md:px-5! md:py-2.5! md:text-[13px]!"
              label={comingSoon ? "Coming Soon" : "Get Started"}
              onClick={comingSoon ? handleComingSoon : onSignUpClick}
              fillColor="#000000"
              accentColor="#d4d4d8"
              accentSoftColor="#ffffff"
              cornerRadius={999}
            />
            <button
              type="button"
              onClick={() => setMobileNavOpen((prev) => !prev)}
              aria-expanded={mobileNavOpen}
              aria-label={mobileNavOpen ? "Close menu" : "Open menu"}
              className="inline-flex size-10 items-center justify-center rounded-md border border-white/15 bg-white/[0.04] text-zinc-200 transition hover:bg-white/[0.08] md:hidden"
            >
              {mobileNavOpen ? (
                <X className="h-4.5 w-4.5" />
              ) : (
                <Menu className="h-4.5 w-4.5" />
              )}
            </button>
          </div>
        </div>

        {mobileNavOpen ? (
          <>
            <div
              aria-hidden="true"
              onClick={() => setMobileNavOpen(false)}
              className="fixed inset-0 top-16 z-40 bg-black/60 backdrop-blur-xs md:hidden"
            />
            <div className="absolute inset-x-0 top-full z-50 border-t border-white/10 bg-black/95 px-4 pt-3 pb-[max(0.75rem,env(safe-area-inset-bottom))] shadow-[0_24px_50px_rgba(0,0,0,0.9)] backdrop-blur-xl md:hidden">
              <nav aria-label="Mobile landing sections" className="flex flex-col gap-0.5">
                <a
                  href="#features"
                  onClick={(e) => handleAnchorClick(e, "features")}
                  className="flex min-h-11 items-center rounded-lg px-3 text-left text-sm text-zinc-300 hover:bg-white/[0.05] hover:text-white"
                >
                  Features
                </a>
                <a
                  href="#voice"
                  onClick={(e) => handleAnchorClick(e, "voice")}
                  className="flex min-h-11 items-center rounded-lg px-3 text-left text-sm text-zinc-300 hover:bg-white/[0.05] hover:text-white"
                >
                  Voice
                </a>
                <a
                  href="#folders"
                  onClick={(e) => handleAnchorClick(e, "folders")}
                  className="flex min-h-11 items-center rounded-lg px-3 text-left text-sm text-zinc-300 hover:bg-white/[0.05] hover:text-white"
                >
                  Folders
                </a>
                <a
                  href="#how-it-works"
                  onClick={(e) => handleAnchorClick(e, "how-it-works")}
                  className="flex min-h-11 items-center rounded-lg px-3 text-left text-sm text-zinc-300 hover:bg-white/[0.05] hover:text-white"
                >
                  How It Works
                </a>
                <a
                  href="#security"
                  onClick={(e) => handleAnchorClick(e, "security")}
                  className="flex min-h-11 items-center rounded-lg px-3 text-left text-sm text-zinc-300 hover:bg-white/[0.05] hover:text-white"
                >
                  Roles
                </a>
                <a
                  href="#faq"
                  onClick={(e) => handleAnchorClick(e, "faq")}
                  className="flex min-h-11 items-center rounded-lg px-3 text-left text-sm text-zinc-300 hover:bg-white/[0.05] hover:text-white"
                >
                  FAQ
                </a>
                <button
                  type="button"
                  onClick={() => {
                    setMobileNavOpen(false);
                    onSignInClick();
                  }}
                  className="mt-2 flex min-h-11 items-center justify-center rounded-full bg-white px-4 text-center text-sm font-semibold text-black hover:bg-zinc-200"
                >
                  {comingSoon ? "Sign In" : "Sign In to Workspace"}
                </button>
              </nav>
            </div>
          </>
        ) : null}
      </header>

      <main id="main-content">
      {/* Hero Section (Silk WebGL1 flow shader + vertical beam + lowered tool dock) */}
      <section
        ref={heroRef}
        id="top"
        aria-label="QuoteKnit overview"
        className="relative flex min-h-dvh flex-col items-center justify-center overflow-hidden bg-black px-4 pt-24 pb-10 sm:px-6 sm:pb-16"
      >
        <motion.div
          style={
            prefersReducedMotion
              ? undefined
              : { y: heroSceneY, scale: heroSceneScale, opacity: heroSceneOpacity }
          }
          className="pointer-events-none absolute inset-0 will-change-transform"
        >
          <SilkShaderBackground />
        </motion.div>

        {/* Seamless pitch-black top, radial, and bottom dissolves */}
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-x-0 top-0 h-28 bg-gradient-to-b from-black/75 via-black/25 to-transparent"
        />
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-0 bg-[radial-gradient(ellipse_88%_76%_at_50%_40%,transparent_28%,rgba(0,0,0,0.8)_100%)]"
        />
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-x-0 bottom-0 h-72 bg-gradient-to-b from-transparent via-black/70 to-black sm:h-80"
        />

        {/* Soft radial spotlight glow behind focal emblem (no vertical line) */}
        <motion.div
          aria-hidden="true"
          style={prefersReducedMotion ? undefined : { y: heroBeamY }}
          className="pointer-events-none absolute inset-x-0 top-72 flex justify-center will-change-transform"
        >
          <div className="h-56 w-56 rounded-full bg-white/[0.04] blur-3xl" />
        </motion.div>

        <motion.div
          style={
            prefersReducedMotion
              ? undefined
              : { y: heroCopyY, opacity: heroCopyOpacity }
          }
          className="relative z-10 mx-auto flex max-w-3xl flex-col items-center text-center will-change-transform"
        >
          <motion.h1
            initial={prefersReducedMotion ? false : { opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.55 }}
            className="bg-gradient-to-b from-white via-white to-zinc-400 bg-clip-text text-[clamp(1.85rem,8.4vw,2.35rem)] leading-[1.12] font-semibold tracking-tight text-transparent sm:text-5xl lg:text-6xl"
          >
            Reply to Buyers First.
            <br />
            Quote in Minutes, Not Days.
          </motion.h1>

          <motion.p
            initial={prefersReducedMotion ? false : { opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.55, delay: 0.08 }}
            className="mt-5 max-w-xl text-sm leading-relaxed text-zinc-400 sm:text-base"
          >
            Turn enquiries from Gmail, WhatsApp, chat, and voice notes into verified
            quotes without copying details into spreadsheets.
          </motion.p>

          <motion.div
            initial={prefersReducedMotion ? false : { opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.55, delay: 0.14 }}
            className="mt-8 flex flex-wrap items-center justify-center gap-3.5"
          >
            <ShinyButton
              label={comingSoon ? "Coming Soon" : "Sign In to Workspace"}
              onClick={comingSoon ? handleComingSoon : onSignInClick}
              fillColor="#000000"
              accentColor="#e4e4e7"
              accentSoftColor="#ffffff"
              cornerRadius={999}
            />
            <a
              href="#features"
              onClick={(e) => handleAnchorClick(e, "features")}
              className="inline-flex min-h-11 items-center rounded-full border border-white/15 bg-white/[0.04] px-6 py-3 text-sm font-medium text-zinc-200 backdrop-blur-md transition hover:border-white/30 hover:bg-white/[0.08]"
            >
              Explore Features
            </a>
          </motion.div>

          {/* Clean Onion AI-inspired focal emblem in vertical light shaft */}
          <motion.div
            style={
              prefersReducedMotion
                ? undefined
                : { y: heroEmblemY, scale: heroEmblemScale }
            }
            initial={prefersReducedMotion ? false : { opacity: 0, scale: 0.92 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ duration: 0.65, delay: 0.2 }}
            className="relative mt-10 flex items-center justify-center will-change-transform sm:mt-16"
          >
            <div
              aria-hidden="true"
              className="absolute h-28 w-28 rounded-3xl bg-white/10 blur-2xl"
            />
            <div className="relative flex size-[72px] items-center justify-center rounded-2xl border border-white/25 bg-gradient-to-b from-zinc-900/95 to-black shadow-[inset_0_1px_0_rgba(255,255,255,0.3),0_0_50px_rgba(255,255,255,0.14)] sm:size-20">
              <EnquiryOSIcon className="size-8 text-white sm:size-9" />
            </div>
          </motion.div>
        </motion.div>
      </section>

      <div
        role="region"
        aria-label="Supported buyer channels"
        className="mx-auto max-w-6xl overflow-hidden py-6 [mask-image:linear-gradient(to_right,transparent,black_6%,black_94%,transparent)]"
      >
        <div className="landing-marquee-track flex w-max">
          {[0, 1, 2].map((copy) => (
            <div key={copy} aria-hidden={copy !== 0} className="flex gap-4 pr-4">
              {CHANNEL_STRIP.map(({ Icon, label }) => (
                <div
                  key={label}
                  className="landing-channel-card flex h-16 w-40 items-center justify-center gap-3 rounded-2xl text-sm font-semibold text-zinc-300 sm:h-18 sm:w-44"
                >
                  <Icon className="size-6 drop-shadow-[0_2px_2px_black]" />
                  <span>{label}</span>
                </div>
              ))}
            </div>
          ))}
        </div>
      </div>

      {/* Section 2: Connected Tools, Agents & RAG Hub (RetainerSolutionShowcase) */}
      <section
        id="features"
        className="relative mx-auto max-w-7xl scroll-mt-16 px-4 py-16 sm:px-6 lg:px-8 lg:py-24"
      >
        <div className="pointer-events-none absolute inset-x-0 top-16 flex justify-center">
          <ParallaxOffset from={-45} to={45}>
            <div
              aria-hidden="true"
              className="h-72 w-[620px] max-w-full rounded-full bg-white/[0.02] blur-3xl"
            />
          </ParallaxOffset>
        </div>

        <RetainerSolutionShowcase
          theme="dark"
          animateBeams
          eyebrow=""
          heading={"Connect every buyer channel,\nquote with verified rules"}
          activeTool={channel}
          onToolSelect={setChannel}
          subtitle={channel ? channelDetails[channel] : "QuoteKnit checks buyer requests against your catalog and policies, then prepares a quote for your team to review."}
          hubLabel="QuoteKnit"
        />
      </section>

      <VoiceIntakeSection />

      {/* Section 3: Interactive Glassmorphism Folder Cards */}
      <FolderArcSection
        firstSlotRef={folderSlot}
        items={[
          <GlassFolder
            key="enquiries"
            label="Buyer Enquiries"
            tone="dark"
            art="obsidian"
            seed={3}
            width={folderWidth}
            appear={false}
            files={ENQUIRY_FOLDER_FILES}
            onAdd={(existing) => ({
              name: `New Buyer RFQ #${existing.length + 1}`,
              meta: "Just received",
              art: "glacier",
            })}
            onFileSelect={(file) =>
              setSelectedFolderFile(
                comingSoon
                  ? `Selected "${file.name}" (${file.meta ?? "Enquiry"}). Coming soon.`
                  : `Selected "${file.name}" (${file.meta ?? "Enquiry"}). Sign in to open in Inbox.`,
              )
            }
          />,
          <GlassFolder
            key="quotes"
            label="Draft Quotes"
            tone="dark"
            art="aurora"
            seed={7}
            width={folderWidth}
            action="more"
            labelPlacement={isMobile ? "bottom-left" : "top-left"}
            appear={false}
            files={QUOTE_FOLDER_FILES}
            menu={[
              { label: "Check Stock & Rates", onSelect: handleComingSoon },
              { label: "Send for Approval", onSelect: handleComingSoon },
              { label: "Open Workspace", onSelect: handleComingSoon },
            ]}
            onFileSelect={(file) =>
              setSelectedFolderFile(
                comingSoon
                  ? `Selected "${file.name}" (${file.meta ?? "Draft"}). Coming soon.`
                  : `Selected "${file.name}" (${file.meta ?? "Draft"}). Sign in to approve or download PDF.`,
              )
            }
          />,
          <GlassFolder
            key="catalog"
            label="Catalog & Policies"
            meta="Verified Sources"
            tone="dark"
            art="glacier"
            seed={11}
            width={folderWidth}
            action="none"
            labelPlacement={isMobile ? "bottom-left" : "top-right"}
            appear={false}
            files={CATALOG_FOLDER_FILES}
            onFileSelect={(file) =>
              setSelectedFolderFile(
                comingSoon
                  ? `Selected "${file.name}" (${file.meta ?? "Source"}). Coming soon.`
                  : `Selected "${file.name}" (${file.meta ?? "Source"}). Sign in to search policies.`,
              )
            }
          />,
          <GlassFolder
            key="followups"
            label="Follow-ups"
            tone="dark"
            art={midnightArt}
            seed={17}
            width={folderWidth}
            action="none"
            appear={false}
            files={FOLLOW_UP_FOLDER_FILES}
            onFileSelect={(file) =>
              setSelectedFolderFile(
                comingSoon
                  ? `Selected "${file.name}". Coming soon.`
                  : `Selected "${file.name}". Sign in to review follow-ups.`,
              )
            }
          />,
        ]}
        footer={
          selectedFolderFile ? (
            <button
              type="button"
              onClick={handleComingSoon}
              className="rounded-full border border-white/15 bg-white/[0.06] px-4 py-1.5 text-xs text-zinc-200 backdrop-blur-md transition hover:border-white/30 hover:bg-white/[0.1]"
            >
              {selectedFolderFile}
            </button>
          ) : null
        }
      />

      <div id="how-it-works" className="scroll-mt-16 bg-black">
        <CardDeal
          cards={HOW_IT_WORKS_DEAL_CARDS}
          columns={2}
          aspect={0.56}
          radius={24}
          length={3.2}
          tint="#222226"
          tintInk="#ffffff"
          shade="#000000"
          curl={95}
          headroom={0.14}
          footroom={0.18}
          className="bg-black text-white"
        >
          <div className="absolute inset-0 bg-black" />
          <div
            aria-hidden="true"
            className="pointer-events-none absolute inset-0"
            style={{
              opacity: "calc(0.08 + var(--form) * 0.55)",
              maskImage:
                "linear-gradient(to bottom, transparent 0%, black 16%, black 64%, transparent 100%)",
              WebkitMaskImage:
                "linear-gradient(to bottom, transparent 0%, black 16%, black 64%, transparent 100%)",
            }}
          >
            <div className="absolute inset-0 bg-[radial-gradient(48%_44%_at_50%_46%,rgba(255,255,255,0.11)_0%,rgba(161,161,170,0.05)_34%,transparent_72%)]" />
          </div>
          {/* Soft top & bottom dissolves so zero seam shows against neighboring pitch-black sections */}
          <div
            aria-hidden="true"
            className="pointer-events-none absolute inset-x-0 top-0 h-[14svh] bg-gradient-to-b from-black to-transparent"
          />
          <div
            aria-hidden="true"
            className="pointer-events-none absolute inset-x-0 bottom-0 h-[24svh] bg-gradient-to-t from-black via-black/75 to-transparent"
          />
          <div className="pointer-events-none absolute inset-0 flex items-center justify-center px-5 pb-[6svh] text-center">
            <h2
              className="text-[clamp(2.4rem,6vw,4.5rem)] leading-[1.02] font-medium tracking-[-0.035em] text-balance"
              style={{
                opacity: "clamp(0, 1 - (var(--p) - 0.01) * 10, 1)",
                translate: "0 calc(clamp(0, var(--p) - 0.01, 0.12) * -55svh)",
                filter: "blur(calc(clamp(0, var(--p) - 0.01, 0.12) * 55px))",
              }}
            >
              <span className="block text-white">How it works.</span>
              <span className="block text-zinc-500">Scroll to deal the steps.</span>
            </h2>
          </div>
        </CardDeal>
      </div>

      <EnquiryPreview />

      {/* Section 5: Interactive Peak Chart Cards */}
      {(() => {
        const enquirySeries = SAMPLE_ENQUIRY_SERIES[enquiryPeriod];
        const speedSeries = TARGET_SPEED_SERIES[speedPeriod];
        return (
          <SalesDeskShowcase
            leftCard={
              <PeakChart
                width={peakWidth}
                palette="obsidian"
                data={enquirySeries.data}
                labels={enquirySeries.labels}
                value={enquirySeries.value}
                valueSuffix=""
                title="Enquiry Volume"
                description="WhatsApp, Gmail, and chat requests."
                updatedText="Sample data"
                trend="none"
                period={enquiryPeriod}
                onPeriodChange={setEnquiryPeriod}
                formatValue={(v) => `${Math.round(v)}`}
              />
            }
            rightCard={
              <PeakChart
                width={peakWidth}
                palette="graphite"
                data={speedSeries.data}
                labels={speedSeries.labels}
                value={speedSeries.value}
                valueSuffix="%"
                title="Time Saved Goal"
                description="Less manual sorting per quote."
                updatedText="Target (pending pilot)"
                trend="none"
                period={speedPeriod}
                onPeriodChange={setSpeedPeriod}
                formatValue={(v) => `${Math.round(v)}%`}
              />
            }
          />
        );
      })()}

      <RolesGuardrailsSection />

      <DeploymentModesSection
        onSignInClick={onSignInClick}
        comingSoon={comingSoon}
        onComingSoonClick={handleComingSoon}
      />

      {/* Section 6: FAQ */}
      <section
        id="faq"
        aria-labelledby="faq-heading"
        className="mx-auto max-w-7xl scroll-mt-16 px-4 py-16 sm:px-6 lg:px-8 lg:py-24"
      >
        <div className="grid grid-cols-1 gap-10 lg:grid-cols-12">
          <div className="space-y-3 lg:sticky lg:top-24 lg:col-span-5 lg:self-start">
            <h2
              id="faq-heading"
              className="text-3xl font-semibold tracking-tight text-white sm:text-4xl"
            >
              Your Questions Answered
            </h2>
            <p className="text-sm leading-relaxed text-zinc-400">
              Everything you need to know about how QuoteKnit fits into your daily sales workflow.
            </p>
          </div>

          <div className="relative isolate lg:col-span-7">
            <div
              aria-hidden="true"
              className="pointer-events-none absolute inset-0 -z-10 bg-[radial-gradient(ellipse_at_80%_25%,#ffffff08,transparent_65%)] blur-2xl"
            />
            <BouncyAccordion items={FAQ_ITEMS} defaultValue="channels" />
          </div>
        </div>
      </section>
      </main>

      <LandingFooter
        onSignIn={handleComingSoon}
        onNavigate={scrollToSection}
        comingSoon={comingSoon}
      />
    </div>
  );
}
