---
doc_id: SLA-001
title: Acuerdo de nivel de servicio de disponibilidad
version: "1.0"
status: active
effective_date: 2026-04-01
category: reliability
tags: [sla, uptime, availability, credits]
---

# SLA-001 — Disponibilidad del servicio

## 1. Alcance

Define la disponibilidad mensual comprometida para la API pública de AegisCloud y los créditos aplicables cuando no se alcanza el objetivo. Aplica a los planes Developer, Pro y Enterprise en las regiones `us-east`, `eu-west` y `ap-south`. No cubre la consola web, los webhooks ni los servicios de terceros.

A efectos de límites de tasa, el plan Developer se identifica con el tier `free` de RFC-002, el plan Pro con `pro` y el plan Enterprise con `enterprise`.

## 2. Definiciones

- **Disponibilidad mensual:** porcentaje de tiempo del mes en que la API responde correctamente.
- **Indisponibilidad:** intervalo continuo de al menos **60 segundos** en el que dos o más sondas externas fallan con error 5xx o agotan el tiempo de espera.
- **Déficit:** diferencia en puntos porcentuales entre el objetivo del plan y la disponibilidad medida.
- **Importe mensual:** cuota recurrente del plan, sin impuestos ni cargos por consumo.
- **Ventana de medición:** mes calendario en UTC, desde las 00:00 del día 1 hasta las 23:59:59 del último día.

La disponibilidad se mide por región contratada y se evalúa de forma independiente. Una región no compensa el déficit de otra.

## 3. Objetivos por tier

| Plan | Disponibilidad mensual | Indisponibilidad máxima de referencia (mes de 30 días) |
| --- | --- | --- |
| Developer | 99.5% | 3 h 36 min |
| Pro | 99.95% | 21 min 36 s |
| Enterprise | 99.99% | 4 min 19 s |

Los valores de indisponibilidad son referenciales; el objetivo vinculante es el porcentaje. El plan Pro garantiza **99.95%** mensual.

## 4. Créditos por caída

| Déficit en puntos porcentuales | Crédito sobre el importe mensual |
| --- | --- |
| Mayor que 0 y hasta 0.50 | 10% |
| Mayor que 0.50 y hasta 1.00 | 25% |
| Mayor que 1.00 | 50% |

El crédito máximo acumulado por mes es del **50%** del importe mensual. No se aplica a impuestos, cargos por consumo ni servicios adicionales. Los créditos no se reembolsan en efectivo y se compensan en la siguiente factura.

## 5. Ventana de medición y evidencia

- Sondas sintéticas cada 60 segundos desde al menos tres ubicaciones externas.
- La peor medición sostenida de las sondas determina la indisponibilidad del intervalo.
- Los incidentes se publican en la página de estado con hora de inicio, hora de recuperación y regiones afectadas.
- Los registros de las sondas y de los incidentes se conservan conforme a RFC-005.

## 6. Exclusiones

| Exclusión | Condición |
| --- | --- |
| Mantenimiento programado | Aviso de al menos 72 horas y ventana máxima de 4 horas al mes |
| Mantenimiento de emergencia | Necesario para proteger datos o claves; documentado después |
| Fuerza mayor | Eventos fuera del control razonable de AegisCloud |
| Configuración del cliente | Credenciales, permisos, redes o endpoints mal configurados |
| Límite de tasa | Respuestas 429 conformes a RFC-002 |
| Endpoints derogados | Rutas no soportadas o fuera de vigencia |
| Red externa | Fallos de DNS, internet o proveedores fuera de la plataforma |

Las exclusiones se detallan en el informe mensual de disponibilidad. Un mantenimiento sin aviso no es excluyente.

## 7. Cómo solicitar un crédito

1. Abrir un ticket de soporte en los **30 días naturales** siguientes al cierre del mes.
2. Indicar cuenta, plan, región, mes afectado y ejemplos de `request_id` fallidos.
3. El equipo de plataforma contrasta la solicitud con las sondas y la página de estado en un máximo de **10 días hábiles**.
4. Si procede, el crédito se aplica en la factura siguiente; si no hay factura siguiente, se abona en 30 días.
5. Una discrepancia se escala al responsable de soporte y la decisión queda documentada.

No existen créditos automáticos: el cliente debe presentar la solicitud.

## 8. Referencias

| Documento | Relación |
| --- | --- |
| RFC-002 | Límites de tasa; una respuesta 429 no constituye indisponibilidad |
| RFC-005 | Conservación de evidencia de incidentes y solicitudes de crédito |
| SEC-001 | Clasificación y respuesta a incidentes |
| SLA-002 | Borrado de datos tras la baja de cuenta |
| GUIDE-001 | Responsables y acceso a la plataforma |
