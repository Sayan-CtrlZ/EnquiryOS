import { ArrowUp, ArrowUpRight, Github } from "lucide-react";
import { EnquiryOSIcon } from "@/components/brand/enquiryos-logo";
import { REPO_URL } from "@/config/seo";
import { SilkShaderBackground } from "./SilkShaderBackground";
import { ParallaxOffset } from "./Parallax";

const sections = [
  ["Features", "features"],
  ["Voice", "voice"],
  ["Folders", "folders"],
  ["How it works", "how-it-works"],
  ["Roles", "security"],
  ["FAQ", "faq"],
];
const resources = [
  ["Documentation", "README.md"],
  ["Changelog", "CHANGELOG.md"],
  ["Contributing", "CONTRIBUTING.md"],
  ["Security", "SECURITY.md"],
];

interface LandingFooterProps {
  onSignIn: () => void;
  onNavigate: (id: string) => void;
  comingSoon?: boolean;
}

export function LandingFooter({
  onSignIn,
  onNavigate,
  comingSoon = false,
}: LandingFooterProps) {
  return (
    <footer className="relative isolate overflow-hidden bg-black text-white">
      <div aria-hidden="true" className="pointer-events-none absolute inset-0 -z-10 grayscale [mask-image:linear-gradient(transparent,black_25%,black_68%,transparent)]">
        <ParallaxOffset className="h-full" from={-75} to={65}>
          <div className="absolute -inset-y-20 inset-x-0 opacity-55">
            <SilkShaderBackground />
          </div>
          <div className="absolute inset-0 bg-[radial-gradient(ellipse_at_70%_28%,#ffffff0d,transparent_60%)]" />
        </ParallaxOffset>
      </div>
      <div className="mx-auto max-w-7xl px-5 pt-16 sm:px-8">
        <div className="footer-invite flex flex-col items-start justify-between gap-5 pt-8 pb-4 md:flex-row md:items-center md:pb-[clamp(1rem,4svh,3.5rem)]">
          <h2 className="text-[clamp(1.875rem,9vw,2.25rem)] leading-tight font-semibold tracking-tight md:text-5xl">
            Ready to draft<br />your next quote?
          </h2>
          <button
            type="button"
            onClick={onSignIn}
            className="inline-flex items-center gap-5 liquid-glass rounded-full grayscale px-6 py-3.5 text-sm font-semibold transition-colors hover:bg-white/15"
          >
            {comingSoon ? "Coming Soon" : "Sign in to workspace"} <ArrowUpRight aria-hidden="true" size={18} />
          </button>
        </div>

        <div className="footer-links grid grid-cols-2 gap-x-5 gap-y-6 py-6 md:grid-cols-[2fr_1fr_1fr] md:py-[clamp(1rem,4svh,4rem)]">
          <div className="footer-brand col-span-2 md:col-span-1">
            <div className="flex items-center gap-3 text-xl font-semibold tracking-tight">
              <EnquiryOSIcon className="size-8" /> QuoteKnit
            </div>
            <p className="mt-3 max-w-72 text-sm leading-6 text-zinc-400">
              One workspace for buyer enquiries, stock checks and quote approvals.
            </p>
            <a
              href={REPO_URL}
              target="_blank"
              rel="noopener noreferrer"
              className="mt-4 inline-flex min-h-10 items-center gap-2 liquid-glass rounded-full grayscale px-4 py-2 text-sm transition-colors hover:bg-white/10"
            >
              <Github aria-hidden="true" size={17} /> GitHub
              <ArrowUpRight aria-hidden="true" size={14} />
            </a>
          </div>
          <nav aria-label="Product" className="flex flex-col items-start gap-0.5 text-sm text-zinc-400">
            <h3 className="mb-1.5 font-medium text-white">Product</h3>
            {sections.map(([label, id]) => (
              <a
                key={id}
                href={`#${id}`}
                onClick={(e) => {
                  e.preventDefault();
                  onNavigate(id);
                }}
                className="inline-flex min-h-9 items-center hover:text-white"
              >
                {label}
              </a>
            ))}
          </nav>
          <nav aria-label="Resources" className="flex flex-col items-start gap-0.5 text-sm text-zinc-400">
            <h3 className="mb-1.5 font-medium text-white">Resources</h3>
            {resources.map(([label, path]) => (
              <a
                key={path}
                href={`${REPO_URL}/blob/master/${path}`}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex min-h-9 items-center gap-1 hover:text-white"
              >
                {label} <ArrowUpRight aria-hidden="true" size={13} />
              </a>
            ))}
          </nav>
        </div>

        <div aria-hidden="true" className="footer-wordmark overflow-hidden text-center select-none">
          <ParallaxOffset from={28} to={-24}>
            <span className="block bg-gradient-to-b from-zinc-500 via-zinc-800 to-black bg-clip-text pb-4 text-[min(18vw,24svh,14rem)] leading-none font-semibold tracking-[-0.075em] text-transparent">
              QuoteKnit
            </span>
          </ParallaxOffset>
        </div>
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2 py-3 text-xs text-zinc-400 md:py-5">
          <span>© {new Date().getFullYear()} Sayan Shil</span>
          <a
            href={`${REPO_URL}/blob/master/LICENSE`}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex min-h-9 items-center hover:text-white"
          >
            MIT License
          </a>
          <a
            href="#top"
            onClick={(e) => {
              e.preventDefault();
              onNavigate("top");
            }}
            className="ml-auto inline-flex min-h-9 items-center gap-2 hover:text-white"
          >
            Back to top <ArrowUp aria-hidden="true" size={15} />
          </a>
        </div>
      </div>
    </footer>
  );
}
