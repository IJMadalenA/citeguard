---
doc_id: SEC-002
title: Gestión de secretos
version: "1.0"
status: active
effective_date: 2026-06-10
category: security
tags: [secrets, kms, rotation, least-privilege]
---

# SEC-002 — Gestión de secretos

## 1. Alcance

Define cómo AegisCloud genera, almacena, distribuye, rota y revoca secretos. Aplica a credenciales de base de datos, claves de firma, secretos de webhooks, tokens de servicio, claves de cifrado y certificados privados. No cubre las claves públicas ni los identificadores no sensibles.

## 2. Prohibición absoluta

Está prohibido incluir secretos en:

- El repositorio Git, incluidos código, tests, fixtures, documentación y ejemplos.
- Archivos de configuración versionados, `Dockerfile` o `docker-compose.yml`.
- Logs, trazas, mensajes de error, tickets, correo o herramientas de chat.
- Capturas de pantalla, grabaciones o documentación de soporte.
- Variables de entorno incluidas en imágenes o artefactos desplegables.

Los archivos de ejemplo solo contienen marcadores como `<definido-en-kms>`. Un secreto expuesto se trata como incidente de seguridad conforme a SEC-001, con revocación inmediata.

## 3. Inventario y rotación

| Secreto | Almacén | Rotación | Responsable |
| --- | --- | --- | --- |
| KEK de cifrado | KMS/HSM | 90 días, RFC-006 | Seguridad |
| Clave de firma de tokens | HSM y JWKS | 90 días, RFC-006 | Plataforma |
| Secreto de webhook | KMS | 90 días, RFC-006 | Plataforma |
| Credencial de base de datos | Gestor de secretos | 90 días | Plataforma |
| Credencial de servicio | Gestor de secretos | 90 días | Plataforma |
| Token de CI/CD | Gestor de secretos | 90 días o menos | Plataforma |
| Clave privada TLS | KMS/HSM | Según emisor, máximo 90 días | Seguridad |

Toda rotación sigue RFC-006: clave nueva, ventana de solapamiento de 7 días y retirada de la anterior al vencer. Las credenciales de servicio se revisan cada 90 días conforme a POL-002.

## 4. Almacén KMS

- Las claves se generan y permanecen en KMS/HSM; nunca se exportan en claro.
- El cifrado de datos usa claves de sobre conforme a RFC-004.
- El acceso a cada clave se concede por identidad de servicio, no por usuario genérico.
- Cada lectura o uso de clave se registra conforme a RFC-005.
- Las claves de producción, staging y desarrollo están separadas.
- No se comparten claves entre inquilinos ni entre entornos.

## 5. Mínimo privilegio

- Cada servicio recibe solo los secretos que necesita para su función.
- Los secretos se leen en tiempo de ejecución y no se copian a variables globales persistentes.
- El acceso de escritura al gestor se limita a los roles de seguridad y plataforma.
- Los humanos acceden mediante roles temporales aprobados, nunca con credenciales compartidas.
- Las cuentas de servicio se revisan cada 90 días y se retiran si no se justifican.

## 6. Detección de fugas

- Escaneo automático de secretos en pre-commit y en integración continua.
- Revisión periódica de repositorios, imágenes y artefactos publicados.
- Alertas por patrones de claves, alta entropía y credenciales conocidas.
- Redacción obligatoria de cabeceras `Authorization` y de parámetros sensibles en logs.
- Los hallazgos se bloquean antes de fusionar y se investigan como incidente.

## 7. Procedimiento de revocación

1. Declarar el incidente y asignar un responsable conforme a SEC-001.
2. Revocar o rotar el secreto afectado en KMS/HSM de inmediato.
3. Invalidar sesiones y tokens emitidos con la credencial comprometida, según RFC-001.
4. Rotar los secretos de webhook afectados, según RFC-003.
5. Si se comprometió una KEK, re-cifrar o re-envolver los datos afectados conforme a RFC-004 y RFC-006.
6. Revisar los accesos y el alcance real mediante RFC-005.
7. Notificar a los afectados y a Legal según SEC-001.
8. Documentar la causa, las acciones y las pruebas de contención.

La revocación no espera a la rotación programada. Un secreto sospechoso se considera comprometido.

## 8. Referencias

| Documento | Relación |
| --- | --- |
| RFC-001 | Tokens y revocación de sesiones |
| RFC-003 | Secretos de firma de webhooks |
| RFC-004 | Cifrado en reposo y claves de sobre |
| RFC-005 | Auditoría de acceso y uso de claves |
| RFC-006 | Rotación y estados de clave |
| POL-002 | Roles, mínimo privilegio y revisión de accesos |
| SEC-001 | Clasificación y respuesta a incidentes |
