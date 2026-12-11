---
doc_id: RFC-006
title: Rotación de claves
version: "1.0"
status: active
effective_date: 2026-02-15
category: security
tags: [keys, rotation, hsm]
---

# RFC-006 — Rotación de claves

## 1. Alcance

Define la rotación de claves de cifrado de RFC-004, de claves de firma de tokens de RFC-001 y de secretos de firma de webhooks de RFC-003. Aplica a KMS/HSM y a los servicios que consumen claves.

## 2. Política

- Rotación programada cada **90 días**.
- Ventana de solapamiento de **7 días** entre la clave nueva y la anterior.
- Durante el solapamiento, la clave anterior solo descifra o verifica; no cifra, no firma y no emite tokens nuevos.
- Las versiones de clave nunca se reutilizan.
- Las claves retiradas se conservan para descifrar copias de seguridad según POL-001: **365 días** en `us-east` y `eu-west`, **180 días** en `ap-south`.
- Al día 75 de vida de una clave activa se emite una alerta de rotación pendiente.

## 3. Estados de clave

| Estado | Operaciones permitidas | Duración máxima | Transición |
| --- | --- | --- | --- |
| `pending` | Ninguna operación de producción | 7 días | `active` |
| `active` | Cifrar, firmar y emitir tokens | 90 días | `fallback` |
| `fallback` | Descifrar y verificar; reactivable durante rollback | 7 días | `retired` |
| `retired` | Descifrar copias de seguridad | 365 días (`180` en `ap-south`) | Destrucción |
| `compromised` | Ninguna; revocación inmediata | Hasta cierre del incidente | Destrucción |

## 4. Procedimiento

1. **Día -7:** generar la clave `pending` en KMS/HSM y asignarle una versión nueva.
2. Publicar las claves públicas en el JWKS o distribuir la KEK envuelta a los servicios.
3. Desplegar lectores que acepten la versión nueva y verificar el descifrado.
4. Cambiar los escritores: los objetos y tokens nuevos usan la clave `active` nueva.
5. Monitorizar durante 24 horas los errores de descifrado y las firmas inválidas.
6. Marcar la clave anterior como `fallback`.
7. Durante los 7 días de solapamiento, envolver de nuevo las DEK con la KEK nueva.
8. Al vencer el solapamiento, pasar la clave anterior a `retired` y conservarla hasta que expiren las copias.
9. Destruir la clave retirada al vencer el plazo y registrar el evento.

## 5. Rollback

- Solo se permite durante la ventana de solapamiento de 7 días.
- Consiste en volver a marcar la clave anterior como `active` y dejar la nueva en `fallback`.
- Los datos escritos con la clave nueva deben seguir siendo legibles; no se destruye ninguna de las dos claves.
- Si la clave nueva se compromete, se revoca de inmediato, se genera otra y se re-cifran o re-envuelven los datos afectados.
- Todo rollback se registra con severidad `warning`; un compromiso se registra con severidad `critical`, conforme a RFC-005.

## 6. Referencias

| Documento | Relación |
| --- | --- |
| RFC-001 | Claves de firma de tokens |
| RFC-003 | Secretos de firma de webhooks |
| RFC-004 | Cifrado en reposo y cifrado de sobre |
| RFC-005 | Auditoría de transiciones y compromisos |
| POL-001 | Retención de copias y materiales cifrados |
