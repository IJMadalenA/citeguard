const dateFormatter = new Intl.DateTimeFormat("es-ES", {
  day: "2-digit",
  month: "short",
  hour: "2-digit",
  minute: "2-digit",
});

export function formatDate(value: string): string {
  return dateFormatter.format(new Date(value));
}

export function formatMs(value: number): string {
  if (value < 1000) return `${Math.round(value)} ms`;
  return `${(value / 1000).toFixed(1)} s`;
}

export function formatUsd(value: number): string {
  return new Intl.NumberFormat("es-ES", {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: 4,
  }).format(value);
}

export function formatTokens(value: number): string {
  return new Intl.NumberFormat("es-ES", {
    notation: "compact",
    maximumFractionDigits: 1,
  }).format(value);
}

export function formatPercent(value: number): string {
  return `${(value * 100).toFixed(1)}%`;
}

export function truncate(value: string, length = 90): string {
  return value.length > length ? `${value.slice(0, length).trimEnd()}…` : value;
}

export const statusLabels: Record<string, string> = {
  answered: "Respondida",
  partial_answer: "Parcial",
  insufficient_evidence: "Sin evidencia",
  budget_exceeded: "Presupuesto agotado",
  failed: "Fallida",
  verified: "Verificada",
  rejected_ungrounded: "Sin respaldo",
  rejected_by_voting: "Veto del panel",
  pending_voting: "En votación",
  sufficient: "Suficiente",
  partial: "Parcial",
  insufficient: "Insuficiente",
  active: "Vigente",
  deprecated: "Derogada",
  draft: "Borrador",
};

export const categoryLabels: Record<string, string> = {
  lexical: "Léxica",
  compound: "Compuesta",
  multihop: "Multi-hop",
  versioning: "Vigencia",
  trap: "Trampa",
};

export const roleLabels: Record<string, string> = {
  strict_entailment: "Entailment estricto",
  numeric_scope_auditor: "Auditor numérico",
  adversarial_skeptic: "Escéptico adversarial",
};

export function statusTone(status: string): "verified" | "partial" | "rejected" | "neutral" {
  if (status === "answered" || status === "verified" || status === "sufficient" || status === "active") {
    return "verified";
  }
  if (status === "partial_answer" || status === "partial" || status === "pending_voting") {
    return "partial";
  }
  if (
    status === "insufficient_evidence" ||
    status === "failed" ||
    status === "budget_exceeded" ||
    status === "rejected_ungrounded" ||
    status === "rejected_by_voting" ||
    status === "deprecated" ||
    status === "insufficient"
  ) {
    return "rejected";
  }
  return "neutral";
}
