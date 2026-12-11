---
doc_id: RFC-003
title: Firma de webhooks
version: "1.0"
status: active
effective_date: 2026-02-01
category: security
tags: [webhooks, hmac, signatures]
---

# RFC-003 — Firma de webhooks

## 1. Alcance

Define cómo AegisCloud firma los webhooks salientes y cómo el receptor debe verificar su autenticidad e integridad. Aplica a todos los eventos entregados a endpoints de clientes.

## 2. Cabeceras

| Cabecera | Valor | Obligatoria |
| --- | --- | --- |
| `X-Aegis-Sig-256` | `t=<epoch>,v1=<hex>` | sí |
| `X-Aegis-Event-Id` | UUID del evento | sí |
| `X-Aegis-Event-Type` | Por ejemplo `document.created` | sí |
| `Content-Type` | `application/json` | sí |

## 3. Canonicalización del payload

- Se firma el cuerpo **tal como se envía**, como bytes UTF-8.
- No se permite reserializar JSON antes de verificar: un cambio de espacios, orden de claves o escapes invalida la firma.
- El contenido firmado es la concatenación del timestamp en decimal, un punto y el cuerpo crudo:

```text
<timestamp>.<raw_body>
```

- No se añade salto de línea final ni se normaliza el cuerpo.
- Los proxies deben preservar el cuerpo sin transformaciones.

## 4. Firma

- Algoritmo: **HMAC-SHA256**.
- Secreto: 32 bytes aleatorios por endpoint, compartidos solo con el cliente.
- Representación: hexadecimal en minúsculas, 64 caracteres.
- La rotación de secretos sigue el procedimiento de RFC-006: cada 90 días con ventana de solapamiento de 7 días.

```python
import hashlib
import hmac

def sign(secret: bytes, timestamp: int, raw_body: bytes) -> str:
    payload = str(timestamp).encode("ascii") + b"." + raw_body
    return hmac.new(secret, payload, hashlib.sha256).hexdigest()
```

## 5. Verificación

1. Leer `t` y `v1` de `X-Aegis-Sig-256`.
2. Rechazar si faltan, si `t` no es entero o si `v1` no tiene 64 caracteres hexadecimales.
3. Comprobar que `|ahora - t| <= 300` segundos.
4. Recalcular HMAC-SHA256 sobre `<t>.<raw_body>`.
5. Comparar con `hmac.compare_digest` en tiempo constante.
6. Rechazar el evento si cualquier paso falla.

La comparación debe ser timing-safe: no usar `==` ni comparar prefijos. La ventana de tolerancia es de **300 segundos** en ambas direcciones.

## 6. Reintentos e idempotencia

- Entrega al menos una vez.
- Hasta **5 intentos** por evento con retroceso: 10, 60, 300, 1800 y 7200 segundos.
- Cada reintento se firma con un timestamp nuevo.
- El receptor debe deduplicar por `X-Aegis-Event-Id` durante al menos 24 horas.
- Tras 5 fallos, el evento pasa a cola de descarte; el cliente puede solicitar reproducción manual durante 7 días.

## 7. Errores

| Condición | HTTP | Código |
| --- | --- | --- |
| Cabecera ausente o mal formada | 403 | `ERR_SIG_4003` |
| Timestamp fuera de la ventana de 300 segundos | 403 | `ERR_SIG_4003` |
| Firma distinta o cuerpo alterado | 403 | `ERR_SIG_4003` |

```json
{"error":{"code":"ERR_SIG_4003","message":"firma de webhook inválida","request_id":"a71d0c55"}}
```

La respuesta no debe revelar la firma esperada ni el secreto. Los rechazos se registran conforme a RFC-005 con severidad `warning`.
