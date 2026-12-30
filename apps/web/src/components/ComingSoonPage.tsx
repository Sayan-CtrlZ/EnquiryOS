import { ArrowLeft } from "lucide-react";
import { EnquiryOSIcon } from "./brand/enquiryos-logo";
import GatewayFlow from "./ui/gateway-flow";

interface ComingSoonPageProps {
  onNavigateHome: (section?: string) => void;
}

const primary =
  "flex min-h-12 w-full items-center justify-center gap-2 rounded-full bg-white px-4 text-sm font-semibold text-black transition hover:bg-zinc-200";

export function ComingSoonPage({ onNavigateHome }: ComingSoonPageProps) {
  return (
    <div className="dark relative isolate flex min-h-dvh flex-col bg-black text-white [color-scheme:dark]">
      <div className="pointer-events-none fixed inset-0 -z-10" aria-hidden="true">
        <GatewayFlow mode="dark" opacity={0.92} density={0.85} size={1.25} />
        <div className="absolute inset-0 bg-linear-to-b from-black/50 via-transparent to-black/50" />
      </div>

      <header className="sticky top-0 z-30 bg-black/65 backdrop-blur-lg">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
          <button
            type="button"
            onClick={() => onNavigateHome()}
            className="inline-flex min-h-10 items-center gap-2.5 text-[15px] font-semibold tracking-tight"
          >
            <span className="grid size-8 place-items-center rounded-md bg-white text-black">
              <EnquiryOSIcon size={16} />
            </span>
            QuoteKnit
          </button>

          <nav
            aria-label="Landing sections"
            className="hidden gap-7 text-[13px] text-zinc-400 md:flex"
          >
            {["Features", "Folders", "How It Works", "FAQ"].map((label) => (
              <button
                key={label}
                type="button"
                onClick={() =>
                  onNavigateHome(label.toLowerCase().replaceAll(" ", "-"))
                }
                className="hover:text-white"
              >
                {label}
              </button>
            ))}
          </nav>

          <button
            type="button"
            onClick={() => onNavigateHome()}
            className="liquid-glass inline-flex min-h-10 items-center rounded-full px-4 py-2.5 text-[13px] font-medium hover:bg-white/10 sm:px-5"
          >
            Back to home
          </button>
        </div>
      </header>

      <main className="flex flex-1 flex-col items-center justify-center px-4 pt-8 pb-[max(2rem,env(safe-area-inset-bottom))]">
        <section
          aria-labelledby="coming-soon-heading"
          className="liquid-glass auth-panel w-full max-w-[440px] space-y-6 rounded-[28px] p-6 text-center sm:p-10"
        >
          <div className="liquid-glass mx-auto grid size-14 place-items-center rounded-2xl">
            <EnquiryOSIcon size={29} strokeWidth={1.6} />
          </div>

          <div className="space-y-2.5">
            <span className="inline-flex items-center rounded-full border border-white/15 bg-white/[0.06] px-3 py-1 text-[11px] font-medium tracking-wide text-zinc-300 uppercase">
              Pre-launch
            </span>
            <h1
              id="coming-soon-heading"
              className="text-3xl font-semibold tracking-tight sm:text-4xl"
            >
              Coming soon
            </h1>
            <p className="text-sm leading-6 text-zinc-400">
              QuoteKnit is not launched yet. Workspace access and sign-in will
              open when we go live.
            </p>
          </div>

          <button
            type="button"
            onClick={() => onNavigateHome()}
            className={primary}
          >
            <ArrowLeft size={16} /> Back to home
          </button>
        </section>
      </main>
    </div>
  );
}
