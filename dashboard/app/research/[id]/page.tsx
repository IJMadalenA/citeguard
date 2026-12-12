import {
  ArrowLeft,
  BadgeCheck,
  CircleSlash,
  Clock3,
  Coins,
  FileWarning,
  MessagesSquare,
  Quote,
  ScrollText,
  ShieldCheck,
} from "lucide-react";
import Link from "next/link";
import { notFound } from "next/navigation";
import { CitationCard } from "@/components/citation-card";
import { CopyButton } from "@/components/copy-button";
import { PipelineTimeline } from "@/components/pipeline-timeline";
import { RunExport } from "@/components/run-export";
import { StatusBadge } from "@/components/status-badge";
import { VotingMatrix } from "@/components/voting-matrix";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { apiGetOrNull } from "@/lib/api";
import {
  formatDate,
  formatMs,
  formatTokens,
  formatUsd,
  truncate,
} from "@/lib/format";
import type { ResearchDetail } from "@/lib/types";

export const dynamic = "force-dynamic";

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg border border-line bg-surface px-3 py-2">
      <p className="text-[10px] uppercase tracking-[0.14em] text-faint">{label}</p>
      <p className="mt-0.5 font-mono text-sm text-ink">{value}</p>
    </div>
  );
}

export default async function RunDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const run = await apiGetOrNull<ResearchDetail>(`/research/${id}`);
  if (!run) notFound();

  const evidence = new Map(run.evidence.map((item) => [item.chunk_id, item]));
  const citations = run.verified_claims.flatMap((claim) => claim.valid_citations);
  const fabricated = run.rejected_claims.flatMap((claim) => claim.fabricated_citations);
  const integrity = citations.length / Math.max(1, citations.length + fabricated.length);

  return (
    <div className="animate-rise">
      <Link
        href="/research"
        className="mb-4 inline-flex items-center gap-1.5 text-xs text-muted hover:text-ink"
      >
        <ArrowLeft className="h-3.5 w-3.5" />
        Investigaciones
      </Link>

      <div className="mb-5 flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0 max-w-3xl">
          <div className="mb-2 flex flex-wrap items-center gap-2">
            <StatusBadge status={run.status} />
            <span className="text-[11px] text-faint">{formatDate(run.created_at)}</span>
            <span className="font-mono text-[10px] text-faint">run {run.run_id.slice(0, 8)}</span>
            <CopyButton value={run.run_id} label="Copiar run id" />
          </div>
          <h1 className="text-balance text-xl font-medium leading-8 tracking-tight text-ink lg:text-2xl">
            {run.question}
          </h1>
        </div>
        <RunExport run={run} />
      </div>

      <div className="mb-5 grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-6">
        <Metric label="Verificadas" value={String(run.verified_claims.length)} />
        <Metric label="Rechazadas" value={String(run.rejected_claims.length)} />
        <Metric
          label="Tokens"
          value={formatTokens(run.total_prompt_tokens + run.total_completion_tokens)}
        />
        <Metric label="Coste" value={formatUsd(run.estimated_cost_usd)} />
        <Metric label="Latencia" value={formatMs(run.total_latency_ms)} />
        <Metric label="Subconsultas" value={String(new Set(run.traces.map((t) => t.subquery_id)).size)} />
      </div>

      <div className="grid gap-5 xl:grid-cols-[1.55fr_1fr]">
        <div className="space-y-5">
          <Card>
            <CardHeader>
              <div>
                <CardTitle>Síntesis verificada</CardTitle>
                <p className="mt-1 text-xs text-muted">
                  Cada claim superó el quote gate y el consenso del panel.
                </p>
              </div>
              <Badge tone="verified">
                <ShieldCheck className="h-3 w-3" />
                {run.verified_claims.length} claims
              </Badge>
            </CardHeader>
            <CardContent className="space-y-5">
              {run.verified_claims.length === 0 ? (
                <div className="rounded-xl border border-line bg-surface px-5 py-8 text-center">
                  <CircleSlash className="mx-auto mb-2 h-5 w-5 text-rejected" />
                  <p className="text-sm text-ink">No se publicó ninguna afirmación.</p>
                  <p className="mt-1 text-xs text-muted">
                    El sistema prefirió abstenerse antes que inventar.
                  </p>
                </div>
              ) : null}
              {run.verified_claims.map((claim, index) => (
                <article key={claim.claim_id} className="animate-fade">
                  <div className="mb-2 flex items-start gap-3">
                    <span className="mt-0.5 grid h-6 w-6 shrink-0 place-items-center rounded-md border border-verified/25 bg-verified/10 font-mono text-[10px] text-verified">
                      {String(index + 1).padStart(2, "0")}
                    </span>
                    <div className="min-w-0 flex-1">
                      <p className="text-sm leading-6 text-ink">{claim.statement}</p>
                      <div className="mt-1 flex flex-wrap items-center gap-2">
                        <StatusBadge status={claim.status} />
                        <span className="font-mono text-[10px] text-faint">
                          {claim.valid_citations.length} cita(s)
                        </span>
                      </div>
                    </div>
                  </div>
                  <div className="space-y-2 pl-9">
                    {claim.valid_citations.map((citation) => (
                      <CitationCard
                        key={`${claim.claim_id}-${citation.chunk_id}`}
                        citation={citation}
                        evidence={evidence.get(citation.chunk_id)}
                      />
                    ))}
                    <details className="group rounded-lg border border-line bg-surface">
                      <summary className="cursor-pointer list-none px-3 py-2 text-[11px] text-muted hover:text-ink">
                        <MessagesSquare className="mr-1.5 inline h-3 w-3" />
                        Votos del panel ({claim.votes.length})
                      </summary>
                      <div className="border-t border-line p-2">
                        <VotingMatrix votes={claim.votes} />
                      </div>
                    </details>
                  </div>
                </article>
              ))}
            </CardContent>
          </Card>

          {run.rejected_claims.length ? (
            <Card>
              <CardHeader>
                <div>
                  <CardTitle>Claims rechazadas</CardTitle>
                  <p className="mt-1 text-xs text-muted">
                    Excluidas de la respuesta, conservadas para auditoría.
                  </p>
                </div>
                <Badge tone="rejected">{run.rejected_claims.length}</Badge>
              </CardHeader>
              <CardContent className="space-y-4">
                {run.rejected_claims.map((claim) => (
                  <div key={claim.claim_id} className="rounded-xl border border-rejected/20 bg-rejected/5 p-3">
                    <div className="flex flex-wrap items-center gap-2">
                      <StatusBadge status={claim.status} />
                      <span className="font-mono text-[10px] text-faint">{claim.claim_id}</span>
                    </div>
                    <p className="mt-2 text-sm leading-6 text-ink/80">{claim.statement}</p>
                    {claim.fabricated_citations.map((citation) => (
                      <div
                        key={`${claim.claim_id}-${citation.chunk_id}`}
                        className="mt-2 rounded-lg border border-rejected/20 bg-canvas px-3 py-2"
                      >
                        <p className="mb-1 flex items-center gap-1.5 text-[10px] uppercase tracking-[0.14em] text-rejected">
                          <FileWarning className="h-3 w-3" />
                          Cita fabricada o alterada
                        </p>
                        <p className="font-mono text-[11px] leading-5 text-muted">
                          {truncate(citation.verbatim_quote, 220)}
                        </p>
                      </div>
                    ))}
                    <div className="mt-2">
                      <VotingMatrix votes={claim.votes} />
                    </div>
                  </div>
                ))}
              </CardContent>
            </Card>
          ) : null}

          {run.unanswered_aspects.length ? (
            <Card>
              <CardHeader>
                <CardTitle>Aspectos sin respuesta</CardTitle>
              </CardHeader>
              <CardContent className="flex flex-wrap gap-2">
                {run.unanswered_aspects.map((aspect) => (
                  <span
                    key={aspect}
                    className="rounded-lg border border-partial/25 bg-partial/10 px-2.5 py-1 text-xs text-partial"
                  >
                    {aspect}
                  </span>
                ))}
              </CardContent>
            </Card>
          ) : null}

          <Card>
            <CardHeader>
              <div>
                <CardTitle>Evidencia recuperada</CardTitle>
                <p className="mt-1 text-xs text-muted">
                  Fragmentos que alimentaron la síntesis, en orden de relevancia.
                </p>
              </div>
              <Badge tone="evidence">{run.evidence.length} chunks</Badge>
            </CardHeader>
            <CardContent className="space-y-2">
              {run.evidence.length === 0 ? (
                <p className="text-xs text-muted">Sin fragmentos de evidencia.</p>
              ) : null}
              {run.evidence.map((chunk) => (
                <details key={chunk.chunk_id} className="group rounded-lg border border-line bg-surface">
                  <summary className="flex cursor-pointer list-none flex-wrap items-center gap-2 px-3 py-2">
                    <Quote className="h-3.5 w-3.5 text-evidence" />
                    <span className="font-mono text-[11px] text-ink">{chunk.doc_id}</span>
                    <span className="font-mono text-[10px] text-faint">v{chunk.version}</span>
                    <StatusBadge status={chunk.status} />
                    <span className="min-w-0 flex-1 truncate text-[11px] text-muted">
                      {chunk.section_path}
                    </span>
                    <span className="text-[10px] text-faint group-open:hidden">ver</span>
                    <span className="hidden text-[10px] text-faint group-open:inline">ocultar</span>
                  </summary>
                  <div className="border-t border-line px-4 py-3">
                    <p className="whitespace-pre-wrap font-mono text-[11.5px] leading-6 text-ink/80">
                      {chunk.content}
                    </p>
                    <div className="mt-2 flex items-center justify-between">
                      <span className="font-mono text-[10px] text-faint">{chunk.chunk_id}</span>
                      <CopyButton value={chunk.content} label="Copiar chunk" />
                    </div>
                  </div>
                </details>
              ))}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <div>
                <CardTitle>Trazas del pipeline</CardTitle>
                <p className="mt-1 text-xs text-muted">
                  Subqueries, rondas, cobertura y referencias cruzadas.
                </p>
              </div>
              <Badge tone="neutral">{run.traces.length} rondas</Badge>
            </CardHeader>
            <PipelineTimeline traces={run.traces} />
          </Card>
        </div>

        <div className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>Estado del run</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3 text-xs">
              <div className="flex items-center justify-between">
                <span className="text-muted">Estado</span>
                <StatusBadge status={run.status} />
              </div>
              <div className="flex items-center justify-between">
                <span className="text-muted">Creado</span>
                <span className="font-mono text-[11px] text-ink">{formatDate(run.created_at)}</span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-muted">Prompt / completion</span>
                <span className="font-mono text-[11px] text-ink">
                  {formatTokens(run.total_prompt_tokens)} / {formatTokens(run.total_completion_tokens)}
                </span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-muted">Coste estimado</span>
                <span className="font-mono text-[11px] text-ink">{formatUsd(run.estimated_cost_usd)}</span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-muted">Latencia total</span>
                <span className="font-mono text-[11px] text-ink">{formatMs(run.total_latency_ms)}</span>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Integridad de la respuesta</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              <div className="flex items-center justify-between rounded-lg border border-verified/20 bg-verified/5 px-3 py-2">
                <span className="flex items-center gap-2 text-xs text-verified">
                  <BadgeCheck className="h-4 w-4" />
                  Citas válidas
                </span>
                <span className="font-mono text-sm text-verified">{citations.length}</span>
              </div>
              <div className="flex items-center justify-between rounded-lg border border-rejected/20 bg-rejected/5 px-3 py-2">
                <span className="flex items-center gap-2 text-xs text-rejected">
                  <FileWarning className="h-4 w-4" />
                  Citas descartadas
                </span>
                <span className="font-mono text-sm text-rejected">{fabricated.length}</span>
              </div>
              <div>
                <div className="mb-1 flex items-center justify-between text-[11px] text-muted">
                  <span>Tasa de integridad</span>
                  <span className="font-mono text-ink">{(integrity * 100).toFixed(1)}%</span>
                </div>
                <div className="h-1.5 overflow-hidden rounded-full bg-line">
                  <div
                    className="h-full rounded-full bg-verified"
                    style={{ width: `${integrity * 100}%` }}
                  />
                </div>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <Title />
            </CardHeader>
            <CardContent className="space-y-2 text-[11px] leading-5 text-muted">
              <p className="flex gap-2">
                <ShieldCheck className="mt-0.5 h-3.5 w-3.5 shrink-0 text-verified" />
                Una cita solo es válida si el chunk existe en este run y la quote aparece literalmente.
              </p>
              <p className="flex gap-2">
                <MessagesSquare className="mt-0.5 h-3.5 w-3.5 shrink-0 text-evidence" />
                El panel exige ≥2 votos SUPPORTED y 0 CONTRADICTED.
              </p>
              <p className="flex gap-2">
                <CircleSlash className="mt-0.5 h-3.5 w-3.5 shrink-0 text-rejected" />
                Toda claim rechazada queda registrada, nunca se oculta.
              </p>
            </CardContent>
          </Card>

          <div className="grid grid-cols-3 gap-2">
            <div className="rounded-lg border border-line bg-surface p-3 text-center">
              <ScrollText className="mx-auto h-3.5 w-3.5 text-faint" />
              <p className="mt-1 font-mono text-xs text-ink">{run.claims.length}</p>
              <p className="text-[10px] text-faint">auditadas</p>
            </div>
            <div className="rounded-lg border border-line bg-surface p-3 text-center">
              <Clock3 className="mx-auto h-3.5 w-3.5 text-faint" />
              <p className="mt-1 font-mono text-xs text-ink">{run.traces.length}</p>
              <p className="text-[10px] text-faint">rondas</p>
            </div>
            <div className="rounded-lg border border-line bg-surface p-3 text-center">
              <Coins className="mx-auto h-3.5 w-3.5 text-faint" />
              <p className="mt-1 font-mono text-xs text-ink">
                {formatUsd(run.estimated_cost_usd)}
              </p>
              <p className="text-[10px] text-faint">coste</p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

function Title() {
  return (
    <div>
      <CardTitle>Cómo leer esta auditoría</CardTitle>
      <p className="mt-1 text-xs text-muted">Transparencia por diseño.</p>
    </div>
  );
}
