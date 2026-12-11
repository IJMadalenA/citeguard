"""Research orchestrator: sectioning agentic RAG with a voting panel."""

import asyncio
import time
from collections.abc import Sequence
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any
from uuid import UUID

from citeguard.core.budget import BudgetExceededError, BudgetTracker
from citeguard.core.citation_verifier import verify_literal_citations
from citeguard.core.contracts import (
    AuditedClaim,
    ClaimStatus,
    CoverageLevel,
    DocumentStatus,
    DraftSynthesis,
    QueryPlan,
    ResearchStatus,
    RetrievalGrade,
    RetrievedChunk,
    SearchFilters,
    SubQuery,
    VerifierBallot,
)
from citeguard.core.cross_refs import extract_cross_references
from citeguard.core.prompts import (
    build_grader_messages,
    build_planner_messages,
    build_synthesizer_messages,
    build_verifier_messages,
)
from citeguard.core.rrf import consolidate_evidence_pool
from citeguard.core.voting_rules import resolve_research_status, resolve_voting_consensus
from citeguard.features.ingestion.models import DocumentChunk
from citeguard.features.research.models import ResearchRun
from citeguard.features.research.repository import DjangoResearchRepository
from citeguard.infra.protocols import (
    DocumentRepository,
    EmbeddingProvider,
    HybridSearchStore,
    LLMMessage,
    LLMProvider,
    LLMResult,
)

_PLANNER_MODEL = "gpt-4o-mini"
_GRADER_MODEL = "gpt-4o-mini"
_SYNTHESIZER_MODEL = "gpt-4o-mini"
_ESTIMATED_TOKENS = 1000
_ESTIMATED_COST_USD = 0.01
_DEFAULT_VERIFIER_MODELS = {
    "strict_entailment": "gpt-4o-mini",
    "numeric_scope_auditor": "gpt-4o-mini",
    "adversarial_skeptic": "gpt-4o-mini",
}


@dataclass(frozen=True, slots=True)
class OrchestratorSettings:
    max_concurrency: int = 4
    max_rounds_ceiling: int = 3
    max_context_chars: int = 24000
    verifier_models: dict[str, str] = field(default_factory=lambda: dict(_DEFAULT_VERIFIER_MODELS))
    max_cost_usd: float = 0.20
    max_tokens_per_run: int = 28000
    llm_timeout_s: float = 30.0
    run_timeout_s: float = 90.0


@dataclass(slots=True)
class _RunBudget:
    tracker: BudgetTracker
    lock: asyncio.Lock
    prompt_tokens: int = 0
    completion_tokens: int = 0
    cost_usd: float = 0.0


class ResearchOrchestrator:
    def __init__(
        self,
        llm: LLMProvider,
        embeddings: EmbeddingProvider,
        search: HybridSearchStore,
        documents: DocumentRepository,
        runs: DjangoResearchRepository,
        settings: OrchestratorSettings,
    ) -> None:
        self._llm = llm
        self._embeddings = embeddings
        self._search = search
        self._documents = documents
        self._runs = runs
        self._settings = settings

    async def run(
        self,
        question: str,
        *,
        max_rounds: int = 2,
        include_deprecated: bool = False,
        max_cost_usd: float | None = None,
    ) -> ResearchRun:
        run = await self._runs.create_run(question, status=ResearchStatus.FAILED)
        started = time.perf_counter()
        cost_limit = self._settings.max_cost_usd
        if max_cost_usd is not None:
            cost_limit = min(cost_limit, max_cost_usd)
        budget = _RunBudget(
            tracker=BudgetTracker(self._settings.max_tokens_per_run, cost_limit),
            lock=asyncio.Lock(),
        )

        fields: dict[str, Any]
        try:
            async with asyncio.timeout(self._settings.run_timeout_s):
                fields = await self._execute(
                    run,
                    question,
                    max_rounds=max_rounds,
                    include_deprecated=include_deprecated,
                    budget=budget,
                )
        except BudgetExceededError:
            fields = {"status": ResearchStatus.BUDGET_EXCEEDED}
        except TimeoutError:
            fields = {"status": ResearchStatus.FAILED}
        except Exception:
            fields = {"status": ResearchStatus.FAILED}

        await self._runs.update_run(
            run.id,
            **fields,
            total_prompt_tokens=budget.prompt_tokens,
            total_completion_tokens=budget.completion_tokens,
            estimated_cost_usd=Decimal(str(budget.cost_usd)),
            total_latency_ms=max(1, int((time.perf_counter() - started) * 1000)),
        )
        return await ResearchRun._default_manager.aget(pk=run.id)

    async def _execute(
        self,
        run: ResearchRun,
        question: str,
        *,
        max_rounds: int,
        include_deprecated: bool,
        budget: _RunBudget,
    ) -> dict[str, Any]:
        rounds = max(1, min(max_rounds, self._settings.max_rounds_ceiling))
        plan = (
            await self._call_llm(
                budget,
                _PLANNER_MODEL,
                build_planner_messages(question),
                QueryPlan,
            )
        ).value

        semaphore = asyncio.Semaphore(max(1, self._settings.max_concurrency))
        per_subquery = await asyncio.gather(
            *[
                self._retrieve_subquery(
                    run.id,
                    subquery,
                    rounds=rounds,
                    include_deprecated=include_deprecated,
                    semaphore=semaphore,
                    budget=budget,
                )
                for subquery in plan.subqueries
            ]
        )
        pool = consolidate_evidence_pool(per_subquery, max_chars=self._settings.max_context_chars)
        evidence_ids = [str(chunk.chunk_id) for chunk in pool]
        if not pool:
            return {
                "status": ResearchStatus.INSUFFICIENT_EVIDENCE,
                "evidence_chunk_ids": evidence_ids,
            }

        evidence = _format_evidence(pool)
        draft = (
            await self._call_llm(
                budget,
                _SYNTHESIZER_MODEL,
                build_synthesizer_messages(question, evidence),
                DraftSynthesis,
            )
        ).value
        if not draft.claims:
            return {
                "status": ResearchStatus.INSUFFICIENT_EVIDENCE,
                "unanswered_aspects": draft.unanswered_aspects,
                "evidence_chunk_ids": evidence_ids,
            }

        audited = verify_literal_citations(draft.claims, {chunk.chunk_id: chunk for chunk in pool})
        pending = [claim for claim in audited if claim.status is ClaimStatus.PENDING_VOTING]
        if not pending:
            await self._runs.add_claim_audits(run.id, audited)
            return {
                "status": ResearchStatus.INSUFFICIENT_EVIDENCE,
                "rejected_claims": [claim.model_dump(mode="json") for claim in audited],
                "unanswered_aspects": draft.unanswered_aspects,
                "evidence_chunk_ids": evidence_ids,
            }

        ballots_by_role = await self._collect_ballots(pending, evidence, budget)
        resolved = resolve_voting_consensus(pending, ballots_by_role)
        resolved_by_id = {claim.claim_id: claim for claim in resolved}
        final_claims = [resolved_by_id.get(claim.claim_id, claim) for claim in audited]
        verified = [claim for claim in final_claims if claim.status is ClaimStatus.VERIFIED]
        rejected = [claim for claim in final_claims if claim.status is not ClaimStatus.VERIFIED]
        status = resolve_research_status(verified, rejected, draft.unanswered_aspects)
        await self._runs.add_claim_audits(run.id, final_claims)
        return {
            "status": status,
            "verified_claims": [claim.model_dump(mode="json") for claim in verified],
            "rejected_claims": [claim.model_dump(mode="json") for claim in rejected],
            "unanswered_aspects": draft.unanswered_aspects,
            "evidence_chunk_ids": evidence_ids,
        }

    async def _retrieve_subquery(
        self,
        run_id: UUID,
        subquery: SubQuery,
        *,
        rounds: int,
        include_deprecated: bool,
        semaphore: asyncio.Semaphore,
        budget: _RunBudget,
    ) -> list[RetrievedChunk]:
        current = subquery.model_copy(
            update={"filters": _adjust_status(subquery, include_deprecated)}
        )
        relevant_chunks: list[RetrievedChunk] = []
        async with semaphore:
            for round_number in range(1, rounds + 1):
                started = time.perf_counter()
                embedding = (await self._embeddings.embed([current.semantic_query]))[0]
                chunks = await self._search.search(current, embedding)
                detected = extract_cross_references(
                    "\n".join(chunk.content for chunk in chunks),
                    set(current.filters.doc_ids),
                )
                grade = (
                    await self._call_llm(
                        budget,
                        _GRADER_MODEL,
                        build_grader_messages(current, chunks),
                        RetrievalGrade,
                    )
                ).value
                chunk_ids = {chunk.chunk_id for chunk in chunks}
                relevant = [
                    chunk for chunk in chunks if chunk.chunk_id in set(grade.relevant_chunk_ids)
                ]
                missing_ids = [
                    chunk_id for chunk_id in grade.relevant_chunk_ids if chunk_id not in chunk_ids
                ]
                relevant.extend(await self._load_relevant(missing_ids, current.filters))
                relevant_chunks.extend(relevant)
                await self._runs.add_subquery_trace(
                    run_id,
                    subquery_id=current.subquery_id,
                    round_number=round_number,
                    semantic_query=current.semantic_query,
                    lexical_keywords=current.lexical_keywords,
                    filters=current.filters.model_dump(mode="json"),
                    retrieved_chunk_ids=[str(chunk.chunk_id) for chunk in chunks],
                    relevant_chunk_ids=[str(chunk.chunk_id) for chunk in relevant],
                    detected_cross_refs=detected,
                    coverage=grade.coverage,
                    latency_ms=max(1, int((time.perf_counter() - started) * 1000)),
                )
                if grade.coverage is CoverageLevel.SUFFICIENT or round_number == rounds:
                    break
                current = current.model_copy(
                    update={
                        "semantic_query": grade.refined_semantic_query or current.semantic_query,
                        "lexical_keywords": grade.refined_lexical_keywords
                        or current.lexical_keywords,
                        "filters": current.filters.model_copy(
                            update={"doc_ids": grade.follow_doc_ids or detected}
                        ),
                    }
                )
        return relevant_chunks

    async def _load_relevant(
        self, chunk_ids: list[UUID], filters: SearchFilters
    ) -> list[RetrievedChunk]:
        """Resolve graded chunk ids the hybrid search did not return, honoring filters."""
        if not chunk_ids:
            return []
        query: dict[str, Any] = {"id__in": chunk_ids}
        if filters.doc_status is not None:
            query["document__status"] = filters.doc_status.value
        if filters.category is not None:
            query["document__category"] = filters.category
        if filters.doc_ids:
            query["document__doc_id__in"] = filters.doc_ids
        rows = [
            row
            async for row in DocumentChunk._default_manager.select_related("document").filter(
                **query
            )
        ]
        return [
            RetrievedChunk(
                chunk_id=row.id,
                doc_id=row.document.doc_id,
                title=row.document.title,
                version=row.document.version,
                status=DocumentStatus(row.document.status),
                section_path=row.section_path,
                content=row.content,
                rrf_score=0.0,
            )
            for row in rows
        ]

    async def _collect_ballots(
        self,
        claims: list[AuditedClaim],
        evidence: str,
        budget: _RunBudget,
    ) -> dict[str, VerifierBallot]:
        requests = [
            (role, model, claim)
            for claim in claims
            for role, model in self._settings.verifier_models.items()
        ]
        results = await asyncio.gather(
            *[
                self._call_llm(
                    budget,
                    model,
                    build_verifier_messages(role, claim.claim_id, claim.statement, evidence),
                    VerifierBallot,
                )
                for role, model, claim in requests
            ]
        )
        grouped: dict[str, list[VerifierBallot]] = {}
        for (role, _, _), result in zip(requests, results, strict=True):
            grouped.setdefault(role, []).append(result.value)
        return {
            role: VerifierBallot(votes=[vote for ballot in ballots for vote in ballot.votes])
            for role, ballots in grouped.items()
        }

    async def _call_llm[T](
        self,
        budget: _RunBudget,
        model: str,
        messages: Sequence[LLMMessage],
        schema: type[T],
    ) -> LLMResult[T]:
        async with budget.lock:
            budget.tracker.reserve(_ESTIMATED_TOKENS, _ESTIMATED_COST_USD)
        try:
            async with asyncio.timeout(self._settings.llm_timeout_s):
                result = await self._llm.complete_structured(model, messages, schema)
        except BaseException:
            async with budget.lock:
                budget.tracker.settle(
                    _ESTIMATED_TOKENS,
                    _ESTIMATED_COST_USD,
                    actual_tokens=0,
                    actual_cost=0.0,
                )
            raise
        async with budget.lock:
            budget.tracker.settle(
                _ESTIMATED_TOKENS,
                _ESTIMATED_COST_USD,
                actual_tokens=result.prompt_tokens + result.completion_tokens,
                actual_cost=result.cost_usd,
            )
            budget.prompt_tokens += result.prompt_tokens
            budget.completion_tokens += result.completion_tokens
            budget.cost_usd += result.cost_usd
        return result


def _adjust_status(subquery: SubQuery, include_deprecated: bool) -> SearchFilters:
    filters = subquery.filters
    if include_deprecated:
        return filters.model_copy(update={"doc_status": None})
    if filters.doc_status is None:
        return filters
    return filters.model_copy(update={"doc_status": DocumentStatus.ACTIVE})


def _format_evidence(pool: list[RetrievedChunk]) -> str:
    return "\n\n---\n\n".join(
        (
            f"chunk_id: {chunk.chunk_id}\n"
            f"doc_id: {chunk.doc_id}\n"
            f"version: {chunk.version}\n"
            f"section_path: {chunk.section_path}\n"
            f"content:\n{chunk.content}"
        )
        for chunk in pool
    )
