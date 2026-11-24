# Especificación Técnica de `pmomo 2.0` (Protocolo Elefante–Pez Dorado)

Documento maestro de ingeniería auto-hospedado (*dogfooding*) para el motor `pmomo 2.0`: framework modular de orquestación agéntica multi-agente, persistencia transaccional de estado con *Hot Handoff* y certificación unificada de seguridad y pre-lanzamiento.

## 1. Objetivo y Problema

Los flujos tradicionales de desarrollo asistido por agentes sufren cinco fallas estructurales graves cuando escalan a proyectos reales: (1) un único agente intenta diseñar, programar, probar y auditar de principio a fin en la misma ventana de contexto, degradando su precisión por saturación cognitiva; (2) las revisiones estáticas superficiales aprueban documentos de especificación vacíos o incompletos antes de codificar; (3) el estado operativo queda fragmentado en múltiples archivos manuales sin trazabilidad temporal ni capacidad de reanudación confiable; (4) la configuración mezcla direcciones de red local, rutas dependientes del sistema operativo o llaves en texto plano; y (5) el usuario carece de un mecanismo limpio para alternar entre supervisión presencial paso a paso y ejecución autónoma desatendida.

`pmomo 2.0` resuelve estos problemas mediante una librería Python instalable (`src/pmomo/`), una interfaz de línea de comandos determinista (`pmomo`) y cuatro flujos operativos concisos (`/momo-init`, `/momo-vivo`, `/momo-solo` y `/momo-qa`). El valor medible del sistema exige alcanzar al menos un 75% de cobertura automatizada con `pytest`, cero hallazgos críticos o fugas de entorno en su propia auto-auditoría (`100/100 A`), portabilidad idéntica entre Windows y Linux sobre Python 3.12+, y cambio en caliente (*Hot Handoff*) sin pérdida de progreso a través de `.agents/pmomo_state.json`.

## 2. Invariantes y Líneas Rojas

1. **Prohibición de Monolito Cognitivo en el Director:** El agente principal (El Director / Elefante) jamás codifica un proyecto completo en su propia ventana de contexto; su responsabilidad exclusiva es especificar, construir el grafo acíclico dirigido (DAG) de tareas, despachar trabajadores efímeros con *briefs* quirúrgicos, auditar sus entregas con revisores independientes e integrar.
2. **Aislamiento de Workers (`no-subagents` y Propiedad de Archivos):** Ningún subagente programador puede invocar otros subagentes ni modificar archivos fuera de la huella explícitamente asignada en `.agents/briefs/task-<id>.md`.
3. **Hard Gate Pez Dorado con Circuit Breaker:** Ninguna línea de código de producción se escribe sin un archivo `docs/SPEC.md` que supere los 6 pilares estructurales y porte el sello `GOLDFISH SEAL: APPROVED`, limitando los ciclos automáticos de corrección a un máximo estricto de `max_goldfish_rounds = 3`.
4. **Cero Secretos, Cero IPs Privadas y Cero Rutas de Usuario:** Queda estrictamente prohibido almacenar llaves reales, direcciones IPv4 privadas de red local o rutas absolutas de perfiles de usuario en el código fuente, pruebas, flujos CI o documentación. Toda parametrización externa fluye por variables de entorno `PMOMO_*` o `pmomo.toml` con defaults seguros hacia `localhost`.
5. **Fuente Única de Verdad Transaccional:** El estado del ciclo de vida reside únicamente en `.agents/pmomo_state.json` con marcas de tiempo UTC ISO-8601; `docs/PROJECT_STATUS.md` es una vista derivada generada automáticamente y nunca se edita a mano para alterar estado.
6. **Cumplimiento Normativo Ley 21.719 en Pruebas y Preflight:** Las validaciones y semillas de prueba emplean exclusivamente perfiles sintéticos verificables mediante algoritmo Módulo 11 chileno (`@sintetico.invalid`), prohibiendo el uso de datos personales reales.

## 3. Alcance (In-Scope / Out-of-Scope)

### Dentro del Alcance (In-Scope)
- **IN-SCOPE:** Configuración tipada mediante `Pydantic v2` y `pydantic-settings` (`src/pmomo/config.py`) con precedencia `ENV > pmomo.toml > defaults` y resolución dinámica de ejecutables con `shutil.which()`.
- **IN-SCOPE:** Motor de estado unificado (`src/pmomo/state.py`) con 6 etapas canónicas (`E0..E5`), Hard Gates (`G0..G5`), trazas `SpanRecord` en UTC y transición en caliente `switch_mode` entre `vivo` y `solo`.
- **IN-SCOPE:** Linter estructural y protocolo adversario Elefante–Pez Dorado (`src/pmomo/egm.py`) con estampado idempotente del sello `GOLDFISH SEAL: APPROVED` y *Circuit Breaker* configurable.
- **IN-SCOPE:** Planificador de olas DAG y escáner de colisiones de rutas normalizadas cross-platform (`src/pmomo/dag.py`) con generación de *briefs* por tarea.
- **IN-SCOPE:** Inicializador inteligente y adoptador AST no destructivo (`src/pmomo/adopt.py` / `pmomo init`) capaz de distinguir directorios nuevos frente a repositorios con código previo.
- **IN-SCOPE:** Motor unificado de certificación `/momo-qa` (`src/pmomo/qa.py`) integrando detección de secretos, reglas SAST/OWASP, inspección de entropía Shannon para binarios nativos REA, generador de RUT sintético Ley 21.719 y Preflight de 3 Actores (Auditor, Triage `P0..P3`, Remediator).
- **IN-SCOPE:** Diagnóstico tolerante a fallos de red (`src/pmomo/doctor.py`), cliente HTTP multipart nativo en Python puro para Stirling-PDF (`src/pmomo/pdf_client.py`), CLI unificada (`src/pmomo/cli.py`), paquete de 5 skills oficiales (`skills/*`) y pipeline CI/CD para Gitea Actions (`.gitea/workflows/ci.yml`).

### Fuera del Alcance (Out-of-Scope)
- **OUT-OF-SCOPE:** Lógica de negocio vertical específica de terceros (como conectores propietarios de presupuestos o ERPs particulares), los cuales deben residir en repositorios o plugins MCP independientes.
- **OUT-OF-SCOPE:** Administración imperativa de hipervisores, contenedores del laboratorio doméstico o rotación manual de credenciales en infraestructura física fuera del ciclo declarativo de despliegue SSH.
- **OUT-OF-SCOPE:** Ejecución de navegadores pesados o llamadas de red obligatorias durante la suite unitaria `pytest`, la cual debe operar 100% determinista y sin conexión externa.

## 4. Modelos de Datos y Contratos

### 4.1 Configuración (`pmomo.config`)
- `PmomoConfig`: agrupa `ServicesConfig` (`gitea_url`, `gitea_token`, `stirling_pdf_url`, `stirling_pdf_key`, `segundo_cerebro_url`, `segundo_cerebro_token`, `ollama_url`), `PathsConfig` (`graphify_bin`, `inkscape_bin`) y `OrchestrationConfig` (`max_goldfish_rounds: int = 3`, `max_task_fix_rounds: int = 3`, `max_parallel_workers: int = 4`, `enable_rea: bool = True`, `enable_e2e: bool = True`).
- Contrato `load_config(project_dir: Path | str | None = None) -> PmomoConfig`: carga defaults seguros en `localhost`, fusiona `pmomo.toml` expandiendo expresiones `${VAR}` y aplica overrides por variables `PMOMO_*`.

### 4.2 Estado y Hot Handoff (`pmomo.state`)
- `PmomoState`: `schema_version="2.0"`, `project: str`, `mode: Literal["vivo", "solo"]`, `current_stage: int` (`0..5`), `gates_passed: list[str]`, `worktree_base: str | None`, `tasks: list[TaskRecord]`, `spans: list[SpanRecord]`, `decisions: list[str]`, `updated_at: str` (UTC).
- `TaskRecord`: `id: str`, `title: str`, `files: list[str]`, `depends_on: list[str]`, `wave: int`, `status: Literal["pending", "in_progress", "done", "failed"]`, `worker: str | None`, `commit: str | None`.
- Contratos públicos: `init_or_load_state`, `save_state`, `switch_mode`, `record_span`, `mark_gate_passed`, `update_task_status` y `get_status_summary`.

### 4.3 Protocolo EGM (`pmomo.egm`) y Planificador DAG (`pmomo.dag`)
- `lint_spec(spec_path) -> dict[str, Any]`: retorna `{"status": "APPROVED" | "REJECTED", "passed": int, "total": 6, "issues": list[str], "has_goldfish_seal": bool}`.
- `run_goldfish_circuit_breaker(spec_path, reviewer_fn, fixer_fn, max_rounds=3) -> dict[str, Any]`: retorna `status` en `{"APPROVED", "REJECTED", "ESCALATED"}`, número de `rounds` e `issues`.
- `TaskSpec`: `id`, `title`, `description`, `files`, `depends_on`, `tests`. `plan_execution_waves(tasks, max_parallel_workers=4) -> list[list[TaskSpec]]` particiona tareas libres de colisión de archivos y dependencias cumplidas.

### 4.4 Certificación QA (`pmomo.qa`) e Interfaz CLI (`pmomo.cli`)
- `run_qa(project_dir, mode="full", self_audit=False, save_html=False, write_backlog=False) -> dict[str, Any]`: devuelve `ok: bool`, `score: int` (`0..100`), `rating: str` (`A`/`B`/`C`/`F`), `p0_count`, `secrets_count`, `vulns_count`, `private_ip_hits`, `security` y `preflight`.
- Subcomandos CLI soportados por `pmomo`: `init`, `vivo`, `solo`, `qa`, `review`, `dag`, `status`, `doctor` y `pdf`.

## 5. Casos Borde y Resiliencia

1. **Caída Total de Servicios Externos (`doctor` y `pdf_client`):** Si Gitea, Stirling-PDF, Segundo Cerebro u Ollama están apagados o agotan el timeout de red (`2.0s` en diagnóstico, `30.0s` en conversión PDF), las funciones capturan `HTTPError`, `URLError` y `OSError` sin propagar trazas fatales, informando estado degradado estructurado; `run_doctor` solo bloquea (`ok=False`) cuando `git` no está instalado en el sistema.
2. **Ciclos, Dependencias Huérfanas y Tareas sin Huella en el DAG:** `_validate_task_graph` ejecuta búsqueda en profundidad de 3 colores para abortar inmediatamente ante dependencias circulares o IDs inexistentes con un `ValueError` explícito. Si una tarea válida no declara lista `files`, el planificador la aísla automáticamente en una ola unitaria exclusiva para impedir condiciones de carrera sobre el árbol de trabajo.
3. **Colisiones de Rutas entre Sistemas Operativos:** `normalize_rel_path` homogeniza separadores `\` y `/`, prefijos `./` y capitalización (`case-insensitive`), garantizando que `src\pmomo\qa.py` y `./src/pmomo/QA.py` se detecten como el mismo archivo compartido y jamás se asignen a dos workers paralelos simultáneos.
4. **Agotamiento de Rondas en Modo Autónomo (*Circuit Breaker*):** Cuando el bucle Maker-Checker supera `max_goldfish_rounds` o `max_task_fix_rounds` sin converger, el motor transiciona de forma determinista a `ESCALATED`, conserva intactos los *spans* diagnósticos en `.agents/pmomo_state.json` y detiene la ejecución antes de contaminar la rama base.
5. **Adopción Idempotente de Repositorios Existentes:** Al ejecutar `pmomo init` sobre un proyecto con código fuente previo o documentos ya redactados, el motor inspecciona el AST sin modificar archivos de usuario preexistentes ni sobrescribir especificaciones aprobadas.

## 6. Criterios de Aceptación y Plan de Tests

- [x] **CA-01 (Configuración y Entorno):** `tests/test_config.py` verifica defaults en `localhost`, expansión de variables `${VAR}` en `pmomo.toml`, prioridad de variables `PMOMO_*` y resolución segura de binarios con `shutil.which`.
- [x] **CA-02 (Linter EGM y Circuit Breaker):** `tests/test_egm.py` comprueba rechazo de plantillas base o secciones cortas, detección de marcadores inconclusos, idempotencia de `stamp_goldfish_seal` y corte en `ESCALATED` al agotar `max_rounds=3`, además de aprobar `docs/SPEC.md` con `6/6` pilares y sello activo.
- [x] **CA-03 (Estado Único y Hot Handoff):** `tests/test_state.py` valida creación y recarga de `.agents/pmomo_state.json`, sincronización automática de `docs/PROJECT_STATUS.md`, avance de Hard Gates `G0..G5` y preservación íntegra de tareas y commits tras invocar `switch_mode` entre `vivo` y `solo`.
- [x] **CA-04 (Planificador DAG de Olas):** `tests/test_dag.py` verifica agrupación paralela de tareas con conjuntos de archivos disjuntos, serialización de tareas con archivos compartidos, aislamiento de tareas sin archivos declarados, rechazo de ciclos y escritura de `.agents/briefs/task-<id>.md`.
- [x] **CA-05 (Seguridad, REA, Ley 21.719 y Preflight):** `tests/test_qa.py` valida detección de llaves expuestas, SAST (`shell`, `eval`, `pickle`), entropía Shannon en binarios PE/ELF, validación Módulo 11 de RUTs sintéticos, clasificación `P0..P3` de los 3 Actores y calificación `100/100 (A)` en auto-auditoría `--self` sobre `src/`.
- [x] **CA-06 (Diagnóstico, PDF Multipart, Adopción y CLI):** `tests/test_doctor.py`, `tests/test_pdf_client.py` y tests de integración CLI/adopción verifican tolerancia offline, construcción RFC 7578 multipart sin binarios externos y cobertura global del paquete `>= 75%` con `ruff check src/ tests/` en cero errores.

<!-- GOLDFISH_SEAL_START -->
---
> **GOLDFISH SEAL: APPROVED**
> - **Fecha UTC:** 2026-11-24T20:48:00+00:00
> - **Nota:** Especificación dogfooding de pmomo 2.0 auditada bajo protocolo cero-contexto (6/6 pilares completos, contratos verificables y cero ambigüedades).
<!-- GOLDFISH_SEAL_END -->
