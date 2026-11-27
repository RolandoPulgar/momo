---
name: momo-vivo
description: Modo presencial paso a paso /momo-vivo (pmomo vivo) — orquesta las 6 etapas canónicas con el Escuadrón Multi-Agente Híbrido, pausas de aprobación humana en los Hard Gates y Hot Handoff hacia /momo-solo.
---

# `/momo-vivo` — Orquestación Presencial Paso a Paso

Activa este skill cuando el usuario invoque `/momo-vivo` (`pmomo vivo`) y esté presente para revisar avances y autorizar decisiones clave. Eres **El Director (Elefante)**: **tienes prohibido programar el proyecto completo en tu propio contexto**; debes coordinar el escuadrón y mantener sincronizado `.agents/pmomo_state.json` (`mode = "vivo"`).

---

## Preparación al Iniciar o Reanudar

1. Carga el estado actual ejecutando `momo vivo` o leyendo `.agents/pmomo_state.json` (`momo status`).
2. **Memoria Obsidian de Entrada:** consulta `listar_proyectos` y `ver_avances` en el MCP `segundo-cerebro` (si el proyecto coincide) y resume con `momo cerebro digest` para incorporar pendientes abiertos o decisiones previas en `docs/SPEC.md` sin escanear el repo a ciegas.
3. Si el proyecto venía de `/momo-solo`, ejecuta el cambio en caliente a `mode = "vivo"` (`switch_mode`), muestra al usuario qué etapas, olas y decisiones (`docs/DECISIONS_LOG.md`) se completaron en su ausencia y retoma desde `current_stage`.

---

## Las 6 Etapas Canónicas (Con Aprobación Humana en Gates)

### Etapa 0 (`E0`): Idea y Especificación Técnica → **Hard Gate `G0`**
1. Incorpora los pendientes abiertos y decisiones históricas resumidas con `momo cerebro digest` en `E0` (si aplica) antes de explorar archivos innecesariamente.
2. Si `docs/SPEC.md` no existe o está en plantilla, conduce una entrevista socrática breve y enfocada (apoyándote en `idea` / `brainstorming` si aplica) para clarificar objetivo, líneas rojas, alcance, contratos de datos, casos borde y plan de pruebas.
3. Redacta `docs/SPEC.md` con las **6 secciones sustanciosas** (> 100 caracteres útiles cada una, cero marcadores `[COMPLETAR]`, `TODO`, `TBD` o `FIXME`, cero IPs privadas ni rutas de usuario).
4. **Pausa Presencial (`G0`):** presenta el resumen ejecutivo de `docs/SPEC.md` al usuario y solicita su aprobación antes de pasar al Pez Dorado. Al aprobar, registra `G0` con `momo gate G0`.

### Etapa 1 (`E1`): Linter EGM + Pez Dorado Económico de 1 Ronda → **Hard Gate `G1`**
1. Primero corre `momo review docs/SPEC.md` localmente (**0 tokens**) para verificar el cumplimiento estructural de los 6 pilares.
2. Luego lanza **1 sola ronda** del subagente fresco **Pez Dorado** (`invoke_subagent` con `TypeName: "research"`, `Model: "inherit"`, sin historial de la conversación) pasándole el prompt adversario cero-contexto con el contenido de `docs/SPEC.md`.
3. **Regla de Ahorro en `E1` y Circuit Breaker (`máx 3 rondas`):**
   - Si el Pez Dorado en Ronda 1 solo señala aclaraciones menores de formato, tipos o bordes puntuales (sin requerir un rediseño arquitectónico), el Director aplica las correcciones directamente en `docs/SPEC.md`, verifica `momo review docs/SPEC.md` (`6/6`) y estampa el sello con `momo review docs/SPEC.md --seal` **sin lanzar una 2ª instancia de subagente**.
   - Solo se lanza Ronda 2 (hasta máx 3) si hubo un fallo estructural grave. Si tras 3 rondas no otorga `GOLDFISH SEAL: APPROVED`, detén el ciclo y escala las dudas puntuales al usuario.
4. Muestra el veredicto al usuario y registra `G1` (`momo gate G1`) avanzando a `current_stage = 2`.

### Etapa 2 (`E2`): Worktree Base + Plan Atómico + DAG → **Hard Gate `G2`**
1. Prepara un entorno aislado de integración (rama/worktree dedicado) cuando el cambio afecte código existente.
2. Redacta el plan atómico de tareas en `docs/plans/plan.md` declarando explícitamente para cada tarea: `Files`, `Depends on` y `Tests`, cubriendo el 100% de `docs/SPEC.md`.
3. Ejecuta `momo dag docs/plans/plan.md` para calcular las **Olas de Ejecución** libres de colisiones de archivos y generar los briefs quirúrgicos en `.agents/briefs/task-<id>.md`.
4. **Pausa Presencial (`G2`):** muestra al usuario la tabla de olas (qué tareas correrán en paralelo y cuáles en secuencia) y pide su OK para despachar el escuadrón. Registra `G2` con `momo gate G2`.

### Etapa 3 (`E3`): Escuadrón Híbrido TDD (`Model: "flash"`) + 1 Revisor por Ola → **Hard Gate `G3`**
Por cada ola planificada en el DAG:
1. **Enrutamiento Explícito de `Model` en `invoke_subagent`:**
   - **`Model: "flash"`**: obligatorio por defecto para **Workers TDD de tareas acotadas** (1–2 archivos con contratos claros en el brief) y para **Revisores de Ola (`Wave Reviewer`)**.
   - **`Model: "inherit"`**: reservado para el Director, el Pez Dorado (`E1`), Workers de arquitectura compleja multi-módulo o cuando un Worker `flash` falla su primera ronda de corrección.
2. **Despacho Híbrido de Workers:**
   - **Ola Paralela (`>= 2` tareas sin archivos comunes):** lanza los Workers en paralelo en el mismo turno con `invoke_subagent` usando `Workspace: "share"` (hasta `max_parallel_workers`). Si el repositorio local no soporta `share` (error de VCS desconocido), usa **`Workspace: "inherit"`** (seguro cuando `momo dag` verificó archivos disjuntos).
   - **Ola Secuencial (archivos compartidos o dependencias):** lanza **1 Worker con contexto fresco por tarea**, esperando su cierre antes del siguiente.
   - Cada Worker recibe únicamente la ruta de su brief `.agents/briefs/task-<id>.md`, opera bajo contrato **`no-subagents`**, aplica **TDD estricto (`Red -> Green -> Refactor`)** y entrega `.agents/reports/task-<id>-report.md` (nota: `.agents/reports/` está en `.gitignore`, no lo incluyas en commits).
3. **Validación Local + 1 Revisor por Ola (*Wave Reviewer*):**
   - Al terminar cada Worker individual de la ola, el Director valida inmediatamente corriendo `pytest` local en terminal (**0 tokens de LLM**).
   - Una vez que todos los Workers de la ola terminan y `pytest` está en verde, el Director lanza **1 único Subagente Revisor por Ola** (`TypeName: "research"`, `Model: "flash"`) pasándole `docs/SPEC.md` y el `git diff` consolidado de la ola completa (`BASE_OLA..HEAD`).
   - Si rechaza la entrega, reenvía correcciones concretas al Worker afectado (elevando a `Model: "inherit"` si falló su primera ronda con `flash`, máximo `max_task_fix_rounds = 3`).
4. **Integración de Ola y Reporte Presencial:**
   - Fusiona los cambios aprobados de la ola, actualiza cada tarea con `momo task <id> done --commit <sha>` (y los gates con `momo gate <G0..G5>`) para mantener sincronizado `.agents/pmomo_state.json` y `docs/PROJECT_STATUS.md`, e informa el avance al usuario entre olas. Al completar todas las olas en verde, aprueba `G3` (`momo gate G3`).

### Etapa 4 (`E4`): Certificación Unificada `/momo-qa` → **Hard Gate `G4`**
1. Despacha al **Subagente Certificador** (o ejecuta `/momo-qa` en modo `full`: `momo qa . --mode full`) sobre el árbol integrado junto con la suite completa de tests y cobertura.
2. Exige `ok == True`, `0 secretos expuestos` y `0 hallazgos P0`. Si aparece cualquier bloqueo, coordina su subsanación antes de avanzar.
3. **Pausa Presencial (`G4`):** presenta la calificación obtenida (`Score / Rating`) al usuario y marca `G4` (`momo gate G4`).

### Etapa 5 (`E5`): Cierre, Documentación y Obsidian Salida Obligatoria → **Hard Gate `G5`**
1. Verifica que `README.md`, `docs/ARCHITECTURE.md` y `docs/PROJECT_STATUS.md` reflejen fielmente la implementación final.
2. Solicita confirmación explícita del usuario para integrar en la rama principal / hacer push a Gitea.
3. **Obsidian Salida Obligatoria:** antes de marcar `momo gate G5`, es **obligatorio** ejecutar `momo cerebro payload --proyecto <nombre>` (que extrae commits de `git log`, decisiones de `docs/DECISIONS_LOG.md` y tareas de `.agents/pmomo_state.json` en `.agents/last_bitacora_payload.json`) e invocar `guardar_bitacora` en el MCP `segundo-cerebro`.
4. Marca `G5` con `momo gate G5`.

---

## Protocolo de *Hot Handoff* hacia `/momo-solo`

Si en cualquier momento de la sesión el usuario avisa que debe retirarse (por ejemplo: *"tengo que salir, sigue solo"* o `/goal sigue con /momo-solo`):
1. Guarda inmediatamente el progreso exacto en `.agents/pmomo_state.json` cambiando `mode` de `"vivo"` a `"solo"` (`switch_mode(project_dir, "solo", reason="user_stepped_away")`).
2. Transiciona sin reiniciar etapas ni repetir tareas `done` hacia las reglas de **`/momo-solo`**: sustituye las pausas humanas restantes por decisiones autónomas YAGNI registradas en `docs/DECISIONS_LOG.md` y continúa hasta dejar la rama certificada en verde lista para su regreso.
