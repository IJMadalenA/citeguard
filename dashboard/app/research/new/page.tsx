import { PageHeader } from "@/components/page-header";
import { ResearchForm } from "@/components/research-form";

export default function NewResearchPage() {
  return (
    <div>
      <PageHeader
        eyebrow="Nueva investigación"
        title="Pregunta al corpus AegisCloud"
        description="Cada afirmación se contrasta con citas literales. Si no hay evidencia suficiente, el sistema se abstiene."
      />
      <ResearchForm />
    </div>
  );
}
