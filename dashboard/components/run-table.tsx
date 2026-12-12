import Link from "next/link";
import { ArrowUpRight } from "lucide-react";
import { StatusBadge } from "@/components/status-badge";
import type { ResearchListItem } from "@/lib/types";
import { formatDate, formatMs, formatTokens, truncate } from "@/lib/format";

export function RunTable({ runs }: { runs: ResearchListItem[] }) {
  if (!runs.length) {
    return (
      <div className="px-5 py-10 text-center text-sm text-muted">
        Todavía no hay investigaciones. Lanza la primera.
      </div>
    );
  }
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[760px] border-collapse text-sm">
        <thead>
          <tr className="border-b border-line text-left text-[11px] uppercase tracking-[0.12em] text-faint">
            <th className="px-5 py-3 font-medium">Pregunta</th>
            <th className="px-4 py-3 font-medium">Estado</th>
            <th className="px-4 py-3 text-right font-medium">Claims</th>
            <th className="px-4 py-3 text-right font-medium">Tokens</th>
            <th className="px-4 py-3 text-right font-medium">Latencia</th>
            <th className="px-4 py-3 text-right font-medium">Fecha</th>
            <th className="w-10 px-3 py-3" />
          </tr>
        </thead>
        <tbody>
          {runs.map((run) => (
            <tr
              key={run.run_id}
              className="group border-b border-line/60 transition hover:bg-elevated/50"
            >
              <td className="max-w-[420px] px-5 py-3">
                <Link href={`/research/${run.run_id}`} className="block">
                  <span className="line-clamp-1 text-ink group-hover:text-verified">
                    {truncate(run.question, 110)}
                  </span>
                  <span className="mt-0.5 block font-mono text-[10px] text-faint">
                    {run.run_id.slice(0, 8)}
                  </span>
                </Link>
              </td>
              <td className="px-4 py-3">
                <StatusBadge status={run.status} />
              </td>
              <td className="px-4 py-3 text-right font-mono text-xs text-muted">
                <span className="text-verified">{run.verified_count}</span>
                <span className="mx-1 text-faint">/</span>
                <span className={run.rejected_count ? "text-rejected" : "text-faint"}>
                  {run.rejected_count}
                </span>
              </td>
              <td className="px-4 py-3 text-right font-mono text-xs text-muted">
                {formatTokens(run.total_tokens)}
              </td>
              <td className="px-4 py-3 text-right font-mono text-xs text-muted">
                {formatMs(run.total_latency_ms)}
              </td>
              <td className="px-4 py-3 text-right font-mono text-xs text-faint">
                {formatDate(run.created_at)}
              </td>
              <td className="px-3 py-3 text-faint">
                <ArrowUpRight className="h-3.5 w-3.5 opacity-0 transition group-hover:opacity-100" />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
