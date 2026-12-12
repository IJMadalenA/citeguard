# ADR 003: Perfiles heterogéneos de verificador y consenso 2/3

## Contexto

Un único verificador LLM tiende a repetir el mismo punto ciego: puede aceptar
una afirmación que suena plausible o pasar por alto una cifra que no coincide
con la fuente. La votación con tres llamadas idénticas tampoco aporta diversidad
real, porque comparte prompt, sesgo y criterio.

## Decisión

Usar un panel de tres perfiles con instrucciones distintas:

1. **Entailment:** ¿el fragmento implica lógicamente la afirmación?
2. **Cifras y datos:** ¿números, fechas, versiones y unidades coinciden?
3. **Escepticismo:** busca activamente contraejemplos y motivos de rechazo.

Un claim se acepta solo si al menos dos de los tres votos son favorables y
ninguno de los votos favorable contradice una cita o un dato del fragmento. El
consenso y los votos quedan persistidos en la auditoría del claim.

## Alternativas consideradas

- **Un solo verificador:** más barato y rápido, pero sin diversidad de criterio
  y con un único punto de fallo.
- **Mayoría simple con tres prompts idénticos:** reduce algo el ruido, pero no
  cubre errores distintos; la heterogeneidad es la que aporta valor.
- **Consenso unánime:** maximiza precisión pero dispara falsos rechazos cuando
  un perfil discrepa por matiz.

## Consecuencias

- Cada claim verificado cuesta tres llamadas; el presupuesto por ejecución debe
  contemplarlo.
- Los perfiles cubren clases de error diferentes y el desacuerdo queda visible
  en la auditoría para análisis.
- Un empate 1-1-1 o dos votos favorables con contradicción detectada se trata
  como rechazo, nunca como aceptación.
- El proveedor `fake` de las evaluaciones simula estos tres perfiles con guiones
  deterministas, de modo que los tests no dependen de un LLM real.
