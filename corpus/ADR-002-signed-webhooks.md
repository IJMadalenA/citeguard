---
doc_id: ADR-002
title: Webhooks firmados con HMAC-SHA256
version: "1.0"
status: active
effective_date: 2026-01-25
category: architecture
tags: [adr, webhooks, hmac, security]
---

# ADR-002 — Webhooks firmados con HMAC-SHA256

## 1. Estado

Aceptada y vigente desde el 2026-01-25. No sustituye a ningún ADR anterior.

## 2. Contexto

AegisCloud entrega eventos a endpoints HTTP de clientes fuera de la red de la plataforma. El receptor debe poder comprobar que el evento procede de AegisCloud y que el cuerpo no fue alterado, sin depender de una infraestructura compleja.

Requisitos:

- Verificación práctica en cualquier lenguaje o framework.
- Protección contra reenvío de eventos capturados.
- Compatibilidad con reintentos y con la rotación periódica de secretos.
- Registro de rechazos y de incidentes conforme a RFC-005.

## 3. Decisión

Se firman los webhooks con **HMAC-SHA256** y la cabecera `X-Aegis-Sig-256`:

| Elemento | Valor |
| --- | --- |
| Algoritmo | HMAC-SHA256 |
| Cabecera | `X-Aegis-Sig-256: t=<epoch>,v1=<hex>` |
| Secreto | 32 bytes aleatorios por endpoint |
| Ventana de tolerancia | 300 segundos en ambas direcciones |
| Comparación | Tiempo constante con `hmac.compare_digest` |
| Idempotencia | `X-Aegis-Event-Id`, deduplicación mínima de 24 horas |

El cuerpo firmado es el cuerpo crudo en bytes UTF-8, sin reserializar. El contenido a autenticar es `<timestamp>.<raw_body>`. Cada reintento usa un timestamp nuevo y el receptor rechaza timestamps fuera de la ventana de 300 segundos.

Los secretos se generan y almacenan en KMS conforme a SEC-002, se rotan cada 90 días según RFC-006 y nunca se incluyen en la respuesta ni en los logs.

## 4. Alternativas descartadas

| Alternativa | Motivo del descarte |
| --- | --- |
| mTLS | Exige certificados de cliente y gestión de confianza mutua en cada receptor |
| Lista de IP permitidas | Frágil ante cambios de red y no autentica el cuerpo |
| JWT firmado | Añade formato, claims y bibliotecas; no aporta ventaja sobre HMAC aquí |
| Firma con clave compartida en query string | Expone el secreto en logs, proxies e historial |
| Sin firma | Impide verificar autenticidad e integridad |

## 5. Consecuencias

**Positivas:**

- Verificación simple y bien soportada por bibliotecas estándar.
- Protección de integridad y autenticidad sin infraestructura adicional.
- La ventana de 300 segundos limita la reutilización de capturas antiguas.
- El identificador de evento permite deduplicar entregas.

**Negativas:**

- El secreto es compartido: su filtración compromete la autenticidad de ese endpoint.
- No existe no repudio criptográfico frente a terceros.
- El receptor debe disponer de reloj razonablemente sincronizado.
- La rotación debe coordinarse con el cliente.

**Mitigaciones:**

- Secretos únicos por endpoint y por entorno, con revocación inmediata ante fuga.
- Ventana de solapamiento de 7 días durante la rotación de RFC-006.
- Registro de firmas inválidas con severidad `warning` en RFC-005.
- Procedimiento de revocación y respuesta de SEC-001.

## 6. Implementación

1. Generar el secreto y entregarlo por un canal seguro al administrador del endpoint.
2. Firmar `str(timestamp).encode("ascii") + b"." + raw_body` con HMAC-SHA256.
3. Emitir hexadecimal en minúsculas y no revelar la firma esperada en errores.
4. Reintentar hasta 5 veces con los intervalos definidos en RFC-003.
5. Rotar el secreto con el procedimiento de RFC-006 y mantener el anterior solo durante el solapamiento.

## 7. Referencias

| Documento | Relación |
| --- | --- |
| RFC-003 | Formato, verificación y reintentos de webhooks |
| RFC-005 | Auditoría de entregas y firmas inválidas |
| RFC-006 | Rotación de secretos y ventana de solapamiento |
| SEC-002 | Almacenamiento, mínimo privilegio y revocación de secretos |
