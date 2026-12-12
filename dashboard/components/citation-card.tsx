import { FileText, Quote } from "lucide-react";
import { CopyButton } from "@/components/copy-button";
import { Badge } from "@/components/ui/badge";
import { StatusBadge } from "@/components/status-badge";
import type { Citation, Evidence } from "@/lib/types";

function highlighted(content: string, quote: string) {
  const index = content.indexOf(quote);
  if (index === -1) return <span className="text-muted">{quote}</span>;
  return (
    <>
      {content.slice(0, index)}
      <mark className="rounded-sm bg-verified/15 px-0.5 text-verified">{quote}</mark>
      {content.slice(index + quote.length)}
    </>
  );
}

export function CitationCard({
  citation,
  evidence,
}: {
  citation: Citation;
  evidence?: Evidence;
}) {
  return (
    <div className="overflow-hidden rounded-xl border border-line bg-surface">
      <div className="flex flex-wrap items-center gap-2 border-b border-line px-4 py-2.5">
        <span className="grid h-6 w-6 place-items-center rounded-md bg-evidence/10 text-evidence">
          <FileText className="h-3.5 w-3.5" />
        </span>
        <span className="font-mono text-[11px] font-medium text-ink">
          {evidence?.doc_id ?? citation.chunk_id.slice(0, 8)}
        </span>
        {evidence ? (
          <>
            <span className="font-mono text-[10px] text-faint">v{evidence.version}</span>
            <StatusBadge status={evidence.status} />
            <span className="min-w-0 flex-1 truncate text-[11px] text-muted">
              {evidence.section_path}
            </span>
          </>
        ) : (
          <Badge tone="rejected">evidencia no disponible</Badge>
        )}
        <CopyButton value={citation.verbatim_quote} label="Copiar cita" />
      </div>
      <div className="quote-highlight px-4 py-3">
        <div className="mb-2 flex items-center gap-1.5 text-[10px] uppercase tracking-[0.16em] text-verified">
          <Quote className="h-3 w-3" />
          Cita literal verificada
        </div>
        <p className="whitespace-pre-wrap font-mono text-[12.5px] leading-6 text-ink/90">
          {evidence ? highlighted(evidence.content, citation.verbatim_quote) : citation.verbatim_quote}
        </p>
      </div>
      <div className="flex items-center justify-between border-t border-line px-4 py-2">
        <span className="font-mono text-[10px] text-faint">chunk {citation.chunk_id}</span>
        {evidence ? (
          <span className="text-[10px] text-faint">{evidence.title}</span>
        ) : null}
      </div>
    </div>
  );
}
