---
doc_id: ADR-001
title: Búsqueda híbrida en PostgreSQL
version: "1.0"
status: active
effective_date: 2026-01-10
category: architecture
tags: [adr, search, pgvector, rrf]
---

# ADR-001 — Búsqueda híbrida en PostgreSQL

## 1. Estado

Aceptada y vigente desde el 2026-01-10. No sustituye a ningún ADR anterior.

## 2. Contexto

El corpus contiene documentos técnicos y normativos en español, con códigos exactos como `RFC-002` o `ERR_AUTH_4011`, tablas y prosa. Las consultas combinan lenguaje natural con identificadores literales. El sistema debe recuperar fragmentos citables, mantener la coherencia entre versiones y operar sobre la misma base de datos que el resto de la aplicación.

Restricciones relevantes:

- PostgreSQL 17 con la extensión `pgvector` ya forma parte de la plataforma.
- No se admite un motor de búsqueda externo que duplique el almacenamiento.
- La recuperación debe respetar los filtros `doc_status`, `category` y `doc_ids`.
- El coste por consulta y la latencia deben permanecer acotados; los límites de tasa se rigen por RFC-002.

## 3. Decisión

Se adopta una **búsqueda híbrida en un único PostgreSQL** con dos recuperadores y fusión RRF:

| Componente | Implementación |
| --- | --- |
| Recuperador denso | `pgvector` con índice HNSW y distancia coseno; top `K_dense = 15` |
| Recuperador léxico | `tsvector` con índice GIN y `ts_rank_cd`; top `K_lexical = 15` |
| Fusión | Reciprocal Rank Fusion con `k = 60`; retención de `K_final = 6` |
| Filtros | `doc_status`, `category` y `doc_ids` aplicados en SQL |

La puntuación de fusión es:

```text
score(d) = Σ 1 / (60 + rank_r(d))   para r en {denso, léxico}
```

Ambos recuperadores usan los mismos filtros SQL. El estado `active` es el valor predeterminado de `doc_status`; las versiones `deprecated` solo se recuperan si la consulta lo solicita. La configuración léxica usa `simple` para no depender de un diccionario de idioma y preservar códigos exactos.

## 4. Alternativas descartadas

| Alternativa | Motivo del descarte |
| --- | --- |
| Solo búsqueda densa | Pierde coincidencias exactas de códigos, cifras y nombres de tabla |
| Solo búsqueda léxica | No cubre paráfrasis ni similitud semántica entre documentos |
| Motor vectorial externo | Añade un servicio, duplica datos y rompe la consistencia transaccional |
| Elasticsearch | Duplica el almacenamiento, exige sincronización y aumenta la operación |
| Búsqueda en memoria | No escala con el corpus ni conserva filtros y versiones |

## 5. Consecuencias

**Positivas:**

- Un solo almacén transaccional: documentos, fragmentos, índices y metadatos.
- Los filtros de versión y categoría se aplican antes de fusionar rankings.
- El cifrado en reposo de RFC-004 y la auditoría de RFC-005 cubren también los índices.
- La recuperación es reproducible y se puede probar sin servicios externos.

**Negativas:**

- El mantenimiento de dos índices consume CPU y disco.
- HNSW exige ajustar `ef_search` para equilibrar recuento y latencia.
- La configuración léxica `simple` no aplica stemming; se compensa con keywords exactas.
- Los cambios de esquema requieren migraciones coordinadas de ambos índices.

**Mitigaciones:**

- Reindexación programada y monitorización del tamaño de los índices.
- Pruebas de recuperación con códigos, paráfrasis y versiones derogadas.
- Límites de tasa y presupuesto de consultas conforme a RFC-002.

## 6. Implementación

- Migración inicial: `CREATE EXTENSION IF NOT EXISTS vector`.
- Índice HNSW sobre la columna de embedding con distancia coseno.
- Índice GIN sobre la columna generada `search_vector`.
- Extracción de referencias cruzadas mediante el patrón `\b(?:RFC|POL|SLA|ADR)-\d{3}\b` para ampliar la recuperación en la siguiente ronda.
- Deduplicación por `chunk_id` y orden por puntuación RRF acumulada.

## 7. Referencias

| Documento | Relación |
| --- | --- |
| RFC-002 | Límites de tasa que acotan las consultas |
| RFC-004 | Cifrado de datos e índices en reposo |
| RFC-005 | Auditoría de accesos y eventos del sistema |
| POL-001 | Retención de documentos e índices |
