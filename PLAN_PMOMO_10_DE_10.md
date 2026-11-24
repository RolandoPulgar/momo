# Plan Maestro: pmomo 2.0 → 10/10 (Edición Multi-Agente & Comandos `momo-*`)

> **Objetivo:** Evolucionar `pmomo` del **7.5/10** actual a un **10/10 real** en ingeniería de software y orquestación agéntica: comandos cortos e intuitivos (`momo-*`), **dos modos según tu tiempo de permanencia** (`/momo-vivo` vs. `/momo-solo` con cambio en caliente) y un **Escuadrón Multi-Agente Híbrido** donde el agente principal dirige y despacha programadores/revisores efímeros en lugar de programar solo de principio a fin.

> [!IMPORTANT]
> Este documento consolida: (1) la auditoría directa sobre `C:\Users\rpulg\proyectopmomo\pmomo.py` (1.685 líneas) y los skills globales actuales, (2) patrones de producción de `obra/superpowers` (`subagent-driven-development`, `dispatching-parallel-agents`, `using-git-worktrees`), Anthropic, LangGraph y OpenTelemetry, y (3) la corrección de los **7 puntos ciegos técnicos** detectados en la revisión arquitectónica.

---

## 1. Radiografía Honesta del Estado Actual

```mermaid
xychart-beta
    title "pmomo — Score por Dimensión (actual vs. objetivo 2.0)"
    x-axis ["Arquit.", "EGM", "MultiAgente", "Testing", "CI-CD", "Config", "Observ.", "Skills-UX"]
    y-axis "Score" 0 --> 10
    bar [9, 8, 3, 2, 2, 3, 2, 6]
    line [10, 10, 10, 9, 9, 10, 9, 10]
```

| Dimensión | Actual | Objetivo | Brecha Real Detectada en Código |
|-----------|:------:|:--------:|---------------------------------|
| **Arquitectura (7 capas → 3 pilares)** | 9 | 10 | Capas 1, 3, 6 y 7 son descriptivas; conviene operar sobre 3 pilares ejecutables |
| **Protocolo EGM (Elefante–Pez Dorado)** | 8 | 10 | `review_spec_file()` en `pmomo.py` solo hace `in content` estático (aprueba plantillas vacías) y no tiene *circuit breaker* |
| **Ejecución Multi-Agente** | 3 | 10 | Un solo agente carga todo el contexto de principio a fin; `orchestrate_project()` en CLI es secuencial y no despacha trabajadores |
| **Testing de `pmomo` sobre sí mismo** | 2 | 9 | Exige TDD estricto a proyectos hijos pero `proyectopmomo/tests/` no tiene unit tests del motor |
| **CI/CD automatizado en LAN** | 2 | 9 | Deploy manual; requiere Gitea Actions con `act_runner` local (un runner en la nube no alcanza `192.168.31.*`) |
| **Configuración, Portabilidad y Secretos** | 3 | 10 | IPs fijas, rutas Windows (`graphify.exe`, `inkscape.com`), `curl.exe` (rompe en Linux), API key de Stirling-PDF en texto plano y código de negocio RJR mezclado en la raíz |
| **Estado y Observabilidad** | 2 | 9 | Estado fragmentado en 4 archivos distintos; sin trazas estructuradas ni reanudación limpia |
| **UX de Comandos y Skills** | 6 | 10 | Nombres largos y duplicados (`pmomo-orchestrator`, `pmomo-goal`, 3 `preflight` distintos, orden inconsistente de fases) |

---

## 2. Nuevo Diseño de Experiencia: Familia `momo-*` y Modos de Permanencia

### 2.1 Vocabulario Único y Acotado (Adiós a los nombres largos)

Se reemplazan los nombres extensos y redundantes por **4 comandos operativos claros** (tanto en chat `/momo-*` como en CLI `pmomo <verbo>`), evitando cualquier colisión con los comandos nativos `/goal` o `/plan` de Antigravity:

| Nuevo Skill / Comando CLI | Reemplaza a | Qué hace exactamente |
| :--- | :--- | :--- |
| **`/momo-init`** (`pmomo init`) | `pmomo init` + `pmomo new` + `pmomo-adopt` | **Inicializador Inteligente:** auto-detecta si la carpeta está vacía (crea estructura + repo Gitea opcional) o si **ya tiene código** (mapea AST, genera `PRD/ARCHITECTURE/SPEC` base e inocula reglas sin sobrescribir). |
| **`/momo-vivo`** (`pmomo vivo`) | `pmomo-orchestrator` | **Modo Presencial (Paso a Paso):** para cuando estás frente a la pantalla. Entrevista socrática en Fase 0, te muestra el veredicto del Pez Dorado, el grafo de agentes y pide tu OK en los Gates clave. |
| **`/momo-solo`** (`pmomo solo`) | `pmomo-goal` | **Modo Desatendido (Sales y sigue solo):** ideal junto a `/goal /momo-solo`. Cero bloqueos por preguntas: decide bajo criterio YAGNI registrando todo en `docs/DECISIONS_LOG.md`, despacha el escuadrón en un worktree aislado y deja todo probado en verde esperando tu revisión al regresar. |
| **`/momo-qa`** (`pmomo qa`) | `preflight` + `pmomo-preflight` + `pmomo-orchestrator-hitos-457` + `pmomo audit` | **Certificación Unificada:** agrupa seguridad (secretos, OWASP, Ley 21719, REA) y Preflight (3 actores + E2E). Soporta `--lite` (rápido), `--security` (solo auditoría) y `--full` (pipeline completo). |

Comandos auxiliares de CLI que se mantienen cortos: `pmomo doctor`, `pmomo review`, `pmomo status`.

### 2.2 Mismo Motor + Cambio de Marcha en Caliente (*Hot Handoff*)

`/momo-vivo` y `/momo-solo` **NO son dos pipelines distintos**: ejecutan exactamente las **mismas 6 etapas en el mismo orden** y leen/escriben el **mismo archivo de estado único** (`.agents/pmomo_state.json`). Solo cambia la **Política de Intervención Humana**:

```mermaid
flowchart LR
    V["👀 /momo-vivo (Estás presente)"] <-->|"Hot Handoff via .agents/pmomo_state.json"| S["🚀 /momo-solo (Tienes que salir)"]
```

- **Si estás en `/momo-vivo` y tienes que salir a mitad de camino:** escribes `/goal sigue con /momo-solo` y el Director retoma exactamente en la tarea pendiente sin repetir pasos.
- **Si dejaste `/momo-solo` y vuelves antes de que termine:** puedes inspeccionar con `pmomo status` o retomar el control interactivo en el siguiente Gate con `/momo-vivo --resume`.

---

## 3. Arquitectura de Ejecución: Escuadrón Multi-Agente Híbrido

> [!IMPORTANT]
> **Regla de Oro de `pmomo 2.0`:** El agente principal (**El Director / Elefante**) **TIENE PROHIBIDO** programar el proyecto de principio a fin en su propia ventana de contexto. Su trabajo es diseñar, partir el trabajo, despachar subagentes frescos, verificar sus entregas e integrar.

### 3.1 Roles del Escuadrón

1. **🐘 El Director (Agente Principal):**
   - Mantiene su contexto liviano (solo lee especificaciones, resúmenes y `.agents/pmomo_state.json`).
   - Construye el plan atómico y ejecuta un **Escaneo de Conflictos de Archivos (DAG)** para decidir qué tareas corren en paralelo y cuáles en secuencia.
   - Nunca pega el historial de la sesión en los prompts de los trabajadores: entrega **briefs quirúrgicos en archivos** (`.agents/briefs/task-N.md`).
2. **🐟 Agente Pez Dorado (`Zero-Context Spec Reviewer`):**
   - Subagente efímero invocado sin historial de chat (`invoke_subagent`) en la Etapa 1.
   - Audita `docs/SPEC.md` buscando vacíos, contradicciones, riesgos de seguridad y casos borde antes de que exista una sola línea de código.
3. **🐝 Agentes Programadores (`Worker Coders` — Híbrido Paralelo / Secuencial):**
   - **Modo Paralelo (Worktrees compartidos `Workspace: "share"` o `run_workflow`):** cuando 2 o más tareas tocan módulos independientes sin archivos en común (ej. *Módulo API* + *Módulo UI* + *Conector CLI*), el Director despacha varios programadores **al mismo tiempo**, cada uno aislado en su copia de trabajo haciendo TDD estricto (`Red → Green → Refactor`).
   - **Modo Secuencial con Contexto Fresco:** cuando las tareas tocan archivos compartidos o dependen del output anterior, despacha **1 subagente nuevo por tarea**, evitando contaminar el contexto entre la tarea 1 y la tarea 8.
   - **Contrato No-Subagents para Workers:** ningún programador lanza sus propios revisores; solo programa, corre sus tests, hace commit atómico y escribe `.agents/reports/task-N.md`.
4. **🔍 Agente Revisor de Tarea (`Task Reviewer`):**
   - Por cada tarea entregada por un Programador, el Director despacha un subagente revisor limpio que recibe únicamente el `brief`, el `report` y el archivo `diff` (`BASE..HEAD`).
   - Verifica cumplimiento estricto de `SPEC.md` + calidad de tests antes de que el Director integre o marque la tarea como completada.
5. **🛡️ Agente Certificador (`QA & Security Gatekeeper`):**
   - En la Etapa 4, un subagente independiente ejecuta la suite integrada completa y `/momo-qa --full` sobre la rama unificada.

### 3.2 Pipeline Canónico de 6 Etapas (Idéntico para `/momo-vivo` y `/momo-solo`)

```mermaid
flowchart TD
    E0["Etapa 0: Idea y Spec (/idea + brainstorming)"] --> G0{"Gate 0: SPEC.md completa"}
    G0 --> E1["Etapa 1: Linter CLI + Subagente Pez Dorado"]
    E1 --> G1{"Gate 1: GOLDFISH SEAL (máx 3 rondas)"}
    G1 -->|3 fallos| ESC["Circuit Breaker: Escalar a humano"]
    G1 -->|APPROVED| E2["Etapa 2: Worktree base + Plan Atómico + DAG de Conflictos"]
    E2 --> G2{"Gate 2: 100% Spec mapeada a tareas"}
    G2 --> E3{"Etapa 3: ¿Tareas independientes?"}
    E3 -->|"Sí (sin archivos comunes)"| P["Despacho Paralelo (N Workers en share worktrees)"]
    E3 -->|"No (archivos compartidos)"| S["Despacho Secuencial (1 Worker fresco por tarea)"]
    P --> R["Subagente Revisor por Tarea (Spec + Diff)"]
    S --> R
    R --> G3{"Gate 3: Todas las tareas e integración en verde"}
    G3 --> E4["Etapa 4: Subagente Certificador (/momo-qa --full)"]
    E4 --> G4{"Gate 4: Exit code 0 + 0 hallazgos P0"}
    G4 --> E5["Etapa 5: Merge/Ready, Docs, Gitea y /bitacora"]
```

---

## 4. Plan de Ejecución por Fases (4 Semanas + Pre-requisito Día 0)

### Pre-requisito Operativo (Día 0 — Fuera del score del repositorio)
> *Separado de la ingeniería del paquete Python para no acoplar la calidad de `pmomo` al estado puntual del homelab.*

- **Limpieza de contenedores zombi (~4 GB RAM liberados):**
  - Servidor `.41`: bajar stack `dify` (~2 GB) y auditar uso de `condo-*`, `autogpt_*`, `supabase_*`.
  - Servidor `.175`: bajar stack `twenty-crm` (~1.06 GB).
- **Rotación de credencial expuesta:** regenerar la API key de Stirling-PDF (actualmente en texto plano en `pmomo.py` líneas 876 y 1182) y eliminar `pmomo.py.bak`.
- **Healthchecks Docker:** agregar `healthcheck` nativo a los `compose.yml` de Gitea y Stirling-PDF.

---

### Fase 1: Fundaciones, Desacoplamiento y Tests (Semana 1)
#### Prioridad: 🔴 Crítica — `pmomo` practica lo que predica

#### 1.1 Externalizar configuración y lograr portabilidad Windows + Linux
- Crear `pmomo.toml` + `pydantic-settings` (con override por variables de entorno) como única fuente de verdad:
  ```toml
  [services]
  gitea_url = "http://localhost:3001"
  stirling_pdf_url = "http://localhost:8088"
  stirling_pdf_key = "${STIRLING_PDF_API_KEY}"
  segundo_cerebro_url = "http://localhost:8765/mcp"
  ollama_url = "http://localhost:11434"

  [paths]
  graphify_bin = "graphify"   # resuelto con shutil.which()
  inkscape_bin = "inkscape"   # resuelto con shutil.which()

  [orchestration]
  max_goldfish_rounds = 3
  max_task_fix_rounds = 3
  max_parallel_workers = 3
  ```
- **Eliminar `curl.exe`** en `generate_pdf()` y usar `httpx` o `urllib` estándar para que funcione idéntico en Windows y en `/opt/pmomo` (Linux).
- **Eliminar bloque muerto de Twenty CRM** en `doctor()`.
- **Desacoplar código de negocio RJR:** mover `mcp_rjr_presupuestos.py` y `rjr_client.py` a su propio repositorio/plugin (`rjr-presupuestos-mcp`), dejando `pmomo` 100% agnóstico del dominio.

#### 1.2 Empaquetado modular (`pyproject.toml`)
Refactorizar el monolito de 80 KB en módulos cohesivos y testeables:
```text
proyectopmomo/
├── pyproject.toml
├── pmomo.example.toml
├── src/
│   └── pmomo/
│       ├── __init__.py
│       ├── cli.py           # Comandos: init, vivo, solo, qa, review, status, doctor
│       ├── config.py        # pydantic-settings + pmomo.toml + shutil.which
│       ├── init_adopt.py    # Auto-detección proyecto vacío vs existente (/momo-init)
│       ├── state.py         # Fuente única: .agents/pmomo_state.json + spans UTC
│       ├── dag.py           # Escaneo de archivos por tarea para despacho paralelo vs secuencial
│       ├── egm.py           # Linter estructural de SPEC.md + cliente opcional LLM review
│       ├── qa.py            # Unificación de audit (OWASP/Ley 21719/secretos) + preflight
│       ├── doctor.py        # Diagnóstico multiplataforma sin IPs fijas
│       └── mapper.py        # Mapeo AST / rutas / Graphify
└── tests/
    ├── conftest.py
    ├── test_config.py
    ├── test_init_adopt.py
    ├── test_state_handoff.py
    ├── test_dag_conflicts.py
    ├── test_egm_linter.py
    ├── test_qa_secrets.py
    └── test_doctor.py
```

#### 1.3 Suite de pruebas con `pytest` (Cobertura ≥ 75%)

| Test | Qué garantiza |
|------|---------------|
| `test_init_auto_detects_existing_code` | `pmomo init` ejecuta flujo de adopción si detecta código previo y no sobrescribe archivos existentes |
| `test_egm_rejects_blank_template` | `pmomo review --lint` devuelve `exit code != 0` si `SPEC.md` solo tiene la plantilla base o `TODO`s |
| `test_dag_groups_disjoint_tasks_parallel` | `dag.py` agrupa en paralelo tareas sin archivos en común y serializa las que colisionan |
| `test_state_hot_handoff_vivo_to_solo` | `.agents/pmomo_state.json` conserva etapa, tareas completadas y commits al cambiar de modo `vivo` a `solo` |
| `test_qa_detects_exposed_secrets` | `pmomo qa --security` detecta API keys hardcodeadas e IPs prohibidas |
| `test_doctor_all_offline_graceful` | `pmomo doctor` termina limpio y reporta estado degradado cuando ningún servicio remoto responde |
| `test_pdf_client_cross_platform` | El cliente de Stirling-PDF construye peticiones multipart en Python puro sin invocar `curl.exe` |

---

### Fase 2: Estado Unificado y Motor EGM Real (Semana 2)
#### Prioridad: 🔴 Alta — Habilita el *Hot Handoff* y los Hard Gates reales

#### 2.1 Fuente única de estado (`.agents/pmomo_state.json`)
Se eliminan los 4 archivos competidores (`checkpoints.json`, `GOAL_STATE.json`, `orchestration_trace.json` suelto y `PROJECT_STATUS.md` manual). Todo converge en `.agents/pmomo_state.json` (con timestamps `datetime.now(timezone.utc)`) y `docs/PROJECT_STATUS.md` se regenera automáticamente como vista legible:

```json
{
  "schema_version": "2.0",
  "project": "mi-proyecto",
  "mode": "vivo",
  "current_stage": 3,
  "gates_passed": ["G0", "G1", "G2"],
  "worktree_base": ".worktrees/momo-main",
  "tasks": [
    {"id": "T1", "title": "Auth API", "files": ["src/auth.py", "tests/test_auth.py"], "group": "wave_1", "status": "done", "commit": "a1b2c3d"},
    {"id": "T2", "title": "UI Login", "files": ["web/Login.tsx", "web/Login.test.tsx"], "group": "wave_1", "status": "in_progress", "worker": "coder-2"}
  ],
  "spans": [
    {"stage": "E1_goldfish", "status": "APPROVED", "rounds": 2, "ts": "2026-11-24T20:15:00Z"}
  ],
  "updated_at": "2026-11-24T20:30:00Z"
}
```

#### 2.2 Separación honesta entre CLI y Subagentes (Pez Dorado + Orquestador)
- **En CLI (`pmomo review --lint`):** analizador estructural estricto de `docs/SPEC.md` (verifica secciones llenas, ausencia de placeholders `TODO`/`TBD`, presencia de contratos de entrada/salida y casos de prueba) con código de salida distinto de cero si falla. Opcionalmente `pmomo review --llm` consulta a Ollama/API sin contexto.
- **En el Agente (`/momo-vivo` y `/momo-solo`):** el *Circuit Breaker* de `MAX_GOLDFISH_ROUNDS = 3` ocurre en el ciclo real donde:
  1. El Director invoca al subagente Pez Dorado (`invoke_subagent`).
  2. Si devuelve observaciones bloqueantes, el Director corrige `docs/SPEC.md` y lanza un **nuevo** Pez Dorado limpio.
  3. Si en 3 rondas no obtiene el sello literal `GOLDFISH SEAL: APPROVED`, dispara el *Circuit Breaker* y escala al humano.

---

### Fase 3: Consolidación de Skills `momo-*` y Despacho Multi-Agente (Semana 3)
#### Prioridad: 🟠 Alta — Elimina deuda cognitiva y activa el escuadrón

#### 3.1 Reemplazo limpio de skills globales (cuando se ejecute esta fase)
1. **Crear / actualizar los 5 skills core inyectables:**
   - `pmomo` (marco general: 3 Pilares Operativos `Elefante`, `Pez Dorado`, `Gatekeeper` + infraestructura de soporte)
   - `momo-init` (nuevo o adopción automática)
   - `momo-vivo` (Director + Escuadrón en modo presencial paso a paso)
   - `momo-solo` (Director + Escuadrón en modo autónomo desatendido)
   - `momo-qa` (Seguridad + Preflight de 3 actores unificado)
2. **Deprecar y archivar los nombres antiguos:** `pmomo-adopt`, `pmomo-orchestrator`, `pmomo-goal`, `pmomo-preflight`, `pmomo-orchestrator-hitos-457` y `preflight` suelto.
3. **Dynamic Skill Discovery:** `pmomo init` ya no copia 15 carpetas de skills en cada proyecto; deja solo las reglas mínimas del proyecto y delega `god-designer`, `doc-architect`, `visual-*` y `bitacora` al catálogo global de Antigravity cuando la tarea lo requiera.

#### 3.2 Protocolo de Despacho Híbrido Inteligente (Etapa 3 de `momo-vivo` / `momo-solo`)
1. **Cálculo de Olas (`pmomo dag docs/plans/plan.md`):**
   - Analiza la lista de archivos declarada en cada tarea del plan.
   - Agrupa tareas **sin intersección de archivos** en **Olas Paralelas** (`wave_1`, `wave_2`...) y encadena las que tocan los mismos archivos.
2. **Ejecución de una Ola Paralela:**
   - Si una ola tiene `N >= 2` tareas independientes, el Director lanza hasta `max_parallel_workers` subagentes en el mismo turno usando `invoke_subagent` con `Workspace: "share"` (o mediante un script `run_workflow` para fan-out estructurado).
   - Cada Worker recibe únicamente `.agents/briefs/task-K.md`, ejecuta TDD (`Red → Green → Refactor`), hace commit en su workspace y devuelve `.agents/reports/task-K.md`.
3. **Revisión por Tarea + Integración:**
   - Por cada Worker terminado, el Director lanza su **Subagente Revisor de Tarea** con el diff exacto (`BASE..HEAD`).
   - Aprobadas las tareas de la ola, el Director fusiona las ramas de la ola al worktree principal, corre `pytest` rápido de humo para confirmar cero conflictos semánticos, actualiza `.agents/pmomo_state.json` y pasa a la siguiente ola.

---

### Fase 4: CI/CD Local en Gitea, Auto-Auditoría y Observabilidad (Semana 4)
#### Prioridad: 🟡 Media-Alta — Cierra el ciclo con evidencia automatizada

#### 4.1 Pipeline en Gitea Actions (`.gitea/workflows/ci.yml` en Runner LAN)
> *Corre en un `act_runner` local dentro de la LAN, sin depender de GitHub Cloud ni hardcodear IPs privadas en el repositorio.*

```yaml
name: pmomo CI & Self-Audit

on:
  push:
    branches: [main]
  pull_request:

jobs:
  verify:
    runs-on: linux-lan
    strategy:
      matrix:
        python-version: ["3.12", "3.14"]
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: ${{ matrix.python-version }}
      - run: pip install -e ".[dev]"
      - run: ruff check src/ tests/
      - run: pytest tests/ -v --cov=pmomo --cov-fail-under=75
      - name: Dogfooding Gatekeeper (pmomo se audita a sí mismo)
        run: pmomo qa . --security

  deploy:
    needs: verify
    if: github.ref == 'refs/heads/main'
    runs-on: linux-lan
    steps:
      - name: Actualizar instalación en servidor local
        run: |
          ssh "${{ secrets.DEPLOY_USER }}@${{ secrets.DEPLOY_HOST }}" \
            "cd /opt/pmomo && git pull origin main && pip install -e . && pmomo doctor"
```

#### 4.2 Comando `pmomo status` y Mapa de Decisión en `README.md`
`pmomo status` lee `.agents/pmomo_state.json` y muestra en terminal: modo activo (`vivo` / `solo`), etapa actual, progreso de olas/workers, último resultado de `pmomo qa` y salud resumida de servicios.

**Mapa de uso para el `README.md`:**

```mermaid
flowchart TD
    A["¿Vas a empezar o retomar un proyecto?"] --> B{"¿Ya está inicializado con pmomo?"}
    B -->|No| C["/momo-init (crea desde cero o adopta código existente)"]
    B -->|Sí| D{"¿Qué necesitas hacer hoy?"}
    C --> D
    D -->|"Tengo tiempo y quiero ver/aprobar paso a paso"| E["👀 /momo-vivo"]
    D -->|"Tengo que salir y dejarlo avanzando solo"| F["🚀 /goal + /momo-solo"]
    D -->|"Solo auditar seguridad y preflight"| G["🛡️ /momo-qa"]
    E -.->|"Me surgió salir a mitad de sesión"| F
    F -.->|"Volví y quiero revisar / cerrar"| E
```

---

## 5. Checklist de Certificación 10/10 (Basado en Evidencia)

Cada punto se valida con un comando reproducible y salida verificable:

- [ ] **Cero IPs y cero secretos en código:** `pmomo qa . --security` ejecutado sobre el propio repositorio `proyectopmomo` devuelve **0 hallazgos** (y la API key antigua de Stirling-PDF fue rotada).
- [ ] **Portabilidad Linux + Windows:** `pytest tests/` pasa en Windows y en Linux (`python 3.12` y `3.14`) sin depender de `curl.exe` ni rutas `C:\Users\...`.
- [ ] **Cobertura real del motor:** `pytest tests/ --cov=pmomo` supera **≥ 75%** de cobertura.
- [ ] **Desacoplamiento limpio:** `mcp_rjr_presupuestos.py` y `rjr_client.py` viven en su propio paquete/conector fuera del core de `pmomo`.
- [ ] **Linter EGM real:** `pmomo review --lint` rechaza con `exit code != 0` un `SPEC.md` recién generado sin rellenar.
- [ ] **Comandos `momo-*` unificados:** existen únicamente `momo-init`, `momo-vivo`, `momo-solo` y `momo-qa` como flujos operativos (cero skills duplicados de preflight u orquestación).
- [ ] **Hot Handoff verificado:** una sesión iniciada en `/momo-vivo` hasta Etapa 2 puede continuarse con `/momo-solo` leyendo `.agents/pmomo_state.json` sin perder ni repetir tareas.
- [ ] **Ejecución Multi-Agente Híbrida verificada:** en un plan de prueba con 2 módulos independientes y 1 dependiente, el Director despacha 2 Workers en paralelo + Revisores por tarea sin escribir código de producción en el contexto principal.
- [ ] **CI/CD local en verde:** un `git push` a Gitea dispara tests + auto-auditoría + actualización automática en `/opt/pmomo`.

---

## 6. Cronograma Visual

```mermaid
flowchart LR
    subgraph D0["Día 0 (Ops)"]
        O1["Limpiar Docker (.41 / .175)"]
        O2["Rotar key Stirling-PDF"]
    end
    subgraph S1["Semana 1: Core & Tests"]
        A1["1.1 Config pmomo.toml + sin curl.exe"]
        A2["1.2 Paquete src/pmomo + sacar RJR"]
        A3["1.3 Suite pytest >= 75%"]
    end
    subgraph S2["Semana 2: Estado & EGM"]
        B1["2.1 .agents/pmomo_state.json"]
        B2["2.2 Linter EGM + Circuit Breaker"]
        B3["2.3 Motor DAG conflictos"]
    end
    subgraph S3["Semana 3: Multi-Agente & UX"]
        C1["3.1 Skills momo-init / vivo / solo / qa"]
        C2["3.2 Despacho paralelo + Revisor tarea"]
        C3["3.3 Dynamic Skill Discovery"]
    end
    subgraph S4["Semana 4: CI/CD & Cierre"]
        D1["4.1 Gitea Actions + Self-Audit"]
        D2["4.2 Comando pmomo status + README"]
    end
    D0 --> S1 --> S2 --> S3 --> S4
```

---

## 7. Referencias de Ingeniería Aplicadas

| Fuente | Patrón incorporado en `pmomo 2.0` |
|--------|-----------------------------------|
| **obra/superpowers (`subagent-driven-development`)** | Un Worker fresco por tarea, briefs en archivo (no historial pegado), Revisor independiente con diff `BASE..HEAD` y contrato *no-subagents* para workers |
| **obra/superpowers (`dispatching-parallel-agents`)** | Agrupación por dominios sin archivos compartidos para despacho concurrente en `Workspace: "share"` |
| **Anthropic (`Building Effective Agents`)** | Separación estricta Director vs. Ejecutor y bucle *Maker-Checker* con tope de iteraciones (*Circuit Breaker*) |
| **LangGraph (`Durable Execution & Checkpointers`)** | Persistencia transaccional en `.agents/pmomo_state.json` para reanudación exacta y *Hot Handoff* entre modo presencial y autónomo |
| **OpenTelemetry GenAI Conventions** | Registro de `spans` por etapa y ronda con timestamps UTC estándar |
