import { useState } from "react";
import { motion, useReducedMotion } from "motion/react";
import { ArrowRight, Check, ChevronRight, LockKeyhole, RotateCcw } from "lucide-react";
import { GmailColorIcon, WebChatColorIcon, WhatsAppColorIcon } from "@/components/ui/brand-icons";
import { ParallaxOffset } from "./Parallax";

const examples = [
  {
    title: "Missing sizes",
    buyer: "Al-Noor Apparel",
    Icon: WhatsAppColorIcon,
    message: "Can we get 500 black cotton T-shirts, 220 GSM, delivered to Dubai?",
    finding: "The total is clear, but the size breakdown is missing.",
    action: "Preview clarification",
    result: "Could you confirm how many shirts you need in each size? We’ll check availability for each one.",
    status: "Awaiting size details",
  },
  {
    title: "Order revision",
    buyer: "Horizon Retail",
    Icon: GmailColorIcon,
    message: "One change to our order. Please switch the split to 150 medium and 350 large.",
    finding: "The quantities changed after approval. The previous quote is on hold.",
    action: "Review changes",
    result: "Medium changes from 200 to 150. Large changes from 300 to 350. Check stock again before submitting the revised quote.",
    status: "New approval required",
  },
  {
    title: "Delivery question",
    buyer: "Purchasing Desk",
    Icon: WebChatColorIcon,
    message: "Can you guarantee delivery to Dubai within five business days?",
    finding: "The shipping policy covers dispatch. It doesn’t guarantee an arrival date.",
    action: "View policy excerpt",
    result: "Standard air dispatch for GCC orders leaves within 5 business days after approval.",
    source: "Shipping_Policy_v1.pdf · Page 2",
    status: "Delivery date unconfirmed",
  },
];

export function EnquiryPreview() {
  const [selected, setSelected] = useState(0);
  const [expanded, setExpanded] = useState(false);
  const reduced = useReducedMotion();
  const example = examples[selected];

  return (
    <section aria-labelledby="preview-heading" className="relative mx-auto grid max-w-6xl items-center gap-10 px-5 py-16 sm:px-8 lg:grid-cols-[2fr_3fr] lg:gap-20 lg:py-24">
      <div>
        <h2 id="preview-heading" className="text-3xl font-semibold tracking-tight sm:text-4xl">
          When the details change
        </h2>
        <p className="mt-4 max-w-md leading-7 text-zinc-400">
          A buyer can change an order in a single message. See what your team would need to check before replying.
        </p>
        <div role="group" aria-label="Sample enquiries" className="mt-7 flex flex-col gap-2">
          {examples.map(({ title, Icon }, index) => (
            <button
              key={title}
              type="button"
              aria-pressed={selected === index}
              onClick={() => {
                setSelected(index);
                setExpanded(false);
              }}
              className="relative flex items-center gap-4 rounded-2xl px-4 py-4 text-left text-sm font-medium text-zinc-400 hover:text-white aria-pressed:text-white"
            >
              {selected === index && (
                <motion.span
                  layoutId={reduced ? undefined : "enquiry-selection"}
                  transition={{ type: "spring", stiffness: 350, damping: 32 }}
                  className="absolute inset-0 rounded-2xl bg-white/[0.05] shadow-[inset_0_1px_1px_#ffffff18]"
                />
              )}
              <Icon className="size-5" />
              {title}
              <ChevronRight className="ml-auto size-4" aria-hidden="true" />
            </button>
          ))}
        </div>
      </div>

      <ParallaxOffset from={22} to={-20}>
        <div className="pointer-events-none absolute inset-6 rounded-full bg-white/[0.035] blur-3xl" />
        <div className="liquid-glass glass-panel rounded-3xl p-6 sm:p-9">
          <div className="flex items-center justify-between gap-2 text-xs text-zinc-400">
            <span>Sample inbox</span>
            <span className="inline-flex items-center gap-1.5"><LockKeyhole size={13} /> Preview only</span>
          </div>
          <div aria-live="polite" aria-atomic="true">
            <motion.div
              key={example.title}
              initial={reduced ? false : { opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.28 }}
              className="mt-7"
            >
              <div className="flex items-center gap-3 text-sm font-semibold">
                <example.Icon className="size-5" /> {example.buyer}
              </div>
              <blockquote className="mt-4 text-xl leading-snug tracking-tight sm:text-2xl">
                “{example.message}”
              </blockquote>
              <p className="mt-6 flex gap-3 text-sm leading-6 text-zinc-300">
                <Check className="mt-1 size-4 shrink-0 text-emerald-300" /> {example.finding}
              </p>
              {expanded && (
                <motion.div
                  initial={reduced ? false : { opacity: 0, y: 6 }}
                  animate={{ opacity: 1, y: 0 }}
                  className="mt-5 border-l-2 border-white/25 pl-4 text-sm leading-6 text-zinc-200"
                >
                  <p className="mb-1 font-semibold text-white">{example.status}</p>
                  <p>{example.result}</p>
                  {example.source && <p className="mt-2 text-xs text-zinc-400">{example.source}</p>}
                </motion.div>
              )}
            </motion.div>
          </div>
          <button
            type="button"
            aria-expanded={expanded}
            onClick={() => setExpanded(!expanded)}
            className="group mt-7 inline-flex items-center gap-3 rounded-full bg-white px-5 py-3 text-sm font-semibold text-black hover:bg-zinc-200"
          >
            {expanded ? <>Reset preview <RotateCcw size={15} /></> : (
              <>{example.action} <ArrowRight size={16} className="motion-safe:transition-transform motion-safe:group-hover:translate-x-1" /></>
            )}
          </button>
        </div>
      </ParallaxOffset>
    </section>
  );
}
