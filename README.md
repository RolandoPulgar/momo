# `pmomo 2.0` — Arquitectura Multi-Agente Híbrida & Protocolo EGM

Framework modular de ingeniería agéntica en Python (`>= 3.12`) que coordina **escuadrones de subagentes especializados**, valida especificaciones bajo el protocolo adversario **Elefante–Pez Dorado (EGM)**, permite cambiar en caliente entre modo presencial y autónomo (**Hot Handoff**) y certifica seguridad, cumplimiento **Ley 21.719** y **Preflight de 3 Actores** en un solo motor.

---

## Instalación Rápida (< 5 minutos)

```bash
# 1. Clonar e instalar en modo editable con herramientas de desarrollo y pruebas
pip install -e ".[dev]"

# (Opcional) Soporte local extendido para manipulación de PDFs
pip install -e ".[dev,pdf]"

# 2. Configurar endpoints opcionales (defaults seguros apuntan a localhost)
cp pmomo.example.toml pmomo.toml

# 3. Verificar salud del entorno, git y conectores
pmomo doctor

# 4. Ejecutar linter, pruebas y auto-auditoría
ruff check src/ tests/
pytest tests/ -v --cov=pmomo --cov-fail-under=75
pmomo review docs/SPEC.md
pmomo qa src/ --mode security --self
```

---

## Familia de Flujos Operativos `momo-*`

`pmomo 2.0` simplifica toda la experiencia en **4 flujos principales** disponibles tanto como skills de agente (`/momo-*`) como en la CLI (`pmomo <subcomando>`):

| Skill / Comando CLI | Modo | Propósito Principal |
|---------------------|------|---------------------|
| **`/momo-init`** (`pmomo init`) | Inicialización / Adopción | Auto-detecta si el directorio es un proyecto nuevo (*greenfield*) o si ya posee código (*brownfield*), mapea su AST sin sobrescribir archivos e inicializa `.agents/pmomo_state.json`. |
| **`/momo-vivo`** (`pmomo vivo`) | Presencial (Paso a Paso) | Orquesta las 6 etapas canónicas mostrando el dictamen del Pez Dorado, el grafo DAG de olas y solicitando aprobación humana en cada Hard Gate clave. |
| **`/momo-solo`** (`pmomo solo`) | Desatendido (Autónomo) | Ideal junto a `/goal /momo-solo`. Ejecuta las mismas 6 etapas sin bloqueos por preguntas (registra decisiones YAGNI en `docs/DECISIONS_LOG.md`), aplica *Circuit Breakers* de 3 rondas y deja la rama probada en verde lista para revisión. |
| **`/momo-qa`** (`pmomo qa`) | Certificación Unificada | Reúne auditoría de secretos, SAST/OWASP, entropía binaria REA, datos sintéticos Ley 21.719 (RUT Módulo 11) y Preflight de 3 Actores (`--mode lite\|security\|preflight\|full`). |

**Comandos auxiliares de diagnóstico y control:**
- `pmomo review docs/SPEC.md` — Valida los 6 pilares estructurales EGM y el sello `GOLDFISH SEAL: APPROVED`.
- `pmomo dag docs/plans/plan.md` — Calcula olas paralelas sin colisión de archivos y genera `.agents/briefs/task-<id>.md`.
- `pmomo status` — Muestra etapa actual, modo activo (`vivo` / `solo`), Hard Gates superados y avance de tareas.
- `pmomo doctor` — Comprueba disponibilidad de `git`, binarios opcionales y servicios HTTP configurados.

---

## Cambio de Marcha en Caliente (*Hot Handoff*)

`/momo-vivo` y `/momo-solo` operan sobre la **misma máquina de 6 etapas** y el **mismo estado transaccional** (`.agents/pmomo_state.json`), permitiendo alternar en cualquier momento según tu disponibilidad de tiempo:

```mermaid
flowchart LR
    INIT["🌱 /momo-init"] --> VIVO["👀 /momo-vivo (Presencial paso a paso)"]
    INIT --> SOLO["🚀 /momo-solo (Autónomo desatendido)"]
    VIVO <-->|"Hot Handoff (.agents/pmomo_state.json)"| SOLO
    VIVO --> QA["🛡️ /momo-qa (Gatekeeper 100/100)"]
    SOLO --> QA
```

- **De presencial a autónomo:** si estás en `/momo-vivo` y necesitas salir, invoca `/goal sigue con /momo-solo` (o `pmomo solo`); el Director conserva `current_stage`, `gates_passed` y tareas completadas, retomando exactamente en la ola pendiente.
- **De autónomo a presencial:** al regresar, consulta `pmomo status` o retoma el control interactivo con `/momo-vivo`.

---

## Escuadrón Multi-Agente Híbrido

En `pmomo 2.0`, el agente principal (**El Director / Elefante**) tiene **prohibido programar todo el proyecto en su propia ventana de contexto**. En su lugar, coordina subagentes efímeros con responsabilidades estrictamente separadas:

```mermaid
flowchart TD
    E0["E0: Especificación Técnica (docs/SPEC.md)"] --> E1["E1: 🐟 Subagente Pez Dorado (Zero-Context + Circuit Breaker 3x)"]
    E1 -->|"GOLDFISH SEAL: APPROVED"| E2["E2: 🐘 Director calcula DAG de conflictos (pmomo dag)"]
    E2 --> E3{"E3: ¿Archivos disjuntos en la ola?"}
    E3 -->|"Sí (0 colisiones)"| PAR["🐝 Workers Paralelos (Workspace: share + TDD)"]
    E3 -->|"No (archivos comunes / deps)"| SEQ["🐝 Worker Secuencial (Contexto fresco + TDD)"]
    PAR --> REV["🔍 Subagente Revisor por Tarea (SPEC + Brief + Diff)"]
    SEQ --> REV
    REV --> E4["E4: 🛡️ Subagente Certificador (/momo-qa --full)"]
    E4 --> E5["E5: Integración limpia, PROJECT_STATUS.md y /bitacora"]
```

---

## Configuración sin Hardcode (`pmomo.toml` y Variables `PMOMO_*`)

Ninguna IP de red privada ni credencial se escribe en el código. `pmomo` aplica la precedencia `Variables PMOMO_* > pmomo.toml > Defaults seguros en localhost`:

```toml
[services]
gitea_url = "http://localhost:3001"
stirling_pdf_url = "http://localhost:8088"
stirling_pdf_key = "${STIRLING_PDF_API_KEY}"
segundo_cerebro_url = "http://localhost:8765/mcp"
ollama_url = "http://localhost:11434"

[orchestration]
max_goldfish_rounds = 3
max_task_fix_rounds = 3
max_parallel_workers = 4
```

Consulta la documentación detallada en [`docs/PRD.md`](docs/PRD.md), [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) y [`docs/SPEC.md`](docs/SPEC.md).
