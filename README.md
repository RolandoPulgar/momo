# 🐘🐟 `momo 3.0` — Protocolo Agéntico por Nivel de Riesgo (`L1`, `L2`, `L3` + `solo`) & Memoria Obsidian

[![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-blue.svg)](https://www.python.org/)
[![Protocol: momo 3.0](https://img.shields.io/badge/protocol-momo%203.0-purple.svg)](#1-protocolo-por-nivel-de-riesgo-l1--l2--l3--solo)
[![Security Gate: 100/100 A](https://img.shields.io/badge/momo--qa-100%2F100%20(A)-success.svg)](#4-certificación-de-seguridad-y-preflight-momo-qa)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

**`momo 3.0`** (paquete Python `pmomo`) evoluciona hacia un protocolo pragmático **calibrado por nivel de riesgo real (`L1`, `L2`, `L3`)** con una única skill unificada (`skills/momo/SKILL.md`), **comandos deterministas de 0 tokens**, **memoria persistente en Obsidian (`segundo-cerebro`)** y un modificador autónomo **`solo`** para ejecución desatendida segura.

---

## 🎯 ¿Qué problema resuelve `momo 3.0`?

1. **Evita ceremonia innecesaria en scripts internos (`L1`):** un script personal no necesita 5 subagentes ni auditorías pesadas; basta spec de 1 página, pruebas reales y `/bitacora`.
2. **Protege entregas con usuarios o datos reales (`L2`):** suma chequeo determinista local (`pytest` + `momo qa . --mode security`), 1 revisión ciega independiente (*Pez Dorado*) sobre el `git diff` y registro de decisiones.
3. **Blinda cambios críticos en hardware, dinero o producción (`L3`):** exige validación previa contra el sistema real, backup + rollback probado y verificación puntual post-cambio (sin agentes en bucle haciendo polling).
4. **Controla el modo desatendido (`solo`):** mantiene `.agents/pmomo_state.json` único para alternar en caliente entre `vivo` y `solo`, con política **YAGNI estricto** y **Circuit Breaker de 3 rondas**.

---

## ✨ Arquitectura y Niveles de Riesgo

### 1. Protocolo por Nivel de Riesgo (`L1` / `L2` / `L3` + `solo`)

**Selector binario rápido** (`--tier 1|2|3` o `-L 1|2|3`):
1. ¿Toca **hardware físico** (ej. impresora), **dinero** o **servidor en producción**? → **`L3`**
2. ¿Tiene **usuarios externos** o **datos personales reales**? → **`L2`**
3. Todo lo demás (uso personal, interno o script) → **`L1`**

| Nivel / Modificador | Flag CLI | Rigor y Pasos Obligatorios |
| :--- | :--- | :--- |
| **`L1` Personal / Interno** | `momo init -L 1` | Spec corta de 1 página (`docs/SPEC.md`) + pruebas del caso real en equipo real + `/bitacora` corta en `segundo-cerebro`. **0 subagentes de ceremonia/revisión.** |
| **`L2` Usuarios / Datos Reales** | `momo init -L 2` | Todo `L1` + chequeo local 0 tokens (`pytest` + `momo qa . --mode security`) + **1 Revisión ciega (Pez Dorado)** `flash`/`research` sobre `git diff` + `docs/DECISIONS_LOG.md` y `/bitacora`. |
| **`L3` Crítico (HW / Dinero / Prod)** | `momo init -L 3` | Todo `L2` (`momo qa . --mode full`) + validación previa en hardware/sistema real + backup y rollback probado + verificación puntual post-cambio (healthcheck + logs 1 vez, sin polling infinito). |
| **Modificador `solo`** | `momo solo [-L 1\|2\|3]` | Ejecución desatendida en rama/worktree aislado, decisiones **YAGNI** trazadas en `docs/DECISIONS_LOG.md` y **Circuit Breaker de 3 intentos**. Comparte estado con `momo vivo` (*Hot Handoff*). |

> **Sin herramientas fijas:** `momo 3.0` no exige Docker, Gitea, REA ni Stirling-PDF salvo que existan en el flujo del proyecto.

```mermaid
flowchart LR
    SEL{"Selector Binario"} -->|"Hardware / Dinero / Prod"| L3["L3 Crítico: L2 + Pre-check Real + Rollback + 1x Post-check"]
    SEL -->|"Usuarios Externos / Datos Reales"| L2["L2 Datos/Usuarios: L1 + qa security + 1 Pez Dorado diff + DECISIONS_LOG"]
    SEL -->|"Personal / Interno / Script"| L1["L1 Personal: Spec 1p + Caso Real + /bitacora (0 subagentes)"]
    L1 -.-> SOLO["Modificador solo: worktree + YAGNI + Circuit Breaker 3 rondas"]
    L2 -.-> SOLO
    L3 -.-> SOLO
```

---

### 2. Protocolo Elefante–Pez Dorado (EGM) y Olas DAG (`L2` / `L3`)
- **🐘 El Elefante (Contexto y Planificación):** en entrada consulta `segundo-cerebro` y resume con `momo cerebro digest` (~150 tokens); redacta `docs/SPEC.md` y al cierre genera `momo cerebro payload` + `guardar_bitacora`.
- **🐟 El Pez Dorado (Auditor Cero-Contexto):** `momo review docs/SPEC.md` valida los 6 pilares localmente (**0 tokens**) antes de lanzar 1 revisión ciega independiente sobre `SPEC.md` o el `git diff` consolidado.
- **🐝 Motor DAG Anti-Colisiones (`momo dag`):** cuando un proyecto `L2`/`L3` tiene múltiples módulos, `momo dag docs/plans/plan.md --write-briefs` separa tareas disjuntas en olas paralelas sin colisión de archivos.

---

### 3. Memoria Obsidian (`momo cerebro`) y Optimización de Tokens
- **Chequeos deterministas primero (0 tokens):** `momo init`, `momo status`, `momo review`, `momo dag`, `pytest` y `momo qa` corren localmente en Python antes de invocar subagentes.
- **Puente con Obsidian / Segundo Cerebro (`momo cerebro`):** `momo cerebro digest` filtra notas de Obsidian a **máximo 15 líneas** y `momo cerebro payload` construye el resumen de cierre con commits, decisiones y tareas.
- **Regla Pragmática (*YAGNI estricto*):** inyectada automáticamente en `.agents/rules/pmomo.md` para evitar código inflado o abstracciones prematuras.

---

### 4. Certificación de Seguridad y Preflight (`momo qa`)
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

### 2. Instalar la skill unificada `/momo` en tu Agente (Antigravity / Claude Code)
Copia la carpeta `skills/momo` al directorio de skills de tu agente:

**En Windows (PowerShell):**
```powershell
git clone https://github.com/RolandoPulgar/momo.git $env:TEMP\momo
Copy-Item "$env:TEMP\momo\skills\momo" "$env:USERPROFILE\.gemini\config\skills\momo" -Recurse -Force
```

**En Linux / macOS:**
```bash
git clone https://github.com/RolandoPulgar/momo.git /tmp/momo
mkdir -p ~/.gemini/config/skills
cp -r /tmp/momo/skills/momo ~/.gemini/config/skills/
```

---

## 🛠️ Guía Rápida de Comandos CLI

```bash
# 1. Inicializar o adoptar proyecto indicando nivel de riesgo (L1, L2 o L3)
momo init --tier 1       # Personal / Interno / Script
momo init -L 2           # Usuarios externos o datos reales
momo init -L 3           # Hardware, dinero o producción

# 2. Validar especificación técnica (6 pilares EGM) y estampar sello Pez Dorado
momo review docs/SPEC.md --seal

# 3. Calcular olas de ejecución paralela sin colisión de archivos y generar briefs
momo dag docs/plans/plan.md --write-briefs

# 4. Consultar o avanzar el estado unificado (.agents/pmomo_state.json)
momo status
momo gate G0
momo task T1 done --worker coder-1 --commit a1b2c3d

# 5. Cambiar entre modo presencial (vivo) y modo autónomo (solo)
momo vivo -L 2
momo solo -L 2

# 6. Ejecutar certificación de seguridad + Preflight (y reporte HTML opcional)
momo qa . --mode security
momo qa . --mode full --html

# 7. Filtrar notas de Obsidian (<= 15 líneas) o armar payload de bitácora de cierre
momo cerebro digest --input notas_obsidian.md
momo cerebro payload --proyecto mi-proyecto --estado terminado

# 8. Diagnosticar herramientas del entorno (git, graphify, inkscape, servicios HTTP)
momo doctor
```

---

## 📊 Calidad y Métricas Verificadas

`momo 3.0` practica estrictamente lo que predica (*dogfooding*):

- **Suite TDD:** suite automatizada con `pytest` cubriendo estado, CLI, niveles `L1..L3`, DAG, EGM, seguridad y memoria.
- **Auto-auditoría (`momo qa . --mode full --self`):** **`PASSED — 100/100 (Rating A)`** (0 secretos, 0 vulnerabilidades SAST, 0 IPs privadas o rutas de usuario hardcodeadas).
- **Persistencia Crash-Safe:** todas las escrituras de estado (`.agents/pmomo_state.json` y `docs/PROJECT_STATUS.md`) usan archivos temporales con `os.fsync` + reemplazo atómico `os.replace`.

---

## 📁 Estructura del Paquete

```text
momo/
├── pyproject.toml
├── pmomo.example.toml
├── skills/                  # Skill unificada para Antigravity / Claude Code (/momo)
│   └── momo/SKILL.md
├── src/pmomo/
│   ├── cli.py               # CLI unificado (`momo` y alias `pmomo`) con --tier / -L
│   ├── config.py            # Configuración sin hardcode (pmomo.toml + env PMOMO_*)
│   ├── state.py             # Estado atómico (.agents/pmomo_state.json) con tier L1-L3 y Hot Handoff
│   ├── dag.py               # Planificador de olas paralelas y detector de colisiones
│   ├── egm.py               # Linter estructural de 6 pilares EGM y Circuit Breaker
│   ├── qa.py                # Seguridad (secretos/OWASP/REA), RUT Mod-11 y Preflight 3 Actores
│   ├── cerebro.py           # Filtro de notas Obsidian (<=15 líneas) y payload de bitácora
│   ├── init_adopt.py        # Auto-detección Greenfield vs Brownfield + reglas momo 3.0
│   ├── mapper.py            # Mapeador estático de rutas, controladores, modelos y tests
│   ├── doctor.py            # Diagnóstico resiliente de binarios y servicios
│   └── pdf_client.py        # Cliente multipart 100% Python para Stirling-PDF
└── tests/                   # Suite de tests unitarios y de integración
```

---

## 📄 Licencia

Distribuido bajo la licencia **MIT**. Libre para usar, modificar y compartir en proyectos personales o comerciales. Consulta el archivo [LICENSE](LICENSE) para más detalles.
