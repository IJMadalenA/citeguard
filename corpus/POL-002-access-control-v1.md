---
doc_id: POL-002
title: Política de control de acceso (versión 1.0)
version: "1.0"
status: deprecated
effective_date: 2024-09-01
category: security
tags: [access-control, roles, mfa]
---

# POL-002 — Política de control de acceso (versión 1.0)

> **Documento sustituido.** Esta versión fue reemplazada por POL-002 versión 2.0, vigente desde el 2026-06-01. Se conserva únicamente como referencia histórica.

## 1. Alcance

Define los roles, permisos y requisitos de autenticación para el acceso a la consola de AegisCloud y a la API administrativa. No cubre el acceso de clientes finales a sus propios datos.

## 2. Roles

| Rol | Permisos |
| --- | --- |
| `viewer` | Leer documentos y ejecutar búsquedas |
| `editor` | Todo lo de `viewer`, más crear, editar y borrar contenido propio |
| `admin` | Todo lo de `editor`, más gestionar usuarios, roles, claves y facturación |

Los roles se asignan por cuenta. Una cuenta puede tener un solo rol vigente.

## 3. Autenticación

- Contraseña de al menos 12 caracteres.
- MFA **opcional** para todos los roles.
- Se recomienda MFA para `admin`, pero no se exige.
- Los códigos de recuperación son responsabilidad del usuario.

## 4. Asignación y revisión

- Solo un `admin` puede asignar o retirar roles.
- La asignación se registra en el log de administración.
- No existe revisión periódica obligatoria de accesos.
- Las cuentas compartidas están permitidas si el cliente las declara.

## 5. Excepciones

- Un `admin` puede conceder permisos temporales sin aprobación adicional.
- No hay plazo máximo definido para los permisos temporales.
- Las excepciones no requieren justificación escrita.

## 6. Vigencia

Esta versión 1.0 estuvo vigente desde el 2024-09-01 hasta el 2026-06-01. La versión 2.0 exige MFA para administradores, limita las excepciones y establece revisión periódica de accesos.
