---
doc_id: SEC-001
title: Respuesta a incidentes de seguridad
version: "1.0"
status: active
effective_date: 2026-06-05
category: security
tags: [incident-response, security, severity, postmortem]
---

# SEC-001 — Respuesta a incidentes de seguridad

## 1. Alcance

Define cómo AegisCloud clasifica, escala, comunica y cierra los incidentes de seguridad. Aplica a todo el personal, a los proveedores con acceso a la plataforma y a los incidentes de disponibilidad con impacto de seguridad. La disponibilidad se rige por SLA-001.

## 2. Severidades

| Severidad | Definición | Tiempo de respuesta | Ejemplos |
| --- | --- | --- | --- |
| SEV-1 | Compromiso grave de datos, claves o servicio | 15 minutos | Fuga de datos, clave comprometida, caída total |
| SEV-2 | Impacto alto y alcance limitado | 1 hora | Acceso no autorizado, caída regional, bypass de autenticación |
| SEV-3 | Impacto medio o riesgo contenido | 4 horas | Acceso sospechoso, política incumplida sin exposición |
| SEV-4 | Impacto bajo o consulta de seguridad | 24 horas | Hallazgo de escaneo, configuración menor |

El tiempo de respuesta es el plazo máximo para acusar recibo, asignar responsable y movilizar al equipo. No es el plazo de resolución.

## 3. Escalado por rol

| Rol | Responsabilidad en el incidente |
| --- | --- |
| Ingeniero de guardia | Detectar, acusar recibo y abrir el incidente |
| Incident Commander | Coordinar la respuesta, priorizar acciones y declarar el cierre |
| Security Lead | Investigar el alcance, contener la amenaza y preservar evidencia |
| Compliance y Legal | Evaluar obligaciones regulatorias y órdenes de retención |
| Director de Ingeniería | Aprobar cambios de emergencia y recursos adicionales |
| Comunicaciones | Gestionar el mensaje público y la página de estado |

Un SEV-1 se escala de inmediato al Security Lead, al Director de Ingeniería y a Comunicaciones. Un SEV-2 se escala al Security Lead y al Incident Commander. Los SEV-3 y SEV-4 siguen el turno ordinario de guardia.

## 4. Comunicación

- Canal interno único por incidente, con línea de tiempo y decisiones.
- Página de estado para impactos en la disponibilidad, conforme a SLA-001.
- Actualizaciones: cada 30 minutos en SEV-1, cada hora en SEV-2 y a diario en SEV-3.
- Un solo portavoz autorizado; prohibido especular sobre causas o alcance.
- La comunicación a clientes afectados la aprueban Comunicaciones y Legal.
- No se incluyen secretos, datos personales ni detalles explotables.

## 5. Evidencia

- Los eventos de auditoría de RFC-005 son la fuente principal de evidencia.
- Se preservan logs, snapshots, hashes y cadenas de custodia antes de aplicar cambios.
- La evidencia no se altera ni se elimina; si hay litigio, se activa `legal hold` conforme a SLA-002.
- El acceso a la evidencia se limita a los roles de investigación.
- La retención de la evidencia sigue el plazo de 180 días de RFC-005, salvo orden legal.

## 6. Postmortem sin culpa

Todo incidente SEV-1 o SEV-2 genera un postmortem sin culpa en un plazo de **5 días hábiles** para SEV-1 y **10 días hábiles** para SEV-2. El documento incluye:

1. Resumen y duración del incidente.
2. Línea de tiempo con detección, contención, recuperación y cierre.
3. Causa raíz y factores contribuyentes.
4. Impacto en clientes, datos y cumplimiento.
5. Acciones correctivas con responsable y fecha.
6. Lecciones aprendidas y cambios en runbooks.

El postmortem no se usa para sancionar a personas. Su objetivo es corregir sistemas y procesos. Las acciones se revisan en la siguiente reunión de fiabilidad.

## 7. Cierre

Un incidente se cierra cuando la amenaza está contenida, el servicio es estable y la evidencia está asegurada. El Incident Commander confirma el cierre y Comunicaciones publica el estado final. Las acciones pendientes se siguen hasta su verificación.

## 8. Referencias

| Documento | Relación |
| --- | --- |
| RFC-005 | Evidencia de auditoría y retención |
| SEC-002 | Revocación de secretos comprometidos |
| SLA-001 | Impacto en disponibilidad y créditos |
| SLA-002 | Excepción legal y borrado de datos |
| POL-002 | Roles, mínimo privilegio y revisión de accesos |
