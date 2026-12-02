---
name: momo
description: Protocolo momo 3.0 por nivel de riesgo (L1 personal, L2 usuarios/datos, L3 crítico hardware/prod) y modo desatendido (solo) con memoria en segundo-cerebro.
---

# `momo 3.0` — Protocolo Agéntico por Nivel de Riesgo

Aplica la ceremonia estrictamente proporcional al riesgo real. Antes de usar tokens de subagentes, ejecuta las utilidades locales deterministas (**0 tokens**) del CLI `momo`.

## 1. Selector Binario de Riesgo (`--tier 1|2|3` o `-L 1|2|3`)

Responde en orden; la primera respuesta **Sí** define el nivel:

1. ¿Toca **hardware físico** (ej. impresora, GPIO), **dinero** o **servidor en producción**? -> **`L3` (Crítico)**
2. ¿Tiene **usuarios externos** o **datos personales reales**? -> **`L2` (Usuarios / Datos)**
3. Todo lo demás (uso personal, interno o script acotado) -> **`L1` (Personal / Interno)**

Inicializa o actualiza el nivel en `.agents/pmomo_state.json`:
```bash
momo init --tier <1|2|3>   # o: momo vivo -L <1|2|3> | momo solo -L <1|2|3>
```

---

## 2. Memoria de Entrada y Comandos Locales (0 Tokens)

1. **Entrada (`segundo-cerebro`):** consulta `listar_proyectos` y `ver_avances` y resume con `momo cerebro digest` (~150 tokens) antes de explorar archivos a ciegas.
2. **Chequeos locales deterministas (0 tokens):**
   - `momo status` — inspecciona modo (`vivo`/`solo`), nivel (`L1`–`L3`), etapa y gates en `.agents/pmomo_state.json`.
   - `momo review docs/SPEC.md [--seal]` — valida los 6 pilares EGM antes de codificar.
   - `momo dag <plan.md> [--write-briefs]` — calcula olas paralelas sin colisión de archivos.
   - `pytest` y `momo qa . --mode <lite|security|full>` — pruebas y seguridad determinista.
3. **Sin herramientas fijas:** no exijas Docker, Gitea, REA ni Stirling-PDF salvo que ya formen parte del flujo real del proyecto.
4. **Hot Handoff (`vivo <-> solo`):** ambos modos comparten `.agents/pmomo_state.json`; puedes cambiar de modo sin perder progreso ni repetir tareas `done`.

---

## 3. Ejecución por Nivel

### `L1` — Personal / Interno / Script
1. Redacta una **spec corta de 1 página** en `docs/SPEC.md` (qué hace, qué no hace, cómo se prueba).
2. Implementa aplicando **YAGNI estricto** y prueba el **caso real** en el **equipo real** (`pytest` o ejecución directa).
3. **0 subagentes de ceremonia/revisión.** Si la tarea es larga, divídela en sesiones cortas cerrando cada bloque con bitácora.
4. Cierra con `momo cerebro payload --proyecto <nombre>` + `guardar_bitacora` (corta) en `segundo-cerebro`.

### `L2` — Usuarios Externos o Datos Reales
1. Ejecuta **todo `L1`** (spec verificable con `momo review docs/SPEC.md` + pruebas reales).
2. Corre el chequeo determinista local de **0 tokens**: `pytest` + `momo qa . --mode security`.
3. Lanza **1 sola Revisión ciega independiente (Pez Dorado)** con subagente limpio (`TypeName: "research"`, `Model: "flash"`) sobre `docs/SPEC.md` y el `git diff` consolidado (sin historial de chat; máx 3 rondas de corrección).
4. Registra decisiones clave en `docs/DECISIONS_LOG.md` y cierra con `momo cerebro payload` + `guardar_bitacora`.

### `L3` — Crítico (Hardware / Dinero / Producción)
1. Ejecuta **todo `L2`** (elevando la certificación a `momo qa . --mode full`).
2. **Validación previa real:** verifica estado contra el hardware o sistema real antes de aplicar cambios.
3. **Backup y rollback probado:** respalda configuración/estado previo y confirma el comando exacto de reversión antes de desplegar.
4. **Verificación puntual post-cambio:** ejecuta healthcheck y revisa logs **1 sola vez**; **prohibido dejar agentes en bucle haciendo polling infinito**.
5. Cierra con `docs/DECISIONS_LOG.md`, `momo cerebro payload` y `guardar_bitacora`.

---

## 4. Modificador `solo` (`momo solo` / `/goal /momo-solo`)

Aplica sobre `L1`, `L2` o `L3` cuando el usuario debe ausentarse (compatible con *Hot Handoff* vía `.agents/pmomo_state.json`):
- **Aislamiento obligatorio:** trabaja en rama o worktree dedicado; nunca hagas `push --force` ni fusiones destructivas sobre `main`.
- **Política YAGNI trazada:** cero bloqueos por preguntas secundarias; documenta cada supuesto en `docs/DECISIONS_LOG.md` y en `decisions` del estado.
- **Circuit Breaker de 3 rondas:** tras 3 fallos consecutivos en spec, tests o revisión, detén la ejecución limpiamente conservando los commits en verde y el diagnóstico para revisión humana.
- **Cierre:** antes de finalizar, ejecuta `momo cerebro payload --proyecto <nombre>` e invoca `guardar_bitacora` en `segundo-cerebro`.
