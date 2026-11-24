---
name: momo-qa
description: Certificación unificada /momo-qa (pmomo qa) — auditoría de seguridad (secretos, OWASP/SAST, datos sintéticos Ley 21.719, triaje binario REA) y Preflight de 3 Actores (--lite, --security, --preflight, --full).
---

# `/momo-qa` — Certificación Unificada de Seguridad, REA y Preflight

Activa este skill cuando el usuario invoque `/momo-qa` (`pmomo qa`) o durante la **Etapa 4 (`E4` / Hard Gate `G4`)** de `/momo-vivo` y `/momo-solo`. Consolida en un solo motor determinista (`src/pmomo/qa.py`) las auditorías de credenciales, SAST/OWASP, protección de datos Ley 21.719, inspección de binarios REA y el pipeline Preflight de 3 Actores.

---

## Modos de Ejecución

Selecciona el modo según la profundidad requerida por el contexto:

| Modo | Invocación CLI | Alcance Exacto |
|------|----------------|----------------|
| **`lite`** | `pmomo qa <ruta> --mode lite` | Verificación rápida de secretos, higiene `.env`/`.gitignore`, reglas SAST y presencia documental básica omitiendo inspección pesada de binarios REA. |
| **`security`** | `pmomo qa <ruta> --mode security` | Escaneo profundo de credenciales expuestas, vulnerabilidades SAST/OWASP e inspección de entropía Shannon en binarios nativos REA (`.exe`, `.dll`, `.so`, `.bin`). |
| **`preflight`** | `pmomo qa <ruta> --mode preflight` | Ejecuta el pipeline completo de **3 Actores** (`Auditor -> Triage P0..P3 -> Remediator`) apoyado en el snapshot de seguridad. |
| **`full`** | `pmomo qa <ruta> --mode full` | Certificación integral previa a producción: Seguridad completa + REA + Preflight de 3 Actores + validación de datos sintéticos Ley 21.719. |

**Modificadores clave:**
- `--self` (`self_audit=True`): activa reglas estrictas de auto-auditoría para repositorios de infraestructura/frameworks, bloqueando también IPs privadas LAN (`RFC 1918`) y rutas absolutas de carpetas de usuario del sistema operativo, exigiendo `0` vulnerabilidades de código.
- `--html` (`save_html=True`): exporta el certificado visual autocontenido en `reports/momo_qa_report.html`.
- `--backlog` (`write_backlog=True`): genera o actualiza `docs/SUBSANACION_BACKLOG.md` con las acciones priorizadas del Actor 3.

---

## Qué Audita el Motor (`src/pmomo/qa.py`)

### 1. Higiene de Credenciales y Secretos (`CRITICAL` / `P0`)
- Llaves privadas PEM, tokens de GitHub (`ghp_`, `gho_`, `github_pat_`), AWS Access Keys, Google API Keys, llaves de Stripe y tokens `sk-*`.
- Credenciales embebidas en cadenas de conexión de bases de datos (`postgresql://`, `mysql://`, `mongodb://`, `redis://`) y asignaciones literales de `api_key`, `secret_key`, `auth_token` o `stirling_pdf_key` (ignorando plantillas legítimas como `${VAR}` o marcadores placeholder).
- Existencia de archivos `.env` con contenido sin regla de exclusión correspondiente en `.gitignore`.

### 2. Análisis Estático SAST / OWASP (`HIGH` / `P1`)
- Ejecución riesgosa de comandos del sistema con intérprete de shell habilitado o llamadas directas al shell del sistema operativo.
- Evaluación dinámica arbitraria de código y deserialización insegura con `pickle`.

### 3. Triaje de Binarios Nativos REA (`P3` / Preventivo)
- Identifica cabeceras `PE` (`MZ`), `ELF` y `RAW` sobre artefactos compilados (`.exe`, `.dll`, `.so`, `.bin`).
- Calcula la **entropía de Shannon** nivel byte en el rango `[0.0, 8.0]` y alerta sobre binarios potencialmente empaquetados o cifrados cuando `entropy >= 7.2`.

### 4. Cumplimiento Ley 21.719 (Datos Sintéticos Chilenos)
- Prohibición de utilizar datos personales reales en semillas, pruebas o validaciones pre-lanzamiento.
- Provee `generate_chilean_rut()` y `validate_chilean_rut()` con dígito verificador exacto **Módulo 11** y perfiles empresariales sintéticos bajo el dominio reservado `@sintetico.invalid`.

### 5. Pipeline Preflight de 3 Actores
1. **Actor 1 — Auditor:** consolida hallazgos de seguridad, verifica existencia real de `tests/`, `docs/SPEC.md`, `README.md` y `.gitignore`, y adjunta el dataset sintético Ley 21.719.
2. **Actor 2 — Triage (`P0..P3`):** agrupa y contabiliza cada hallazgo por severidad (`P0` bloqueante crítico, `P1` urgente de seguridad/tests, `P2` brecha de especificación, `P3` higiene y binarios empaquetados).
3. **Actor 3 — Remediator:** redacta pasos accionables inmediatos para erradicar el 100% de los hallazgos `P0` y `P1`.

---

## Criterio de Aprobación (`Hard Gate G4`)

Para certificar una entrega como lista para producción:
1. `ok` debe ser `True` (`secrets_count == 0` y `p0_count == 0`; en modo `--self`, además `private_ip_hits == []` y `vulns_count == 0`).
2. Calificación objetivo: **Rating `A`** (`score >= 90/100`).
3. Si `ok` es `False`, emite la tabla priorizada `P0 -> P1 -> P2 -> P3`, genera `docs/SUBSANACION_BACKLOG.md` si corresponde y bloquea el paso a `E5` hasta verificar la corrección con una nueva corrida de `/momo-qa`.
