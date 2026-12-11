---
doc_id: RFC-001
title: Token de autenticación Aegis
version: "1.0"
status: active
effective_date: 2026-01-15
category: security
tags: [auth, tokens, oauth]
---

# RFC-001 — Token de autenticación Aegis

## 1. Alcance

Define el formato, la firma, la vigencia y la renovación de los tokens de acceso emitidos por AegisCloud. Aplica a la API pública `api.aegiscloud.example` y a los servicios internos que validan identidad de usuario o de cliente.

## 2. Formato

Los tokens usan el formato compacto de JWT (estándar externo RFC 7519): tres segmentos separados por puntos, codificados en base64url sin relleno.

```text
<header>.<payload>.<signature>
```

Cabecera:

```json
{"alg":"ES256","typ":"JWT","kid":"aegis-2026-01"}
```

Payload mínimo:

| Claim | Tipo | Obligatorio | Descripción |
| --- | --- | --- | --- |
| `iss` | string | sí | Emisor: `https://auth.aegiscloud.example` |
| `sub` | string | sí | Identificador del usuario o cliente |
| `aud` | string | sí | Audiencia: `aegis-api` |
| `iat` | integer | sí | Emisión en segundos Unix |
| `exp` | integer | sí | Expiración en segundos Unix |
| `jti` | string | sí | Identificador único del token (UUID) |
| `scope` | string | sí | Permisos separados por espacio |
| `client_type` | string | sí | `interactive`, `service` o `batch` |

## 3. Firma

- Algoritmo: **ES256** (ECDSA sobre curva P-256 con SHA-256).
- Clave privada: almacenada en HSM, nunca exportada.
- Clave pública: publicada en `https://auth.aegiscloud.example/.well-known/jwks.json`.
- Rotación de claves de firma: según RFC-006, cada 90 días con ventana de solapamiento de 7 días.
- El campo `kid` de la cabecera identifica la clave de firma y debe existir en el JWKS.

## 4. Vigencia

| Tipo de cliente | TTL del access token | Uso |
| --- | --- | --- |
| `interactive` | 900 segundos | Sesiones de usuario en consola o CLI |
| `service` | 3600 segundos | Llamadas entre servicios |
| `batch` | 7200 segundos | Procesos por lotes de larga duración |

El TTL es absoluto: no se extiende por actividad. La validación acepta un desfase de reloj máximo de 30 segundos entre emisor y receptor.

## 5. Uso en peticiones

Cabecera obligatoria:

```http
Authorization: Bearer <access_token>
```

Ejemplo:

```bash
curl -H "Authorization: Bearer $AEGIS_TOKEN" \
  https://api.aegiscloud.example/v1/documents
```

Está prohibido transportar el token en query string, en cookies sin `Secure` o en logs. Los proxies deben redactar la cabecera `Authorization`.

## 6. Renovación

- El refresh token tiene un TTL de **2592000 segundos** (30 días).
- Se canjea en `POST /v1/auth/token/refresh`.
- Es de un solo uso: cada canje emite un refresh token nuevo.
- La reutilización de un refresh token ya canjeado revoca toda la familia de tokens y registra un evento de seguridad.
- El access token renovado conserva el `client_type` original y recibe un TTL nuevo según la tabla anterior.

## 7. Errores

| Condición | HTTP | Código | Cabecera adicional |
| --- | --- | --- | --- |
| Token ausente, mal formado, expirado o revocado | 401 | `ERR_AUTH_4011` | `WWW-Authenticate: Bearer error="invalid_token"` |
| Refresh token expirado o reutilizado | 401 | `ERR_AUTH_4011` | — |

Respuesta:

```json
{"error":{"code":"ERR_AUTH_4011","message":"token de acceso inválido o expirado","request_id":"8f14e45f"}}
```

No se distingue públicamente entre token expirado, firma inválida y token revocado. El motivo exacto solo aparece en los logs de auditoría, conforme a RFC-005.
