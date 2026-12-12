"use client";

import { FileText, Layers, Loader2, Search, X } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { CopyButton } from "@/components/copy-button";
import { StatusBadge } from "@/components/status-badge";
import { Badge } from "@/components/ui/badge";
import { Input, Select } from "@/components/ui/input";
import { ProxyError, proxyGet } from "@/lib/client";
import type { DocumentSummary, DocumentVersion } from "@/lib/types";
import { cn } from "@/lib/utils";

export function DocumentsBrowser({ documents }: { documents: DocumentSummary[] }) {
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("");
  const [selected, setSelected] = useState<string | null>(null);
  const [versions, setVersions] = useState<DocumentVersion[] | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [activeVersion, setActiveVersion] = useState(0);

  const grouped = useMemo(() => {
    const map = new Map<string, DocumentSummary[]>();
    for (const doc of documents) {
      const bucket = map.get(doc.doc_id);
      if (bucket) bucket.push(doc);
      else map.set(doc.doc_id, [doc]);
    }
    return [...map.entries()].sort(([a], [b]) => a.localeCompare(b));
  }, [documents]);

  const filtered = grouped.filter(([docId, items]) => {
    const matchesQuery =
      !query ||
      docId.toLowerCase().includes(query.toLowerCase()) ||
      items.some((item) => item.title.toLowerCase().includes(query.toLowerCase()));
    const matchesStatus = !status || items.some((item) => item.status === status);
    return matchesQuery && matchesStatus;
  });

  useEffect(() => {
    if (!selected) return;
    let cancelled = false;
    setLoading(true);
    setError(null);
    proxyGet<DocumentVersion[]>(`/documents/${selected}`)
      .then((data) => {
        if (!cancelled) {
          setVersions(data);
          setActiveVersion(0);
        }
      })
      .catch((cause) => {
        if (!cancelled) {
          setError(cause instanceof ProxyError ? cause.message : "No se pudo cargar el documento");
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [selected]);

  const detail = versions?.[activeVersion];

  return (
    <div className={cn("grid gap-4", detail ? "xl:grid-cols-[1fr_1.15fr]" : "grid-cols-1")}>
      <div>
        <div className="mb-3 flex flex-col gap-2 sm:flex-row">
          <div className="relative flex-1">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-faint" />
            <Input
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="Buscar doc_id o título…"
              className="pl-9"
            />
          </div>
          <Select value={status} onChange={(event) => setStatus(event.target.value)}>
            <option value="">Todos los estados</option>
            <option value="active">Vigente</option>
            <option value="deprecated">Derogada</option>
            <option value="draft">Borrador</option>
          </Select>
        </div>

        <div className="overflow-hidden rounded-xl border border-line">
          <div className="flex items-center justify-between border-b border-line bg-surface px-4 py-2.5 text-[11px] text-faint">
            <span>{filtered.length} referencias</span>
            <span>{documents.length} versiones</span>
          </div>
          <div className="divide-y divide-line">
            {filtered.map(([docId, items]) => {
              const primary =
                items.find((item) => item.status === "active") ??
                items[items.length - 1] ??
                items[0];
              return (
                <button
                  key={docId}
                  type="button"
                  onClick={() => setSelected(docId)}
                  className={cn(
                    "flex w-full items-center gap-3 px-4 py-3 text-left transition hover:bg-elevated/60",
                    selected === docId ? "bg-elevated" : "bg-surface/40",
                  )}
                >
                  <span className="grid h-8 w-8 shrink-0 place-items-center rounded-lg border border-line-strong bg-elevated text-faint">
                    <FileText className="h-4 w-4" />
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className="flex items-center gap-2">
                      <span className="font-mono text-xs text-ink">{docId}</span>
                      <span className="text-[10px] text-faint">{items.length} versión(es)</span>
                    </span>
                    <span className="mt-0.5 block truncate text-[11px] text-muted">
                      {primary?.title}
                    </span>
                  </span>
                  <span className="flex shrink-0 gap-1">
                    {items.map((item) => (
                      <StatusBadge key={item.version} status={item.status} label={item.version} />
                    ))}
                  </span>
                </button>
              );
            })}
            {!filtered.length ? (
              <p className="px-4 py-10 text-center text-sm text-muted">Sin documentos.</p>
            ) : null}
          </div>
        </div>
      </div>

      {detail ? (
        <div className="animate-fade rounded-xl border border-line bg-surface">
          <div className="flex items-start justify-between gap-3 border-b border-line px-4 py-3">
            <div>
              <div className="flex items-center gap-2">
                <span className="font-mono text-sm text-ink">{detail.doc_id}</span>
                <StatusBadge status={detail.status} />
              </div>
              <p className="mt-1 text-sm text-ink">{detail.title}</p>
              <p className="mt-0.5 text-[11px] text-faint">
                {detail.category} · {detail.chunk_count} chunks · {detail.source_path}
              </p>
            </div>
            <button
              onClick={() => {
                setSelected(null);
                setVersions(null);
              }}
              className="rounded-md p-1.5 text-muted hover:text-ink"
              aria-label="Cerrar detalle"
            >
              <X className="h-4 w-4" />
            </button>
          </div>

          {loading ? (
            <div className="flex items-center gap-2 px-4 py-10 text-sm text-muted">
              <Loader2 className="h-4 w-4 animate-spin" />
              Cargando documento…
            </div>
          ) : error ? (
            <p className="px-4 py-10 text-sm text-rejected">{error}</p>
          ) : (
            <>
              <div className="flex flex-wrap gap-2 border-b border-line px-4 py-2">
                {versions?.map((version, index) => (
                  <button
                    key={version.version}
                    onClick={() => setActiveVersion(index)}
                    className={cn(
                      "rounded-md border px-2.5 py-1 font-mono text-[11px]",
                      index === activeVersion
                        ? "border-verified/30 bg-verified/10 text-verified"
                        : "border-line-strong text-muted hover:text-ink",
                    )}
                  >
                    v{version.version}
                  </button>
                ))}
              </div>
              <div className="flex flex-wrap gap-2 border-b border-line px-4 py-3 text-[11px] text-muted">
                <Badge tone="neutral">
                  <Layers className="h-3 w-3" />
                  {detail.tags.join(" · ") || "sin tags"}
                </Badge>
                <Badge tone="neutral">
                  effective {detail.effective_date ?? "—"}
                </Badge>
                <CopyButton value={detail.chunks.map((chunk) => chunk.content).join("\n\n")} label="Copiar documento" />
              </div>
              <div className="max-h-[70vh] space-y-2 overflow-y-auto px-4 py-3">
                {detail.chunks.map((chunk) => (
                  <details key={chunk.chunk_id} className="rounded-lg border border-line bg-canvas/60">
                    <summary className="flex cursor-pointer list-none items-center gap-2 px-3 py-2">
                      <span className="font-mono text-[10px] text-faint">
                        #{String(chunk.chunk_index).padStart(2, "0")}
                      </span>
                      <span className="min-w-0 flex-1 truncate text-[11px] text-ink">
                        {chunk.section_path}
                      </span>
                      <span className="font-mono text-[10px] text-faint">{chunk.char_count} chars</span>
                    </summary>
                    <p className="whitespace-pre-wrap border-t border-line px-3 py-2 font-mono text-[11px] leading-5 text-muted">
                      {chunk.content}
                    </p>
                  </details>
                ))}
              </div>
            </>
          )}
        </div>
      ) : null}
    </div>
  );
}
