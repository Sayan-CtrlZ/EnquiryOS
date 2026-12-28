"use client";

import { useId, useSyncExternalStore } from "react";

const REDUCED_MOTION_QUERY = "(prefers-reduced-motion: reduce)";

function prefersReducedMotion() {
  if (typeof window === "undefined") return false;
  return window.matchMedia?.(REDUCED_MOTION_QUERY)?.matches ?? false;
}

function subscribeToReducedMotion(callback: () => void) {
  if (typeof window === "undefined") return () => {};
  const mediaQueryList = window.matchMedia(REDUCED_MOTION_QUERY);
  mediaQueryList.addEventListener("change", callback);
  return () => mediaQueryList.removeEventListener("change", callback);
}

function getServerReducedMotionSnapshot() {
  return false;
}

function usePrefersReducedMotion() {
  return useSyncExternalStore(
    subscribeToReducedMotion,
    prefersReducedMotion,
    getServerReducedMotionSnapshot,
  );
}

export interface ShinyButtonProps {
  label?: string;
  onClick?: () => void;
  className?: string;
  size?: "sm" | "md";
  fillColor?: string;
  labelColor?: string;
  accentColor?: string;
  accentSoftColor?: string;
  sweepDuration?: number;
  easeDuration?: number;
  arcWidth?: number;
  cornerRadius?: number;
  showSpeckle?: boolean;
  showSheen?: boolean;
  speckleOpacity?: number;
}

export function ShinyButton({
  label = "Get Started",
  onClick,
  className = "",
  size = "md",
  fillColor = "#0a0a0c",
  labelColor = "#ffffff",
  accentColor = "#e4e4e7",
  accentSoftColor = "#ffffff",
  sweepDuration = 3,
  easeDuration = 0.8,
  arcWidth = 5,
  cornerRadius = 32,
  showSpeckle = true,
  showSheen = true,
  speckleOpacity = 0.35,
}: ShinyButtonProps) {
  const reducedMotion = usePrefersReducedMotion();
  const instanceId = useId().replace(/[^a-zA-Z0-9]/g, "");
  const scope = `gleam-edge-${instanceId}`;

  const paddingCss = size === "sm" ? "0.5rem 1.15rem" : "0.85rem 1.95rem";
  const fontSizeCss = size === "sm" ? "0.75rem" : "0.9375rem";

  const css = `
    @property --gradient-angle-${instanceId} {
      syntax: "<angle>";
      initial-value: 0deg;
      inherits: false;
    }
    @property --gradient-angle-offset-${instanceId} {
      syntax: "<angle>";
      initial-value: 0deg;
      inherits: false;
    }
    @property --gradient-percent-${instanceId} {
      syntax: "<percentage>";
      initial-value: ${arcWidth}%;
      inherits: false;
    }
    @property --gradient-shine-${instanceId} {
      syntax: "<color>";
      initial-value: white;
      inherits: false;
    }

    .${scope} {
      --gleam-base: ${fillColor};
      --gleam-inset: #1f1f24;
      --gleam-label: ${labelColor};
      --gleam-accent: ${accentColor};
      --gleam-accent-soft: ${accentSoftColor};
      --animation: gradient-angle-${instanceId} linear infinite;
      --duration: ${sweepDuration}s;
      --shadow-size: 2px;
      --transition: ${easeDuration}s cubic-bezier(0.25, 1, 0.5, 1);

      isolation: isolate;
      position: relative;
      overflow: hidden;
      cursor: pointer;
      outline-offset: 4px;
      padding: ${paddingCss};
      font-size: ${fontSizeCss};
      line-height: 1.2;
      font-weight: 500;
      letter-spacing: -0.01em;
      white-space: nowrap;
      border: 1px solid transparent;
      border-radius: ${cornerRadius}px;
      color: var(--gleam-label);
      background:
        linear-gradient(var(--gleam-base), var(--gleam-base)) padding-box,
        conic-gradient(
          from calc(var(--gradient-angle-${instanceId}) - var(--gradient-angle-offset-${instanceId})),
          transparent,
          var(--gleam-accent) var(--gradient-percent-${instanceId}),
          var(--gradient-shine-${instanceId}) calc(var(--gradient-percent-${instanceId}) * 2),
          var(--gleam-accent) calc(var(--gradient-percent-${instanceId}) * 3),
          transparent calc(var(--gradient-percent-${instanceId}) * 4)
        ) border-box;
      box-shadow: inset 0 0 0 1px var(--gleam-inset);
      transition:
        transform 0.25s cubic-bezier(0.22, 1, 0.36, 1),
        box-shadow 0.35s cubic-bezier(0.22, 1, 0.36, 1),
        --gradient-angle-offset-${instanceId} var(--transition),
        --gradient-percent-${instanceId} var(--transition),
        --gradient-shine-${instanceId} var(--transition);
    }

    .${scope}::before,
    .${scope}::after {
      content: "";
      pointer-events: none;
      position: absolute;
      border-radius: inherit;
      z-index: 0;
    }

    .${scope}:active {
      transform: translateY(0px) scale(0.985);
    }

    .${scope}::before {
      inset: 2px;
      background: radial-gradient(
        circle at 2px 2px,
        white 0.5px,
        transparent 0
      );
      background-size: 4px 4px;
      mask-image: conic-gradient(
        from calc(var(--gradient-angle-${instanceId}) + 45deg),
        black,
        transparent 10% 90%,
        black
      );
      opacity: ${showSpeckle ? speckleOpacity * 0.65 : 0};
      transition: opacity 0.3s ease;
    }

    .${scope}::after {
      inset: 0;
      background: linear-gradient(
        110deg,
        transparent 28%,
        rgba(255, 255, 255, 0.16) 50%,
        transparent 72%
      );
      transform: translateX(-115%);
      opacity: ${showSheen ? 1 : 0};
      transition: transform 0.65s cubic-bezier(0.22, 1, 0.36, 1);
    }

    .${scope} span {
      position: relative;
      z-index: 1;
    }

    .${scope} {
      animation: var(--animation) var(--duration);
    }

    .${scope}:is(:hover, :focus-visible) {
      --gradient-percent-${instanceId}: 18%;
      --gradient-angle-offset-${instanceId}: 95deg;
      --gradient-shine-${instanceId}: var(--gleam-accent-soft);
      transform: translateY(-1.5px);
      box-shadow:
        inset 0 0 0 1px rgba(255, 255, 255, 0.18),
        0 10px 28px -8px rgba(255, 255, 255, 0.2);
    }

    .${scope}:is(:hover, :focus-visible)::after {
      transform: translateX(115%);
    }

    @keyframes gradient-angle-${instanceId} {
      to {
        --gradient-angle-${instanceId}: 360deg;
      }
    }

    @media (prefers-reduced-motion: reduce) {
      .${scope},
      .${scope}::before,
      .${scope}::after {
        animation: none !important;
        transition: none !important;
      }

      .${scope}:is(:hover, :focus-visible) {
        transform: none;
      }
    }
  `;

  return (
    <>
      <style>{css}</style>
      <button
        type="button"
        className={`${scope} ${className}`}
        onClick={onClick}
        aria-label={label}
        data-reduced-motion={reducedMotion ? "true" : undefined}
      >
        <span>{label}</span>
      </button>
    </>
  );
}

export default ShinyButton;
