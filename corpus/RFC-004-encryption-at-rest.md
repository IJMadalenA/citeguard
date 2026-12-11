---
doc_id: RFC-004
title: Cifrado en reposo
version: "1.0"
status: active
effective_date: 2026-02-01
category: security
tags: [encryption, aes-256-gcm, keys]
---

# RFC-004 — Cifrado en reposo

## 1. Alcance

Define el cifrado de datos almacenados de forma persistente en AegisCloud: PostgreSQL, almacenamiento de objetos, exportaciones, copias de seguridad, snapshots, índices vectoriales y colas persistentes. El cifrado en tránsito se rige por la configuración TLS de cada servicio y queda fuera de este documento.

## 2. Esquema de cifrado

- Algoritmo: **AES-256-GCM**.
- Nonce: 96 bits aleatorios por objeto; prohibido reutilizar un nonce con la misma clave.
- Etiqueta de autenticación: 128 bits.
- Datos asociados (AAD): `tenant_id`, `object_id`, `key_version` y clasificación del dato. El AAD impide intercambiar ciphertexts entre objetos o inquilinos.
- Cifrado de sobre (envelope):
  1. Se genera una DEK aleatoria de 256 bits por objeto o por inquilino.
  2. La DEK se envuelve con una KEK alojada en KMS/HSM.
  3. El objeto guarda `ciphertext`, `nonce`, `tag` y `key_version` de la KEK.

## 3. Algoritmos por clasificación

| Clasificación | Cifrado | Ámbito de la DEK | AAD adicional | Retención |
| --- | --- | --- | --- | --- |
| `interna` | AES-256-GCM | Por objeto | `tenant_id`, `object_id`, `key_version` | POL-001 |
| `confidencial` | AES-256-GCM | Por objeto | Los anteriores + `classification` | POL-001 |
| `restringida` | AES-256-GCM | Por objeto y por inquilino | Los anteriores + `tenant_id` reforzado | POL-001 |

Todo dato en reposo usa AES-256-GCM, incluidas las copias de seguridad. No se permite cifrado débil, ECB, CBC sin autenticación ni claves compartidas entre inquilinos.

## 4. Gestión de claves

- Las KEK se generan y permanecen en KMS/HSM; nunca se exportan en claro.
- Las DEK existen solo en memoria durante la operación y se envuelven antes de persistirse.
- La rotación de claves sigue RFC-006: cada 90 días, con ventana de solapamiento de 7 días.
- Las versiones de clave antiguas se conservan para descifrar datos y copias hasta que estas expiran.
- Cada acceso a una KEK o DEK se registra conforme a RFC-005.

## 5. Retención y borrado

- El ciphertext de las copias de seguridad y snapshots, junto con su DEK envuelta, se conserva según POL-001: 365 días en `us-east` y `eu-west`, 180 días en `ap-south`, contados desde la creación de cada copia.
- Las copias de seguridad cifradas expiran en los mismos plazos regionales.
- Los datos operativos se eliminan en un plazo máximo de **30 días** desde la verificación de la baja, conforme a SLA-002; la baja no implica el borrado inmediato de las copias.
- La destrucción de la DEK de un objeto o copia constituye **borrado criptográfico** y es irreversible.
- No se conservan claves en claro junto a los datos cifrados.

## 6. Errores

| Condición | HTTP | Código |
| --- | --- | --- |
| Fallo de descifrado o etiqueta GCM inválida | 500 | `ERR_CRY_5001` |
| KMS no disponible o clave inaccesible | 503 | `ERR_CRY_5001` |

```json
{"error":{"code":"ERR_CRY_5001","message":"error de cifrado en reposo","request_id":"d90b7e21"}}
```

La respuesta pública no incluye detalles de la clave ni fragmentos del dato. El incidente se registra con severidad `critical` en auditoría conforme a RFC-005.
