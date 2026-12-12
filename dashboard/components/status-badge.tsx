import {
  AlertTriangle,
  CheckCircle2,
  CircleDashed,
  ShieldCheck,
  XCircle,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { statusLabels, statusTone } from "@/lib/format";

const icons = {
  verified: CheckCircle2,
  partial: AlertTriangle,
  rejected: XCircle,
  neutral: CircleDashed,
} as const;

export function StatusBadge({
  status,
  label,
}: {
  status: string;
  label?: string;
}) {
  const tone = statusTone(status);
  const Icon = tone === "verified" && status.startsWith("rejected") ? ShieldCheck : icons[tone];
  return (
    <Badge tone={tone}>
      <Icon className="h-3 w-3" />
      {label ?? statusLabels[status] ?? status}
    </Badge>
  );
}
