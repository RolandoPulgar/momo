# 🐘🐟 `momo 2.1` — Framework Open-Source de Orquestación Multi-Agente, Bajo Consumo de Tokens & Protocolo EGM

[![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-blue.svg)](https://www.python.org/)
[![Tests: 110 Passed](https://img.shields.io/badge/tests-110%20passed-brightgreen.svg)](#calidad-y-métricas-verificadas)
[![Coverage: 93%](https://img.shields.io/badge/coverage-93%25-brightgreen.svg)](#calidad-y-métricas-verificadas)
[![Security Gate: 100/100 A](https://img.shields.io/badge/momo--qa-100%2F100%20(A)-success.svg)](#5-certificación-de-seguridad-y-preflight-momo-qa)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

**`momo 2.1`** (paquete Python `pmomo`) es un framework ligero y determinista para que tus agentes de IA (Antigravity, Claude Code, Cursor u orquestadores compatibles con `SKILL.md`) **dejen de programar como un único agente solitario que satura su ventana de contexto** y pasen a trabajar como un **Escuadrón Multi-Agente coordinado por olas**, con validación ciega previa al código (**Protocolo Elefante–Pez Dorado**), **TDD estricto**, **bajo consumo de tokens** y **certificación de seguridad integrada**.

---

## 🎯 ¿Qué problema resuelve `momo`?

Cuando le pides a un agente de IA que construya o modifique un proyecto mediano o grande en una sola sesión:
1. **Se degrada su memoria:** a medida que lee archivos, corre tests y corrige errores, la ventana de contexto se llena de ruido y empieza a olvidar requisitos o romper código que ya funcionaba.
2. **Empieza a programar sin cuestionar vacíos:** si tu idea inicial tenía una ambigüedad, el agente la adivina mal y escribe cientos de líneas sobre una base defectuosa.
3. **Te obliga a elegir entre micro-gestionar o rezar:** o te quedas pegado aprobando cada comando, o lo dejas solo y al volver rompió la rama principal.
4. **Dispara el consumo de tokens:** reenviar todo el historial acumulado en cada turno o usar el modelo más caro para tareas mecánicas multiplica el costo por 4× o 5×.

**`momo 2.1` lo resuelve dividiendo el trabajo en 3 Pilares Operativos y adaptándose a tu tiempo disponible.**

---

## ✨ Características Principales y Beneficios

### 1. Diseñado según tu disponibilidad de tiempo (*Presencial vs. Desatendido + Hot Handoff*)
No siempre tienes el mismo tiempo frente al computador. `momo` organiza todo el ciclo de vida en **4 comandos cortos** (en chat `/momo-*` y en terminal `momo <comando>`):

| Situación | Comando en Chat | Comando en Terminal | Qué hace |
| :--- | :--- | :--- | :--- |
| **Empezar proyecto o adoptar uno existente** | **`/momo-init`** | `momo init` | Auto-detecta si la carpeta está vacía (*greenfield*) o si ya tiene código (*brownfield*). Si hay código, mapea rutas, modelos y tests sin sobrescribir nada. |
| **Tengo tiempo para ver y aprobar paso a paso** | **`/momo-vivo`** | `momo vivo` | **Modo Presencial:** hace entrevista socrática breve, te muestra las observaciones del Pez Dorado, la tabla de olas paralelas y pide tu OK en cada Hard Gate. |
| **Tengo que salir y dejarlo avanzando solo** | **`/goal /momo-solo`** | `momo solo` | **Modo Autónomo:** cero bloqueos por preguntas triviales. Toma decisiones bajo criterio **YAGNI**, las documenta en `docs/DECISIONS_LOG.md` y deja todo probado en verde en una rama aislada. |
| **Auditar seguridad y certificar entrega** | **`/momo-qa`** | `momo qa` | Escanea secretos expuestos, vulnerabilidades OWASP/SAST, binarios empaquetados (entropía Shannon REA), datos sintéticos y Preflight de 3 Actores. |

🔄 **Cambio de marcha en caliente (*Hot Handoff*):** `/momo-vivo` y `/momo-solo` comparten exactamente las mismas **6 etapas (`E0..E5`)** y el mismo archivo de estado atómico (`.agents/pmomo_state.json`). Si estás trabajando paso a paso en `/momo-vivo` y te surge salir, escribes `/goal sigue con /momo-solo` y el agente continúa desde la tarea exacta donde ibas sin perder ni repetir nada.

```mermaid
flowchart LR
    INIT["🌱 /momo-init"] --> VIVO["👀 /momo-vivo (Estás presente)"]
    INIT --> SOLO["🚀 /momo-solo (Tienes que salir)"]
    VIVO <-->|"Hot Handoff (.agents/pmomo_state.json)"| SOLO
    VIVO --> QA["🛡️ /momo-qa (Certificación 100/100)"]
    SOLO --> QA
```

---

### 2. Protocolo Adversario Elefante–Pez Dorado (EGM)
Antes de escribir una sola línea de código:
- **🐘 El Elefante (Director):** sintetiza el contexto histórico y redacta `docs/SPEC.md` con **6 pilares obligatorios** (Objetivo, Invariantes/Líneas Rojas, Alcance IN/OUT, Modelos/Contratos, Casos Borde/Resiliencia y Plan de Tests).
- **🐟 El Pez Dorado (Auditor Cero-Contexto):** primero `momo review docs/SPEC.md` valida la estructura localmente con **0 tokens** (rechazando plantillas vacías o con `TODO`). Luego se lanza un subagente limpio, **sin acceso al historial del chat**, cuya única misión es encontrar huecos, contradicciones o casos borde en `SPEC.md`. Solo cuando la especificación es 100% implementable sin adivinar nada se estampa el sello `GOLDFISH SEAL: APPROVED`.

---

### 3. Escuadrón Multi-Agente por Olas (Motor DAG Anti-Colisiones)
**Regla de Oro de `momo`:** el agente principal (**El Director**) **tiene prohibido programar el proyecto completo en su propia ventana de contexto**.
1. En la Etapa `E2`, el comando `momo dag docs/plans/plan.md --write-briefs` analiza en Python qué archivos y carpetas toca cada tarea.
2. Agrupa automáticamente en **Olas Paralelas** las tareas que no comparten archivos ni directorios padre/hijo, y serializa las que tienen dependencias.
3. Genera un **brief quirúrgico** (`.agents/briefs/task-<id>.md`) para cada agente programador (*Worker*), de modo que cada Worker arranca con un contexto fresco de pocos tokens, aplica **TDD estricto (`Red → Green → Refactor`)** y entrega su código sin contaminar al resto.

---

### 4. Optimización Radical de Tokens (`momo 2.1`)
`momo 2.1` reduce entre un **60% y 75% el consumo de tokens** frente a los flujos multi-agente tradicionales gracias a 5 mecanismos:
- **Enrutamiento inteligente de modelos (`Model Routing`):**
  - **`Model: "flash"`** por defecto para Workers TDD de tareas acotadas (1–2 archivos con contratos claros en el brief) y para los Revisores de Ola.
  - **`Model: "inherit"`** reservado únicamente para el Director, la auditoría del Pez Dorado y tareas de arquitectura compleja multi-módulo.
- **1 Revisor por Ola (*Wave Reviewer*) en vez de 1 por micro-tarea:** cada Worker se verifica inmediatamente con `pytest` en terminal (**0 tokens de LLM**). Al cerrarse la ola, un único subagente revisor (`Model: "flash"`) audita el `git diff` consolidado de toda la ola contra `docs/SPEC.md`.
- **Pez Dorado en 1 sola ronda para ajustes menores:** si en Ronda 1 el Pez Dorado solo señala aclaraciones de formato sin cambios arquitectónicos, el Director las corrige y sella con `momo review --seal` sin pagar una segunda instancia.
- **Puente con Obsidian / Segundo Cerebro (`momo cerebro`):** `momo cerebro digest` filtra en Python local cientos de líneas de notas históricas de Obsidian y entrega al agente un resumen de **máximo 15 líneas (~150 tokens)** con solo los `Pendientes - [ ]` abiertos, las últimas decisiones y commits.
- **Regla Pragmática Anti-Bloat (*YAGNI estricto*):** inyectada automáticamente en `.agents/rules/pmomo.md` para prohibir abstracciones prematuras, fábricas de un solo uso y comentarios obvios.

```mermaid
flowchart TD
    E0["E0: Obsidian Digest (~150 tokens) + SPEC.md"] --> E1["E1: momo review (0 tokens) + 1 Ronda Pez Dorado (inherit)"]
    E1 -->|"GOLDFISH SEAL: APPROVED"| E2["E2: Plan Atómico + momo dag --write-briefs (0 tokens)"]
    E2 --> E3{"E3: ¿Tareas con archivos disjuntos?"}
    E3 -->|Sí| PAR["🐝 Workers TDD en Paralelo (Model: flash)"]
    E3 -->|No| SEQ["🐝 Worker TDD Secuencial Fresco (Model: flash)"]
    PAR --> PY["🧪 pytest local por Worker (0 tokens)"]
    SEQ --> PY
    PY --> REV["🔍 1 Revisor por Ola (Model: flash, SPEC + git diff BASE..HEAD)"]
    REV --> E4["E4: 🛡️ momo qa --mode full (0 tokens)"]
    E4 --> E5["E5: momo cerebro payload + Bitácora -> momo gate G5"]
```

---

### 5. Certificación de Seguridad y Preflight (`momo qa`)
Unifica en un solo comando determinista (`0 tokens`):
- **Escaneo de Secretos (`CRITICAL / P0`):** llaves privadas PEM, tokens de GitHub (`ghp_`), AWS (`AKIA`), Google (`AIza`), OpenAI/Anthropic (`sk-`), Stripe, credenciales en URLs de base de datos y verificación de que `.env` esté realmente cubierto en `.gitignore`.
- **Análisis Estático SAST / OWASP (`HIGH / P1`):** detección de `shell=True` en subprocesos, `os.system`, `eval`/`exec` y deserialización insegura con `pickle`.
- **Triaje Forense de Binarios Nativos (`REA`):** inspección de cabeceras `PE`/`ELF` y cálculo de **entropía de Shannon** (`0.0..8.0`) para alertar sobre ejecutables empaquetados o cifrados (`entropy >= 7.2`).
- **Privacidad y Datos Sintéticos (Ley 21.719):** generador y validador matemático de RUTs chilenos (**Módulo 11**) y perfiles PYME sintéticos (`@sintetico.invalid`) para pruebas E2E sin datos personales reales.
- **Pipeline Preflight de 3 Actores:** *Actor 1 (Auditor)* → *Actor 2 (Triage `P0..P3`)* → *Actor 3 (Remediator con `docs/SUBSANACION_BACKLOG.md` y reporte visual HTML)*.

---

## 🚀 Instalación en 1 Minuto

Requisitos: **Python 3.12+** y **Git**. Solo depende de `pydantic>=2.0` y `pydantic-settings>=2.0`.

### 1. Instalar el CLI `momo` directamente desde GitHub
```bash
pip install git+https://github.com/RolandoPulgar/momo.git
```

O clonando el repositorio para desarrollo:
```bash
git clone https://github.com/RolandoPulgar/momo.git
cd momo
pip install -e ".[dev]"
```

Comprueba la instalación:
```bash
momo --version
momo --help
```

### 2. Instalar los comandos `/momo-*` en tu Agente (Antigravity / Claude Code)
Copia las 5 carpetas incluidas en `skills/` (`pmomo`, `momo-init`, `momo-vivo`, `momo-solo`, `momo-qa`) al directorio de skills de tu agente:

**En Windows (PowerShell):**
```powershell
git clone https://github.com/RolandoPulgar/momo.git $env:TEMP\momo
Copy-Item "$env:TEMP\momo\skills\*" "$env:USERPROFILE\.gemini\config\skills\" -Recurse -Force
```

**En Linux / macOS:**
```bash
git clone https://github.com/RolandoPulgar/momo.git /tmp/momo
mkdir -p ~/.gemini/config/skills
cp -r /tmp/momo/skills/* ~/.gemini/config/skills/
```

---

## 🛠️ Guía Rápida de Comandos CLI

```bash
# 1. Inicializar un proyecto nuevo o adoptar uno que ya tiene código
momo init

# 2. Validar especificación técnica (6 pilares EGM) y estampar sello Pez Dorado
momo review docs/SPEC.md --seal

# 3. Calcular olas de ejecución paralela sin colisión de archivos y generar briefs
momo dag docs/plans/plan.md --write-briefs

# 4. Consultar o avanzar el estado unificado (.agents/pmomo_state.json)
momo status
momo gate G0
momo task T1 done --worker coder-1 --commit a1b2c3d

# 5. Cambiar entre modo presencial (vivo) y modo autónomo (solo)
momo vivo
momo solo

# 6. Ejecutar certificación de seguridad + Preflight (y reporte HTML opcional)
momo qa . --mode full --html

# 7. Filtrar notas de Obsidian (<= 15 líneas) o armar payload de bitácora de cierre
momo cerebro digest --input notas_obsidian.md
momo cerebro payload --proyecto mi-proyecto --estado terminado

# 8. Diagnosticar herramientas del entorno (git, graphify, inkscape, servicios HTTP)
momo doctor
```

---

## 📊 Calidad y Métricas Verificadas

`momo 2.1` practica estrictamente lo que predica (*dogfooding*):

- **Suite TDD:** `110 passed` con `pytest`.
- **Cobertura de código:** **93%** sobre `2.000` sentencias en `src/pmomo/`.
- **Auto-auditoría (`momo qa . --mode full --self`):** **`PASSED — 100/100 (Rating A)`** (0 secretos, 0 vulnerabilidades SAST, 0 IPs privadas o rutas de usuario hardcodeadas).
- **Persistencia Crash-Safe:** todas las escrituras de estado (`.agents/pmomo_state.json` y `docs/PROJECT_STATUS.md`) usan archivos temporales con `os.fsync` + reemplazo atómico `os.replace`.

---

## 📁 Estructura del Paquete

```text
momo/
├── pyproject.toml
├── pmomo.example.toml
├── skills/                  # Skills listos para Antigravity / Claude Code (/momo-*)
│   ├── pmomo/SKILL.md
│   ├── momo-init/SKILL.md
│   ├── momo-vivo/SKILL.md
│   ├── momo-solo/SKILL.md
│   └── momo-qa/SKILL.md
├── src/pmomo/
│   ├── cli.py               # CLI unificado (`momo` y alias `pmomo`)
│   ├── config.py            # Configuración sin hardcode (pmomo.toml + env PMOMO_*)
│   ├── state.py             # Estado atómico (.agents/pmomo_state.json) y Hot Handoff
│   ├── dag.py               # Planificador de olas paralelas y detector de colisiones
│   ├── egm.py               # Linter estructural de 6 pilares EGM y Circuit Breaker
│   ├── qa.py                # Seguridad (secretos/OWASP/REA), RUT Mod-11 y Preflight 3 Actores
│   ├── cerebro.py           # Filtro de notas Obsidian (<=15 líneas) y payload de bitácora
│   ├── init_adopt.py        # Auto-detección Greenfield vs Brownfield + reglas YAGNI
│   ├── mapper.py            # Mapeador estático de rutas, controladores, modelos y tests
│   ├── doctor.py            # Diagnóstico resiliente de binarios y servicios
│   └── pdf_client.py        # Cliente multipart 100% Python para Stirling-PDF
└── tests/                   # 110 tests unitarios y de integración
```

---

## 📄 Licencia

Distribuido bajo la licencia **MIT**. Libre para usar, modificar y compartir en proyectos personales o comerciales. Consulta el archivo [LICENSE](LICENSE) para más detalles.
