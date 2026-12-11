---
doc_id: GUIDE-001
title: Onboarding de equipos en la plataforma
version: "1.0"
status: active
effective_date: 2026-06-15
category: operations
tags: [onboarding, operations, access, environments]
---

# GUIDE-001 — Onboarding de equipos en la plataforma

## 1. Objetivo

Facilitar la incorporación segura de ingenieros, SRE y soporte a AegisCloud. El proceso cubre accesos, entornos, documentación obligatoria y los primeros 30 días. No sustituye a las políticas de seguridad ni a los procedimientos de guardia.

## 2. Lecturas obligatorias

| Documento | Motivo |
| --- | --- |
| RFC-001 | Uso y renovación de tokens de acceso |
| SLA-001 | Disponibilidad comprometida y créditos |
| SEC-002 | Prohibición de secretos en repositorio y revocación |
| POL-002 | Roles, MFA y mínimo privilegio |
| SEC-001 | Severidades, escalado y postmortem |
| SLA-002 | Borrado de datos y excepciones legales |

Cada nuevo miembro confirma la lectura en su primer día. El incumplimiento de SEC-002 es una falta de seguridad, no un error de configuración.

## 3. Entornos

| Entorno | Uso | Datos | Acceso |
| --- | --- | --- | --- |
| Local | Desarrollo y pruebas | Sintéticos; nunca datos de producción | Docker Compose con PostgreSQL 17 y pgvector |
| Staging | Validación previa a producción | Sintéticos o anonimizados | Mismos controles que producción |
| Producción | Servicio a clientes | Reales, cifrados según RFC-004 | Solo guardia y roles aprobados |

Regiones: `us-east`, `eu-west` y `ap-south`. Los límites de tasa por plan y región se rigen por RFC-002.

## 4. Checklist de alta

- [ ] Identidad corporativa verificada y cuenta nominal creada.
- [ ] MFA configurado; obligatorio para el rol `admin`.
- [ ] Rol inicial `viewer` asignado conforme a POL-002.
- [ ] Aprobación escrita del responsable para cualquier rol superior.
- [ ] Acceso al repositorio y al gestor de secretos aprobado.
- [ ] Lecturas obligatorias completadas y registradas.
- [ ] Entorno local levantado con el comando documentado.
- [ ] Guardia y runbooks revisados con el buddy asignado.
- [ ] Primer ticket de baja complejidad asignado.
- [ ] Canal de incidentes y página de estado conocidos.

Ningún secreto se comparte durante el alta. Las credenciales se solicitan al gestor, nunca por chat ni por correo.

## 5. Responsables

| Rol | Responsabilidad |
| --- | --- |
| Manager | Iniciar el alta y aprobar el rol solicitado |
| Plataforma | Crear cuentas, entornos y accesos técnicos |
| Seguridad | Validar MFA, secretos y permisos elevados |
| SRE de guardia | Explicar escalado, runbooks y respuesta |
| Compliance | Confirmar lecturas y requisitos regulatorios |
| Buddy | Acompañar los primeros 30 días |

## 6. Primeros 30 días

| Periodo | Objetivo |
| --- | --- |
| Días 1-3 | Alta, lecturas, entorno local y recorrido de arquitectura |
| Semana 1 | Primer ticket, revisión de logs y uso correcto de tokens |
| Semana 2 | Participar en una revisión de código y en un simulacro de incidente |
| Semana 3 | Asumir tareas de guardia supervisadas y revisar runbooks |
| Semana 4 | Retrospectiva de onboarding y objetivos del siguiente trimestre |

El buddy registra el progreso y escala cualquier bloqueo al manager. Al finalizar, el nuevo miembro conoce los límites de su rol y sabe a quién escalar un incidente.

## 7. Operación diaria

- Usar siempre tokens de RFC-001 y renovarlos antes de su expiración.
- No copiar datos de producción al entorno local.
- Reportar cualquier secreto expuesto de inmediato conforme a SEC-002.
- Clasificar y escalar incidentes según SEC-001.
- Respetar los límites de tasa de RFC-002 y no reintentar en bucle.
- Mantener la documentación y los runbooks actualizados.

## 8. Referencias

| Documento | Relación |
| --- | --- |
| RFC-001 | Tokens de autenticación |
| RFC-002 | Límites de tasa por plan y región |
| SLA-001 | Disponibilidad y créditos |
| SLA-002 | Borrado de datos tras la baja |
| SEC-001 | Respuesta a incidentes |
| SEC-002 | Gestión de secretos |
| POL-002 | Control de acceso y roles |
