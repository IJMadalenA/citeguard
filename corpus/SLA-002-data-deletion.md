---
doc_id: SLA-002
title: Plazo de borrado de datos tras la baja
version: "1.0"
status: active
effective_date: 2026-05-01
category: compliance
tags: [data-deletion, retention, crypto-shredding, compliance]
---

# SLA-002 — Borrado de datos tras la baja

## 1. Alcance

Establece el plazo y el procedimiento para eliminar los datos de un cliente tras la baja definitiva de su cuenta. Aplica a datos operativos, copias de seguridad cifradas y registros de auditoría. No regula la retención durante la vida de la cuenta, que se rige por POL-001.

Se considera **baja definitiva** la solicitud verificada e irreversible del titular de la cuenta. Una suspensión, un impago o una baja temporal no inician este procedimiento.

## 2. Plazos por tipo de dato

| Tipo de dato | Plazo máximo | Inicio del cómputo | Mecanismo |
| --- | --- | --- | --- |
| Datos operativos | 30 días | Verificación de la baja | Borrado físico y destrucción de la DEK |
| Copias de seguridad cifradas | 365 días en `us-east` y `eu-west`; 180 días en `ap-south` | Creación de la copia | Expiración y destrucción de la DEK |
| Registros de auditoría | 180 días | Fecha del evento | Expiración del almacén WORM |

El plazo de **30 días** es el compromiso principal de este SLA y aplica a todos los planes. Las copias de seguridad no se modifican durante el proceso; desaparecen al vencer su retención regional.

## 3. Procedimiento de baja

1. El administrador de la cuenta presenta la solicitud de baja definitiva.
2. Compliance verifica identidad, titularidad y ausencia de órdenes de retención legal.
3. Se inicia el cómputo de 30 días desde la verificación.
4. Se revocan los tokens y credenciales de servicio conforme a RFC-001 y SEC-002.
5. La purga diaria de las 02:00 UTC elimina los datos operativos, según POL-001.
6. Se destruyen las DEK de los datos operativos y se verifica que no quedan objetos accesibles.
7. Las DEK de las copias se destruyen al vencer la retención de cada copia.
8. Se emite el certificado de borrado descrito en la sección 6.

Si una ejecución falla, se reintenta en el siguiente ciclo diario. Superar los 30 días se trata como incidente conforme a SEC-001.

## 4. Borrado criptográfico

- Los datos y las copias se cifran con AES-256-GCM según RFC-004.
- La destrucción de la DEK que protege un objeto o una copia constituye **borrado criptográfico** y es irreversible.
- Las KEK permanecen en KMS/HSM y se rotan cada 90 días según RFC-006.
- No se conservan claves en claro junto a los datos cifrados.
- Cada destrucción de DEK se registra como evento de auditoría conforme a RFC-005.

El borrado criptográfico es el mecanismo previsto para las copias cifradas; no se reescriben ni se sobrescriben los medios de respaldo.

## 5. Excepción legal

- Una orden de `legal hold` suspende la purga de los datos afectados.
- La excepción requiere aprobación del equipo legal y del responsable de compliance.
- Los datos se conservan hasta **90 días** después del cierre formal del procedimiento y después se purgan en el siguiente ciclo diario.
- Los datos bajo excepción no se incluyen en las métricas ordinarias de purga.
- La suspensión y su cierre se registran conforme a RFC-005.

La excepción no se concede por presión comercial ni para conservar datos más allá del plazo legal aplicable.

## 6. Certificado de borrado

Compliance emite un certificado dentro de los **10 días hábiles** siguientes a la verificación del borrado. El certificado contiene:

| Campo | Contenido |
| --- | --- |
| Cuenta | Identificador de la cuenta y plan |
| Fechas | Fecha de baja verificada y fecha de finalización |
| Datos | Categorías de datos eliminadas |
| Método | Borrado físico y destrucción de DEK |
| Regiones | Regiones afectadas |
| Evidencia | Referencia al evento de auditoría de RFC-005 |

El certificado se pone a disposición del rol `admin` en la consola. No incluye datos personales, secretos ni material de clave.

## 7. Reclamaciones

Cualquier discrepancia sobre el borrado se presenta en los 30 días siguientes a la recepción del certificado. La investigación se apoya en los eventos de auditoría de RFC-005 y en el inventario de copias de POL-001.

## 8. Referencias

| Documento | Relación |
| --- | --- |
| RFC-004 | Cifrado en reposo y borrado criptográfico |
| RFC-005 | Auditoría de purgas, excepciones y destrucción de claves |
| RFC-006 | Rotación y destrucción de claves |
| POL-001 | Plazos de retención y proceso de purga |
| SEC-002 | Gestión y revocación de credenciales |
| SEC-001 | Tratamiento de incidentes |
