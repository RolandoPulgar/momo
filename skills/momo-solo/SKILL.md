---
name: momo-solo
description: Modo autónomo desatendido /momo-solo (pmomo solo, combinable con /goal /momo-solo) — ejecuta las 6 etapas canónicas sin bloqueos por preguntas, con decisiones YAGNI trazadas, Circuit Breakers de 3 rondas y escuadrón híbrido en worktrees aislados.
---

# `/momo-solo` — Orquestación Autónoma Desatendida

Activa este skill cuando el usuario invoque `/momo-solo` (`pmomo solo`), `/goal /momo-solo`, o realice un *Hot Handoff* porque debe ausentarse. Opera sobre **las mismas 6 etapas exactas** y el **mismo archivo `.agents/pmomo_state.json`** que `/momo-vivo`, cambiando únicamente la **Política de Intervención Humana** a ejecución continua y segura.

---

## Reglas Inquebrantables del Modo Desatendido

1. **Prohibición del Agente Solitario:** igual que en `/momo-vivo`, el Director jamás escribe todo el código en su propio contexto; dirige el escuadrón multi-agente mediante briefs en `.agents/briefs/task-<id>.md`.
2. **Cero Bloqueos por Preguntas Triviales (Política YAGNI):**
   - No te detengas a formular preguntas abiertas sobre detalles secundarios.
   - Aplica criterio **YAGNI** (*You Aren't Gonna Need It*), defaults seguros (`localhost`, variables de entorno) y mínimo privilegio.
   - Registra **obligatoriamente** cada decisión autónoma con timestamp UTC, contexto y alternativa descartada en `docs/DECISIONS_LOG.md` y como cadena de texto (`list[str]`, ej. `"[2026-11-25T00:00:00Z] Contexto: Decisión (YAGNI)"`) en `decisions` de `.agents/pmomo_state.json`.
3. **Aislamiento de Seguridad en Worktree / Rama Dedicada:**
   - Nunca hagas push forzado ni fusiones destructivas sobre `main` sin supervisión; trabaja en un worktree o rama dedicada dejando todo listo y verificado en verde para revisión humana al volver.
4. **Circuit Breakers Estrictos (Tope de 3 Intentos):**
   - Si el Pez Dorado rechaza `docs/SPEC.md` en **3 rondas consecutivas** (`max_goldfish_rounds = 3`), detén la ejecución en estado `ESCALATED` documentando los bloqueos exactos.
   - Si una tarea falla la revisión o sus tests tras **3 rondas de corrección** (`max_task_fix_rounds = 3`), detén la ola de forma limpia conservando los commits previos verificados y el diagnóstico en `.agents/pmomo_state.json`.

---

## Ejecución Autónoma de las 6 Etapas Canónicas

### 1. Reanudación o Arranque (`init_or_load_state` / `switch_mode` + Memoria Obsidian)
- Lee `.agents/pmomo_state.json` (`momo solo` / `momo status`). Si existía una sesión previa en `mode = "vivo"`, ejecuta `switch_mode(project_dir, "solo")` preservando `current_stage`, `gates_passed` y todas las tareas ya marcadas como `done`.
- **Memoria Obsidian de Entrada (`E0`):** consulta `listar_proyectos` y `ver_avances` en el MCP `segundo-cerebro` (si el proyecto coincide) y resume con `momo cerebro digest` para incorporar pendientes abiertos o decisiones previas en `docs/SPEC.md` sin escanear el repo a ciegas.

### 2. `E0 Spec` → `Gate G0`
- Si `docs/SPEC.md` aún no está completo, redáctalo cubriendo exhaustivamente los 6 pilares EGM a partir del objetivo entregado por el usuario, el resumen de `momo cerebro digest` y el código existente, registrando cualquier supuesto de diseño en `docs/DECISIONS_LOG.md`. Marca `G0` con `momo gate G0`.

### 3. `E1 Pez Dorado` (Económico de 1 Ronda) → `Gate G1`
- Primero corre `momo review docs/SPEC.md` localmente (**0 tokens**).
- Luego lanza **1 sola ronda** del subagente **Pez Dorado** (`invoke_subagent` con `TypeName: "research"`, `Model: "inherit"`, cero-contexto).
- **Regla de Ahorro en `E1`:** si el Pez Dorado en Ronda 1 solo señala aclaraciones menores de formato, tipos o bordes puntuales (sin requerir un rediseño arquitectónico), el Director aplica las correcciones directamente en `docs/SPEC.md`, verifica `momo review docs/SPEC.md` (`6/6`) y estampa el sello con `momo review docs/SPEC.md --seal` **sin lanzar una 2ª instancia de subagente**.
- Solo lanza Ronda 2 (hasta máx 3) si hubo un fallo estructural grave. Si se agotan los 3 intentos, aborta en `ESCALATED`. Estampado el sello, marca `G1` (`momo gate G1`).

### 4. `E2 Worktree & DAG` → `Gate G2`
- Crea o verifica el worktree aislado de trabajo.
- Descompone el 100% de `docs/SPEC.md` en tareas atómicas (`docs/plans/plan.md`) con `Files`, `Depends on` y `Tests`.
- Ejecuta `momo dag` para construir las olas libres de conflicto y escribir `.agents/briefs/task-<id>.md`. Registra las tareas en `.agents/pmomo_state.json` y marca `G2` (`momo gate G2`).

### 5. `E3 Escuadrón TDD Híbrido` (`Model: "flash"` + 1 Revisor por Ola) → `Gate G3`
Procesa cada ola del DAG de forma determinista:
- **Enrutamiento Explícito de `Model` en `invoke_subagent`:**
  - **`Model: "flash"`**: obligatorio por defecto para **Workers TDD de tareas acotadas** (1–2 archivos con contratos claros en el brief) y para **Revisores de Ola (`Wave Reviewer`)**.
  - **`Model: "inherit"`**: reservado para el Director, el Pez Dorado (`E1`), Workers de arquitectura compleja multi-módulo o cuando un Worker `flash` falla su primera ronda de corrección.
- **Olas sin archivos comunes:** despacha Workers concurrentes en paralelo usando `invoke_subagent` con `Workspace: "share"` (hasta `max_parallel_workers`). Si `share` falla por VCS no soportado, haz fallback a **`Workspace: "inherit"`** (seguro porque `momo dag` garantizó archivos disjuntos).
- **Olas con archivos compartidos o dependencias secuenciales:** despacha **1 Worker fresco por tarea** secuencialmente.
- **Reglas de cada Worker:** contrato `no-subagents`, propiedad exclusiva de archivos de su brief, ciclo TDD (`Red -> Green -> Refactor`) y entrega de `.agents/reports/task-<id>-report.md` (no commitear `.agents/reports/`, ya está en `.gitignore`).
- **Validación Local + 1 Revisor por Ola (*Wave Reviewer*):**
  - Al terminar cada Worker individual de una ola, el Director valida inmediatamente corriendo `pytest` local en terminal (**0 tokens de LLM**).
  - Una vez que todos los Workers de la ola terminan y `pytest` está en verde, el Director lanza **1 único Subagente Revisor por Ola** (`TypeName: "research"`, `Model: "flash"`) pasándole `docs/SPEC.md` y el `git diff` consolidado de la ola completa (`BASE_OLA..HEAD`).
  - Si el Revisor rechaza, reenvía correcciones al Worker afectado (subiendo a `Model: "inherit"` si falló la primera ronda con `flash`, máx 3 rondas). Al aprobar la ola, marca las tareas con `momo task <id> done --commit <sha>`. Completadas todas las olas, marca `G3` (`momo gate G3`).

### 6. `E4 Certificación /momo-qa` → `Gate G4`
- Ejecuta la suite completa de tests (`pytest --cov`) y la certificación unificada `momo qa . --mode full`.
- Si se detectan hallazgos `P0`, vulnerabilidades SAST de severidad alta o secretos expuestos, lanza una tarea quirúrgica de subsanación y re-verifica. Confirmado `ok == True` y `0 P0`, marca `G4` (`momo gate G4`).

### 7. `E5 Preparación de Entrega y Obsidian Salida Obligatoria` → `Gate G5`
- Sincroniza `docs/PROJECT_STATUS.md` y `docs/DECISIONS_LOG.md`, y verifica limpieza de `git status`.
- **Obsidian Salida Obligatoria:** antes de marcar `momo gate G5`, es **obligatorio** ejecutar `momo cerebro payload --proyecto <nombre>` (que extrae commits de `git log`, decisiones de `docs/DECISIONS_LOG.md` y tareas de `.agents/pmomo_state.json` en `.agents/last_bitacora_payload.json`) e invocar `guardar_bitacora` en el MCP `segundo-cerebro`.
- Marca `G5` (`momo gate G5`) y deja un resumen ejecutivo claro para cuando el usuario regrese indicando: commits generados, cobertura alcanzada, decisiones YAGNI tomadas y comando exacto para revisar e integrar la rama (o retomar con `/momo-vivo` si desea ajustes interactivos).
