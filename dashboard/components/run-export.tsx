"use client";

import { Download, FileJson, FileText } from "lucide-react";
import { Button } from "@/components/ui/button";
import type { ResearchDetail } from "@/lib/types";

function download(name: string, content: string, type: string) {
  const blob = new Blob([content], { type });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = name;
  anchor.click();
  URL.revokeObjectURL(url);
}

function toMarkdown(run: ResearchDetail) {
  const lines = [
    `# ${run.question}`,
    "",
    `- Run: \`${run.run_id}\``,
    `- Estado: **${run.status}**`,
    `- Citas verificadas: ${run.verified_claims.length}`,
    `- Claims rechazadas: ${run.rejected_claims.length}`,
    `- Latencia: ${run.total_latency_ms} ms`,
    "",
    "## Claims verificadas",
  ];
  for (const claim of run.verified_claims) {
    lines.push("", `### ${claim.statement}`);
    for (const citation of claim.valid_citations) {
      lines.push(`> ${citation.verbatim_quote}`, "", `chunk: \`${citation.chunk_id}\``);
    }
  }
  if (run.unanswered_aspects.length) {
    lines.push("", "## Aspectos sin respuesta");
    for (const aspect of run.unanswered_aspects) lines.push(`- ${aspect}`);
  }
  return lines.join("\n");
}

export function RunExport({ run }: { run: ResearchDetail }) {
  return (
    <div className="flex flex-wrap gap-2">
      <Button
        variant="secondary"
        size="sm"
        onClick={() =>
          download(`citeguard-${run.run_id}.json`, JSON.stringify(run, null, 2), "application/json")
        }
      >
        <FileJson className="h-3.5 w-3.5" />
        JSON
      </Button>
      <Button
        variant="secondary"
        size="sm"
        onClick={() =>
          download(`citeguard-${run.run_id}.md`, toMarkdown(run), "text/markdown")
        }
      >
        <FileText className="h-3.5 w-3.5" />
        Markdown
      </Button>
      <Button
        variant="ghost"
        size="sm"
        onClick={() => navigator.clipboard.writeText(run.run_id)}
      >
        <Download className="h-3.5 w-3.5" />
        Copiar run id
      </Button>
    </div>
  );
}
