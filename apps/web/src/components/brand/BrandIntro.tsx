import { useEffect, useState } from "react";
import { useReducedMotion } from "motion/react";
import { EnquiryOSIcon } from "./enquiryos-logo";
import { LumaSpin } from "@/components/ui/luma-spin";
import "./brand-intro.css";

export function BrandIntro() {
  const reduced = useReducedMotion();
  const [visible, setVisible] = useState(true);

  useEffect(() => {
    if (!visible || reduced) return;
    const dismiss = () => setVisible(false);
    const controller = new AbortController();
    for (const event of ["keydown", "wheel", "touchstart", "popstate"]) {
      window.addEventListener(event, dismiss, { passive: true, signal: controller.signal });
    }
    // Never leave the entrance covering the page if animations are interrupted.
    const timeout = window.setTimeout(dismiss, 2800);
    return () => {
      controller.abort();
      window.clearTimeout(timeout);
    };
  }, [visible, reduced]);

  if (!visible || reduced) return null;

  return (
    <div
      aria-hidden="true"
      className="brand-intro fixed inset-0 z-[9999] grid place-items-center bg-black text-white motion-reduce:hidden"
      onClick={() => setVisible(false)}
      onAnimationEnd={(event) => {
        if (event.target === event.currentTarget) setVisible(false);
      }}
    >
      <div className="relative grid place-items-center">
        <div className="brand-intro-orbit">
          <LumaSpin />
        </div>
        <EnquiryOSIcon className="brand-intro-mark absolute" size={80} strokeWidth={1.45} />
        <span className="brand-intro-name absolute top-full mt-6 text-2xl font-semibold tracking-tight">
          QuoteKnit
        </span>
      </div>
    </div>
  );
}
