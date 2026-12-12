# ADR 002: Gate literal determinista antes del panel de votación

## Contexto

El mayor riesgo de un sistema de investigación con citas es presentar como
verificada una cita fabricada. Un verificador LLM puede pasar por alto una
cita inventada, y el panel de votación consume tokens por cada comprobación.
La comprobación de que una cita aparece literalmente en el fragmento fuente no
necesita un modelo: es una comparación de cadenas.

## Decisión

Antes de enviar cualquier claim al panel de verificadores, ejecutar un quote
gate determinista que comprueba que el texto citado aparece textualmente en el
contenido del chunk referenciado. Si la cita no aparece, el claim se marca como
rechazado con la cita en `fabricated_citations` y no llega a votación. El gate
no consume tokens y falla cerrado.

## Alternativas consideradas

- **Confiar solo en el LLM:** flexible ante paráfrasis, pero puede validar una
  cita inventada y gasta tokens en comprobaciones que una comparación resuelve.
- **Fuzzy matching (ratio de similitud):** tolera erratas y reformateos, pero
  introduce un umbral arbitrario y puede aceptar citas alteradas. Se descartó
  porque el contrato del producto exige literalidad verificable.

## Consecuencias

- Las citas fabricadas se rechazan siempre, sin coste de tokens ni latencia de
  red, y el rechazo queda auditado.
- Una cita válida pero parafraseada se rechaza; el sintetizador debe copiar el
  texto exacto del fragmento.
- Cambios de formato en la ingesta (espacios, normalización Unicode) pueden
  romper coincidencias legítimas; el gate debe comparar contra el contenido
  almacenado tal como se sirve al sintetizador.
- El panel de votación solo recibe claims con citas literales, así que su
  trabajo se centra en el respaldo semántico y no en detectar invenciones.
