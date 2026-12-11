---
doc_id: RFC-002
title: Límites de tasa por plan y región
version: "1.0"
status: active
effective_date: 2026-01-20
category: security
tags: [rate-limiting, api, quotas]
---

# RFC-002 — Límites de tasa por plan y región

## 1. Alcance

Define los límites de peticiones de la API de AegisCloud por región y por plan contratado. Aplica a todas las rutas bajo `https://<region>.api.aegiscloud.example/v1/`, incluidas las llamadas autenticadas con tokens de RFC-001.

## 2. Ventana y ráfaga

- Ventana deslizante de **60 segundos**.
- Ráfaga: cubo de fichas con capacidad limitada que se rellena a razón de `límite / 60` fichas por segundo.
- Una petición consume una ficha del cubo y una unidad de la ventana.
- La clave de control es la tupla `tenant_id + api_key_id + región`.
- La región se determina por el hostname: `us-east`, `eu-west` o `ap-south`.

## 3. Límites por plan y región

| Región | Plan | Límite sostenido (req/60 s) | Ráfaga máxima (fichas) |
| --- | --- | --- | --- |
| `us-east` | free | 60 | 20 |
| `us-east` | pro | 600 | 200 |
| `us-east` | enterprise | 6000 | 2000 |
| `eu-west` | free | 50 | 15 |
| `eu-west` | pro | 500 | 150 |
| `eu-west` | enterprise | 5000 | 1500 |
| `ap-south` | free | 40 | 10 |
| `ap-south` | pro | 400 | 100 |
| `ap-south` | enterprise | 4000 | 1000 |

Los límites se aplican por región: agotar la cuota de `us-east` no consume la de `eu-west`.

## 4. Cabeceras de respuesta

Toda respuesta incluye:

| Cabecera | Ejemplo | Significado |
| --- | --- | --- |
| `X-RateLimit-Limit` | `600` | Límite sostenido vigente en 60 segundos |
| `X-RateLimit-Remaining` | `412` | Unidades disponibles en la ventana actual |
| `X-RateLimit-Reset` | `1736935260` | Instante Unix en que se recupera la ventana |

Ejemplo para un plan `pro` en `us-east`:

```http
HTTP/1.1 200 OK
X-RateLimit-Limit: 600
X-RateLimit-Remaining: 412
X-RateLimit-Reset: 1736935260
```

## 5. Respuesta 429

Cuando se agota la ventana o la ráfaga, la API responde con HTTP 429 y `Retry-After` en segundos (máximo 60):

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 17
X-RateLimit-Limit: 600
X-RateLimit-Remaining: 0
X-RateLimit-Reset: 1736935260
```

```json
{"error":{"code":"ERR_RL_4291","message":"límite de tasa excedido","retry_after":17,"request_id":"c2f4a1b9"}}
```

## 6. Comportamiento esperado del cliente

- Respetar `Retry-After` antes de reintentar.
- Usar retroceso exponencial con jitter si no hay cabecera.
- No reintentar de inmediato en bucle: las peticiones rechazadas también cuentan para la ventana.
- Distribuir cargas por región cuando el plan lo permita.

## 7. Errores

| Condición | HTTP | Código |
| --- | --- | --- |
| Límite sostenido o ráfaga excedidos | 429 | `ERR_RL_4291` |

Toda denegación por tasa usa `ERR_RL_4291`, independientemente de la región o del plan. Los eventos de límite excedido se registran conforme a RFC-005 con severidad `warning`, sin incluir el cuerpo completo de la petición.
