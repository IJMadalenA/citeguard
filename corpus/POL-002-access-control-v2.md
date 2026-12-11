---
doc_id: POL-002
title: Política de control de acceso (versión 2.0)
version: "2.0"
status: active
effective_date: 2026-06-01
category: security
tags: [access-control, roles, mfa, least-privilege]
---

# POL-002 — Política de control de acceso (versión 2.0)

## 1. Alcance

Define los roles, permisos, requisitos de autenticación y excepciones para el acceso a la consola de AegisCloud y a la API administrativa. Esta versión sustituye a POL-002 versión 1.0.

## 2. Autenticación

- **MFA obligatorio para el rol `admin`.** Sin MFA configurado, la cuenta no puede iniciar sesión con permisos administrativos.
- MFA opcional para `viewer` y `editor`, aunque recomendado.
- Método admitido: TOTP de 30 segundos conforme al estándar externo RFC 6238.
- Cada cuenta dispone de 10 códigos de recuperación de un solo uso.
- Las cuentas de servicio usan credenciales de cliente y no MFA interactivo; se revisan cada 90 días.

## 3. Roles y permisos

| Permiso | `viewer` | `editor` | `admin` |
| --- | --- | --- | --- |
| Leer documentos y buscar | sí | sí | sí |
| Crear y editar contenido propio | no | sí | sí |
| Borrar contenido propio | no | sí | sí |
| Gestionar webhooks | no | no | sí |
| Ver logs de auditoría | no | no | sí |
| Gestionar usuarios y roles | no | no | sí |
| Gestionar claves y secretos | no | no | sí |
| Aprobar excepciones | no | no | sí |

El rol predeterminado al crear una cuenta es `viewer`. La elevación de rol requiere aprobación de un `admin` y queda registrada conforme a RFC-005.

## 4. Mínimo privilegio

- Cada cuenta recibe solo los permisos necesarios para su función.
- Las elevaciones temporales tienen un máximo de **30 días** y caducan automáticamente.
- Se revisan los accesos cada **90 días**; si un permiso ya no se justifica, se retira.
- Prohibidas las cuentas compartidas y el uso de credenciales de administrador para tareas rutinarias.
- Los límites de peticiones asociados al plan se rigen por RFC-002.

## 5. Excepciones

- Una excepción requiere aprobación del responsable de seguridad y de un segundo `admin`.
- Duración máxima: **30 días**, sin prórroga automática.
- Debe indicar justificación, alcance y fecha de caducidad.
- Toda excepción se registra conforme a RFC-005 y se revisa al vencer.

## 6. Auditoría y vigencia

- Los cambios de rol, las elevaciones y las excepciones se auditan según RFC-005.
- El acceso a los logs de auditoría está limitado al rol `admin`.
- Esta versión 2.0 está vigente desde el 2026-06-01 y reemplaza a la versión 1.0.

| Referencia | Materia |
| --- | --- |
| RFC-002 | Límites de tasa por plan y región |
| RFC-005 | Registro y retención de auditoría |
