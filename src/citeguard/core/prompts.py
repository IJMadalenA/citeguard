"""Pure prompt builders for the pure core."""

import json

from citeguard.core.contracts import SubQuery

_NO_FABRICATION_RULES = (
    "No inventes datos. Si la evidencia no sostiene una afirmación, no la incluyas. "
    "Responde únicamente con JSON válido que cumpla el esquema indicado."
)

_VERIFIER_SYSTEMS: dict[str, str] = {
    "strict_entailment": (
        "Eres el verificador strict_entailment. Comprueba la implicación lógica "
        "(entailment) directa entre la evidencia citada y la afirmación. "
        "Veredictos permitidos: supported, unsupported, contradicted."
    ),
    "numeric_scope_auditor": (
        "Eres el verificador numeric_scope_auditor. Audita cifras, plazos, unidades, "
        "condiciones, versiones vigentes y el alcance de los cuantificadores. "
        "Veredictos permitidos: supported, unsupported, contradicted."
    ),
    "adversarial_skeptic": (
        "Eres el verificador adversarial_skeptic. Busca omisiones de salvedades y "
        "contradicciones con otros fragmentos mediante escepticismo adversarial. "
        "Veredictos permitidos: supported, unsupported, contradicted."
    ),
}


def _messages(system: str, user: str) -> list[dict[str, str]]:
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": user},
    ]


def build_planner_messages(question: str) -> list[dict[str, str]]:
    """Build the Planner request for a user question."""
    system = (
        "Eres el planificador de búsqueda. Divide la pregunta en un máximo de cuatro "
        "subconsultas. " + _NO_FABRICATION_RULES
    )
    return _messages(system, f"Pregunta:\n{question}")


def build_grader_messages(subquery: SubQuery, chunk_text: str) -> list[dict[str, str]]:
    """Build the Grader request for one subquery and one retrieved chunk."""
    payload = json.dumps(
        {"subquery": subquery.model_dump(mode="json"), "chunk": chunk_text},
        ensure_ascii=False,
    )
    system = (
        "Eres el evaluador de recuperación. Decide si el fragmento cubre la subconsulta "
        "y clasifica la cobertura como sufficient, partial o insufficient. " + _NO_FABRICATION_RULES
    )
    return _messages(system, payload)


def build_synthesizer_messages(question: str, evidence: str) -> list[dict[str, str]]:
    """Build the Synthesizer request with the citation contract."""
    system = (
        "Eres el sintetizador. Responde solo con afirmaciones respaldadas por la "
        "evidencia. Cada cita debe incluir chunk_id y verbatim_quote, copiada "
        "literalmente del fragmento citado. " + _NO_FABRICATION_RULES
    )
    return _messages(system, f"Pregunta:\n{question}\n\nEvidencia:\n{evidence}")


def build_verifier_messages(role: str, claim: str, evidence: str) -> list[dict[str, str]]:
    """Build a Verifier request for one of the three audit profiles."""
    try:
        profile = _VERIFIER_SYSTEMS[role]
    except KeyError:
        raise ValueError(f"unknown verifier role: {role}") from None
    system = f"{profile} {_NO_FABRICATION_RULES}"
    return _messages(system, f"Afirmación:\n{claim}\n\nEvidencia:\n{evidence}")
