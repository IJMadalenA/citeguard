import { PageHeader } from "@/components/page-header";
import { DocumentsBrowser } from "@/components/documents-browser";
import { apiGet } from "@/lib/api";
import type { DocumentSummary } from "@/lib/types";

export const dynamic = "force-dynamic";

export default async function DocumentsPage() {
  const documents = await apiGet<DocumentSummary[]>("/documents?limit=100");
  return (
    <div>
      <PageHeader
        eyebrow="Conocimiento"
        title="Corpus AegisCloud"
        description="18 documentos técnicos con versiones vigentes y derogadas. Cada chunk conserva su section path y metadatos."
      />
      <DocumentsBrowser documents={documents} />
    </div>
  );
}
