import type { LucideIcon } from "lucide-react";
import { Card } from "@/components/ui/card";
import { cn } from "@/lib/utils";

const tones = {
  verified: "text-verified bg-verified/10 border-verified/20",
  evidence: "text-evidence bg-evidence/10 border-evidence/20",
  partial: "text-partial bg-partial/10 border-partial/20",
  rejected: "text-rejected bg-rejected/10 border-rejected/20",
  neutral: "text-muted bg-elevated border-line-strong",
} as const;

export function MetricCard({
  label,
  value,
  hint,
  icon: Icon,
  tone = "neutral",
}: {
  label: string;
  value: React.ReactNode;
  hint?: string;
  icon: LucideIcon;
  tone?: keyof typeof tones;
}) {
  return (
    <Card className="relative overflow-hidden px-5 py-4">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-[11px] font-medium uppercase tracking-[0.16em] text-faint">
            {label}
          </p>
          <p className="mt-2 font-mono text-2xl font-medium tracking-tight text-ink">{value}</p>
          {hint ? <p className="mt-1 text-xs text-muted">{hint}</p> : null}
        </div>
        <span className={cn("rounded-lg border p-2", tones[tone])}>
          <Icon className="h-4 w-4" />
        </span>
      </div>
    </Card>
  );
}
