import { AlertTriangle, CheckCircle2, Clock, HelpCircle, ShieldAlert } from "lucide-react";
import { Badge } from "@/components/ui/badge";

interface StatusBadgeProps {
  status: "ready" | "needs_clarification" | "needs_review" | "timeout" | "error";
}

const BADGE_MAP: Record<
  StatusBadgeProps["status"],
  {
    label: string;
    classes: string;
    icon: typeof CheckCircle2;
  }
> = {
  ready: {
    label: "Draft Ready (Hold for Approval)",
    classes:
      "border-emerald-500/30 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300",
    icon: CheckCircle2,
  },
  needs_clarification: {
    label: "Needs Clarification",
    classes: "border-amber-500/30 bg-amber-500/10 text-amber-700 dark:text-amber-300",
    icon: HelpCircle,
  },
  needs_review: {
    label: "Needs Review",
    classes: "border-orange-500/30 bg-orange-500/10 text-orange-700 dark:text-orange-300",
    icon: AlertTriangle,
  },
  timeout: {
    label: "Model Timeout — Manual Entry",
    classes: "border-rose-500/30 bg-rose-500/10 text-rose-700 dark:text-rose-300",
    icon: Clock,
  },
  error: {
    label: "Extraction Error — Manual Entry",
    classes: "border-rose-500/30 bg-rose-500/10 text-rose-700 dark:text-rose-300",
    icon: ShieldAlert,
  },
};

export function StatusBadge({ status }: StatusBadgeProps) {
  const config = BADGE_MAP[status];
  const Icon = config.icon;
  return (
    <Badge variant="outline" className={`h-6 gap-1.5 px-2.5 text-xs ${config.classes}`}>
      <Icon className="h-3.5 w-3.5 shrink-0" />
      <span>{config.label}</span>
    </Badge>
  );
}
