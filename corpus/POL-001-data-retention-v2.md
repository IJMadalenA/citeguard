---
doc_id: POL-001
title: Política de retención de datos (versión 2.0)
version: "2.0"
status: active
effective_date: 2026-05-01
category: compliance
tags: [retention, data, compliance, backups]
---

# POL-001 — Retención de datos (versión 2.0)

## 1. Alcance

Establece los plazos de conservación y el proceso de purga de los datos de clientes de AegisCloud, incluidas las copias de seguridad cifradas. Excluye los registros de auditoría, regidos por RFC-005.

Esta versión sustituye a POL-001 versión 1.0 (90 días).

## 2. Plazos por región

| Región | Datos de sistemas activos | Copias de seguridad cifradas | Nota |
| --- | --- | --- | --- |
| `us-east` | Máximo **30 días** desde la baja verificada | 365 días desde la creación de la copia | Plazo general para copias |
| `eu-west` | Máximo **30 días** desde la baja verificada | 365 días desde la creación de la copia | Plazo general para copias |
| `ap-south` | Máximo **30 días** desde la baja verificada | 180 días desde la creación de la copia | Requisito local para copias |

Los datos de los sistemas activos se eliminan en un plazo máximo de **30 días** desde la verificación de la baja, conforme a SLA-002, en todas las regiones. El plazo de las copias de seguridad cifradas se cuenta desde la creación de cada copia.

## 3. Baja de cuenta

- La baja se ejecuta según SLA-002: los datos de los sistemas activos se eliminan en un plazo máximo de **30 días** desde la solicitud verificada.
- Las copias de seguridad no se modifican durante ese proceso.
- Las copias están cifradas en reposo según RFC-004 y expiran al cumplir el plazo regional: **365 días** en `us-east` y `eu-west`, **180 días** en `ap-south`.
- La baja en producción no implica el borrado inmediato de las copias; estas desaparecen al vencer su retención.

## 4. Excepciones legales

- Un litigio o una orden de `legal hold` suspende la purga.
- Los datos se conservan hasta **90 días** después del cierre formal del procedimiento; después se purgan en el siguiente ciclo diario.
- La excepción requiere aprobación del equipo legal y del responsable de compliance, y queda registrada conforme a RFC-005.
- Los datos bajo excepción no se incluyen en las métricas ordinarias de purga.

## 5. Copias de seguridad cifradas

- Cifrado: AES-256-GCM con claves gestionadas según RFC-004 y rotadas según RFC-006.
- Cada copia referencia la versión de clave necesaria para descifrarla.
- La destrucción de la clave de cifrado de datos (DEK) de una copia constituye borrado criptográfico y es irreversible.
- El catálogo de copias conserva solo metadatos mínimos: identificador, región, fecha de creación y fecha de expiración.

## 6. Proceso de purga

1. Ejecución diaria a las **02:00 UTC**.
2. Selección de cuentas y copias cuyo plazo regional haya vencido.
3. Borrado de datos activos y destrucción de las DEK asociadas.
4. Borrado de copias expiradas y destrucción de sus DEK.
5. Verificación de ausencia de objetos accesibles.
6. Registro del evento `retention.purge.completed` con el número de cuentas y copias procesadas, conforme a RFC-005.

Si una ejecución falla, se reintenta en el siguiente ciclo diario. La purga nunca se acelera por presión comercial ni por solicitud del cliente antes del plazo legal.

## 7. Coherencia documental

| Referencia | Materia |
| --- | --- |
| RFC-004 | Cifrado en reposo de datos y copias |
| RFC-005 | Auditoría de eventos de purga y excepciones |
| RFC-006 | Rotación de claves de cifrado |
| SLA-002 | Plazo de 30 días para la baja de cuenta |
