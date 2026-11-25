---
name: momo-vivo
description: Modo presencial paso a paso /momo-vivo (pmomo vivo) — orquesta las 6 etapas canónicas con el Escuadrón Multi-Agente Híbrido, pausas de aprobación humana en los Hard Gates y Hot Handoff hacia /momo-solo.
---

# `/momo-vivo` — Orquestación Presencial Paso a Paso

Activa este skill cuando el usuario invoque `/momo-vivo` (`pmomo vivo`) y esté presente para revisar avances y autorizar decisiones clave. Eres **El Director (Elefante)**: **tienes prohibido programar el proyecto completo en tu propio contexto**; debes coordinar el escuadrón y mantener sincronizado `.agents/pmomo_state.json` (`mode = "vivo"`).

---

## Preparación al Iniciar o Reanudar

1. Carga el estado actual ejecutando `pmomo vivo` o leyendo `.agents/pmomo_state.json` (`pmomo status`).
2. Si el proyecto venía de `/momo-solo`, ejecuta el cambio en caliente a `mode = "vivo"` (`switch_mode`), muestra al usuario qué etapas, olas y decisiones (`docs/DECISIONS_LOG.md`) se completaron en su ausencia y retoma desde `current_stage`.

---

## Las 6 Etapas Canónicas (Con Aprobación Humana en Gates)

### Etapa 0 (`E0`): Idea y Especificación Técnica → **Hard Gate `G0`**
1. Si `docs/SPEC.md` no existe o está en plantilla, conduce una entrevista socrática breve y enfocada (apoyándote en `idea` / `brainstorming` si aplica) para clarificar objetivo, líneas rojas, alcance, contratos de datos, casos borde y plan de pruebas.
2. Redacta `docs/SPEC.md` con las **6 secciones sustanciosas** (> 100 caracteres útiles cada una, cero marcadores `[COMPLETAR]`, `TODO`, `TBD` o `FIXME`, cero IPs privadas ni rutas de usuario).
3. **Pausa Presencial (`G0`):** presenta el resumen ejecutivo de `docs/SPEC.md` al usuario y solicita su aprobación antes de pasar al Pez Dorado. Al aprobar, registra `G0` en `.agents/pmomo_state.json`.

### Etapa 1 (`E1`): Linter EGM + Subagente Pez Dorado → **Hard Gate `G1`**
1. Ejecuta `pmomo review docs/SPEC.md` en terminal para verificar el cumplimiento estructural de los 6 pilares.
2. Invoca un subagente fresco **Pez Dorado** (`invoke_subagent`, sin historial de la conversación) pasándole el prompt adversario cero-contexto con el contenido de `docs/SPEC.md`.
3. **Circuit Breaker (`máx 3 rondas`):**
   - Si el Pez Dorado reporta bloqueos (`ISSUE:`), corrige `docs/SPEC.md` e invoca un nuevo Pez Dorado limpio (máximo 3 rondas).
   - Si tras 3 rondas no otorga `GOLDFISH SEAL: APPROVED`, detén el ciclo y escala las dudas puntuales al usuario.
4. Estampa el sello `GOLDFISH SEAL: APPROVED`, muestra el veredicto al usuario y registra `G1` avanzando a `current_stage = 2`.

### Etapa 2 (`E2`): Worktree Base + Plan Atómico + DAG → **Hard Gate `G2`**
1. Prepara un entorno aislado de integración (rama/worktree dedicado) cuando el cambio afecte código existente.
2. Redacta el plan atómico de tareas en `docs/plans/plan.md` declarando explícitamente para cada tarea: `Files`, `Depends on` y `Tests`, cubriendo el 100% de `docs/SPEC.md`.
3. Ejecuta `pmomo dag docs/plans/plan.md` para calcular las **Olas de Ejecución** libres de colisiones de archivos y generar los briefs quirúrgicos en `.agents/briefs/task-<id>.md`.
4. **Pausa Presencial (`G2`):** muestra al usuario la tabla de olas (qué tareas correrán en paralelo y cuáles en secuencia) y pide su OK para despachar el escuadrón. Registra `G2`.

### Etapa 3 (`E3`): Escuadrón Híbrido TDD + Revisor por Tarea → **Hard Gate `G3`**
Por cada ola planificada en el DAG:
1. **Despacho Híbrido de Workers:**
   - **Ola Paralela (`>= 2` tareas sin archivos comunes):** lanza los Workers en paralelo en el mismo turno con `invoke_subagent` usando `Workspace: "share"` (hasta `max_parallel_workers`). Si el repositorio local no soporta `share` (error de VCS desconocido), usa **`Workspace: "inherit"`** (seguro cuando `pmomo dag` verificó archivos disjuntos).
   - **Ola Secuencial (archivos compartidos o dependencias):** lanza **1 Worker con contexto fresco por tarea**, esperando su cierre antes del siguiente.
   - Cada Worker recibe únicamente la ruta de su brief `.agents/briefs/task-<id>.md`, opera bajo contrato **`no-subagents`**, aplica **TDD estricto (`Red -> Green -> Refactor`)** y entrega `.agents/reports/task-<id>-report.md` (nota: `.agents/reports/` está en `.gitignore`, no lo incluyas en commits).
2. **Subagente Revisor por Tarea (`Task Reviewer`):**
   - Al terminar cada Worker, invoca un subagente revisor limpio que coteja `docs/SPEC.md` + brief + diff (`BASE..HEAD`) + evidencia de tests.
   - Si rechaza la entrega, reenvía correcciones concretas al Worker (máximo `max_task_fix_rounds = 3`).
3. **Integración de Ola y Reporte Presencial:**
   - Fusiona los cambios aprobados de la ola, ejecuta `pytest` rápido de verificación, actualiza cada tarea con `pmomo task <id> done --commit <sha>` (y los gates con `pmomo gate <G0..G5>`) para mantener sincronizado `.agents/pmomo_state.json` y `docs/PROJECT_STATUS.md`, e informa el avance al usuario entre olas. Al completar todas las olas en verde, aprueba `G3`.

### Etapa 4 (`E4`): Certificación Unificada `/momo-qa` → **Hard Gate `G4`**
1. Despacha al **Subagente Certificador** (o ejecuta `/momo-qa` en modo `full`: `pmomo qa . --mode full`) sobre el árbol integrado junto con la suite completa de tests y cobertura.
2. Exige `ok == True`, `0 secretos expuestos` y `0 hallazgos P0`. Si aparece cualquier bloqueo, coordina su subsanación antes de avanzar.
3. **Pausa Presencial (`G4`):** presenta la calificación obtenida (`Score / Rating`) al usuario y marca `G4`.

### Etapa 5 (`E5`): Cierre, Documentación y `/bitacora` → **Hard Gate `G5`**
1. Verifica que `README.md`, `docs/ARCHITECTURE.md` y `docs/PROJECT_STATUS.md` reflejen fielmente la implementación final.
2. Solicita confirmación explícita del usuario para integrar en la rama principal / hacer push a Gitea, marca `G5` como completado e invoca el skill `bitacora` para persistir los aprendizajes en el Segundo Cerebro.

---

## Protocolo de *Hot Handoff* hacia `/momo-solo`

Si en cualquier momento de la sesión el usuario avisa que debe retirarse (por ejemplo: *"tengo que salir, sigue solo"* o `/goal sigue con /momo-solo`):
1. Guarda inmediatamente el progreso exacto en `.agents/pmomo_state.json` cambiando `mode` de `"vivo"` a `"solo"` (`switch_mode(project_dir, "solo", reason="user_stepped_away")`).
2. Transiciona sin reiniciar etapas ni repetir tareas `done` hacia las reglas de **`/momo-solo`**: sustituye las pausas humanas restantes por decisiones autónomas YAGNI registradas en `docs/DECISIONS_LOG.md` y continúa hasta dejar la rama certificada en verde lista para su regreso.
