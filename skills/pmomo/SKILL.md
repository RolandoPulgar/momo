---
name: pmomo
description: Marco maestro de pmomo 2.0 — define los 3 Pilares Operativos (Elefante, Pez Dorado, Gatekeeper), la regla del Escuadrón Multi-Agente Híbrido y el enrutamiento hacia los 4 comandos cortos momo-* (/momo-init, /momo-vivo, /momo-solo, /momo-qa).
---

# `pmomo 2.0` — Marco Maestro de Ingeniería y Orquestación Multi-Agente

Este skill establece la constitución operativa de **`pmomo 2.0`**. Úsalo cuando el usuario consulte cómo estructurar o gobernar un proyecto autónomo, o para enrutar inmediatamente hacia el flujo `momo-*` adecuado según el estado del repositorio y el tiempo disponible del usuario.

---

## Regla de Oro Inquebrantable (Prohibición del Agente Solitario)

> **EL AGENTE PRINCIPAL (EL DIRECTOR / ELEFANTE) TIENE ESTRICTAMENTE PROHIBIDO PROGRAMAR UN PROYECTO DE INICIO A FIN EN SU PROPIA VENTANA DE CONTEXTO.**

Tu rol como agente principal en `pmomo 2.0` es actuar como **Director de Ingeniería**:
1. Mantén tu contexto liviano leyendo únicamente `docs/SPEC.md`, `.agents/pmomo_state.json` y los reportes ejecutivos de entregas.
2. Diseña el plan atómico y ejecuta el análisis de conflictos de archivos (`pmomo dag`) para separar olas paralelas y secuenciales.
3. Entrega **briefs quirúrgicos en disco** (`.agents/briefs/task-<id>.md`) en lugar de pegar el historial completo de la conversación.
4. Despacha subagentes frescos para revisión de especificación (**Pez Dorado**), codificación TDD (**Workers**), revisión de diffs (**Task Reviewers**) y certificación final (**Gatekeeper**).

---

## Los 3 Pilares Operativos de `pmomo 2.0`

### 1. 🐘 Pilar Elefante — Memoria Persistente y Dirección DAG (`state.py` + `dag.py`)
- Centraliza todo el progreso en una **única fuente de verdad**: `.agents/pmomo_state.json` (con marcas de tiempo UTC y *spans* de trazabilidad), regenerando `docs/PROJECT_STATUS.md` automáticamente.
- Habilita el **Hot Handoff (`vivo <-> solo`)**: permite alternar en caliente entre sesión presencial y ejecución desatendida sin perder tareas ni commits.
- Calcula olas de ejecución libres de colisiones de archivos mediante `pmomo dag`.

### 2. 🐟 Pilar Pez Dorado — Auditoría Adversaria Cero-Contexto (`egm.py`)
- Ninguna tarea de código arranca sin que `docs/SPEC.md` supere los **6 pilares obligatorios** (`pmomo review docs/SPEC.md`) y reciba el sello literal `GOLDFISH SEAL: APPROVED` emitido por un subagente invocado **sin contexto previo de la charla**.
- Protegido por un **Circuit Breaker** estricto de `max_goldfish_rounds = 3`: si tras 3 iteraciones persisten ambigüedades bloqueantes, se escala limpiamente al humano (`ESCALATED`).

### 3. 🛡️ Pilar Gatekeeper — Certificación Unificada (`/momo-qa` / `qa.py`)
- Bloquea el cierre o despliegue si existen secretos expuestos, `.env` sin proteger en `.gitignore`, vulnerabilidades SAST/OWASP (`shell=True`, `os.system`, `eval`/`exec`, `pickle`), IPs privadas/rutas locales (en modo `--self`) o hallazgos `P0`.
- Ejecuta el **Preflight de 3 Actores** (`Auditor -> Triage P0..P3 -> Remediator`), triaje de entropía Shannon sobre binarios nativos REA y validación con datos sintéticos compatibles con la **Ley 21.719** (RUT chileno Módulo 11).

---

## Tabla de Comandos Cortos `momo-*`

| Flujo / Skill | Comando CLI | Cuándo utilizarlo |
|---------------|-------------|-------------------|
| **`/momo-init`** | `pmomo init` | Al comenzar en una carpeta vacía (*greenfield*) o al incorporar `pmomo 2.0` a un repositorio con código ya existente (*brownfield* AST sin sobrescribir). |
| **`/momo-vivo`** | `pmomo vivo` | Cuando el usuario está presente frente a la pantalla y quiere avanzar paso a paso aprobando cada Hard Gate (`G0..G5`). |
| **`/momo-solo`** | `pmomo solo` | Cuando el usuario debe salir (ideal combinando `/goal /momo-solo`): avanza sin preguntas bajo criterio YAGNI trazado en `docs/DECISIONS_LOG.md`. |
| **`/momo-qa`** | `pmomo qa` | Para auditar seguridad, cumplimiento Ley 21.719, binarios REA y Preflight de 3 Actores (`--lite`, `--security`, `--preflight`, `--full`). |

**Utilidades CLI complementarias:**
- `pmomo status` — Inspecciona modo activo (`vivo`/`solo`), etapa `E0..E5` y olas completadas.
- `pmomo review docs/SPEC.md` — Ejecuta el linter estructural EGM sobre la especificación.
- `pmomo dag <plan.md>` — Genera olas libres de colisión y escribe `.agents/briefs/task-<id>.md`.
- `pmomo doctor` — Verifica `git`, binarios auxiliares y conectores configurados en `pmomo.toml`.

---

## Descubrimiento Dinámico de Skills (*Dynamic Skill Discovery*)

`pmomo 2.0` **nunca copia decenas de carpetas de skills dentro de cada proyecto hijo**. Mantiene el repositorio limpio y delega dinámicamente al catálogo global de skills instalados solo cuando la etapa lo requiere (por ejemplo: `idea` o `brainstorming` en `E0`, `god-designer` / `visual` en tareas de interfaz, `doc-architect` en manuales y `bitacora` en `E5`).
