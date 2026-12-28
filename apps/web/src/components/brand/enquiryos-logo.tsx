import type { SVGProps } from "react";
import { cn } from "@/lib/utils";

export interface EnquiryOSIconProps extends SVGProps<SVGSVGElement> {
  /** Icon size in pixels or CSS units. Defaults to 24; Tailwind `size-*` classes override cleanly. */
  size?: number | string;
}

/**
 * Lucide / shadcn/ui compatible monochrome icon mark for QuoteKnit.
 * Two open channel brackets bridged by a unified routing slash.
 */
export function EnquiryOSIcon({
  size = 24,
  strokeWidth = 2,
  className,
  ...props
}: EnquiryOSIconProps) {
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={strokeWidth}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden={props["aria-label"] ? undefined : true}
      className={cn("shrink-0", className)}
      {...props}
    >
      <path d="M3 14.5V6.5A3.5 3.5 0 0 1 6.5 3H14.5" />
      <path d="M7.5 16.5L16.5 7.5" />
      <path d="M9.5 21H17.5A3.5 3.5 0 0 0 21 17.5V9.5" />
    </svg>
  );
}

export interface EnquiryOSBadgeProps {
  /** Square badge dimensions matching shadcn/ui header and sidebar conventions. */
  size?: "sm" | "md" | "lg";
  className?: string;
}

const BADGE_SIZES: Record<NonNullable<EnquiryOSBadgeProps["size"]>, { box: string; icon: string }> = {
  sm: { box: "size-7 rounded-md", icon: "size-4" },
  md: { box: "size-8 rounded-lg", icon: "size-4.5" },
  lg: { box: "size-10 rounded-xl", icon: "size-5" },
};

/**
 * High-contrast shadcn/ui badge wrapping EnquiryOSIcon using semantic theme tokens.
 */
export function EnquiryOSBadge({ size = "md", className }: EnquiryOSBadgeProps) {
  const dims = BADGE_SIZES[size];
  return (
    <span
      className={cn(
        "inline-flex aspect-square shrink-0 items-center justify-center bg-primary text-primary-foreground shadow-xs",
        dims.box,
        className,
      )}
    >
      <EnquiryOSIcon className={dims.icon} />
    </span>
  );
}

export interface EnquiryOSLogoProps {
  /** Render icon inside a high-contrast shadcn badge or bare inline stroke icon. */
  variant?: "badge" | "minimal";
  size?: "sm" | "md" | "lg";
  subtitle?: string;
  showWordmark?: boolean;
  className?: string;
}

/**
 * Full QuoteKnit brand lockup for headers, sidebars, and authentication cards.
 */
export function EnquiryOSLogo({
  variant = "badge",
  size = "md",
  subtitle,
  showWordmark = true,
  className,
}: EnquiryOSLogoProps) {
  return (
    <div className={cn("inline-flex items-center gap-2.5 select-none", className)}>
      {variant === "badge" ? (
        <EnquiryOSBadge size={size} />
      ) : (
        <EnquiryOSIcon
          className={cn(
            "text-foreground",
            size === "sm" ? "size-4" : size === "lg" ? "size-6" : "size-5",
          )}
        />
      )}
      {showWordmark && (
        <div className="grid text-left leading-tight">
          <span
            className={cn(
              "font-semibold tracking-tight text-foreground",
              size === "sm" ? "text-sm" : size === "lg" ? "text-lg" : "text-base",
            )}
          >
            QuoteKnit
          </span>
          {subtitle && (
            <span className="truncate text-xs text-muted-foreground">{subtitle}</span>
          )}
        </div>
      )}
    </div>
  );
}

export const QuoteKnitIcon = EnquiryOSIcon;
export const QuoteKnitBadge = EnquiryOSBadge;
export const QuoteKnitLogo = EnquiryOSLogo;
