import { useEffect, useRef, useState } from "react";
import { motion, useReducedMotion, useScroll, useTransform } from "motion/react";
import {
  CheckCircle2,
  Lock,
  Menu,
  X,
} from "lucide-react";
import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
} from "@/components/ui/accordion";
import {
  GmailColorIcon,
  PdfColorIcon,
  SheetsColorIcon,
  VoiceColorIcon,
  WebChatColorIcon,
  WhatsAppColorIcon,
} from "@/components/ui/brand-icons";
import GlassFolder, { type FolderFile } from "@/components/ui/glass-folder-cards";
import { PeakChart } from "@/components/ui/peak-chart";
import { RetainerSolutionShowcase } from "@/components/ui/retainer-solution-showcase";
import { ShinyButton } from "@/components/ui/shiny-button";
import { EnquiryOSIcon } from "@/components/brand/enquiryos-logo";
import { ParallaxOffset, ScrollProgressBar } from "./Parallax";
import { SilkShaderBackground } from "./SilkShaderBackground";
import { SpotlightCard } from "./SpotlightCard";

interface LandingPageProps {
  onSignInClick: () => void;
}

const CHANNEL_STRIP = [
  { label: "Gmail", Icon: GmailColorIcon },
  { label: "WhatsApp", Icon: WhatsAppColorIcon },
  { label: "Web Chat", Icon: WebChatColorIcon },
  { label: "Voice Notes", Icon: VoiceColorIcon },
  { label: "Catalog CSV", Icon: SheetsColorIcon },
  { label: "PDF Policies", Icon: PdfColorIcon },
] as const;

const MATCH_PLATFORMS = [
  { name: "Gmail", status: "Connected", Icon: GmailColorIcon },
  { name: "WhatsApp", status: "Active", Icon: WhatsAppColorIcon },
  { name: "Web Chat", status: "Live", Icon: WebChatColorIcon },
  { name: "Voice Notes", status: "Transcript", Icon: VoiceColorIcon },
  { name: "Catalog CSV", status: "Synced", Icon: SheetsColorIcon },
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

export function LandingPage({ onSignInClick }: LandingPageProps) {
  const prefersReducedMotion = useReducedMotion();
  const heroRef = useRef<HTMLElement | null>(null);
  const { scrollYProgress: heroScrollProgress } = useScroll({
    target: heroRef,
    offset: ["start start", "end start"],
  });
  const heroSceneY = useTransform(heroScrollProgress, [0, 1], [0, 120]);
  const heroSceneScale = useTransform(heroScrollProgress, [0, 1], [1, 1.06]);
  const heroSceneOpacity = useTransform(heroScrollProgress, [0, 1], [1, 0.2]);
  const heroCopyY = useTransform(heroScrollProgress, [0, 1], [0, -52]);
  const heroCopyOpacity = useTransform(heroScrollProgress, [0, 1], [1, 0.28]);
  const heroBeamY = useTransform(heroScrollProgress, [0, 1], [0, -90]);
  const heroEmblemY = useTransform(heroScrollProgress, [0, 1], [0, -76]);
  const heroEmblemScale = useTransform(heroScrollProgress, [0, 1], [1, 0.9]);

  const [activeMatchIdx, setActiveMatchIdx] = useState<number>(1);
  const [mobileNavOpen, setMobileNavOpen] = useState<boolean>(false);
  const [selectedFolderFile, setSelectedFolderFile] = useState<string | null>(null);
  const [enquiryPeriod, setEnquiryPeriod] = useState<string>("Monthly");
  const [speedPeriod, setSpeedPeriod] = useState<string>("Monthly");
  const [folderWidth, setFolderWidth] = useState<number>(() => {
    if (typeof window === "undefined") return 336;
    if (window.innerWidth < 400) return 296;
    if (window.innerWidth >= 1024 && window.innerWidth < 1280) return 296;
    return 336;
  });
  const [peakWidth, setPeakWidth] = useState<number>(() => {
    if (typeof window === "undefined") return 380;
    if (window.innerWidth < 420) return 276;
    if (window.innerWidth < 768) return 330;
    return 380;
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
      if (window.innerWidth < 400) {
        setFolderWidth(296);
      } else if (window.innerWidth >= 1024 && window.innerWidth < 1280) {
        setFolderWidth(296);
      } else {
        setFolderWidth(336);
      }
      if (window.innerWidth < 420) {
        setPeakWidth(276);
      } else if (window.innerWidth < 768) {
        setPeakWidth(330);
      } else {
        setPeakWidth(380);
      }
    }
    window.addEventListener("resize", updateWidth);
    return () => window.removeEventListener("resize", updateWidth);
  }, []);

  useEffect(() => {
    if (prefersReducedMotion) return;
    const matchTimer = window.setInterval(() => {
      setActiveMatchIdx((prev) => (prev + 1) % MATCH_PLATFORMS.length);
    }, 2400);
    return () => window.clearInterval(matchTimer);
  }, [prefersReducedMotion]);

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
    <div className="min-h-screen w-full overflow-x-clip bg-black text-white selection:bg-white selection:text-black">
      {/* Minimal Frosted Header */}
      <header className="sticky top-0 z-40 w-full border-b border-white/[0.08] bg-black/80 backdrop-blur-xl">
        <ScrollProgressBar />
        <div className="mx-auto flex h-14 max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
          <button
            type="button"
            onClick={() => scrollToSection("top")}
            className="inline-flex items-center gap-2.5 text-left select-none"
          >
            <span className="inline-flex size-7 items-center justify-center rounded-md border border-white/15 bg-white text-black shadow-xs">
              <EnquiryOSIcon className="size-4" />
            </span>
            <span className="text-sm font-semibold tracking-tight text-white">
              QuoteKnit
            </span>
          </button>

          <nav
            aria-label="Landing sections"
            className="hidden items-center gap-7 text-xs text-zinc-400 md:flex"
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
              className="hidden px-2 py-1.5 text-xs font-medium text-zinc-300 transition hover:text-white sm:inline-flex"
            >
              Sign In
            </button>
            <ShinyButton
              size="sm"
              label="Get Started"
              onClick={onSignInClick}
              fillColor="#000000"
              accentColor="#d4d4d8"
              accentSoftColor="#ffffff"
              cornerRadius={999}
            />
            <button
              type="button"
              onClick={() => setMobileNavOpen((prev) => !prev)}
              aria-label={mobileNavOpen ? "Close menu" : "Open menu"}
              className="inline-flex size-8 items-center justify-center rounded-md border border-white/15 bg-white/[0.04] text-zinc-200 md:hidden"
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
          <div className="absolute inset-x-0 top-full z-50 border-b border-white/[0.08] bg-black/95 px-4 py-3 shadow-[0_24px_50px_rgba(0,0,0,0.9)] backdrop-blur-xl md:hidden">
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
        className="relative flex min-h-[calc(100svh-3.5rem)] flex-col items-center justify-between overflow-hidden bg-black px-4 pt-12 pb-6 sm:px-6 sm:pt-16 sm:pb-7 lg:pt-20"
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
            Connect Gmail, WhatsApp, chat, and voice notes — turn buyer enquiries
            into verified price quotes without copy-pasting into spreadsheets.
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

        {/* Official Colored Platform Strip (pinned low inside first viewport) */}
        <div className="relative z-10 mt-14 w-full max-w-6xl overflow-hidden border-t border-white/[0.08] pt-5 sm:mt-16">
          <div
            aria-hidden="true"
            className="pointer-events-none absolute inset-y-0 left-0 z-10 w-16 bg-gradient-to-r from-black to-transparent"
          />
          <div
            aria-hidden="true"
            className="pointer-events-none absolute inset-y-0 right-0 z-10 w-16 bg-gradient-to-l from-black to-transparent"
          />
          <div className="landing-marquee-track flex w-max items-center gap-10 sm:gap-14">
            {[...CHANNEL_STRIP, ...CHANNEL_STRIP, ...CHANNEL_STRIP].map((item, idx) => {
              const Icon = item.Icon;
              return (
                <div
                  key={`${item.label}-${idx}`}
                  className="inline-flex shrink-0 items-center gap-2.5 text-xs font-medium text-zinc-300"
                >
                  <Icon className="size-4" />
                  <span>{item.label}</span>
                </div>
              );
            })}
          </div>
        </div>
      </section>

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
          eyebrow="FEATURES & AGENTS"
          heading={"Connect every buyer channel,\nquote with verified rules"}
          subtitle="QuoteKnit links Gmail, WhatsApp, chat, voice notes, catalogs, and PDF policies into one hub — powered by extraction, hybrid RAG, and human-approved pricing."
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
          <span className="inline-flex items-center rounded-full border border-white/15 bg-white/[0.04] px-4 py-1 text-[11px] font-medium tracking-wider text-zinc-300 uppercase backdrop-blur-md">
            Interactive Folders
          </span>
          <h2 className="mt-4 text-3xl font-semibold tracking-tight text-white sm:text-4xl">
            Every Document, Neatly Filed
          </h2>
          <p className="mt-3 text-sm leading-relaxed text-zinc-400 sm:text-base">
            Hover over a folder to look inside, click to open its sheets, or tap{" "}
            <span className="font-semibold text-white">+</span> to drop in a new buyer request.
          </p>
        </motion.div>

        <div className="relative mt-14 grid grid-cols-1 items-end justify-items-center gap-x-6 gap-y-14 md:grid-cols-2 lg:grid-cols-3 xl:gap-x-10">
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
                setSelectedFolderFile(`Selected "${file.name}" (${file.meta ?? "Enquiry"}) — sign in to open in Inbox.`)
              }
            />
          </ParallaxOffset>

          <ParallaxOffset from={46} to={-30}>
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
                setSelectedFolderFile(`Selected "${file.name}" (${file.meta ?? "Draft"}) — sign in to approve or download PDF.`)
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
                setSelectedFolderFile(`Selected "${file.name}" (${file.meta ?? "Source"}) — sign in to search policies.`)
              }
            />
          </ParallaxOffset>
        </div>

        <div className="mt-10 flex flex-col items-center gap-2 text-center">
          <p className="text-xs tracking-wider text-zinc-500 uppercase">
            Hover to tilt · Click folder to open · Tap + to add a request
          </p>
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

      {/* Section 4: Onion AI-Style Edge-to-Edge 4-Card Row (No box-inside-box clutter) */}
      <section
        id="how-it-works"
        className="relative mx-auto max-w-7xl scroll-mt-16 px-4 py-16 sm:px-6 lg:px-8 lg:py-24"
      >
        <motion.div
          initial={prefersReducedMotion ? false : { opacity: 0, y: 20 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true, amount: "some" }}
          transition={{ duration: 0.5 }}
          className="mx-auto flex max-w-2xl flex-col items-center text-center"
        >
          <span className="inline-flex items-center rounded-full border border-white/15 bg-white/[0.04] px-4 py-1 text-[11px] font-medium tracking-wider text-zinc-300 uppercase backdrop-blur-md">
            Receive · Connect · Draft · Approve
          </span>
          <h2 className="mt-4 text-3xl font-semibold tracking-tight text-white sm:text-4xl">
            How it Works
          </h2>
          <p className="mt-3 text-sm text-zinc-400 sm:text-base">
            From raw buyer message to an approved quote in four clean steps.
          </p>
        </motion.div>

        <div className="mt-12 grid grid-cols-1 gap-5 md:grid-cols-2 xl:grid-cols-4">
          {/* Card 1: Edge-to-edge live message feed with colored platform icons */}
          <ParallaxOffset from={20} to={-14} className="h-full">
            <div className="flex h-full min-h-[380px] flex-col justify-between overflow-hidden rounded-2xl border border-white/[0.08] bg-gradient-to-b from-[#09090b] to-black shadow-[inset_0_1px_0_rgba(255,255,255,0.08)]">
              <div className="p-6 pb-4">
                <h3 className="text-lg font-semibold tracking-tight text-white">
                  Receive
                </h3>
                <p className="mt-1.5 text-sm leading-relaxed text-zinc-400">
                  Messages arrive in one thread without duplicate tickets.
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
                          <span className="shrink-0 text-[11px] text-zinc-500">
                            {msg.time}
                          </span>
                        </div>
                        <p className="mt-0.5 truncate text-xs text-zinc-400">
                          {msg.text}
                        </p>
                      </div>
                    </div>
                  );
                })}
                <div
                  aria-hidden="true"
                  className="pointer-events-none absolute inset-x-0 bottom-0 h-10 bg-gradient-to-t from-black to-transparent"
                />
              </div>
            </div>
          </ParallaxOffset>

          {/* Card 2: Faithful to Onion AI "Deploy to CORA" edge-to-edge platform stack */}
          <ParallaxOffset from={20} to={-14} className="h-full">
            <div className="flex h-full min-h-[380px] flex-col justify-between overflow-hidden rounded-2xl border border-white/[0.08] bg-gradient-to-b from-[#09090b] to-black shadow-[inset_0_1px_0_rgba(255,255,255,0.08)]">
              <div className="p-6 pb-4">
                <h3 className="text-lg font-semibold tracking-tight text-white">
                  Connect
                </h3>
                <p className="mt-1.5 text-sm leading-relaxed text-zinc-400">
                  Link your buyer channels and approved catalog sources.
                </p>
              </div>
              <div className="border-t border-white/[0.07] py-2">
                {MATCH_PLATFORMS.map((item, idx) => {
                  const Icon = item.Icon;
                  const isActive = activeMatchIdx === idx;
                  return (
                    <button
                      key={item.name}
                      type="button"
                      onClick={() => setActiveMatchIdx(idx)}
                      className={`relative flex w-full items-center justify-between px-6 py-3 text-left text-xs transition ${
                        isActive ? "text-black" : "text-zinc-300 hover:text-white"
                      }`}
                    >
                      {isActive ? (
                        <motion.span
                          layoutId="onion-platform-highlight"
                          transition={{ type: "spring", stiffness: 360, damping: 32 }}
                          className="absolute inset-0 bg-gradient-to-r from-zinc-300 via-white to-zinc-300 shadow-[0_0_24px_rgba(255,255,255,0.2)]"
                        />
                      ) : null}
                      <span className="relative z-10 inline-flex items-center gap-3 font-medium">
                        <Icon className="size-4.5 shrink-0" />
                        <span>{item.name}</span>
                      </span>
                      <span
                        className={`relative z-10 text-[11px] ${
                          isActive ? "font-semibold text-zinc-700" : "text-zinc-500"
                        }`}
                      >
                        {item.status}
                      </span>
                    </button>
                  );
                })}
              </div>
            </div>
          </ParallaxOffset>

          {/* Card 3: Edge-to-edge clean hairline spec sheet */}
          <ParallaxOffset from={20} to={-14} className="h-full">
            <div className="flex h-full min-h-[380px] flex-col justify-between overflow-hidden rounded-2xl border border-white/[0.08] bg-gradient-to-b from-[#09090b] to-black shadow-[inset_0_1px_0_rgba(255,255,255,0.08)]">
              <div className="p-6 pb-4">
                <h3 className="text-lg font-semibold tracking-tight text-white">
                  Draft
                </h3>
                <p className="mt-1.5 text-sm leading-relaxed text-zinc-400">
                  Extracts product specs, sizes, and deadlines automatically.
                </p>
              </div>
              <div className="border-t border-white/[0.07]">
                {DRAFT_SPEC_ROWS.map((row) => (
                  <div
                    key={row.label}
                    className="flex items-center justify-between border-b border-white/[0.06] px-6 py-3 text-xs last:border-b-0"
                  >
                    <span className="text-zinc-500">{row.label}</span>
                    <span className="font-medium text-zinc-100">{row.value}</span>
                  </div>
                ))}
              </div>
            </div>
          </ParallaxOffset>

          {/* Card 4: Edge-to-edge quote ledger & approval footer */}
          <ParallaxOffset from={20} to={-14} className="h-full">
            <div className="flex h-full min-h-[380px] flex-col justify-between overflow-hidden rounded-2xl border border-white/[0.08] bg-gradient-to-b from-[#09090b] to-black shadow-[inset_0_1px_0_rgba(255,255,255,0.08)]">
              <div className="p-6 pb-4">
                <h3 className="text-lg font-semibold tracking-tight text-white">
                  Approve
                </h3>
                <p className="mt-1.5 text-sm leading-relaxed text-zinc-400">
                  Every rate and stock line is checked before sending.
                </p>
              </div>
              <div className="border-t border-white/[0.07] bg-white/[0.015]">
                <div className="flex items-center justify-between border-b border-white/[0.06] px-6 py-3 text-xs">
                  <span className="text-zinc-400">200 × Size M</span>
                  <span className="text-zinc-200">$840.00</span>
                </div>
                <div className="flex items-center justify-between border-b border-white/[0.06] px-6 py-3 text-xs">
                  <span className="text-zinc-400">300 × Size L</span>
                  <span className="text-zinc-200">$1,260.00</span>
                </div>
                <div className="flex items-center justify-between border-b border-white/[0.06] px-6 py-3.5">
                  <span className="text-xs text-zinc-400">Total</span>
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
            </div>
          </ParallaxOffset>
        </div>
      </section>

      {/* Section 5: Interactive Peak Chart Cards */}
      <section className="relative mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8 lg:py-24">
        <motion.div
          initial={prefersReducedMotion ? false : { opacity: 0, y: 20 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true, amount: "some" }}
          transition={{ duration: 0.5 }}
          className="mx-auto flex max-w-2xl flex-col items-center text-center"
        >
          <span className="inline-flex items-center rounded-full border border-white/15 bg-white/[0.04] px-4 py-1 text-[11px] font-medium tracking-wider text-zinc-300 uppercase backdrop-blur-md">
            Live Visibility
          </span>
          <h2 className="mt-4 text-3xl font-semibold tracking-tight text-white sm:text-4xl">
            See What Moves Your Sales Desk
          </h2>
          <p className="mt-3 text-sm leading-relaxed text-zinc-400 sm:text-base">
            Hover across any curve or switch periods to see how QuoteKnit tracks enquiry volume and quote turnaround.
          </p>
        </motion.div>

        <div className="relative mt-12 flex flex-col items-center justify-center gap-12 overflow-hidden rounded-3xl border border-white/[0.08] bg-black px-4 py-14 shadow-[0_28px_80px_-16px_rgba(0,0,0,0.95)] sm:px-8 lg:flex-row lg:gap-16 lg:py-16">
          <ParallaxOffset from={24} to={-18}>
            <PeakChart
              width={peakWidth}
              data={SAMPLE_ENQUIRY_SERIES[enquiryPeriod].data}
              labels={SAMPLE_ENQUIRY_SERIES[enquiryPeriod].labels}
              value={SAMPLE_ENQUIRY_SERIES[enquiryPeriod].value}
              valueSuffix=""
              title="Sample Enquiry Volume"
              caption="Interactive preview trend"
              updatedText="Sample preview"
              period={enquiryPeriod}
              onPeriodChange={setEnquiryPeriod}
              formatValue={(v) => `${Math.round(v)}`}
            />
          </ParallaxOffset>
          <ParallaxOffset from={24} to={-18}>
            <PeakChart
              width={peakWidth}
              accent="#2ec99a"
              data={TARGET_SPEED_SERIES[speedPeriod].data}
              labels={TARGET_SPEED_SERIES[speedPeriod].labels}
              value={TARGET_SPEED_SERIES[speedPeriod].value}
              valueSuffix="%"
              title="Time Saved Goal"
              caption="Target faster quote turnaround"
              updatedText="Target benchmark"
              period={speedPeriod}
              onPeriodChange={setSpeedPeriod}
              formatValue={(v) => `${Math.round(v)}%`}
            />
          </ParallaxOffset>
        </div>
        <p className="mt-5 text-center text-xs text-zinc-500">
          Interactive sample previews — hover along each curve or switch Weekly / Monthly / Yearly.
        </p>
      </section>

      {/* Section 6: FAQ */}
      <section
        id="faq"
        className="mx-auto max-w-7xl scroll-mt-16 px-4 py-16 sm:px-6 lg:px-8 lg:py-24"
      >
        <div className="grid grid-cols-1 gap-10 lg:grid-cols-12">
          <div className="space-y-3 lg:sticky lg:top-24 lg:col-span-5 lg:self-start">
            <span className="inline-flex items-center rounded-full border border-white/15 bg-white/[0.04] px-4 py-1 text-[11px] font-medium tracking-wider text-zinc-300 uppercase backdrop-blur-md">
              FAQ
            </span>
            <h2 className="text-3xl font-semibold tracking-tight text-white sm:text-4xl">
              Your Questions Answered
            </h2>
            <p className="text-sm leading-relaxed text-zinc-400">
              Everything you need to know about how QuoteKnit fits into your daily sales workflow.
            </p>
          </div>

          <div className="lg:col-span-7">
            <Accordion
              type="single"
              collapsible
              defaultValue="channels"
              className="space-y-3"
            >
              {FAQ_ITEMS.map((item) => (
                <AccordionItem
                  key={item.id}
                  value={item.id}
                  className="rounded-2xl border border-white/[0.08] bg-[#050506] px-5 transition data-[state=open]:border-white/20 data-[state=open]:bg-[#0b0b0d]"
                >
                  <AccordionTrigger className="py-4 text-sm font-medium text-white hover:no-underline">
                    {item.question}
                  </AccordionTrigger>
                  <AccordionContent className="pb-4 text-sm leading-relaxed text-zinc-300">
                    {item.answer}
                  </AccordionContent>
                </AccordionItem>
              ))}
            </Accordion>
          </div>
        </div>
      </section>

      {/* Section 8: Final CTA with ShinyButton + Giant Outlined Wordmark */}
      <footer className="border-t border-white/[0.08] px-4 pt-16 pb-6 sm:px-6 lg:px-8">
        <div className="mx-auto max-w-7xl">
          <SpotlightCard className="p-8 text-center sm:p-14">
            <h2 className="text-2xl font-semibold tracking-tight text-white sm:text-4xl">
              Ready to reply faster and close more orders?
            </h2>
            <p className="mx-auto mt-3 max-w-md text-sm leading-relaxed text-zinc-400">
              Open the workspace with pre-filled demo credentials to try live
              enquiries, stock checks, and quote approvals.
            </p>
            <div className="mt-8 flex items-center justify-center">
              <ShinyButton
                label="Sign In to Workspace"
                onClick={onSignInClick}
                fillColor="#000000"
                accentColor="#e4e4e7"
                accentSoftColor="#ffffff"
                cornerRadius={999}
              />
            </div>
          </SpotlightCard>

          <div className="mt-10 flex flex-wrap items-center justify-between gap-4 text-xs text-zinc-500">
            <div className="inline-flex items-center gap-2 text-zinc-300">
              <EnquiryOSIcon className="size-4" />
              <span className="font-semibold text-white">QuoteKnit</span>
            </div>
            <div className="flex items-center gap-6">
              <button
                type="button"
                onClick={() => scrollToSection("features")}
                className="hover:text-zinc-300"
              >
                Features
              </button>
              <button
                type="button"
                onClick={() => scrollToSection("folders")}
                className="hover:text-zinc-300"
              >
                Folders
              </button>
              <button
                type="button"
                onClick={() => scrollToSection("how-it-works")}
                className="hover:text-zinc-300"
              >
                How It Works
              </button>
              <button
                type="button"
                onClick={() => scrollToSection("faq")}
                className="hover:text-zinc-300"
              >
                FAQ
              </button>
              <button
                type="button"
                onClick={onSignInClick}
                className="hover:text-zinc-300"
              >
                Sign In
              </button>
            </div>
          </div>

          <ParallaxOffset from={40} to={-10}>
            <div
              aria-hidden="true"
              className="mt-8 overflow-hidden text-center select-none"
            >
              <span
                className="block text-[clamp(3.2rem,14vw,10.5rem)] leading-none font-bold tracking-tighter text-transparent"
                style={{
                  WebkitTextStroke: "1px rgba(255,255,255,0.14)",
                }}
              >
                QuoteKnit
              </span>
            </div>
          </ParallaxOffset>
        </div>
      </footer>
    </div>
  );
}
