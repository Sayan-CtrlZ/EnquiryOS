"use client";

import { useEffect, useRef, useState, type CSSProperties } from "react";
import { cn } from "@/lib/utils";

type GatewayMode = "dark" | "light";
type GatewayModePreference = GatewayMode | "auto";

export type GatewayFlowProps = {
  mode?: GatewayModePreference;
  speed?: number;
  size?: number;
  density?: number;
  opacity?: number;
  className?: string;
  style?: CSSProperties;
};

function resolveAutoMode(): GatewayMode {
  if (typeof document === "undefined") return "dark";
  const root = document.documentElement;
  if (root.classList.contains("dark") || root.dataset.theme === "dark") {
    return "dark";
  }
  if (root.dataset.theme === "light") return "light";
  return "light";
}

/**
 * Native React canvas implementation of GatewayFlow (zero iframes, zero external CDNs).
 */
export default function GatewayFlow({
  mode = "auto",
  speed = 1,
  size = 1,
  density = 1,
  opacity = 1,
  className,
  style,
}: GatewayFlowProps) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const [autoMode, setAutoMode] = useState<GatewayMode>(resolveAutoMode);

  useEffect(() => {
    if (mode !== "auto" || typeof document === "undefined") return;
    const root = document.documentElement;
    const update = () => setAutoMode(resolveAutoMode());
    const observer = new MutationObserver(update);
    observer.observe(root, {
      attributes: true,
      attributeFilter: ["class", "data-theme", "data-scheme"],
    });
    update();
    return () => observer.disconnect();
  }, [mode]);

  const activeMode: GatewayMode = mode === "auto" ? autoMode : mode;

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const prefersReducedMotion =
      typeof window !== "undefined" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    let width = 0;
    let height = 0;
    let rafId = 0;

    const numPaths = Math.max(12, Math.round(72 * Math.min(2.5, Math.max(0.25, density))));
    const paths = Array.from({ length: numPaths }, (_, i) => ({
      isLeft: i % 2 === 0,
      startYRatio: (i / numPaths) * 1.4 - 0.2,
      t: Math.random(),
      speed: (0.0014 + Math.random() * 0.0018) * Math.max(0, Math.min(3, speed)),
    }));

    function resize() {
      if (!canvas || !ctx) return;
      const parent = canvas.parentElement;
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      width = parent?.clientWidth || window.innerWidth;
      height = parent?.clientHeight || window.innerHeight;
      canvas.width = Math.max(1, Math.floor(width * dpr));
      canvas.height = Math.max(1, Math.floor(height * dpr));
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    }

    function getBezierPoint(
      t: number,
      p0: { x: number; y: number },
      p1: { x: number; y: number },
      p2: { x: number; y: number },
      p3: { x: number; y: number },
    ) {
      const u = 1 - t;
      return {
        x:
          u * u * u * p0.x +
          3 * u * u * t * p1.x +
          3 * u * t * t * p2.x +
          t * t * t * p3.x,
        y:
          u * u * u * p0.y +
          3 * u * u * t * p1.y +
          3 * u * t * t * p2.y +
          t * t * t * p3.y,
      };
    }

    function drawFrame(advance: boolean) {
      if (!ctx) return;
      ctx.clearRect(0, 0, width, height);
      const centerX = width / 2;
      const centerY = height / 2;

      const strokeColor =
        activeMode === "light"
          ? "rgba(24, 24, 27, 0.22)"
          : "rgba(255, 255, 255, 0.28)";
      const dotColor =
        activeMode === "light"
          ? "rgba(24, 24, 27, 0.55)"
          : "rgba(255, 255, 255, 0.72)";

      for (const path of paths) {
        const startY = path.startYRatio * height;
        const p0 = { x: path.isLeft ? 0 : width, y: startY };
        const p1 = {
          x: path.isLeft ? centerX * 0.5 : width - centerX * 0.5,
          y: startY,
        };
        const p2 = {
          x: path.isLeft ? centerX * 0.8 : width - centerX * 0.8,
          y: centerY,
        };
        const p3 = { x: centerX, y: centerY };

        ctx.beginPath();
        ctx.moveTo(p0.x, p0.y);
        ctx.bezierCurveTo(p1.x, p1.y, p2.x, p2.y, p3.x, p3.y);
        ctx.strokeStyle = strokeColor;
        ctx.lineWidth = 1.1 * Math.max(0.4, Math.min(3, size));
        ctx.setLineDash([1, 4]);
        ctx.stroke();
        ctx.setLineDash([]);

        if (advance) {
          path.t += path.speed;
          if (path.t > 1) path.t = 0;
        }

        const pos = getBezierPoint(path.t, p0, p1, p2, p3);
        ctx.fillStyle = dotColor;
        ctx.fillRect(pos.x - 1.5, pos.y - 1.5, 3, 3);
      }
    }

    resize();
    window.addEventListener("resize", resize);
    drawFrame(false);

    function tick() {
      drawFrame(true);
      rafId = window.requestAnimationFrame(tick);
    }

    if (!prefersReducedMotion) {
      rafId = window.requestAnimationFrame(tick);
    }

    return () => {
      window.cancelAnimationFrame(rafId);
      window.removeEventListener("resize", resize);
    };
  }, [activeMode, density, size, speed]);

  return (
    <canvas
      ref={canvasRef}
      aria-hidden="true"
      className={cn("pointer-events-none block h-full w-full", className)}
      style={{ opacity, ...style }}
    />
  );
}
