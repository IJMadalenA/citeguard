# ADR 001: PostgreSQL como único motor para RAG híbrido

## Contexto

CiteGuard necesita recuperar fragmentos por significado y por términos exactos
(códigos de error, cabeceras, identificadores normativos), y además conservar
documentos, chunks, trazas y auditoría de cada ejecución. Mantener varios
almacenes obliga a sincronizar escrituras, transacciones y borrados entre
sistemas, y complica la reproducibilidad de las evaluaciones.

## Decisión

Usar una sola base PostgreSQL 17 con:

- `pgvector` y un índice HNSW sobre los embeddings para recuperación densa.
- `tsvector` con índice GIN para recuperación léxica.
- Reciprocal Rank Fusion (RRF) para combinar ambas listas de resultados.
- Expansión de referencias cruzadas entre documentos como paso adicional del
  pipeline de recuperación.

Los documentos, chunks y metadatos viven en las mismas tablas que sus vectores
y su índice full-text, de modo que una ingesta es una única transacción.

## Alternativas consideradas

- **Motor vectorial externo (Qdrant, Weaviate, Pinecone):** mejor rendimiento
  vectorial a gran escala, pero añade un servicio, otra credencial, otro
  backup y un problema de consistencia con PostgreSQL.
- **Elasticsearch/OpenSearch:** excelente búsqueda léxica, pero duplica el
  almacenamiento y requiere sincronizar documentos, vectores y metadatos.
- **Solo recuperación densa:** falla en códigos y nombres exactos que los
  embeddings difuminan.
- **Solo recuperación léxica:** falla en paráfrasis y preguntas compuestas.

## Consecuencias

- Una sola fuente de verdad, un solo `docker compose` y transacciones únicas.
- RRF no necesita calibrar puntuaciones entre motores; solo órdenes de rank.
- El rendimiento depende del tuning de PostgreSQL (`maintenance_work_mem`,
  `hnsw.ef_search`); a mayor escala habrá que revisar el índice HNSW.
- El índice GIN usa la configuración de texto elegida; cambios de idioma o de
  stemming requieren reconstruirlo.
- Si el volumen supera lo que un solo PostgreSQL sirve con latencia aceptable,
  habrá que reevaluar un motor vectorial dedicado con este ADR como referencia.
