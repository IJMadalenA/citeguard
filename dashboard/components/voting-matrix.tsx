import { Badge } from "@/components/ui/badge";
import { roleLabels, statusLabels } from "@/lib/format";
import type { VoteTuple } from "@/lib/types";
import { cn } from "@/lib/utils";

const verdictTone = {
  supported: "verified",
  unsupported: "partial",
  contradicted: "rejected",
} as const;

export function VotingMatrix({ votes }: { votes: VoteTuple[] }) {
  if (!votes.length) {
    return <p className="text-xs text-faint">Sin votos registrados.</p>;
  }
  return (
    <div className="divide-y divide-line rounded-lg border border-line">
      {votes.map(([role, vote]) => (
        <div key={`${role}-${vote.claim_id}`} className="flex items-start gap-3 px-3 py-2">
          <span className="mt-0.5 w-32 shrink-0 text-[11px] text-muted">
            {roleLabels[role] ?? role}
          </span>
          <Badge tone={verdictTone[vote.verdict] ?? "neutral"}>
            {statusLabels[vote.verdict] ?? vote.verdict}
          </Badge>
          <p className={cn("min-w-0 text-[11px] leading-5 text-faint")}>{vote.reason}</p>
        </div>
      ))}
    </div>
  );
}
