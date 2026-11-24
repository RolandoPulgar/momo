# Arquitectura Técnica — `pmomo 2.0`

## 1. Visión Arquitectónica: Los 3 Pilares Operativos

`pmomo 2.0` reemplaza las capas puramente descriptivas por **3 pilares ejecutables en Python** respaldados por un **Escuadrón Multi-Agente Híbrido**:

```mermaid
flowchart TB
    subgraph P1["🐘 Pilar 1: El Elefante (Dirección & Estado)"]
        CFG["config.py (ENV > pmomo.toml > localhost)"]
        ST["state.py (.agents/pmomo_state.json + Hot Handoff)"]
        DAG["dag.py (Escáner de Conflictos & Olas)"]
        ADP["adopt.py / init (Greenfield + AST Brownfield)"]
    end

    subgraph P2["🐟 Pilar 2: El Pez Dorado (Zero-Context Gate)"]
        EGM["egm.py (Linter 6 Pilares + Circuit Breaker 3x)"]
        SEAL["GOLDFISH SEAL: APPROVED"]
        EGM --> SEAL
    end

    subgraph P3["🛡️ Pilar 3: El Gatekeeper (/momo-qa)"]
        SEC["Escáner Secretos + SAST + Higiene .env"]
        REA["Triaje Binario REA (Entropía Shannon)"]
        PF["Preflight 3 Actores (Auditor -> Triage -> Remediator)"]
        RUT["Datos Sintéticos Ley 21.719 (RUT Módulo 11)"]
    end

    P1 --> P2 --> P3
```

1. **Pilar 1 — El Elefante (`state.py`, `dag.py`, `config.py`, `adopt.py`):** conserva la memoria estructural del proyecto en `.agents/pmomo_state.json`, regenera `docs/PROJECT_STATUS.md`, registra trazas UTC (`SpanRecord`) y particiona planes en olas paralelas o secuenciales según huella de archivos.
2. **Pilar 2 — El Pez Dorado (`egm.py`):** impide codificar sobre especificaciones ambiguas combinando validación determinista (`lint_spec`) con revisión adversaria sin contexto (`build_goldfish_prompt`) protegida por un *Circuit Breaker* de 3 rondas (`run_goldfish_circuit_breaker`).
3. **Pilar 3 — El Gatekeeper (`qa.py`):** unifica ciberseguridad estática, cálculo de entropía de binarios PE/ELF (`>= 7.2` como indicador de empaquetado), generación de datos sintéticos compatibles con la Ley 21.719 y certificación Preflight de 3 Actores (`Auditor -> Triage P0..P3 -> Remediator`).

---

## 2. Escuadrón Multi-Agente Híbrido

El agente principal (**El Director**) tiene prohibido programar un proyecto completo en su propia ventana de contexto. Opera despachando subagentes especializados con contexto mínimo y *briefs* persistidos en disco:

```mermaid
flowchart TD
    DIR["🐘 Director (Agente Principal)"]
    GF["🐟 Subagente Pez Dorado (Zero-Context Spec Reviewer)"]
    W1["🐝 Worker 1 (Workspace: share | TDD)"]
    W2["🐝 Worker 2 (Workspace: share | TDD)"]
    WS["🐝 Worker Secuencial (Contexto fresco)"]
    REV["🔍 Subagente Revisor de Tarea (SPEC + Brief + Diff)"]
    QA["🛡️ Subagente Certificador (/momo-qa --full)"]

    DIR -->|"Etapa 1: docs/SPEC.md"| GF
    GF -->|"GOLDFISH SEAL / ISSUE:"| DIR
    DIR -->|"Ola sin colisión de archivos"| W1
    DIR -->|"Ola sin colisión de archivos"| W2
    DIR -->|"Ola con archivos compartidos"| WS
    W1 -->|"Reporte + Commit"| REV
    W2 -->|"Reporte + Commit"| REV
    WS -->|"Reporte + Commit"| REV
    REV -->|"Aprobación Tarea"| DIR
    DIR -->|"Etapa 4: Rama integrada"| QA
```

### Reglas de Despacho y Aislamiento
- **Briefs Quirúrgicos en Disco:** cada Worker recibe exclusivamente `.agents/briefs/task-<id>.md` generado por `write_task_briefs()`, nunca el volcado del historial de chat del Director.
- **Paralelismo Seguro (`Workspace: "share"`):** `plan_execution_waves()` agrupa en la misma ola hasta `max_parallel_workers` tareas cuyas listas normalizadas de `files` y `tests` son disjuntas (`footprint.isdisjoint(occupied_paths)`).
- **Serialización Determinista:** tareas que comparten archivos, dependen de otra tarea (`depends_on`) o carecen de archivos predeclarados se ubican en olas subsecuentes o exclusivas con un Worker fresco por tarea.
- **Contrato `no-subagents`:** los Workers no anidan subagentes; ejecutan TDD (`Red -> Green -> Refactor`) y escriben evidencia en `.agents/reports/task-<id>-report.md`.
- **Doble Verificación Independiente:** ningún cambio pasa a `done` sin el visto bueno de un **Revisor de Tarea** sobre el diff real, ni el proyecto cierra sin el **Certificador QA** en Etapa 4.

---

## 3. Pipeline Canónico de 6 Etapas y *Hot Handoff* (`vivo <-> solo`)

`/momo-vivo` y `/momo-solo` comparten exactamente la misma máquina de estados (`CANONICAL_STAGES` en `src/pmomo/state.py`):

| Etapa | Nombre Canónico | Hard Gate | Comportamiento `/momo-vivo` | Comportamiento `/momo-solo` |
|:-----:|-----------------|:---------:|-----------------------------|-----------------------------|
| `0` | `E0 Spec` | `G0` | Entrevista socrática y confirmación humana de alcance | Derivación autónoma + registro YAGNI en `docs/DECISIONS_LOG.md` |
| `1` | `E1 Pez Dorado` | `G1` | Muestra dictamen Pez Dorado y pide OK tras sello | Bucle autónomo hasta 3 rondas; si falla dispara `ESCALATED` |
| `2` | `E2 Worktree & DAG` | `G2` | Presenta olas DAG y espera autorización de despacho | Crea worktree, calcula olas DAG, escribe briefs y avanza |
| `3` | `E3 Escuadrón TDD` | `G3` | Reporta avances por ola con pausas de control | Despacha olas paralelas/secuenciales + Revisores (máx 3 fixes/tarea) |
| `4` | `E4 Certificación momo-qa` | `G4` | Presenta reporte `/momo-qa` y valida cierre | Exige `ok=True`, `0 secretos` y `0 P0`; detiene si hay bloqueo |
| `5` | `E5 Integración & Bitácora` | `G5` | Confirma merge/push a Gitea y guarda `/bitacora` | Deja rama limpia en verde, estado sincronizado y bitácora lista |

### Mecánica de *Hot Handoff*
La función `switch_mode(project_dir, new_mode, reason="hot_handoff")` muta `state.mode` entre `"vivo"` y `"solo"`, anexa un evento `SpanRecord(stage="mode_handoff", status="vivo->solo")` con timestamp UTC y regenera `docs/PROJECT_STATUS.md`, preservando `current_stage`, `gates_passed`, `tasks` y `commits`.

---

## 4. Mapa de Módulos de `src/pmomo/`

| Módulo | Responsabilidad Técnica | Artefactos / Salidas Clave |
|--------|-------------------------|----------------------------|
| `src/pmomo/__init__.py` | Metadatos y versión semántica del paquete (`2.0.0`). | `__version__` |
| `src/pmomo/config.py` | Modelos Pydantic (`PmomoConfig`, `ServicesConfig`, `PathsConfig`, `OrchestrationConfig`), expansión `${VAR}` en `pmomo.toml` y precedencia de variables `PMOMO_*`. | `load_config()`, `resolve_binary()` |
| `src/pmomo/state.py` | Persistencia transaccional del estado único, Hard Gates, *Hot Handoff* y trazabilidad UTC. | `.agents/pmomo_state.json`, `docs/PROJECT_STATUS.md` |
| `src/pmomo/egm.py` | Linter estructural de 6 pilares de `SPEC.md`, detección de marcadores pendientes, estampado idempotente del sello y *Circuit Breaker* Maker-Checker. | `docs/SPEC.md` (`GOLDFISH SEAL: APPROVED`) |
| `src/pmomo/dag.py` | Parseo Markdown de planes, detección DFS de ciclos, normalización cross-platform de rutas, cálculo de olas disjuntas y emisión de *briefs*. | `.agents/briefs/task-<id>.md` |
| `src/pmomo/qa.py` | Escáner de secretos y SAST, inspección de entropía Shannon en binarios REA, generador RUT Módulo 11 (Ley 21.719) y Preflight de 3 Actores. | `reports/momo_qa_report.html`, `docs/SUBSANACION_BACKLOG.md` |
| `src/pmomo/doctor.py` | Verificación HTTP sin excepciones (`Gitea`, `Segundo Cerebro`, `Ollama`, `Stirling-PDF`), binarios en `PATH` y librerías opcionales PDF. | Reporte tabular y diccionario de salud |
| `src/pmomo/pdf_client.py` | Construcción `multipart/form-data` RFC 7578 en Python estándar (`urllib.request`) hacia Stirling-PDF sin invocar `curl`. | Archivos `.pdf` compilados |
| `src/pmomo/adopt.py` | Auto-detección de proyecto vacío vs. código existente, inventario AST de símbolos/rutas e inicialización no destructiva. | Estructura `docs/` + estado inicial |
| `src/pmomo/cli.py` | Punto de entrada `pmomo` (`argparse`) para `init`, `vivo`, `solo`, `qa`, `review`, `dag`, `status`, `doctor` y `pdf`. | Códigos de salida deterministas (`0` / `!= 0`) |

---

## 5. Seguridad, Portabilidad y CI/CD Local

- **Portabilidad Windows + Linux:** uso exclusivo de `pathlib.Path`, `urllib.request`, `tomllib` y `shutil.which()`, eliminando llamadas a `curl.exe` o rutas absolutas dependientes del host.
- **Gitea Actions en Runner LAN (`.gitea/workflows/ci.yml`):** ejecuta matriz `Python 3.12` y `3.14` en `linux-lan`, valida estilo con `ruff`, exige cobertura `>= 75%` en `pytest`, corre *dogfooding* sobre su propio `docs/SPEC.md` y su código fuente (`pmomo qa src/ --mode security --self`), y despliega mediante secretos parametrizados `${{ secrets.DEPLOY_USER }}@${{ secrets.DEPLOY_HOST }}`.
