---
doc_id: RFC-005
title: Registro de auditoría
version: "1.0"
status: active
effective_date: 2026-03-01
category: security
tags: [audit, logging, compliance]
---

# RFC-005 — Registro de auditoría

## 1. Alcance

Define los eventos que AegisCloud debe auditar, su formato, su retención y las garantías de integridad. No cubre logs de depuración, trazas de aplicación ni métricas de rendimiento.

## 2. Eventos auditables

- Autenticación: inicio de sesión correcto o fallido, refresco de token y reutilización de token.
- Autorización: accesos denegados a recursos y cambios de roles o permisos.
- Límites de tasa excedidos.
- Firmas de webhook inválidas.
- Rotación, compromiso o destrucción de claves.
- Fallos de cifrado o descifrado.
- Purga de datos y excepciones de retención.
- Cambios en la configuración de seguridad.

## 3. Formato

Cada evento ocupa una línea JSON (JSON Lines), codificada en UTF-8. Campos obligatorios:

| Campo | Tipo | Descripción |
| --- | --- | --- |
| `actor` | string | Usuario, servicio o cuenta que ejecuta la acción |
| `action` | string | Acción en formato `dominio.objeto.verbo` |
| `resource` | string | Recurso afectado, con identificador estable |
| `timestamp` | string | ISO 8601 en UTC, con milisegundos |
| `request_id` | string | UUID de la petición que originó el evento |

Campos opcionales: `tenant_id`, `outcome`, `severity`, `source_ip` y `metadata`. `metadata` no puede contener secretos, tokens ni datos personales innecesarios.

```json
{"actor":"admin@acme.example","action":"key.rotation.completed","resource":"kek/us-east/v42","timestamp":"2026-03-01T10:15:30.123Z","request_id":"6b1f4d2a-9c3e-4b7a-8f21-0d5e6a7b8c90","tenant_id":"acme","outcome":"success","severity":"info"}
```

## 4. Severidad

| Severidad | Eventos de ejemplo | Tratamiento |
| --- | --- | --- |
| `info` | `auth.login.success`, `token.refresh`, `retention.purge.completed`, `key.rotation.completed` | Almacenar y consultar bajo demanda |
| `warning` | `auth.login.failed`, `rate_limit.exceeded`, `webhook.signature.invalid` | Almacenar y revisar umbrales en panel |
| `critical` | `access.denied`, `key.compromised`, `crypto.decrypt.failed` | Alerta inmediata al equipo de seguridad |

La severidad no altera la retención: todos los eventos se conservan **180 días**.

## 5. Retención e integridad

- Retención: **180 días** en todas las regiones.
- Almacenamiento de solo escritura (WORM) durante los 180 días; prohibido editar o borrar eventos individuales.
- Cada lote incluye el SHA-256 del lote anterior para detectar alteraciones.
- Las copias de seguridad de los logs también expiran a los 180 días.
- Al vencer el plazo, la purga es definitiva.
- El acceso de lectura se limita al rol `admin` conforme a POL-002.

## 6. Errores

| Condición | HTTP | Código |
| --- | --- | --- |
| No se puede persistir un evento obligatorio | 503 | `ERR_AUDIT_5002` |

```json
{"error":{"code":"ERR_AUDIT_5002","message":"no se pudo registrar el evento de auditoría","request_id":"f3a9c712"}}
```

Si el destino de auditoría no está disponible, las operaciones críticas se rechazan con HTTP 503 y `ERR_AUDIT_5002`. Los eventos no críticos pueden almacenarse en un búfer local durante un máximo de **300 segundos**; agotado ese plazo, también se rechazan.
