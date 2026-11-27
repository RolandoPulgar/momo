---
name: pmomo
description: Marco maestro de pmomo 2.0 — define los 3 Pilares Operativos (Elefante, Pez Dorado, Gatekeeper), la regla del Escuadrón Multi-Agente Híbrido y el enrutamiento hacia los 4 comandos cortos momo-* (/momo-init, /momo-vivo, /momo-solo, /momo-qa).
---

# `pmomo 2.1` — Marco Maestro de Ingeniería y Orquestación Multi-Agente

Este skill establece la constitución operativa de **`pmomo 2.1`**. Úsalo cuando el usuario consulte cómo estructurar o gobernar un proyecto autónomo, o para enrutamiento inmediato hacia el flujo `momo-*` adecuado según el estado del repositorio y el tiempo disponible del usuario.

---

## Regla de Oro Inquebrantable (Prohibición del Agente Solitario)

> **EL AGENTE PRINCIPAL (EL DIRECTOR / ELEFANTE) TIENE ESTRICTAMENTE PROHIBIDO PROGRAMAR UN PROYECTO DE INICIO A FIN EN SU PROPIA VENTANA DE CONTEXTO.**

Tu rol como agente principal en `pmomo 2.1` es actuar como **Director de Ingeniería**:
1. Mantén tu contexto liviano leyendo únicamente `docs/SPEC.md`, `.agents/pmomo_state.json`, el digest de Obsidian (`momo cerebro digest`) y los reportes ejecutivos de entregas.
2. Diseña el plan atómico y ejecuta el análisis de conflictos de archivos (`momo dag`) para separar olas paralelas y secuenciales.
3. Entrega **briefs quirúrgicos en disco** (`.agents/briefs/task-<id>.md`) en lugar de pegar el historial completo de la conversación.
4. Despacha subagentes frescos para revisión de especificación (**Pez Dorado** en 1 ronda), codificación TDD (**Workers** con `Model: "flash"`), revisión consolidada (**1 Revisor por Ola**) y certificación final (**Gatekeeper**).

---

## Los 3 Pilares Operativos de `pmomo 2.1`

### 1. 🐘 Pilar Elefante — Memoria Persistente, Obsidian y Dirección DAG (`state.py` + `dag.py`)
- Centraliza todo el progreso en una **única fuente de verdad**: `.agents/pmomo_state.json` (con marcas de tiempo UTC y *spans* de trazabilidad), regenerando `docs/PROJECT_STATUS.md` automáticamente.
- Habilita el **Hot Handoff (`vivo <-> solo`)**: permite alternar en caliente entre sesión presencial y ejecución desatendida sin perder tareas ni commits.
- Calcula olas de ejecución libres de colisiones de archivos mediante `momo dag`.
- **Conexión `E0`/`G5` con Obsidian (`segundo-cerebro`):** en `E0`/inicio consulta `ver_avances` y resume con `momo cerebro digest` (~150 tokens); antes de `momo gate G5` genera el payload con `momo cerebro payload --proyecto <nombre>` e invoca `guardar_bitacora`.

### 2. 🐟 Pilar Pez Dorado — Auditoría Adversaria Económica en 1 Ronda (`egm.py`)
- Ninguna tarea de código arranca sin que `docs/SPEC.md` supere los **6 pilares obligatorios** (`momo review docs/SPEC.md` a **0 tokens**) y reciba el sello literal `GOLDFISH SEAL: APPROVED`.
- Se lanza **1 sola ronda** de subagente Pez Dorado (`TypeName: "research"`, `Model: "inherit"`). Si solo reporta ajustes menores, el Director corrige, verifica `6/6` y sella con `momo review docs/SPEC.md --seal` sin 2ª ronda. Solo se relanza (hasta `max_goldfish_rounds = 3`) ante fallos estructurales graves.

### 3. 🛡️ Pilar Gatekeeper — Certificación Unificada (`/momo-qa` / `qa.py`)
- Bloquea el cierre o despliegue si existen secretos expuestos, `.env` sin proteger en `.gitignore`, vulnerabilidades SAST/OWASP (`shell=True`, `os.system`, `eval`/`exec`, `pickle`), IPs privadas/rutas locales (en modo `--self`) o hallazgos `P0`.
- Ejecuta el **Preflight de 3 Actores** (`Auditor -> Triage P0..P3 -> Remediator`), triaje de entropía Shannon sobre binarios nativos REA y validación con datos sintéticos compatibles con la **Ley 21.719** (RUT chileno Módulo 11).

---

## Regla de Ahorro de Tokens (`momo 2.1`)

- **Pez Dorado en 1 Ronda (`E1`):** linter `momo review` local (**0 tokens**) + 1 ronda `Model: "inherit"`. Aclaraciones menores se corrigen localmente y se sellan con `--seal`.
- **`Model: "flash"` para Workers acotados y 1 Revisor por Ola (`E3`):** Workers TDD de 1–2 archivos usan `Model: "flash"` por defecto (`"inherit"` solo para arquitectura compleja o reintento tras fallo). Tras cada Worker, el Director valida con `pytest` local (**0 tokens**) y al cerrar la ola lanza **1 único Revisor por Ola** (`Model: "flash"`) sobre el `git diff` consolidado (`BASE_OLA..HEAD`).
- **Conexión `E0`/`G5` con Obsidian:** `momo cerebro digest` en `E0` evita escaneos ciegos del repositorio; `momo cerebro payload` + `guardar_bitacora` antes de `momo gate G5` preserva la memoria entre sesiones.

---

## Tabla de Comandos Cortos `momo-*`

| Flujo / Skill | Comando CLI | Cuándo utilizarlo |
|---------------|-------------|-------------------|
| **`/momo-init`** | `momo init` | Al comenzar en una carpeta vacía (*greenfield*) o al incorporar `pmomo` a un repositorio con código ya existente (*brownfield* AST sin sobrescribir). |
| **`/momo-vivo`** | `momo vivo` | Cuando el usuario está presente frente a la pantalla y quiere avanzar paso a paso aprobando cada Hard Gate (`G0..G5`). |
| **`/momo-solo`** | `momo solo` | Cuando el usuario debe salir (ideal combinando `/goal /momo-solo`): avanza sin preguntas bajo criterio YAGNI trazado en `docs/DECISIONS_LOG.md`. |
| **`/momo-qa`** | `momo qa` | Para auditar seguridad, cumplimiento Ley 21.719, binarios REA y Preflight de 3 Actores (`--lite`, `--security`, `--preflight`, `--full`). |

**Utilidades CLI complementarias:**
- `momo status` — Inspecciona modo activo (`vivo`/`solo`), etapa `E0..E5` y olas completadas.
- `momo gate <G0..G5>` — Marca el Hard Gate aprobado y sincroniza `docs/PROJECT_STATUS.md`.
- `momo task <id> done --commit <sha>` — Registra una tarea completada con trazabilidad de commit.
- `momo cerebro digest | payload` — Filtra avances de Obsidian para `E0` o arma `.agents/last_bitacora_payload.json` previo a `G5`.
- `momo review docs/SPEC.md [--seal]` — Ejecuta el linter estructural EGM (y estampa el sello tras Ronda 1 menor).
- `momo dag <plan.md>` — Genera olas libres de colisión y escribe `.agents/briefs/task-<id>.md`.
- `momo doctor` — Verifica `git`, binarios auxiliares y conectores configurados en `pmomo.toml`.

---

## Descubrimiento Dinámico de Skills (*Dynamic Skill Discovery*)

`pmomo 2.1` **nunca copia decenas de carpetas de skills dentro de cada proyecto hijo**. Mantiene el repositorio limpio y delega dinámicamente al catálogo global de skills instalados solo cuando la etapa lo requiere (por ejemplo: `idea` o `brainstorming` en `E0`, `god-designer` / `visual` en tareas de interfaz, `doc-architect` en manuales y `bitacora` en `E5`).
