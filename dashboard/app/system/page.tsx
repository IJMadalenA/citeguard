import {
  Activity,
  ArrowRight,
  Database,
  FileWarning,
  Gauge,
  KeyRound,
  Layers,
  Server,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { PageHeader } from "@/components/page-header";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { apiGet } from "@/lib/api";
import { formatMs, formatTokens } from "@/lib/format";
import type { Health, Stats } from "@/lib/types";

export const dynamic = "force-dynamic";

const layers = [
  {
    icon: Layers,
    name: "Next.js Console",
    detail: "Server components + cliente interactivo",
    tone: "text-evidence",
  },
  {
    icon: ShieldCheck,
    name: "BFF / proxy",
    detail: "API key server-side · rate limit demo",
    tone: "text-verified",
  },
  {
    icon: Server,
    name: "Django-Ninja API",
    detail: "async · validación Pydantic · auditoría",
    tone: "text-partial",
  },
  {
    icon: Database,
    name: "PostgreSQL 17 + pgvector",
    detail: "HNSW + GIN · rol citeguard_app",
    tone: "text-violet",
  },
];

export default async function SystemPage() {
  const [health, stats] = await Promise.all([
    apiGet<Health>("/health"),
    apiGet<Stats>("/stats"),
  ]);

  return (
    <div>
      <PageHeader
        eyebrow="Sistema"
        title="Estado y configuración"
        description="Vista read-only de la demo: salud, límites, seguridad y arquitectura."
        actions={
          <span className="flex items-center gap-2 rounded-lg border border-line bg-surface px-3 py-2 text-[11px] text-muted">
            <span
              className={`h-1.5 w-1.5 rounded-full ${health.status === "ok" ? "bg-verified" : "bg-partial"}`}
            />
            {health.status === "ok" ? "API operativa" : "API degradada"}
          </span>
        }
      />

      <div className="grid gap-4 xl:grid-cols-3">
        <Card>
          <CardHeader>
            <CardTitle>Salud</CardTitle>
            <Activity className="h-4 w-4 text-faint" />
          </CardHeader>
          <CardContent className="space-y-2 text-xs">
            {[
              ["PostgreSQL", health.database],
              ["Extensión vector", health.vector],
              ["API", health.status === "ok"],
            ].map(([label, ok]) => (
              <div key={String(label)} className="flex items-center justify-between rounded-lg border border-line bg-surface px-3 py-2">
                <span className="text-muted">{label}</span>
                <span className={ok ? "text-verified" : "text-rejected"}>
                  {ok ? "operativo" : "caído"}
                </span>
              </div>
            ))}
            <div className="flex items-center justify-between rounded-lg border border-line bg-surface px-3 py-2">
              <span className="text-muted">Latencia media</span>
              <span className="font-mono text-ink">{formatMs(stats.avg_latency_ms)}</span>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Corpus</CardTitle>
            <Layers className="h-4 w-4 text-faint" />
          </CardHeader>
          <CardContent className="grid grid-cols-2 gap-2 text-xs">
            <div className="rounded-lg border border-line bg-surface px-3 py-2">
              <p className="text-[10px] uppercase tracking-[0.12em] text-faint">Documentos</p>
              <p className="mt-1 font-mono text-lg text-ink">{stats.total_documents}</p>
            </div>
            <div className="rounded-lg border border-line bg-surface px-3 py-2">
              <p className="text-[10px] uppercase tracking-[0.12em] text-faint">Chunks</p>
              <p className="mt-1 font-mono text-lg text-ink">{formatTokens(stats.total_chunks)}</p>
            </div>
            <div className="rounded-lg border border-line bg-surface px-3 py-2">
              <p className="text-[10px] uppercase tracking-[0.12em] text-faint">Runs</p>
              <p className="mt-1 font-mono text-lg text-ink">{stats.total_runs}</p>
            </div>
            <div className="rounded-lg border border-line bg-surface px-3 py-2">
              <p className="text-[10px] uppercase tracking-[0.12em] text-faint">Claims</p>
              <p className="mt-1 font-mono text-lg text-ink">{stats.verified_claims}</p>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Límites de la demo</CardTitle>
            <Gauge className="h-4 w-4 text-faint" />
          </CardHeader>
          <CardContent className="space-y-2 text-xs">
            {[
              ["Provider", "fake · determinista"],
              ["Concurrencia", "4 subconsultas"],
              ["Rondas máx.", "3"],
              ["Tokens / run", "28 000"],
              ["Coste / run", "$0.20"],
              ["Research / IP", "20 por hora"],
            ].map(([label, value]) => (
              <div key={label} className="flex items-center justify-between">
                <span className="text-muted">{label}</span>
                <span className="font-mono text-[11px] text-ink">{value}</span>
              </div>
            ))}
          </CardContent>
        </Card>
      </div>

      <Card className="mt-5">
        <CardHeader>
          <div>
            <CardTitle>Arquitectura</CardTitle>
            <p className="mt-1 text-xs text-muted">
              Una sola base de datos para relacional, vectorial y full-text.
            </p>
          </div>
          <Sparkles className="h-4 w-4 text-partial" />
        </CardHeader>
        <CardContent className="grid gap-3 lg:grid-cols-4">
          {layers.map((layer, index) => {
            const Icon = layer.icon;
            return (
              <div key={layer.name} className="relative">
                <div className="h-full rounded-xl border border-line bg-surface px-4 py-4">
                  <Icon className={`h-5 w-5 ${layer.tone}`} />
                  <p className="mt-3 text-xs font-medium text-ink">{layer.name}</p>
                  <p className="mt-1 text-[11px] leading-5 text-faint">{layer.detail}</p>
                </div>
                {index < layers.length - 1 ? (
                  <ArrowRight className="absolute -right-2.5 top-1/2 hidden h-4 w-4 -translate-y-1/2 text-line-strong lg:block" />
                ) : null}
              </div>
            );
          })}
        </CardContent>
      </Card>

      <div className="mt-5 grid gap-4 xl:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Seguridad</CardTitle>
            <KeyRound className="h-4 w-4 text-faint" />
          </CardHeader>
          <CardContent className="space-y-2 text-[11px] leading-5 text-muted">
            <p className="flex gap-2">
              <ShieldCheck className="mt-0.5 h-3.5 w-3.5 shrink-0 text-verified" />
              La API key de Django solo existe en el servidor Next; el navegador nunca la recibe.
            </p>
            <p className="flex gap-2">
              <ShieldCheck className="mt-0.5 h-3.5 w-3.5 shrink-0 text-verified" />
              Rate limit por IP en el BFF y en la API. Sin login: demo pública read-mostly.
            </p>
            <p className="flex gap-2">
              <FileWarning className="mt-0.5 h-3.5 w-3.5 shrink-0 text-partial" />
              Datos sintéticos. No hay información real de clientes ni secretos en el corpus.
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Operación</CardTitle>
            <Server className="h-4 w-4 text-faint" />
          </CardHeader>
          <CardContent className="space-y-2 font-mono text-[11px] leading-6 text-muted">
            <p><span className="text-faint"># API local</span><br />uv run uvicorn citeguard.config.asgi:application --port 8001</p>
            <p><span className="text-faint"># Dashboard</span><br />cd dashboard && npm run dev</p>
            <p><span className="text-faint"># Seed demo</span><br />uv run python manage.py seed_demo --reset --limit 20</p>
            <p><span className="text-faint"># Benchmark</span><br />uv run citeguard eval --provider fake</p>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
