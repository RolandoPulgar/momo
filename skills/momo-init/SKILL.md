---
name: momo-init
description: Inicializador inteligente /momo-init (pmomo init) — auto-detecta proyecto nuevo vs adopción de código existente, mapea AST sin sobrescribir archivos e inicializa .agents/pmomo_state.json.
---

# `/momo-init` — Inicialización Inteligente y Adopción AST

Activa este skill cuando el usuario invoque `/momo-init` o necesite poner un directorio nuevo o existente bajo gobierno de **`pmomo 2.1`**. Reemplaza y unifica los flujos antiguos de creación desde cero y adopción de proyectos legados.

---

## Procedimiento Operativo Paso a Paso

### Paso 1: Diagnóstico Rápido, Memoria Obsidian de Entrada y Directorio
1. **Memoria Obsidian de Entrada (antes de explorar archivos):** consulta el MCP `segundo-cerebro` (`listar_proyectos` y `ver_avances` del proyecto correspondiente) y filtra la salida con `momo cerebro digest` (o extrae únicamente los `Pendientes - [ ]` abiertos y las últimas 3 `Decisiones` en `<= 15` líneas) para recuperar el contexto histórico pagando ~150 tokens antes de abrir archivos del repo.
2. Ejecuta `momo init` sobre el directorio raíz del proyecto (o inspecciona si ya existe `.agents/pmomo_state.json`).
3. Verifica la disponibilidad básica de herramientas con `momo doctor` (confirmando que `git` esté operativo y que la configuración use defaults seguros en `localhost` o `pmomo.toml` sin IPs privadas ni secretos en texto plano).
4. **Si es un proyecto existente (*Brownfield*) y `graphify` está disponible:** usa `momo graph` / `graphify-out/` para consultar la arquitectura y relaciones de módulos evitando lecturas exploratorias masivas.

### Paso 2: Auto-Detección Dual (Greenfield vs. Brownfield)

#### Caso A — Proyecto Nuevo (*Greenfield*: sin código fuente previo)
Cuando el directorio no contiene módulos de código de aplicación:
1. Inicializa `git` si aún no es un repositorio y asegura un `.gitignore` higiénico (que excluya `.env`, `.env.*`, `__pycache__/`, `.venv/`, `node_modules/`, `.worktrees/` y `reports/`).
2. Genera la estructura documental base en `docs/`:
   - `docs/PRD.md` (plantilla concisa de objetivos y métricas).
   - `docs/ARCHITECTURE.md` (mapa inicial de componentes y contratos).
   - `docs/SPEC.md` (plantilla de los 6 pilares del protocolo Elefante–Pez Dorado lista para completarse en `E0`).
3. Crea `.agents/pmomo_state.json` en `current_stage = 0` (`E0 Spec`), `mode = "vivo"` (o `"solo"` si el usuario lo solicitó explícitamente) y sincroniza automáticamente `docs/PROJECT_STATUS.md`.

#### Caso B — Proyecto Existente (*Brownfield*: código detectado)
Cuando se detectan archivos de código fuente existentes (`.py`, `.ts`, `.tsx`, `.js`, etc.):
1. **Regla Cero Destrucción:** **PROHIBIDO** sobrescribir código existente, tests previos o documentos `docs/PRD.md`, `docs/ARCHITECTURE.md` o `docs/SPEC.md` que el equipo ya haya redactado.
2. **Mapeo Estático AST:** analiza el árbol de directorios y el AST de los módulos existentes para inventariar paquetes, clases, funciones públicas, puntos de entrada CLI/API, frameworks detectados y cobertura actual en `tests/`.
3. **Generación Documental Asistida:** únicamente para los documentos faltantes en `docs/`, redacta borradores reales basados en la evidencia extraída del AST (evitando dejar marcadores vacíos si el comportamiento ya existe en código).
4. **Inicialización de Estado:** crea o carga `.agents/pmomo_state.json` registrando un span `init_adopt` con el resumen de archivos y símbolos detectados, y genera `docs/PROJECT_STATUS.md`.

### Paso 3: Higiene de Configuración y Dynamic Skill Discovery
1. Si el proyecto requiere conectores (`Gitea`, `Stirling-PDF`, `Segundo Cerebro`, `Ollama`), ofrece crear `pmomo.toml` a partir de `pmomo.example.toml` empleando placeholders `${VAR_NAME}` y nunca credenciales literales ni rutas de usuario del sistema operativo.
2. **No copies carpetas de skills al repositorio**; confía en el descubrimiento dinámico global de `pmomo 2.1`.

### Paso 4: Resumen y Enrutamiento al Usuario
Presenta un reporte breve con:
- Modo detectado (`Greenfield` o `Adopción AST`) y artefactos creados/preservados.
- Salida resumida de `momo status`.
- Siguiente acción recomendada según su disponibilidad:
  - Si se queda frente a la pantalla: continuar con **`/momo-vivo`**.
  - Si debe salir y dejar el avance autónomo: lanzar **`/goal /momo-solo`**.
  - Si solo desea auditar el estado actual de un proyecto adoptado: ejecutar **`/momo-qa`**.
