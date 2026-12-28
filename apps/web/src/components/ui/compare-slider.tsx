"use client";

import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import { GripVertical } from "lucide-react";
import { cn } from "@/lib/utils";

interface CompareSliderProps {
  leftContent: ReactNode;
  rightContent: ReactNode;
  leftLabel?: string;
  rightLabel?: string;
  initialPosition?: number;
  className?: string;
}

/**
 * Interactive Before/After split comparison slider supporting drag, touch, keyboard,
 * and quick preset buttons.
 */
export function CompareSlider({
  leftContent,
  rightContent,
  leftLabel = "The Old Way",
  rightLabel = "With QuoteKnit",
  initialPosition = 50,
  className,
}: CompareSliderProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const [position, setPosition] = useState<number>(initialPosition);
  const [isDragging, setIsDragging] = useState<boolean>(false);

  const updateFromClientX = useCallback((clientX: number) => {
    const el = containerRef.current;
    if (!el) return;
    const rect = el.getBoundingClientRect();
    if (!rect.width) return;
    const pct = ((clientX - rect.left) / rect.width) * 100;
    setPosition(Math.max(4, Math.min(96, pct)));
  }, []);

  useEffect(() => {
    if (!isDragging) return;
    const onMove = (e: PointerEvent) => {
      updateFromClientX(e.clientX);
    };
    const onUp = () => setIsDragging(false);
    window.addEventListener("pointermove", onMove);
    window.addEventListener("pointerup", onUp);
    window.addEventListener("pointercancel", onUp);
    return () => {
      window.removeEventListener("pointermove", onMove);
      window.removeEventListener("pointerup", onUp);
      window.removeEventListener("pointercancel", onUp);
    };
  }, [isDragging, updateFromClientX]);

  function handleKeyDown(e: React.KeyboardEvent<HTMLButtonElement>) {
    if (e.key === "ArrowLeft") {
      e.preventDefault();
      setPosition((p) => Math.max(4, p - 6));
    } else if (e.key === "ArrowRight") {
      e.preventDefault();
      setPosition((p) => Math.min(96, p + 6));
    } else if (e.key === "Home") {
      e.preventDefault();
      setPosition(4);
    } else if (e.key === "End") {
      e.preventDefault();
      setPosition(96);
    }
  }

  return (
    <div className={cn("space-y-4", className)}>
      {/* Main draggable comparison stage */}
      <div
        ref={containerRef}
        onPointerDown={(e) => {
          updateFromClientX(e.clientX);
          setIsDragging(true);
        }}
        className="relative h-[400px] w-full cursor-ew-resize overflow-hidden rounded-3xl border border-white/[0.12] bg-black shadow-[inset_0_1px_0_0_rgba(255,255,255,0.14),0_28px_80px_-16px_rgba(0,0,0,0.95)] select-none touch-pan-y sm:h-[440px] lg:h-[460px]"
      >
        {/* Right layer (With QuoteKnit) — full width underneath */}
        <div className="absolute inset-0">{rightContent}</div>

        {/* Left layer (The Old Way) — clipped smoothly by split position */}
        <div
          className="absolute inset-0 will-change-[clip-path]"
          style={{
            clipPath: `inset(0 ${100 - position}% 0 0)`,
            transition: isDragging ? "none" : "clip-path 380ms cubic-bezier(0.22, 1, 0.36, 1)",
          }}
        >
          {leftContent}
        </div>

        {/* Divider line & draggable handle */}
        <div
          className="pointer-events-none absolute inset-y-0 z-20 flex flex-col items-center justify-center will-change-[left]"
          style={{
            left: `${position}%`,
            transform: "translateX(-50%)",
            transition: isDragging ? "none" : "left 380ms cubic-bezier(0.22, 1, 0.36, 1)",
          }}
        >
          <div className="h-full w-px bg-gradient-to-b from-transparent via-white/85 to-transparent shadow-[0_0_16px_rgba(255,255,255,0.65)]" />
          <button
            type="button"
            role="slider"
            aria-label="Compare before and after workflow"
            aria-valuemin={0}
            aria-valuemax={100}
            aria-valuenow={Math.round(position)}
            onKeyDown={handleKeyDown}
            onPointerDown={(e) => {
              e.stopPropagation();
              setIsDragging(true);
            }}
            className="pointer-events-auto absolute top-1/2 flex size-11 -translate-y-1/2 items-center justify-center rounded-full border border-white/40 bg-black/65 text-white shadow-[0_0_30px_rgba(255,255,255,0.28),inset_0_1px_0_rgba(255,255,255,0.3)] backdrop-blur-xl transition-transform hover:scale-105 focus-visible:ring-2 focus-visible:ring-white focus-visible:outline-none active:scale-95"
          >
            <GripVertical className="h-4 w-4" />
          </button>
        </div>

        {/* Corner mode labels */}
        <div className="pointer-events-none absolute top-4 left-4 z-10 rounded-full border border-white/15 bg-black/55 px-3 py-1 text-[11px] font-medium text-zinc-200 backdrop-blur-md">
          {leftLabel}
        </div>
        <div className="pointer-events-none absolute top-4 right-4 z-10 rounded-full border border-white/25 bg-white px-3 py-1 text-[11px] font-semibold text-black shadow-sm">
          {rightLabel}
        </div>
      </div>

      {/* Quick switch pills */}
      <div className="flex flex-wrap items-center justify-center gap-2">
        {[
          { label: leftLabel, value: 92 },
          { label: "Split View", value: 50 },
          { label: rightLabel, value: 8 },
        ].map((preset) => {
          const active = Math.abs(position - preset.value) < 8;
          return (
            <button
              key={preset.label}
              type="button"
              onClick={() => setPosition(preset.value)}
              className={cn(
                "rounded-full border px-4 py-1.5 text-xs font-medium transition backdrop-blur-md",
                active
                  ? "border-white/35 bg-white text-black shadow-sm"
                  : "border-white/12 bg-white/[0.04] text-zinc-300 hover:border-white/25 hover:bg-white/[0.08] hover:text-white",
              )}
            >
              {preset.label}
            </button>
          );
        })}
      </div>
    </div>
  );
}
