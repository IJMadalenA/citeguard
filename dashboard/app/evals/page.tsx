import {
  ArrowUpRight,
  BadgeCheck,
  CircleSlash,
  FlaskConical,
  Gauge,
  Target,
  Timer,
  Trophy,
} from "lucide-react";
import Link from "next/link";
import { BaselineChart } from "@/components/charts";
import { MetricCard } from "@/components/metric-card";
import { PageHeader } from "@/components/page-header";
import { StatusBadge } from "@/components/status-badge";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { apiGetOrNull } from "@/lib/api";
import {
  categoryLabels,
  formatMs,
  formatPercent,
  formatTokens,
} from "@/lib/format";
import type { EvalReport } from "@/lib/types";

export const dynamic = "force-dynamic";

export default async function EvalsPage() {
  const report = await apiGetOrNull<EvalReport>("/evals/latest");

  if (!report) {
    return (
      <div>
        <PageHeader
          eyebrow="Calidad"
          title="Evaluaciones"
          description="Benchmark reproducible de 20 casos sobre el corpus AegisCloud."
        />
        <Card className="px-6 py-10 text-center">
          <FlaskConical className="mx-auto mb-3 h-6 w-6 text-faint" />
          <p className="text-sm text-ink">Todavía no hay informe de evaluación.</p>
          <p className="mt-1 text-xs text-muted">
            Genera uno con{" "}
            <code className="rounded bg-elevated px-1.5 py-0.5 font-mono text-[11px] text-verified">
              uv run citeguard eval --provider fake
            </code>
          </p>
        </Card>
      </div>
    );
  }

  const metrics = report.metrics;
  const cases = report.rows.length;

  return (
    <div>
      <PageHeader
        eyebrow="Calidad"
        title="Evaluaciones"
        description={`Benchmark de ${cases} casos etiquetados: léxicos, compuestos, multi-hop, vigencia y trampa.`}
        actions={
          <Badge tone={report.passed ? "verified" : "rejected"}>
            {report.passed ? "PASS" : "FAIL"} · integridad + abstención
          </Badge>
        }
      />

      <div className="mb-5 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard
          label="Recall@6"
          value={formatPercent(metrics.recall_at_6 ?? 0)}
          hint="documento esperado recuperado"
          icon={Target}
          tone="verified"
        />
        <MetricCard
          label="MRR"
          value={formatPercent(metrics.mrr ?? 0)}
          hint="posición media del primer acierto"
          icon={Trophy}
          tone="evidence"
        />
        <MetricCard
          label="Integridad de citas"
          value={formatPercent(metrics.citation_integrity ?? 0)}
          hint="citas literales contra el chunk"
          icon={BadgeCheck}
          tone="partial"
        />
        <MetricCard
          label="Abstención"
          value={formatPercent(metrics.abstention_accuracy ?? 0)}
          hint="trampas sin evidencia"
          icon={CircleSlash}
          tone="neutral"
        />
      </div>

      <div className="grid gap-4 xl:grid-cols-[1.35fr_1fr]">
        <Card>
          <CardHeader>
            <div>
              <CardTitle>Recuperación por estrategia</CardTitle>
              <p className="mt-1 text-xs text-muted">
                Dense solo vs híbrida RRF vs pipeline agéntico completo.
              </p>
            </div>
            <Gauge className="h-4 w-4 text-faint" />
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

        <Card>
          <CardHeader>
            <div>
              <CardTitle>Coste y latencia</CardTitle>
              <p className="mt-1 text-xs text-muted">Por caso, proveedor fake determinista.</p>
            </div>
            <Timer className="h-4 w-4 text-faint" />
          </CardHeader>
          <CardContent className="grid grid-cols-2 gap-3">
            <div className="rounded-lg border border-line bg-surface px-3 py-3">
              <p className="text-[10px] uppercase tracking-[0.14em] text-faint">p50</p>
              <p className="mt-1 font-mono text-lg text-ink">{formatMs(metrics.p50_latency_ms ?? 0)}</p>
            </div>
            <div className="rounded-lg border border-line bg-surface px-3 py-3">
              <p className="text-[10px] uppercase tracking-[0.14em] text-faint">p95</p>
              <p className="mt-1 font-mono text-lg text-ink">{formatMs(metrics.p95_latency_ms ?? 0)}</p>
            </div>
            <div className="rounded-lg border border-line bg-surface px-3 py-3">
              <p className="text-[10px] uppercase tracking-[0.14em] text-faint">Rondas</p>
              <p className="mt-1 font-mono text-lg text-ink">
                {(metrics.mean_rounds ?? 0).toFixed(2)}
              </p>
            </div>
            <div className="rounded-lg border border-line bg-surface px-3 py-3">
              <p className="text-[10px] uppercase tracking-[0.14em] text-faint">Tokens</p>
              <p className="mt-1 font-mono text-lg text-ink">
                {formatTokens(metrics.mean_tokens ?? 0)}
              </p>
            </div>
            <div className="col-span-2 rounded-lg border border-partial/20 bg-partial/5 px-3 py-2 text-[11px] leading-5 text-partial">
              VotingRejectionRate {formatPercent(metrics.voting_rejection_rate ?? 0)}. El veto
              numérico se verifica en tests de integración; este dataset no incluye un caso con
              contradicción.
            </div>
          </CardContent>
        </Card>
      </div>

      <Card className="mt-5 overflow-hidden">
        <CardHeader>
          <div>
            <CardTitle>Casos del benchmark</CardTitle>
            <p className="mt-1 text-xs text-muted">
              Cada fila enlaza a la investigación persistida cuando existe.
            </p>
          </div>
          <Badge tone="neutral">{cases} casos</Badge>
        </CardHeader>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[980px] text-sm">
            <thead>
              <tr className="border-b border-line text-left text-[10px] uppercase tracking-[0.12em] text-faint">
                <th className="px-4 py-3 font-medium">Caso</th>
                <th className="px-3 py-3 font-medium">Categoría</th>
                <th className="px-3 py-3 font-medium">Pregunta</th>
                <th className="px-3 py-3 font-medium">Esperado</th>
                <th className="px-3 py-3 font-medium">Estado</th>
                <th className="px-3 py-3 text-right font-medium">Recall</th>
                <th className="px-3 py-3 text-right font-medium">Latencia</th>
              </tr>
            </thead>
            <tbody>
              {report.rows.map((row) => (
                <tr key={row.id} className="border-b border-line/60 hover:bg-elevated/40">
                  <td className="px-4 py-2.5 font-mono text-[10px] text-faint">{row.id}</td>
                  <td className="px-3 py-2.5">
                    <Badge tone="neutral">{categoryLabels[row.category] ?? row.category}</Badge>
                  </td>
                  <td className="max-w-[380px] px-3 py-2.5">
                    <Link href={`/research?q=${encodeURIComponent(row.question)}`} className="line-clamp-1 text-xs text-ink hover:text-verified">
                      {row.question}
                    </Link>
                  </td>
                  <td className="px-3 py-2.5 font-mono text-[10px] text-muted">
                    {row.expected_doc_ids.join(", ")}
                  </td>
                  <td className="px-3 py-2.5">
                    <StatusBadge status={row.status} />
                  </td>
                  <td className="px-3 py-2.5 text-right font-mono text-[11px] text-verified">
                    {formatPercent(row.recall_at_6)}
                  </td>
                  <td className="px-3 py-2.5 text-right font-mono text-[11px] text-muted">
                    {formatMs(row.latency_ms)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      <p className="mt-3 flex items-center gap-1.5 text-[11px] text-faint">
        <ArrowUpRight className="h-3 w-3" />
        Informe generado con el proveedor fake. Para métricas reales, configura LLM_API_KEY y usa
        <code className="font-mono text-muted">--provider openai</code>.
      </p>
    </div>
  );
}
