import { Crosshair, GitBranch, Hash, Search } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { StatusBadge } from "@/components/status-badge";
import type { Trace } from "@/lib/types";
import { formatMs } from "@/lib/format";

export function PipelineTimeline({ traces }: { traces: Trace[] }) {
  if (!traces.length) {
    return <p className="px-5 py-8 text-center text-sm text-muted">Sin trazas registradas.</p>;
  }
  const grouped = traces.reduce<Record<string, Trace[]>>((acc, trace) => {
    (acc[trace.subquery_id] ??= []).push(trace);
    return acc;
  }, {});

  return (
    <div className="space-y-5 px-5 py-4">
      {Object.entries(grouped).map(([subqueryId, rounds]) => (
        <div key={subqueryId}>
          <div className="mb-2 flex items-center gap-2">
            <GitBranch className="h-3.5 w-3.5 text-evidence" />
            <span className="font-mono text-xs text-ink">{subqueryId}</span>
            <span className="text-[11px] text-faint">{rounds.length} ronda(s)</span>
          </div>
          <div className="space-y-2 border-l border-line-strong pl-4">
            {rounds.map((trace) => (
              <div key={trace.id} className="relative rounded-lg border border-line bg-surface px-3 py-2.5">
                <span className="absolute -left-[21px] top-4 h-2 w-2 rounded-full border border-evidence/50 bg-evidence/30" />
                <div className="flex flex-wrap items-center gap-2">
                  <Badge tone="neutral">ronda {trace.round_number}</Badge>
                  <StatusBadge status={trace.coverage} />
                  <span className="ml-auto font-mono text-[10px] text-faint">
                    {formatMs(trace.latency_ms)}
                  </span>
                </div>
                <p className="mt-2 flex items-start gap-1.5 text-xs leading-5 text-ink/90">
                  <Search className="mt-0.5 h-3 w-3 shrink-0 text-faint" />
                  {trace.semantic_query}
                </p>
                {trace.lexical_keywords.length ? (
                  <div className="mt-1.5 flex flex-wrap items-center gap-1.5">
                    <Hash className="h-3 w-3 text-faint" />
                    {trace.lexical_keywords.map((keyword) => (
                      <span
                        key={keyword}
                        className="rounded border border-line bg-canvas px-1.5 py-0.5 font-mono text-[10px] text-muted"
                      >
                        {keyword}
                      </span>
                    ))}
                  </div>
                ) : null}
                <div className="mt-2 flex flex-wrap items-center gap-3 text-[10px] text-faint">
                  <span className="inline-flex items-center gap-1">
                    <Crosshair className="h-3 w-3" />
                    {trace.retrieved_chunk_ids.length} recuperados · {trace.relevant_chunk_ids.length} relevantes
                  </span>
                  {trace.detected_cross_refs.length ? (
                    <span className="text-evidence">
                      cross-refs: {trace.detected_cross_refs.join(", ")}
                    </span>
                  ) : null}
                </div>
              </div>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}
