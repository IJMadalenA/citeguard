import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

const badgeVariants = cva(
  "inline-flex items-center gap-1.5 rounded-md border px-2 py-0.5 text-[11px] font-medium tracking-wide",
  {
    variants: {
      tone: {
        verified: "border-verified/25 bg-verified/10 text-verified",
        partial: "border-partial/25 bg-partial/10 text-partial",
        rejected: "border-rejected/25 bg-rejected/10 text-rejected",
        evidence: "border-evidence/25 bg-evidence/10 text-evidence",
        neutral: "border-line-strong bg-elevated text-muted",
      },
    },
    defaultVariants: { tone: "neutral" },
  },
);

type BadgeProps = React.HTMLAttributes<HTMLSpanElement> & VariantProps<typeof badgeVariants>;

export function Badge({ className, tone, ...props }: BadgeProps) {
  return <span className={cn(badgeVariants({ tone }), className)} {...props} />;
}
