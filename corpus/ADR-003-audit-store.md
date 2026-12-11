---
doc_id: ADR-003
title: Almacén de auditoría append-only
version: "1.0"
status: active
effective_date: 2026-02-20
category: architecture
tags: [adr, audit, postgresql, worm]
---

# ADR-003 — Almacén de auditoría append-only

## 1. Estado

Aceptada y vigente desde el 2026-02-20. No sustituye a ningún ADR anterior.

## 2. Contexto

RFC-005 exige registrar eventos de seguridad y compliance, conservarlos **180 días** en todas las regiones y garantizar que no se puedan editar ni borrar individualmente. El acceso de lectura está limitado al rol `admin`. Si el almacén no está disponible, las operaciones críticas deben rechazarse.

Requisitos:

- Inmutabilidad durante el plazo de retención.
- Consulta por rango temporal, inquilino, acción y severidad.
- Detección de alteraciones mediante encadenamiento de hashes.
- Cifrado en reposo y copias de seguridad conformes a RFC-004.

## 3. Decisión

Se utiliza un **almacén append-only en PostgreSQL**, en un esquema dedicado, con las siguientes garantías:

| Control | Implementación |
| --- | --- |
| Escritura | Solo `INSERT`; sin `UPDATE` ni `DELETE` para el rol de aplicación |
| Inmutabilidad | Permisos restringidos y disparadores que rechazan modificaciones |
| Integridad | SHA-256 del lote anterior incluido en cada lote |
| Retención | 180 días; particiones mensuales eliminadas solo al vencer el plazo |
| Lectura | Rol `admin` conforme a POL-002 |
| Disponibilidad | Si falla, las operaciones críticas responden 503 con `ERR_AUDIT_5002` |
| Cifrado | AES-256-GCM en reposo y copias conforme a RFC-004 |

La eliminación de una partición completa al cumplir los 180 días es la única operación de borrado permitida. No existe borrado selectivo de eventos. Los backups de auditoría expiran también a los 180 días.

## 4. Eventos registrados

| Dominio | Eventos de ejemplo | Severidad típica |
| --- | --- | --- |
| Autenticación | `auth.login.success`, `auth.login.failed`, `token.refresh`, `token.reuse` | `info` o `warning` |
| Autorización | `access.denied`, cambios de rol o permisos | `critical` |
| Límites | `rate_limit.exceeded` | `warning` |
| Webhooks | `webhook.signature.invalid`, entrega fallida | `warning` |
| Claves | rotación, compromiso, destrucción | `info` o `critical` |
| Cifrado | fallo de descifrado o etiqueta GCM inválida | `critical` |
| Retención | purga completada, excepción legal | `info` |
| Configuración | cambios en la configuración de seguridad | `warning` |

Cada evento incluye `actor`, `action`, `resource`, `timestamp`, `request_id` y, cuando aplica, `tenant_id`, `outcome`, `severity`, `source_ip` y `metadata`. `metadata` no contiene secretos, tokens ni datos personales innecesarios.

## 5. Alternativas descartadas

| Alternativa | Motivo del descarte |
| --- | --- |
| S3 con Object Lock (WORM) | Añade un segundo almacén y complica las consultas transaccionales |
| SIEM externo | Coste y dependencia operativa; el envío puede fallar y romper la garantía |
| Archivos append-only en disco | Sin consultas SQL, sin transacciones y con recuperación frágil |
| Tabla PostgreSQL editable | Incumple la inmutabilidad exigida por RFC-005 |
| Base de datos documental | Duplica la infraestructura sin aportar garantías adicionales |

## 6. Consecuencias

**Positivas:**

- Una sola base de datos para aplicación, índices y auditoría.
- Inmutabilidad verificable y encadenamiento de hashes.
- Consultas SQL para investigaciones y evidencias de incidentes.
- Cifrado y retención alineados con RFC-004 y POL-001.

**Negativas:**

- El volumen de auditoría compite por recursos con las consultas de negocio.
- Las particiones mensuales requieren mantenimiento programado.
- El borrado por partición debe auditarse para demostrar que no se adelantó.
- Un fallo del almacén bloquea operaciones críticas por diseño.

**Mitigaciones:**

- Particiones mensuales e índices por `timestamp`, `tenant_id` y `action`.
- Réplica de lectura para investigaciones.
- Monitorización de crecimiento y de errores `ERR_AUDIT_5002`.
- Revisión trimestral de la cadena de hashes y de las políticas de acceso.

## 7. Referencias

| Documento | Relación |
| --- | --- |
| RFC-004 | Cifrado en reposo de la auditoría y sus copias |
| RFC-005 | Formato, eventos, retención e integridad |
| POL-002 | Roles y acceso de lectura a la auditoría |
| SEC-001 | Uso de la auditoría como evidencia de incidentes |
