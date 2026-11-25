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

### 1. Reanudación o Arranque (`init_or_load_state` / `switch_mode`)
- Lee `.agents/pmomo_state.json`. Si existía una sesión previa en `mode = "vivo"`, ejecuta `switch_mode(project_dir, "solo")` preservando `current_stage`, `gates_passed` y todas las tareas ya marcadas como `done`.

### 2. `E0 Spec` → `Gate G0`
- Si `docs/SPEC.md` aún no está completo, redáctalo cubriendo exhaustivamente los 6 pilares EGM a partir del objetivo entregado por el usuario y el código existente, registrando cualquier supuesto de diseño en `docs/DECISIONS_LOG.md`. Marca `G0`.

### 3. `E1 Pez Dorado` → `Gate G1`
- Corre `pmomo review docs/SPEC.md` y despacha un subagente **Pez Dorado** (`invoke_subagent` cero-contexto).
- Si devuelve `ISSUE:`, corrige `docs/SPEC.md` y lanza un nuevo Pez Dorado limpio hasta obtener `GOLDFISH SEAL: APPROVED` (máximo 3 intentos; si se agotan, aborta en `ESCALATED`). Estampa el sello y marca `G1`.

### 4. `E2 Worktree & DAG` → `Gate G2`
- Crea o verifica el worktree aislado de trabajo.
- Descompone el 100% de `docs/SPEC.md` en tareas atómicas (`docs/plans/plan.md`) con `Files`, `Depends on` y `Tests`.
- Ejecuta `pmomo dag` para construir las olas libres de conflicto y escribir `.agents/briefs/task-<id>.md`. Registra las tareas en `.agents/pmomo_state.json` y marca `G2`.

### 5. `E3 Escuadrón TDD Híbrido + Revisor por Tarea` → `Gate G3`
Procesa cada ola del DAG de forma determinista:
- **Olas sin archivos comunes:** despacha Workers concurrentes en paralelo usando `invoke_subagent` con `Workspace: "share"` (hasta `max_parallel_workers`). Si `share` falla por VCS no soportado, haz fallback a **`Workspace: "inherit"`** (seguro porque `pmomo dag` garantizó archivos disjuntos).
- **Olas con archivos compartidos o dependencias secuenciales:** despacha **1 Worker fresco por tarea** secuencialmente.
- **Reglas de cada Worker:** contrato `no-subagents`, propiedad exclusiva de archivos de su brief, ciclo TDD (`Red -> Green -> Refactor`) y entrega de `.agents/reports/task-<id>-report.md` (no commitear `.agents/reports/`, ya está en `.gitignore`).
- **Revisión obligatoria por tarea:** por cada Worker finalizado, invoca un **Subagente Revisor de Tarea** con `SPEC.md`, el brief y el diff real (`BASE..HEAD`). Solo cuando el Revisor aprueba y `pytest` pasa en verde en la rama de integración marca la tarea con `pmomo task <id> done --commit <sha>` (y usa `pmomo gate <G0..G5>` para avanzar gates y regenerar `docs/PROJECT_STATUS.md`). Completadas todas las olas, marca `G3`.

### 6. `E4 Certificación /momo-qa` → `Gate G4`
- Ejecuta la suite completa de tests (`pytest --cov`) y la certificación unificada `pmomo qa . --mode full`.
- Si se detectan hallazgos `P0`, vulnerabilidades SAST de severidad alta o secretos expuestos, lanza una tarea quirúrgica de subsanación y re-verifica. Confirmado `ok == True` y `0 P0`, marca `G4`.

### 7. `E5 Preparación de Entrega y Bitácora` → `Gate G5`
- Sincroniza `docs/PROJECT_STATUS.md` y `docs/DECISIONS_LOG.md`, verifica limpieza de `git status`, marca `G5` y registra el avance en el Segundo Cerebro si el conector `bitacora` está activo.
- Deja un resumen ejecutivo claro para cuando el usuario regrese indicando: commits generados, cobertura alcanzada, decisiones YAGNI tomadas y comando exacto para revisar e integrar la rama (o retomar con `/momo-vivo` si desea ajustes interactivos).
