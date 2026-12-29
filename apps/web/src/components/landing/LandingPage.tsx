import { useEffect, useRef, useState, type ReactNode } from "react";
import { motion, useInView, useReducedMotion, useScroll, useTransform } from "motion/react";
import {
  CheckCircle2,
  Lock,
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
import GlassFolder, { type ArtRecipe, type FolderFile } from "@/components/ui/glass-folder-cards";
import { PeakChart } from "@/components/ui/peak-chart";
import { RetainerSolutionShowcase, type ChannelToolId } from "@/components/ui/retainer-solution-showcase";
import { ShinyButton } from "@/components/ui/shiny-button";
import { EnquiryOSIcon } from "@/components/brand/enquiryos-logo";
import { ParallaxOffset } from "./Parallax";
import { SilkShaderBackground } from "./SilkShaderBackground";
import { EnquiryPreview } from "./EnquiryPreview";
import { LandingFooter } from "./LandingFooter";

interface LandingPageProps {
  onSignInClick: () => void;
  onSignUpClick: () => void;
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

const INCOMING_MESSAGES = [
  {
    platform: "WhatsApp",
    sender: "Al-Noor Apparel",
    text: "500 black cotton T-shirts, 220 GSM to Dubai.",
    time: "10:14",
    Icon: WhatsAppColorIcon,
  },
  {
    platform: "Gmail",
    sender: "Purchasing Desk",
    text: "Size split attached: 200 M, 300 L, plain.",
    time: "10:18",
    Icon: GmailColorIcon,
  },
  {
    platform: "Web Chat",
    sender: "Horizon Retail",
    text: "Can you deliver before 15 January 2027?",
    time: "10:21",
    Icon: WebChatColorIcon,
  },
] as const;

const DRAFT_SPEC_ROWS = [
  { label: "Product", value: "Cotton T-Shirt" },
  { label: "Fabric", value: "220 GSM · Black" },
  { label: "Sizes", value: "200 M · 300 L" },
  { label: "Destination", value: "Dubai" },
  { label: "Deadline", value: "15 Jan 2027" },
] as const;

const FAQ_ITEMS = [
  {
    id: "channels",
    question: "Do buyers have to change how they message us?",
    answer:
      "No. Customers keep using Gmail, WhatsApp, web chat, or voice notes. Everything arrives in one unified inbox for your team.",
  },
  {
    id: "pricing",
    question: "Can QuoteKnit ever invent prices or stock numbers?",
    answer:
      "Never. Every unit price and stock count comes directly from your approved product catalog and rate sheets. Missing details are flagged for review.",
  },
  {
    id: "missing",
    question: "What happens if an enquiry is missing sizes or specs?",
    answer:
      "QuoteKnit highlights the missing details and drafts a short clarification question your team can copy or send back to the buyer.",
  },
  {
    id: "approval",
    question: "Can a quote be sent without human approval?",
    answer:
      "No. Every quote requires an approver to sign off on the exact revision before any message leaves your workspace.",
  },
  {
    id: "mobile",
    question: "Does it work on mobile?",
    answer:
      "Yes. Your team can check the inbox, review pipeline stages, and approve quotes cleanly from both desktop and mobile browsers.",
  },
] as const;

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

interface WorkflowCardProps {
  index: 0 | 1 | 2;
  revealRow?: boolean;
  children: ReactNode;
}

function WorkflowCard({ index, revealRow, children }: WorkflowCardProps) {
  const reduced = useReducedMotion();
  const desktop = revealRow !== undefined;
  const settled = { opacity: 1, y: 0, rotateX: 0, rotateY: 0, scale: 1 };

  return (
    <motion.article
      initial={reduced ? false : {
        opacity: 0,
        y: desktop ? 64 : 30,
        rotateX: 12,
        rotateY: (1 - index) * 7,
        scale: 0.97,
      }}
      style={{ transformPerspective: 950 }}
      animate={reduced || revealRow ? settled : undefined}
      whileInView={desktop || reduced ? undefined : settled}
      viewport={{ once: true, amount: 0.08 }}
      transition={{
        duration: reduced ? 0 : desktop ? 0.68 : 0.55,
        delay: desktop && !reduced ? index * 0.18 : 0,
        ease: [0.22, 0.8, 0.22, 1],
      }}
      className="liquid-glass glass-panel flex h-full flex-col justify-between overflow-hidden rounded-[1.375rem] pb-5"
    >
      {children}
    </motion.article>
  );
}

export function LandingPage({ onSignInClick, onSignUpClick }: LandingPageProps) {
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
  // A shared trigger keeps the desktop sequence independent of scroll speed.
  const workflowRow = useRef<HTMLDivElement>(null);
  const rowVisible = useInView(workflowRow, { once: true, amount: 0.08 });
  const [wideWorkflow, setWideWorkflow] = useState(() => window.innerWidth >= 900);
  const folderSlot = useRef<HTMLDivElement>(null);
  const [folderWidth, setFolderWidth] = useState(280);

  useEffect(() => {
    const slot = folderSlot.current;
    if (!slot) return;
    const observer = new ResizeObserver(([entry]) => {
      setFolderWidth(Math.min(336, Math.floor(entry.contentRect.width)));
    });
    observer.observe(slot);
    return () => observer.disconnect();
  }, []);

  const [peakWidth, setPeakWidth] = useState<number>(() => {
    if (typeof window === "undefined") return 392;
    if (window.innerWidth < 420) return 276;
    if (window.innerWidth < 768) return 330;
    return 392;
  });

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
    function updateWidth() {
      setWideWorkflow(window.innerWidth >= 900);
      if (window.innerWidth < 420) {
        setPeakWidth(276);
      } else if (window.innerWidth < 768) {
        setPeakWidth(330);
      } else {
        setPeakWidth(392);
      }
    }
    window.addEventListener("resize", updateWidth);
    return () => window.removeEventListener("resize", updateWidth);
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

  return (
    <div className="landing-page min-h-screen w-full overflow-x-clip bg-black text-white selection:bg-white selection:text-black">
      {/* Minimal Frosted Header */}
      <header className="sticky top-0 z-40 -mb-16 w-full">
        <motion.div
          aria-hidden="true"
          style={{ opacity: mobileNavOpen || prefersReducedMotion ? 1 : navOpacity }}
          className="pointer-events-none absolute inset-x-0 top-0 -z-10 h-22 bg-black/65 backdrop-blur-lg [mask-image:linear-gradient(to_bottom,black_55%,transparent)]"
        />
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
          <button
            type="button"
            onClick={() => scrollToSection("top")}
            className="inline-flex items-center gap-2.5 text-left select-none"
          >
            <span className="inline-flex size-9 items-center justify-center rounded-md border border-white/15 bg-white text-black shadow-xs">
              <EnquiryOSIcon className="size-4" />
            </span>
            <span className="text-[15px] font-semibold tracking-tight text-white">
              QuoteKnit
            </span>
          </button>

          <nav
            aria-label="Landing sections"
            className="hidden items-center gap-7 text-[13px] text-zinc-400 md:flex"
          >
            <button
              type="button"
              onClick={() => scrollToSection("features")}
              className="transition hover:text-white"
            >
              Features
            </button>
            <button
              type="button"
              onClick={() => scrollToSection("folders")}
              className="transition hover:text-white"
            >
              Folders
            </button>
            <button
              type="button"
              onClick={() => scrollToSection("how-it-works")}
              className="transition hover:text-white"
            >
              How It Works
            </button>
            <button
              type="button"
              onClick={() => scrollToSection("faq")}
              className="transition hover:text-white"
            >
              FAQ
            </button>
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
              className="px-3! py-2! text-xs! md:px-5! md:py-2.5! md:text-[13px]!"
              label="Get Started"
              onClick={onSignUpClick}
              fillColor="#000000"
              accentColor="#d4d4d8"
              accentSoftColor="#ffffff"
              cornerRadius={999}
            />
            <button
              type="button"
              onClick={() => setMobileNavOpen((prev) => !prev)}
              aria-label={mobileNavOpen ? "Close menu" : "Open menu"}
              className="inline-flex size-9 items-center justify-center rounded-md border border-white/15 bg-white/[0.04] text-zinc-200 md:hidden"
            >
              {mobileNavOpen ? (
                <X className="h-4 w-4" />
              ) : (
                <Menu className="h-4 w-4" />
              )}
            </button>
          </div>
        </div>

        {mobileNavOpen ? (
          <div className="absolute inset-x-0 top-full z-50 bg-black/95 px-4 py-3 shadow-[0_24px_50px_rgba(0,0,0,0.9)] backdrop-blur-xl md:hidden">
            <div className="flex flex-col gap-1">
              <button
                type="button"
                onClick={() => scrollToSection("features")}
                className="rounded-lg px-3 py-2 text-left text-sm text-zinc-300 hover:bg-white/[0.05] hover:text-white"
              >
                Features
              </button>
              <button
                type="button"
                onClick={() => scrollToSection("folders")}
                className="rounded-lg px-3 py-2 text-left text-sm text-zinc-300 hover:bg-white/[0.05] hover:text-white"
              >
                Folders
              </button>
              <button
                type="button"
                onClick={() => scrollToSection("how-it-works")}
                className="rounded-lg px-3 py-2 text-left text-sm text-zinc-300 hover:bg-white/[0.05] hover:text-white"
              >
                How It Works
              </button>
              <button
                type="button"
                onClick={() => scrollToSection("faq")}
                className="rounded-lg px-3 py-2 text-left text-sm text-zinc-300 hover:bg-white/[0.05] hover:text-white"
              >
                FAQ
              </button>
              <button
                type="button"
                onClick={onSignInClick}
                className="mt-1 rounded-lg bg-white px-3 py-2 text-center text-sm font-semibold text-black"
              >
                Sign In to Workspace
              </button>
            </div>
          </div>
        ) : null}
      </header>

      {/* Hero Section (Silk WebGL1 flow shader + vertical beam + lowered tool dock) */}
      <section
        ref={heroRef}
        id="top"
        className="relative flex min-h-dvh flex-col items-center justify-center overflow-hidden bg-black px-4 pt-24 pb-12 sm:px-6 sm:pb-16"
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
            className="bg-gradient-to-b from-white via-white to-zinc-400 bg-clip-text text-4xl font-semibold tracking-tight text-transparent sm:text-5xl lg:text-6xl"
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
              label="Sign In to Workspace"
              onClick={onSignInClick}
              fillColor="#000000"
              accentColor="#e4e4e7"
              accentSoftColor="#ffffff"
              cornerRadius={999}
            />
            <button
              type="button"
              onClick={() => scrollToSection("features")}
              className="rounded-full border border-white/15 bg-white/[0.04] px-6 py-3 text-sm font-medium text-zinc-200 backdrop-blur-md transition hover:border-white/30 hover:bg-white/[0.08]"
            >
              Explore Features
            </button>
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
            className="relative mt-14 flex items-center justify-center will-change-transform sm:mt-16"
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

      <div className="mx-auto max-w-6xl overflow-hidden py-6 [mask-image:linear-gradient(to_right,transparent,black_6%,black_94%,transparent)]">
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

      {/* Section 3: Interactive Glassmorphism Folder Cards */}
      <section
        id="folders"
        className="relative mx-auto max-w-7xl scroll-mt-16 px-4 py-16 sm:px-6 lg:px-8 lg:py-24"
      >
        <div className="pointer-events-none absolute inset-x-0 top-40 flex justify-center">
          <ParallaxOffset from={-45} to={45}>
            <div
              aria-hidden="true"
              className="h-80 w-[760px] max-w-full rounded-full bg-white/[0.025] blur-3xl"
            />
          </ParallaxOffset>
        </div>

        <motion.div
          initial={prefersReducedMotion ? false : { opacity: 0, y: 20 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true, amount: "some" }}
          transition={{ duration: 0.5 }}
          className="mx-auto flex max-w-2xl flex-col items-center text-center"
        >
          <h2 className="text-3xl font-semibold tracking-tight text-white sm:text-4xl">
            Every Document, Neatly Filed
          </h2>
          <p className="mt-3 text-sm leading-relaxed text-zinc-400 sm:text-base">
            Hover over a folder to preview it or tap to open it.
          </p>
        </motion.div>

        <div className="relative mt-20 grid grid-cols-1 items-end justify-items-center gap-x-5 gap-y-16 sm:grid-cols-2 lg:mt-24 lg:grid-cols-4">
          <div ref={folderSlot} className="grid w-full min-w-0 justify-items-center">
            <ParallaxOffset from={26} to={-18}>
              <GlassFolder
                label="Buyer Enquiries"
                tone="dark"
                art="obsidian"
                seed={3}
                width={folderWidth}
                appearDelay={0}
                files={ENQUIRY_FOLDER_FILES}
                onAdd={(existing) => ({
                  name: `New Buyer RFQ #${existing.length + 1}`,
                  meta: "Just received",
                  art: "glacier",
                })}
                onFileSelect={(file) =>
                  setSelectedFolderFile(`Selected "${file.name}" (${file.meta ?? "Enquiry"}). Sign in to open in Inbox.`)
                }
              />
            </ParallaxOffset>
          </div>

          <ParallaxOffset from={26} to={-18}>
            <GlassFolder
              label="Draft Quotes"
              tone="dark"
              art="aurora"
              seed={7}
              width={folderWidth}
              action="more"
              labelPlacement="top-left"
              appearDelay={140}
              files={QUOTE_FOLDER_FILES}
              menu={[
                { label: "Check Stock & Rates", onSelect: onSignInClick },
                { label: "Send for Approval", onSelect: onSignInClick },
                { label: "Open Workspace", onSelect: onSignInClick },
              ]}
              onFileSelect={(file) =>
                setSelectedFolderFile(`Selected "${file.name}" (${file.meta ?? "Draft"}). Sign in to approve or download PDF.`)
              }
            />
          </ParallaxOffset>

          <ParallaxOffset from={26} to={-18}>
            <GlassFolder
              label="Catalog & Policies"
              meta="Verified Sources"
              tone="dark"
              art="glacier"
              seed={11}
              width={folderWidth}
              action="none"
              labelPlacement="top-right"
              appearDelay={260}
              files={CATALOG_FOLDER_FILES}
              onFileSelect={(file) =>
                setSelectedFolderFile(`Selected "${file.name}" (${file.meta ?? "Source"}). Sign in to search policies.`)
              }
            />
          </ParallaxOffset>

          <ParallaxOffset from={26} to={-18}>
            <GlassFolder
              label="Follow-ups"
              tone="dark"
              art={midnightArt}
              seed={17}
              width={folderWidth}
              action="none"
              appearDelay={380}
              files={FOLLOW_UP_FOLDER_FILES}
              onFileSelect={(file) =>
                setSelectedFolderFile(`Selected "${file.name}". Sign in to review follow-ups.`)
              }
            />
          </ParallaxOffset>
        </div>

        <div className="mt-10 text-center empty:hidden">
          {selectedFolderFile ? (
            <button
              type="button"
              onClick={onSignInClick}
              className="rounded-full border border-white/15 bg-white/[0.06] px-4 py-1.5 text-xs text-zinc-200 backdrop-blur-md transition hover:border-white/30 hover:bg-white/[0.1]"
            >
              {selectedFolderFile}
            </button>
          ) : null}
        </div>
      </section>

      <section
        id="how-it-works"
        className="relative isolate mx-auto max-w-7xl scroll-mt-16 px-4 py-16 sm:px-6 lg:px-8 lg:py-24"
      >
        <motion.div
          initial={prefersReducedMotion ? false : { opacity: 0, y: 20 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true, amount: "some" }}
          transition={{ duration: 0.5 }}
          className="mx-auto flex max-w-2xl flex-col items-center text-center"
        >
          <h2 className="text-3xl font-semibold tracking-tight text-white sm:text-4xl">
            How it works
          </h2>
          <p className="mt-5 max-w-xl text-base leading-7 text-zinc-300">
            Connect your inbox and catalog once. When a buyer sends a request,
            QuoteKnit brings the details together, checks stock and pricing,
            and prepares a draft. Your team decides what goes out.
          </p>
        </motion.div>

        <div ref={workflowRow} className="mx-auto mt-10 grid max-w-md gap-5 min-[900px]:max-w-none min-[900px]:grid-cols-3">
          <ParallaxOffset from={24} to={-12} className="h-full">
            <WorkflowCard index={0} revealRow={wideWorkflow ? rowVisible : undefined}>
              <div className="p-7">
                <h3 className="text-2xl font-semibold tracking-tight text-white">
                  Receive
                </h3>
                <p className="mt-1.5 text-sm leading-relaxed text-zinc-300">
                  Follow the request across channels in one conversation.
                </p>
              </div>
              <div className="relative border-t border-white/[0.07]">
                {INCOMING_MESSAGES.map((msg) => {
                  const Icon = msg.Icon;
                  return (
                    <div
                      key={msg.sender}
                      className="flex items-start gap-3 border-b border-white/[0.06] px-6 py-4 last:border-b-0"
                    >
                      <Icon className="mt-0.5 size-5 shrink-0" />
                      <div className="min-w-0 flex-1">
                        <div className="flex items-center justify-between gap-2 text-xs">
                          <span className="truncate font-medium text-zinc-100">
                            {msg.sender}
                          </span>
                          <span className="shrink-0 text-[11px] text-zinc-300">
                            {msg.time}
                          </span>
                        </div>
                        <p className="mt-0.5 leading-5 text-xs text-zinc-300">
                          {msg.text}
                        </p>
                      </div>
                    </div>
                  );
                })}
              </div>
            </WorkflowCard>
          </ParallaxOffset>

          <ParallaxOffset from={42} to={-21} className="h-full">
            <WorkflowCard index={1} revealRow={wideWorkflow ? rowVisible : undefined}>
              <div className="p-7">
                <h3 className="text-2xl font-semibold tracking-tight text-white">
                  Draft
                </h3>
                <p className="mt-1.5 text-sm leading-relaxed text-zinc-300">
                  Review the sizes, fabric and delivery date against the original request.
                </p>
              </div>
              <div className="border-t border-white/[0.07]">
                {DRAFT_SPEC_ROWS.map((row) => (
                  <div
                    key={row.label}
                    className="flex items-center justify-between border-b border-white/[0.06] px-6 py-3 text-xs last:border-b-0"
                  >
                    <span className="text-zinc-300">{row.label}</span>
                    <span className="font-medium text-zinc-100">{row.value}</span>
                  </div>
                ))}
              </div>
            </WorkflowCard>
          </ParallaxOffset>

          <ParallaxOffset from={30} to={-15} className="h-full">
            <WorkflowCard index={2} revealRow={wideWorkflow ? rowVisible : undefined}>
              <div className="p-7">
                <h3 className="text-2xl font-semibold tracking-tight text-white">
                  Approve
                </h3>
                <p className="mt-1.5 text-sm leading-relaxed text-zinc-300">
                  Check the rates and available quantities before approving the quote.
                </p>
              </div>
              <div className="border-t border-white/[0.07] bg-white/[0.015]">
                <div className="flex items-center justify-between border-b border-white/[0.06] px-6 py-3 text-xs">
                  <span className="text-zinc-300">200 × Size M</span>
                  <span className="text-zinc-200">$840.00</span>
                </div>
                <div className="flex items-center justify-between border-b border-white/[0.06] px-6 py-3 text-xs">
                  <span className="text-zinc-300">300 × Size L</span>
                  <span className="text-zinc-200">$1,260.00</span>
                </div>
                <div className="flex items-center justify-between border-b border-white/[0.06] px-6 py-3.5">
                  <span className="text-xs text-zinc-300">Total</span>
                  <span className="text-base font-semibold text-white">
                    USD 2,100.00
                  </span>
                </div>
                <div className="flex items-center justify-between px-6 py-4 text-xs">
                  <span className="inline-flex items-center gap-1.5 text-zinc-300">
                    <Lock className="h-3.5 w-3.5" />
                    <span>Ready for approval</span>
                  </span>
                  <span className="inline-flex items-center gap-1 text-emerald-300">
                    <CheckCircle2 className="h-3.5 w-3.5" />
                    <span>In Stock</span>
                  </span>
                </div>
              </div>
            </WorkflowCard>
          </ParallaxOffset>
        </div>
      </section>

      <EnquiryPreview />

      {/* Section 5: Interactive Peak Chart Cards */}
      <section className="relative mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8 lg:py-24">
        <motion.div
          initial={prefersReducedMotion ? false : { opacity: 0, y: 20 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true, amount: "some" }}
          transition={{ duration: 0.5 }}
          className="mx-auto flex max-w-2xl flex-col items-center text-center"
        >
          <h2 className="text-3xl font-semibold tracking-tight text-white sm:text-4xl">
            See What Moves Your Sales Desk
          </h2>
          <p className="mt-3 text-sm leading-relaxed text-zinc-400 sm:text-base">
            Switch periods or hover either curve to inspect illustrative buyer demand and target turnaround goals.
          </p>
        </motion.div>

        <div className="relative mt-12 flex flex-col items-center justify-center gap-12 lg:flex-row lg:gap-14">
          {(() => {
            const enquirySeries = SAMPLE_ENQUIRY_SERIES[enquiryPeriod];
            const enquiryAvg = Math.round(
              enquirySeries.data.reduce((sum, n) => sum + n, 0) / enquirySeries.data.length,
            );
            const speedSeries = TARGET_SPEED_SERIES[speedPeriod];
            return (
              <>
                <ParallaxOffset from={24} to={-18}>
                  <PeakChart
                    width={peakWidth}
                    palette="iris"
                    data={enquirySeries.data}
                    labels={enquirySeries.labels}
                    value={enquirySeries.value}
                    valueSuffix=""
                    title="Sample Enquiry Volume"
                    badgeText="Peak volume"
                    description="Combined WhatsApp, Gmail, and web chat buyer requests tracked in one queue."
                    updatedText="Sample preview"
                    period={enquiryPeriod}
                    onPeriodChange={setEnquiryPeriod}
                    formatValue={(v) => `${Math.round(v)}`}
                    stats={[
                      { label: "Period average", value: `${enquiryAvg} enquiries` },
                      { label: "Data source", value: "Sample data" },
                    ]}
                  />
                </ParallaxOffset>
                <ParallaxOffset from={24} to={-18}>
                  <PeakChart
                    width={peakWidth}
                    palette="amber"
                    data={speedSeries.data}
                    labels={speedSeries.labels}
                    value={speedSeries.value}
                    valueSuffix="%"
                    title="Time Saved Goal"
                    badgeText="Target"
                    description="Planned reduction in manual spec sorting and spreadsheet lookups per quote."
                    updatedText="Target benchmark"
                    period={speedPeriod}
                    onPeriodChange={setSpeedPeriod}
                    formatValue={(v) => `${Math.round(v)}%`}
                    stats={[
                      { label: "Baseline", value: "Manual sheets" },
                      { label: "Measurement", value: "Pending pilot" },
                    ]}
                  />
                </ParallaxOffset>
              </>
            );
          })()}
        </div>
      </section>

      {/* Section 6: FAQ */}
      <section
        id="faq"
        className="mx-auto max-w-7xl scroll-mt-16 px-4 py-16 sm:px-6 lg:px-8 lg:py-24"
      >
        <div className="grid grid-cols-1 gap-10 lg:grid-cols-12">
          <div className="space-y-3 lg:sticky lg:top-24 lg:col-span-5 lg:self-start">
            <h2 className="text-3xl font-semibold tracking-tight text-white sm:text-4xl">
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

      <LandingFooter onSignIn={onSignInClick} onNavigate={scrollToSection} />
    </div>
  );
}
