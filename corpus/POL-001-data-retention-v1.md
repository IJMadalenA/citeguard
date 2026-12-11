---
doc_id: POL-001
title: Política de retención de datos (versión 1.0)
version: "1.0"
status: deprecated
effective_date: 2024-03-01
category: compliance
tags: [retention, data, compliance]
---

# POL-001 — Retención de datos (versión 1.0)

> **Documento sustituido.** Esta versión fue reemplazada por POL-001 versión 2.0, vigente desde el 2026-05-01. Se conserva únicamente como referencia histórica.

## 1. Alcance

Define los plazos de conservación y el procedimiento de purga de los datos de clientes de AegisCloud en producción y en copias de seguridad. No cubre los registros de auditoría, que se rigen por su propio documento.

## 2. Plazos de retención

| Tipo de dato | Retención | Inicio del cómputo |
| --- | --- | --- |
| Datos de cuenta | Mientras la cuenta esté activa | — |
| Datos tras la baja | 90 días | Verificación de la solicitud de baja |
| Copias de seguridad | 90 días | Creación de la copia |
| Metadatos de facturación | 90 días | Cierre de la cuenta |

La retención máxima de datos de cliente es de **90 días** tras la baja. Cumplido el plazo, la purga es definitiva.

## 3. Procedimiento de purga

- Ejecución diaria a las **03:00 UTC**.
- Selección de registros cuyo plazo haya vencido.
- Borrado lógico y posterior borrado físico en la misma ejecución.
- Eliminación de las copias de seguridad al cumplir sus 90 días.
- Verificación de que no quedan objetos accesibles en producción.

La purga es irreversible. No existe restauración de datos eliminados por vencimiento de plazo.

## 4. Excepciones

- **Litigio o investigación:** la purga se suspende mediante una orden de conservación (legal hold) emitida por el equipo legal.
- La suspensión se mantiene hasta que el equipo legal comunique el cierre del procedimiento.
- Los datos afectados no se incluyen en las métricas ordinarias de purga.

## 5. Responsabilidades

| Rol | Responsabilidad |
| --- | --- |
| Compliance | Aprobar excepciones y revisar informes de purga |
| Plataforma | Ejecutar y verificar la purga diaria |
| Seguridad | Auditar accesos a datos retenidos por excepción |

## 6. Vigencia

Esta versión 1.0 estuvo vigente desde el 2024-03-01 hasta el 2026-05-01. La versión 2.0 amplía el plazo general a 365 días, incorpora requisitos regionales y redefine el tratamiento de copias cifradas.
