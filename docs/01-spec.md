# Especificación Funcional y Técnica: `citeguard`

## 1. Propósito del sistema
`citeguard` es un motor de investigación documental y generación de respuestas verificables sobre corpus técnicos, normativos o contractuales. Descompone preguntas compuestas en subconsultas concurrentes, recupera evidencia mediante búsqueda híbrida en PostgreSQL (`pgvector` + `tsvector` + filtros estructurados), ejecuta rondas acotadas de refinamiento y seguimiento de referencias cruzadas, y valida cada afirmación generada mediante una compuerta determinista de cita literal seguida de un panel paralelo de verificación (*Voting*).

El sistema garantiza dos invariantes obligatorias:
1. **Trazabilidad literal verificable:** Ninguna afirmación se entrega al usuario sin estar vinculada a un `chunk_id` real de la ejecución y a una cita textual contenida literalmente en dicho fragmento.
2. **Abstención explícita frente a alucinación:** Si el corpus no contiene evidencia suficiente o el panel detecta extrapolación o contradicción, la afirmación se descarta o la ejecución finaliza con estado `INSUFFICIENT_EVIDENCE`.

---

## 2. Alcance y no-objetivos

### Dentro de alcance (v1.0)
- Ingesta idempotente de documentos Markdown con *frontmatter* YAML (`doc_id`, `title`, `version`, `status`, `effective_date`, `category`, `tags`).
- Segmentación estructural (*structure-aware chunking*) preservando la jerarquía de encabezados (`section_path`) sin partir tablas ni bloques de código.
- Búsqueda híbrida en PostgreSQL 17 combinando similitud vectorial (`pgvector` HNSW), búsqueda léxica (`tsvector` + GIN) y filtros SQL, fusionados con *Reciprocal Rank Fusion* (RRF).
- **Patrón Paralelización — Sectioning:** Descomposición de consultas complejas en `1..4` subconsultas atómicas ejecutadas concurrentemente con `asyncio.Semaphore`.
- **Patrón Agentic RAG:** Evaluación de cobertura por subconsulta, detección determinista de referencias cruzadas (`doc_id` citados dentro de fragmentos) y reformulación acotada (`max_retrieval_rounds`).
- **Patrón Paralelización — Voting:** Verificación en dos capas: compuerta determinista de cita literal (0 tokens) + panel concurrente de `N = 3` verificadores con perfiles de auditoría heterogéneos.
- API HTTP asíncrona en Django 5.2 + Django-Ninja y CLI con Typer.
- Persistencia completa en PostgreSQL de documentos, fragmentos, ejecuciones, subconsultas, rondas, votos individuales, tokens, coste y latencia.
- Suite determinista de tests (sin llamadas a APIs externas) y suite reproducible de evaluaciones (`evals/`) sobre un corpus técnico propio de 18+ documentos con versiones vigentes/obsoletas y referencias cruzadas.

### Fuera de alcance (YAGNI)
- OCR de PDFs escaneados, extracción de imágenes o transcripción multimedia.
- Conectores externos (Notion, Confluence, SharePoint, Drive).
- Memoria conversacional multi-turno abierta (cada consulta es una investigación autocontenida).
- Frameworks RAG/agénticos de terceros (LangChain, LlamaIndex, LangGraph, Haystack). Toda la orquestación se implementa en Python tipado.

---

## 3. Patrones agénticos implementados

### Patrón A: Paralelización — Sectioning
Evita degradar la recuperación al colapsar preguntas compuestas en un único vector promedio.

1. **Planificación de subconsultas (LLM rápido con salida estructurada):**
   - Analiza la pregunta y emite `1..4` `SubQuery` independientes. Si la pregunta es simple, emite exactamente `1`.
   - Para cada `SubQuery` genera:
     - `semantic_query`: enunciado optimizado para búsqueda densa.
     - `lexical_keywords`: términos exactos, códigos, cifras o identificadores para `tsvector`.
     - `filters`: filtros estructurados (`doc_status="active"` por defecto, salvo petición explícita de historial o versiones derogadas; `category`; `doc_ids`).
2. **Concurrencia acotada:**
   - Las subconsultas corren en paralelo mediante `asyncio.gather` controladas por un `asyncio.Semaphore(max_concurrency)` (default `4`).

---

### Patrón B: Agentic RAG (Recuperación híbrida con refinamiento acotado)
Cada subconsulta ejecuta un bucle de hasta `max_retrieval_rounds` rondas (default `2`, máximo absoluto `3`):

1. **Recuperación híbrida en PostgreSQL:**
   - Ejecuta dos búsquedas sobre `chunks` con los mismos filtros SQL (`document.status`, `document.category`, `document.doc_id`):
     - **Densa:** distancia coseno (`embedding <=> query_embedding`), índice HNSW, top `K_dense = 15`.
     - **Léxica:** `ts_rank_cd(search_vector, websearch_to_tsquery('simple', keywords))`, índice GIN, top `K_lexical = 15`.
   - Fusiona ambos rankings en el *Functional Core* con **Reciprocal Rank Fusion (RRF)**:
     $$\text{score}(d) = \sum_{r \in \{\text{dense}, \text{lexical}\}} \frac{1}{60 + \text{rank}_r(d)}$$
   - Retiene los top `K_final = 6` fragmentos por ronda.

2. **Expansión determinista de referencias cruzadas (código puro, sin LLM):**
   - Extrae mediante regex explícito identificadores de documentos citados en el texto recuperado (`\b(?:RFC|POL|SLA|ADR)-\d{3}\b`).
   - Cualquier `doc_id` detectado que aún no esté en el conjunto recuperado se pasa como candidato explícito al evaluador de cobertura.

3. **Grader de relevancia y cobertura (LLM ligero por subconsulta):**
   - Devuelve `RetrievalGrade`:
     - `relevant_chunk_ids`: IDs realmente útiles (descarta falsos positivos de similitud superficial).
     - `coverage`: `SUFFICIENT` | `PARTIAL` | `INSUFFICIENT`.
     - `missing_information`: brecha concreta si no es suficiente.
     - `refined_semantic_query` y `refined_lexical_keywords`: nueva consulta si `coverage != SUFFICIENT`.
     - `follow_doc_ids`: referencias cruzadas que deben recuperarse explícitamente en la ronda siguiente.

4. **Consolidación de `EvidencePool` y cortocircuito temprano:**
   - Al terminar todas las subconsultas, se deduplican los fragmentos relevantes por `chunk_id`, ordenados por puntuación RRF acumulada, respetando `max_context_chars = 24000`.
   - Si `EvidencePool` queda vacío, el sistema termina inmediatamente con estado `INSUFFICIENT_EVIDENCE` sin invocar síntesis ni verificación.

---

### Patrón C: Síntesis atribuida y Paralelización — Voting
Impide citas fabricadas, confusión de versiones y extrapolaciones fuera del texto.

1. **Síntesis atómica atribuida (LLM principal):**
   - Recibe la pregunta y el `EvidencePool` con `chunk_id`, `doc_id`, `version`, `status`, `section_path` y texto literal.
   - Emite `DraftSynthesis` con:
     - `claims`: lista de `AttributedClaim` (`claim_id`, `statement`, `citations: list[CitationRef]` donde cada cita exige `chunk_id` + `verbatim_quote`).
     - `unanswered_aspects`: lista de aspectos de la pregunta sin respaldo en la evidencia.

2. **Compuerta 1 — Verificación determinista de cita literal (código puro, 0 tokens):**
   - Para cada `CitationRef` comprueba:
     - `chunk_id` existe en el `EvidencePool` de esta ejecución.
     - `verbatim_quote` tiene longitud `>= 15` caracteres y aparece como subcadena exacta del texto del fragmento tras normalizar exclusivamente secuencias de espacios en blanco (`" ".join(text.split())`).
   - Toda cita inválida se marca `FABRICATED_CITATION` y se descarta. Toda afirmación que quede sin citas válidas pasa directamente a `REJECTED_UNGROUNDED` sin gastar tokens en el panel de votación.

3. **Compuerta 2 — Panel de votación paralelo (`N = 3` verificadores concurrentes):**
   - Sobre las afirmaciones que superan la Compuerta 1, se lanzan `3` verificadores en paralelo con perfiles de auditoría diferenciados (y modelos configurables de forma independiente):
     - **`strict_entailment`:** Valida implicación lógica directa entre evidencia citada y `statement`.
     - **`numeric_scope_auditor`:** Audita cifras, plazos, unidades, excepciones, condiciones, versiones vigentes y cuantificadores absolutos.
     - **`adversarial_skeptic`:** Detecta omisión de salvedades relevantes o contradicciones con otros fragmentos presentes en el `EvidencePool`.
   - Cada verificador devuelve para cada `claim_id` un veredicto (`SUPPORTED`, `UNSUPPORTED`, `CONTRADICTED`) y justificación breve.

4. **Regla determinista de consenso (`voting_rules.py`):**
   - Una afirmación se marca `VERIFIED` si y solo si obtiene:
     - `>= ceil(N / 2)` votos `SUPPORTED` (mínimo `2` de `3`), **Y**
     - **`0` votos `CONTRADICTED`**.
   - Toda afirmación rechazada se excluye de la respuesta final pero queda registrada en auditoría.
   - **Estado final:**
     - `ANSWERED`: `>= 1` afirmación verificada, `0` afirmaciones rechazadas y `unanswered_aspects` vacío.
     - `PARTIAL_ANSWER`: `>= 1` afirmación verificada, pero existen afirmaciones descartadas o `unanswered_aspects` no vacío (se reporta explícitamente qué quedó sin soporte).
     - `INSUFFICIENT_EVIDENCE`: `0` afirmaciones verificadas.

---

## 4. Requisitos no funcionales y guardrails de producción

| Dimensión | Requisito obligatorio |
| :--- | :--- |
| **Presupuesto por ejecución** | `max_tokens_per_run` (default `28000`) y `max_cost_usd` (default `0.20`), verificado antes de cada ronda de recuperación, síntesis y llamada de votación. |
| **Concurrencia acotada** | `asyncio.Semaphore(max_concurrency)` (default `4`) para peticiones LLM y consultas híbridas paralelas. |
| **Timeouts** | LLM HTTP `30s`, consulta SQL híbrida `3s`, timeout global por investigación `90s`. |
| **Idempotencia de ingesta** | Verificación por `sha256` del archivo completo: re-ingestar sin cambios no recalcula embeddings ni duplica filas; un cambio reemplaza fragmentos atómicamente en una transacción. |
| **Trazabilidad** | Logs estructurados JSON con `run_id`, `stage`, `subquery_index`, `round`, `verifier_role`, `model`, `prompt_tokens`, `completion_tokens`, `latency_ms` y `status`. |
| **Reproducibilidad en tests** | `pytest` corre al 100 % sin APIs externas usando PostgreSQL + `pgvector` en Docker, `FakeLLMProvider` y `FakeEmbeddingProvider` (proyección determinista por *feature hashing* de n-gramas normalizada a norma L2 = 1). |
| **Calidad de código** | `ruff check`, `ruff format --check` y `ty check` con cero errores. Cobertura mínima `>= 90%` en `core/` y `features/`. |

---

## 5. Criterios de aceptación (Definition of Done)
1. `docker compose up -d` levanta PostgreSQL 17 con `pgvector` y la API Django-Ninja; `uv run citeguard ingest corpus/` ingesta de forma idempotente el corpus de `>= 18` documentos Markdown.
2. `POST /api/v1/research` y `uv run citeguard ask "..."` ejecutan el flujo completo y persisten el historial en PostgreSQL.
3. `GET /api/v1/research/{run_id}` devuelve afirmaciones verificadas con citas literales (`doc_id`, `version`, `section_path`, `verbatim_quote`), aspectos sin respuesta, afirmaciones descartadas, subconsultas, rondas, votos individuales, tokens, coste y latencia.
4. Una pregunta compuesta dispara `>= 2` subconsultas concurrentes (verificable en trazas y test de concurrencia).
5. Una pregunta con referencia cruzada (ej. `POL-001` remite a `RFC-004`) recupera el documento enlazado en la ronda 2 y cita ambos.
6. Un documento `deprecated` no se mezcla con uno `active` salvo que la pregunta pida historial explícitamente.
7. Una cita fabricada o alterada por el LLM es rechazada en la Compuerta 1 con `0` tokens gastados en votación.
8. Una contradicción numérica es bloqueada por el panel de votación y excluida de la respuesta final.
9. `evals/runner.py` ejecuta `>= 20` casos etiquetados y genera informe JSON/Markdown con `Recall@K`, integridad de citas (objetivo **100 %**), precisión de abstención (objetivo **100 %**), tasa de cobertura y coste medio.