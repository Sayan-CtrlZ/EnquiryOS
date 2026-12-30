import { useState } from "react";
import { ArrowLeft, ArrowRight, Check, Copy, Eye, EyeOff, Mail, LockKeyhole, UserRound } from "lucide-react";
import { EnquiryOSIcon } from "./brand/enquiryos-logo";
import GatewayFlow from "./ui/gateway-flow";
import { LumaSpin } from "./ui/luma-spin";

const DEFAULT_LOGIN_EMAIL = "lead@enquiryos.local";
const DEFAULT_LOGIN_PASSWORD = "enquiryos-dev-pass";

const DEMO_ACCOUNTS = [
  { email: "rep@enquiryos.local", role: "Sales Rep" },
  { email: "lead@enquiryos.local", role: "Approver" },
  { email: "admin@enquiryos.local", role: "Admin" },
] as const;

export type AuthMode = "login" | "signup";

interface AuthPageProps {
  mode: AuthMode;
  checking: boolean;
  pending: boolean;
  error: string | null;
  onNavigate: (mode: AuthMode | null, section?: string) => void;
  onSignIn: (email: string, password: string) => Promise<void>;
  onClearError: () => void;
  onComingSoon?: () => void;
}

const field = "h-12 w-full rounded-xl border border-white/15 bg-black/70 pl-11 pr-4 text-base text-white placeholder:text-zinc-600 transition focus:border-white/40 focus:outline-none focus:ring-2 focus:ring-white/10 sm:text-sm";
const icon = "pointer-events-none absolute left-4 top-4 size-4 text-zinc-400";
const primary = "flex min-h-12 w-full items-center justify-center gap-2 rounded-full bg-white px-4 text-sm font-semibold text-black transition hover:bg-zinc-200 disabled:opacity-60";

function AccessRequest({ onComingSoon }: { onComingSoon?: () => void }) {
  const [request, setRequest] = useState("");
  const [status, setStatus] = useState("");

  if (request) {
    return (
      <div className="space-y-4">
        <textarea
          aria-label="Access request"
          readOnly
          value={request}
          onFocus={(e) => e.target.select()}
          className="min-h-36 w-full resize-y rounded-xl border border-white/15 bg-black/70 p-4 text-sm leading-6"
        />
        <button
          type="button"
          className={primary}
          onClick={async () => {
            try {
              await navigator.clipboard.writeText(request);
              setStatus("Copied. Share this request with your workspace admin.");
            } catch {
              setStatus("Select the text above and copy it to share with your admin.");
            }
          }}
        >
          Copy request <Copy size={16} />
        </button>
        <p role="status" className="text-center text-sm text-zinc-400">{status}</p>
        <button type="button" className="mx-auto block text-sm text-zinc-300 hover:text-white" onClick={() => { setRequest(""); setStatus(""); }}>
          Start over
        </button>
      </div>
    );
  }

  return (
    <form
      className="space-y-5"
      onSubmit={(event) => {
        event.preventDefault();
        if (onComingSoon) {
          onComingSoon();
          return;
        }
        const data = new FormData(event.currentTarget);
        setRequest(`Hi, I’m ${data.get("name")}. Could you add me to your QuoteKnit workspace using ${data.get("email")}? Thank you.`);
      }}
    >
      <label className="block space-y-2 text-sm font-medium">
        <span>Full name</span>
        <span className="relative block">
          <UserRound className={icon} />
          <input name="name" autoComplete="name" required pattern=".*\S.*" placeholder="Your name" className={field} />
        </span>
      </label>
      <label className="block space-y-2 text-sm font-medium">
        <span>Work email</span>
        <span className="relative block">
          <Mail className={icon} />
          <input name="email" type="email" autoComplete="email" required placeholder="you@company.com" className={field} />
        </span>
      </label>
      <button type="submit" className={primary}>Prepare access request <ArrowRight size={17} /></button>
    </form>
  );
}

function SignInForm({ error, pending, onSignIn, onClearError }: Pick<AuthPageProps, "error" | "pending" | "onSignIn" | "onClearError">) {
  const [email, setEmail] = useState(DEFAULT_LOGIN_EMAIL);
  const [password, setPassword] = useState(DEFAULT_LOGIN_PASSWORD);
  const [showPassword, setShowPassword] = useState(false);

  return (
    <form
      className="space-y-5"
      onSubmit={(event) => {
        event.preventDefault();
        if (!pending) void onSignIn(email, password);
      }}
    >
      <label className="block space-y-2 text-sm font-medium">
        <span>Staff email</span>
        <span className="relative block">
          <Mail className={icon} />
          <input id="login-email" type="email" autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} className={field} required />
        </span>
      </label>
      <div className="space-y-2 text-sm font-medium">
        <label htmlFor="login-password">Password</label>
        <div className="relative">
          <LockKeyhole className={icon} />
          <input id="login-password" type={showPassword ? "text" : "password"} autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} className={field + " pr-12!"} required />
          <button type="button" aria-label={showPassword ? "Hide password" : "Show password"} className="absolute inset-y-0 right-0 grid w-12 place-items-center text-zinc-400 hover:text-white" onClick={() => setShowPassword(!showPassword)}>
            {showPassword ? <EyeOff size={17} /> : <Eye size={17} />}
          </button>
        </div>
      </div>
      {error && <p role="alert" className="text-sm text-red-300">{error}</p>}
      <button type="submit" className={primary} disabled={pending}>
        {pending ? "Signing in…" : "Sign in to workspace"} <ArrowRight size={17} />
      </button>
      <fieldset disabled={pending}>
        <legend className="mb-3 w-full text-center text-xs text-zinc-400">Demo accounts</legend>
        <div className="grid grid-cols-3 gap-1 rounded-2xl bg-white/[0.045] p-1">
          {DEMO_ACCOUNTS.map((account) => (
            <button
              key={account.email}
              type="button"
              aria-pressed={email === account.email}
              title={account.email}
              onClick={() => {
                setEmail(account.email);
                setPassword(DEFAULT_LOGIN_PASSWORD);
                setShowPassword(false);
                onClearError();
              }}
              className="flex min-h-11 items-center justify-center gap-1 rounded-xl text-[11px] text-zinc-400 transition hover:text-white aria-pressed:bg-white/10 aria-pressed:text-white aria-pressed:shadow-[inset_0_1px_1px_#ffffff26] sm:text-xs"
            >
              {email === account.email && <Check className="hidden size-3 sm:block" />}
              {account.role}
            </button>
          ))}
        </div>
      </fieldset>
    </form>
  );
}

export function AuthPage(props: AuthPageProps) {
  const { mode, checking, onNavigate } = props;
  const signup = mode === "signup";
  const switchMode = () => onNavigate(signup ? "login" : "signup");
  return (
    <div className="dark relative isolate flex min-h-dvh flex-col bg-black text-white [color-scheme:dark]">
      <div className="pointer-events-none fixed inset-0 -z-10" aria-hidden="true">
        <GatewayFlow mode="dark" opacity={0.92} density={0.85} size={1.25} />
        <div className="absolute inset-0 bg-linear-to-b from-black/50 via-transparent to-black/50" />
      </div>
      <header className="sticky top-0 z-30 bg-black/65 backdrop-blur-lg">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
          <button type="button" onClick={() => onNavigate(null)} className="inline-flex min-h-10 items-center gap-2.5 text-[15px] font-semibold tracking-tight">
            <span className="grid size-8 place-items-center rounded-md bg-white text-black"><EnquiryOSIcon size={16} /></span>
            QuoteKnit
          </button>
          <nav aria-label="Landing sections" className="hidden gap-7 text-[13px] text-zinc-400 md:flex">
            {["Features", "Folders", "How It Works", "FAQ"].map((label) => (
              <button key={label} type="button" onClick={() => onNavigate(null, label.toLowerCase().replaceAll(" ", "-"))} className="hover:text-white">
                {label}
              </button>
            ))}
          </nav>
          <button type="button" className="liquid-glass inline-flex min-h-10 items-center rounded-full px-5 py-2.5 text-[13px] font-medium hover:bg-white/10" onClick={switchMode}>
            {signup ? "Sign in" : "Sign up"}
          </button>
        </div>
      </header>
      <main className="flex flex-1 flex-col items-center justify-center gap-5 px-4 pt-5 pb-[max(1.25rem,env(safe-area-inset-bottom))]">
        <section aria-labelledby="auth-heading" className="liquid-glass auth-panel w-full max-w-[440px] space-y-6 rounded-[28px] p-5 sm:space-y-7 sm:p-9">
          <div className="text-center">
            <div className="liquid-glass mx-auto mb-5 grid size-14 place-items-center rounded-2xl">
              <EnquiryOSIcon size={29} strokeWidth={1.6} />
            </div>
            <h1 id="auth-heading" className="text-3xl font-semibold tracking-tight">
              {signup ? "Join your workspace" : "Welcome back"}
            </h1>
            <p className="mt-2 text-sm leading-6 text-zinc-400">
              {signup ? "Your admin creates your account. Prepare a request here, then share it with them." : "Sign in to your QuoteKnit workspace."}
            </p>
          </div>
          {checking ? (
            <div role="status" className="grid justify-items-center gap-4 py-6 text-sm text-zinc-400"><LumaSpin />Checking your session…</div>
          ) : signup ? <AccessRequest onComingSoon={props.onComingSoon} /> : <SignInForm {...props} />}
        </section>
        <button type="button" onClick={() => onNavigate(null)} className="inline-flex min-h-11 items-center gap-2 rounded-full px-3 text-sm text-zinc-400 hover:text-white">
          <ArrowLeft size={15} /> Back to home
        </button>
      </main>
    </div>
  );
}
