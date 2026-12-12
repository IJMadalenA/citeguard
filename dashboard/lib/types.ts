export type ResearchStatus =
  | "answered"
  | "partial_answer"
  | "insufficient_evidence"
  | "budget_exceeded"
  | "failed";

export type VoteVerdict = "supported" | "unsupported" | "contradicted";

export interface Citation {
  chunk_id: string;
  verbatim_quote: string;
}

export interface ClaimVote {
  claim_id: string;
  verdict: VoteVerdict;
  reason: string;
}

export type VoteTuple = [role: string, vote: ClaimVote];

export interface AuditedClaim {
  claim_id: string;
  statement: string;
  status: string;
  valid_citations: Citation[];
  fabricated_citations: Citation[];
  votes: VoteTuple[];
}

export interface ResearchListItem {
  run_id: string;
  question: string;
  status: ResearchStatus;
  verified_count: number;
  rejected_count: number;
  total_tokens: number;
  estimated_cost_usd: number;
  total_latency_ms: number;
  created_at: string;
}

export interface ResearchList {
  items: ResearchListItem[];
  total: number;
  limit: number;
  offset: number;
}

export interface Trace {
  id: string;
  subquery_id: string;
  round_number: number;
  semantic_query: string;
  lexical_keywords: string[];
  filters: Record<string, unknown>;
  retrieved_chunk_ids: string[];
  relevant_chunk_ids: string[];
  detected_cross_refs: string[];
  coverage: "sufficient" | "partial" | "insufficient";
  latency_ms: number;
}

export interface Evidence {
  chunk_id: string;
  doc_id: string;
  title: string;
  version: string;
  status: string;
  section_path: string;
  content: string;
}

export interface ResearchDetail {
  run_id: string;
  question: string;
  status: ResearchStatus;
  verified_claims: AuditedClaim[];
  rejected_claims: AuditedClaim[];
  unanswered_aspects: string[];
  total_prompt_tokens: number;
  total_completion_tokens: number;
  estimated_cost_usd: number;
  total_latency_ms: number;
  created_at: string;
  traces: Trace[];
  claims: AuditedClaim[];
  evidence: Evidence[];
}

export interface DocumentSummary {
  doc_id: string;
  title: string;
  version: string;
  status: string;
  category: string;
}

export interface Chunk {
  chunk_id: string;
  chunk_index: number;
  section_path: string;
  content: string;
  char_count: number;
}

export interface DocumentVersion extends DocumentSummary {
  effective_date: string | null;
  tags: string[];
  source_path: string;
  updated_at: string;
  chunk_count: number;
  chunks: Chunk[];
}

export interface StatusCount {
  status: string;
  count: number;
}

export interface Stats {
  total_runs: number;
  runs_by_status: StatusCount[];
  total_documents: number;
  total_chunks: number;
  verified_claims: number;
  rejected_claims: number;
  avg_latency_ms: number;
  p50_latency_ms: number;
  p95_latency_ms: number;
  total_tokens: number;
  total_cost_usd: number;
  eval_metrics: Record<string, number> | null;
}

export interface EvalRow {
  id: string;
  category: string;
  question: string;
  expected_doc_ids: string[];
  retrieved_doc_ids: string[];
  recall_at_6: number;
  mrr: number;
  citation_integrity: number;
  expected_status: string;
  status: string;
  latency_ms: number;
  rounds: number;
  tokens: number;
  cost_usd: number;
  claims_total: number;
  claims_rejected_by_voting: number;
  baseline_dense_recall_at_6: number;
  baseline_hybrid_recall_at_6: number;
  baseline_dense_mrr: number;
  baseline_hybrid_mrr: number;
}

export interface EvalReport {
  case_count: number;
  passed: boolean;
  metrics: Record<string, number>;
  rows: EvalRow[];
}

export interface Health {
  status: "ok" | "degraded";
  database: boolean;
  vector: boolean;
}
