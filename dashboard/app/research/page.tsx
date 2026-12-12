import { Plus } from "lucide-react";
import Link from "next/link";
import { PageHeader } from "@/components/page-header";
import { ResearchFilters } from "@/components/research-filters";
import { RunTable } from "@/components/run-table";
import { ButtonLink } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { apiGet } from "@/lib/api";
import type { ResearchList } from "@/lib/types";

export const dynamic = "force-dynamic";

const PAGE_SIZE = 20;

export default async function ResearchPage({
  searchParams,
}: {
  searchParams: Promise<{ status?: string; q?: string; page?: string }>;
}) {
  const params = await searchParams;
  const page = Math.max(1, Number.parseInt(params.page ?? "1", 10) || 1);
  const search = new URLSearchParams({
    limit: String(PAGE_SIZE),
    offset: String((page - 1) * PAGE_SIZE),
  });
  if (params.status) search.set("status", params.status);
  if (params.q) search.set("q", params.q);

  const data = await apiGet<ResearchList>(`/research?${search.toString()}`);
  const pages = Math.max(1, Math.ceil(data.total / PAGE_SIZE));
  const hasNext = page < pages;

  return (
    <div>
      <PageHeader
        eyebrow="Operaciones"
        title="Investigaciones"
        description="Historial de runs con su estado, coste y trazabilidad. Cada fila abre la auditoría completa."
        actions={
          <ButtonLink href="/research/new">
            <Plus className="h-4 w-4" />
            Nueva investigación
          </ButtonLink>
        }
      />

      <Card className="mb-4 px-4 py-3">
        <ResearchFilters />
      </Card>

      <Card>
        <div className="flex items-center justify-between border-b border-line px-5 py-3">
          <p className="text-xs text-muted">
            {data.total} {data.total === 1 ? "run" : "runs"}
            {params.q ? ` para “${params.q}”` : ""}
          </p>
          <p className="font-mono text-[11px] text-faint">
            página {page} / {pages}
          </p>
        </div>
        <RunTable runs={data.items} />
        {pages > 1 ? (
          <div className="flex items-center justify-between border-t border-line px-5 py-3 text-xs">
            <span className="text-faint">Límite {PAGE_SIZE} por página</span>
            <div className="flex gap-2">
              {page > 1 ? (
                <Link
                  href={{ pathname: "/research", query: { ...params, page: page - 1 } }}
                  className="rounded-md border border-line-strong px-3 py-1.5 text-muted hover:text-ink"
                >
                  Anterior
                </Link>
              ) : null}
              {hasNext ? (
                <Link
                  href={{ pathname: "/research", query: { ...params, page: page + 1 } }}
                  className="rounded-md border border-line-strong px-3 py-1.5 text-muted hover:text-ink"
                >
                  Siguiente
                </Link>
              ) : null}
            </div>
          </div>
        ) : null}
      </Card>
    </div>
  );
}
