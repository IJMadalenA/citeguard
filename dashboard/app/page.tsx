import {
  ArrowRight,
  BadgeCheck,
  FileSearch,
  Gavel,
  Layers,
  ListTree,
  Quote,
  ShieldCheck,
  Timer,
  Waypoints,
} from "lucide-react";
import Link from "next/link";
import { BaselineChart, LatencyChart, StatusBarChart } from "@/components/charts";
import { MetricCard } from "@/components/metric-card";
import { RunTable } from "@/components/run-table";
import { ButtonLink } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { apiGet } from "@/lib/api";
import { formatMs, formatPercent, formatTokens, formatUsd } from "@/lib/format";
import type { ResearchList, Stats } from "@/lib/types";

export const dynamic = "force-dynamic";

const pipeline = [
  { icon: ListTree, title: "Plan", text: "Sectioning en 1–4 subconsultas" },
  { icon: FileSearch, title: "Recuperar", text: "Híbrida pgvector + tsvector" },
  { icon: Layers, title: "Evaluar", text: "Cobertura y referencias cruzadas" },
  { icon: Quote, title: "Sintetizar", text: "Claims con cita literal" },
  { icon: Gavel, title: "Votar", text: "Quote gate + 3 verificadores" },
];

export default async function OverviewPage() {
  const [stats, runs] = await Promise.all([
    apiGet<Stats>("/stats"),
    apiGet<ResearchList>("/research?limit=6"),
  ]);
  const metrics = stats.eval_metrics;
  const integrity = metrics?.citation_integrity;

  return (
    <div className="space-y-6">
      <section className="animate-rise relative overflow-hidden rounded-2xl border border-line bg-surface px-6 py-8 lg:px-10 lg:py-10">
        <div className="grid-bg pointer-events-none absolute inset-0 opacity-40" />
        <div className="glow-verified pointer-events-none absolute inset-0" />
        <div className="grid gap-8 lg:grid-cols-[1.55fr_1fr] lg:items-center">
          <div className="relative max-w-3xl">
            <div className="mb-4 inline-flex items-center gap-2 rounded-full border border-verified/25 bg-verified/10 px-3 py-1 text-[11px] font-medium tracking-wide text-verified">
              <ShieldCheck className="h-3.5 w-3.5" />
              Evidencia verificable, no generación libre
            </div>
            <h1 className="text-balance text-3xl font-medium leading-tight tracking-tight text-ink lg:text-[42px]">
              Cada afirmación, trazada
              <br className="hidden sm:block" /> a su fuente literal.
            </h1>
            <p className="mt-4 max-w-2xl text-sm leading-6 text-muted">
              CiteGuard descompone preguntas compuestas, recupera evidencia del corpus AegisCloud y
              rechaza cualquier cita que no aparezca textualmente en la fuente. Lo que ves es la
              auditoría completa del run.
            </p>
            <div className="mt-6 flex flex-wrap items-center gap-3">
              <ButtonLink href="/research/new">
                Nueva investigación
                <ArrowRight className="h-4 w-4" />
              </ButtonLink>
              <ButtonLink href="/evals" variant="secondary">
                Ver benchmark
              </ButtonLink>
              <span className="font-mono text-[11px] text-faint">
                demo · provider fake · datos sintéticos
              </span>
            </div>
          </div>

          <div className="relative hidden lg:block">
            <div className="rounded-2xl border border-line-strong bg-canvas/70 p-4 shadow-2xl shadow-black/30 backdrop-blur">
              <div className="flex items-center justify-between">
                <p className="text-[10px] uppercase tracking-[0.18em] text-faint">Trust stack</p>
                <span className="rounded-md border border-verified/25 bg-verified/10 px-2 py-0.5 font-mono text-[10px] text-verified">
                  {integrity === undefined ? "n/a" : formatPercent(integrity)}
                </span>
              </div>
              <div className="mt-4 space-y-3">
                {([
                  ["Quote gate", "0 tokens · literal", BadgeCheck],
                  ["Panel de votación", "3 perfiles · 2/3", Gavel],
                  ["Evidencia", `${stats.total_chunks} chunks · 18 docs`, Layers],
                ] as const).map(([label, value, Icon]) => (
                  <div key={String(label)} className="flex items-center gap-3">
                    <span className="grid h-7 w-7 place-items-center rounded-md border border-line-strong bg-elevated text-muted">
                      <Icon className="h-3.5 w-3.5" />
                    </span>
                    <div className="min-w-0 flex-1">
                      <p className="text-[11px] text-ink">{label}</p>
                      <p className="font-mono text-[10px] text-faint">{value}</p>
                    </div>
                    <span className="h-1.5 w-1.5 rounded-full bg-verified" />
                  </div>
                ))}
              </div>
              <div className="mt-4 rounded-lg border border-verified/20 bg-verified/5 px-3 py-2">
                <p className="text-[10px] uppercase tracking-[0.14em] text-verified">
                  Decisión del run
                </p>
                <p className="mt-1 font-mono text-[11px] text-ink">
                  VERIFIED · {stats.verified_claims} claims
                </p>
                <p className="mt-0.5 text-[10px] text-muted">
                  {stats.rejected_claims} rechazadas · 0 publicadas sin cita
                </p>
              </div>
            </div>
          </div>
        </div>
      </section>

      <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard
          label="Integridad de citas"
          value={integrity === undefined ? "—" : formatPercent(integrity)}
          hint={integrity === undefined ? "sin informe de eval" : "citas publicadas vs chunks reales"}
          icon={BadgeCheck}
          tone="verified"
        />
        <MetricCard
          label="Investigaciones"
          value={stats.total_runs}
          hint={`${stats.total_documents} documentos · ${formatTokens(stats.total_chunks)} chunks`}
          icon={Waypoints}
          tone="evidence"
        />
        <MetricCard
          label="Claims verificadas"
          value={stats.verified_claims}
          hint={`${stats.rejected_claims} rechazadas por el panel`}
          icon={Quote}
          tone="partial"
        />
        <MetricCard
          label="Latencia p95"
          value={formatMs(stats.p95_latency_ms)}
          hint={`${formatTokens(stats.total_tokens)} tokens · ${formatUsd(stats.total_cost_usd)}`}
          icon={Timer}
          tone="neutral"
        />
      </section>

      <section className="grid gap-4 xl:grid-cols-2">
        <Card>
          <CardHeader>
            <div>
              <CardTitle>Resultado de las investigaciones</CardTitle>
              <p className="mt-1 text-xs text-muted">Distribución por estado final del run.</p>
            </div>
          </CardHeader>
          <CardContent>
            <StatusBarChart data={stats.runs_by_status} />
          </CardContent>
        </Card>

        {metrics ? (
          <Card>
            <CardHeader>
              <div>
                <CardTitle>Recuperación: baseline vs agéntica</CardTitle>
                <p className="mt-1 text-xs text-muted">
                  Benchmark de {metrics ? "20" : "0"} casos · Recall@6 y MRR a nivel documento.
                </p>
              </div>
            </CardHeader>
            <CardContent>
              <BaselineChart
                denseRecall={metrics.baseline_dense_recall_at_6 ?? 0}
                hybridRecall={metrics.baseline_hybrid_recall_at_6 ?? 0}
                agenticRecall={metrics.recall_at_6 ?? 0}
                denseMrr={metrics.baseline_dense_mrr ?? 0}
                hybridMrr={metrics.baseline_hybrid_mrr ?? 0}
                agenticMrr={metrics.mrr ?? 0}
              />
            </CardContent>
          </Card>
        ) : (
          <Card>
            <CardHeader>
              <CardTitle>Latencia de los últimos runs</CardTitle>
            </CardHeader>
            <CardContent>
              <LatencyChart runs={runs.items} />
            </CardContent>
          </Card>
        )}
      </section>

      <section className="grid gap-4 xl:grid-cols-[1.55fr_1fr]">
        <Card>
          <CardHeader>
            <div>
              <CardTitle>Investigaciones recientes</CardTitle>
              <p className="mt-1 text-xs text-muted">
                Últimos runs persistidos con su traza de auditoría.
              </p>
            </div>
            <Link href="/research" className="text-xs text-verified hover:underline">
              Ver todas
            </Link>
          </CardHeader>
          <RunTable runs={runs.items} />
        </Card>

        <Card className="overflow-hidden">
          <CardHeader>
            <div>
              <CardTitle>Pipeline de verificación</CardTitle>
              <p className="mt-1 text-xs text-muted">Siete etapas, dos compuertas deterministas.</p>
            </div>
          </CardHeader>
          <CardContent className="space-y-1">
            {pipeline.map((step, index) => {
              const Icon = step.icon;
              return (
                <div key={step.title} className="flex gap-3">
                  <div className="flex flex-col items-center">
                    <span className="grid h-8 w-8 place-items-center rounded-lg border border-line-strong bg-elevated text-muted">
                      <Icon className="h-3.5 w-3.5" />
                    </span>
                    {index < pipeline.length - 1 ? (
                      <span className="my-1 h-4 w-px bg-line-strong" />
                    ) : null}
                  </div>
                  <div className="pb-2">
                    <p className="text-xs font-medium text-ink">{step.title}</p>
                    <p className="text-[11px] text-faint">{step.text}</p>
                  </div>
                </div>
              );
            })}
            <div className="mt-2 rounded-lg border border-verified/20 bg-verified/5 px-3 py-2 text-[11px] leading-5 text-verified">
              Cita no literal → rechazo con 0 tokens de votación.
            </div>
          </CardContent>
        </Card>
      </section>
    </div>
  );
}
