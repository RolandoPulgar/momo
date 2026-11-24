# Product Requirements Document (PRD) — `pmomo 2.0`

## 1. Visión Ejecutiva

`pmomo 2.0` es un framework de ingeniería y orquestación multi-agente diseñado para dirigir el ciclo de vida completo de proyectos de software con **cero improvisación**, **trazabilidad transaccional** y **certificación de seguridad integrada**. Transforma al agente principal en un **Director Técnico (El Elefante)** que planifica, audita especificaciones con revisores adversarios sin contexto (**El Pez Dorado**), coordina escuadrones de programadores efímeros paralelos o secuenciales, y certifica cada entrega mediante un **Gatekeeper** determinista antes de tocar producción.

## 2. Problemas que Resuelve

| Problema en flujos agénticos clásicos | Solución en `pmomo 2.0` |
|---------------------------------------|-------------------------|
| **Saturación de contexto:** un solo agente diseña, programa y depura todo el proyecto hasta degradar su calidad. | **Escuadrón Multi-Agente Híbrido:** el Director nunca programa el proyecto completo solo; despacha Workers frescos por tarea con *briefs* quirúrgicos y Revisores independientes. |
| **Especificaciones huecas:** plantillas aprobadas con secciones vacías o ambiguas antes de codificar. | **Protocolo EGM Real + Circuit Breaker:** linter estructural de 6 pilares (`pmomo review`) + subagente Pez Dorado cero-contexto con tope de 3 rondas hasta estampar `GOLDFISH SEAL: APPROVED`. |
| **Rigidez presencial vs. autónomo:** flujos separados que impiden salir a mitad de sesión sin perder el hilo. | **Hot Handoff (`vivo <-> solo`):** mismo motor de 6 etapas sobre `.agents/pmomo_state.json`; cambio instantáneo de política humana sin repetir trabajo. |
| **Acoplamiento y secretos expuestos:** IPs privadas fijas, rutas locales de usuario y llaves en código. | **Configuración limpia (`pmomo.toml` + `PMOMO_*`)** con defaults en `localhost` y modo de auto-auditoría (`pmomo qa --self`). |
| **Fricción cognitiva en comandos:** decenas de skills redundantes y nombres extensos. | **Familia unificada `momo-*`:** 4 comandos claros (`/momo-init`, `/momo-vivo`, `/momo-solo`, `/momo-qa`). |

## 3. Perfiles de Uso y Modos de Permanencia

1. **Desarrollador Presencial (`/momo-vivo` / `pmomo vivo`):**
   - Está frente a la pantalla y desea co-diseñar en Fase 0, inspeccionar el dictamen del Pez Dorado, revisar el grafo DAG de olas y autorizar los Hard Gates clave paso a paso.
2. **Desarrollador en Tránsito (`/momo-solo` / `pmomo solo` + `/goal`):**
   - Necesita retirarse y dejar al escuadrón avanzando sin bloqueos por preguntas triviales. El Director aplica criterio **YAGNI**, documenta cada supuesto en `docs/DECISIONS_LOG.md`, opera aislado en worktrees y deja la rama probada y certificada en verde lista para revisión al volver.
3. ** Cambio en Caliente (*Hot Handoff*):**
   - Una sesión iniciada en `/momo-vivo` puede transferirse en cualquier etapa a `/momo-solo` (y viceversa al regresar) leyendo `.agents/pmomo_state.json`.

## 4. Los 3 Pilares Operativos

1. **🐘 Pilar 1 — El Elefante (Memoria Persistente y Dirección DAG):**
   - Mantiene la visión arquitectónica, persiste el progreso en `.agents/pmomo_state.json` (sincronizando `docs/PROJECT_STATUS.md`) y calcula olas libres de conflictos de archivos con `pmomo dag`.
2. **🐟 Pilar 2 — El Pez Dorado (Auditoría Adversaria Cero-Contexto):**
   - Valida `docs/SPEC.md` sin acceso al historial conversacional del autor, exigiendo contratos completos, manejo de fallos y criterios verificables antes de habilitar la codificación.
3. **🛡️ Pilar 3 — El Gatekeeper (Seguridad, Ley 21.719, REA y Preflight 3 Actores):**
   - Ejecuta `/momo-qa` para bloquear secretos expuestos, vulnerabilidades SAST/OWASP, binarios nativos empaquetados de alta entropía y brechas de pre-lanzamiento clasificadas de `P0` a `P3`.

## 5. Requerimientos Funcionales Clave

- **RF-01 (`/momo-init`):** Inicializar proyectos nuevos o adoptar repositorios existentes mediante análisis AST sin sobrescribir archivos previos.
- **RF-02 (`/momo-vivo` y `/momo-solo`):** Ejecutar el pipeline canónico de 6 etapas (`E0 Spec -> E1 Pez Dorado -> E2 Worktree & DAG -> E3 Escuadrón TDD -> E4 Certificación momo-qa -> E5 Integración & Bitácora`) con *Hot Handoff* bidireccional.
- **RF-03 (`pmomo dag`):** Detectar intersección de archivos cross-platform para paralelizar tareas independientes en worktrees compartidos (`Workspace: "share"`) y serializar tareas dependientes.
- **RF-04 (`/momo-qa`):** Proveer modos `lite`, `security`, `preflight` y `full`, generación de datos sintéticos compatibles con Ley 21.719 (RUT Módulo 11), reporte HTML autocontenido y backlog de subsanación.
- **RF-05 (`pmomo doctor` y `pdf_client`):** Diagnosticar conectores (`Gitea`, `Segundo Cerebro`, `Ollama`, `Stirling-PDF`, `git`, `graphify`, `inkscape`) con degradación elegante offline y convertir documentos a PDF en Python puro sin depender de binarios externos del sistema.

## 6. Métricas de Éxito y Calidad

- **Cobertura de tests del motor:** `>= 75%` verificado automáticamente en CI sobre Python `3.12` y `3.14`.
- **Auto-auditoría de seguridad (`dogfooding`):** `100/100 (Rating A)` en `pmomo qa src/ --mode security --self` con 0 secretos, 0 vulnerabilidades SAST y 0 IPs privadas o rutas de usuario.
- **Tiempo de incorporación (*Onboarding*):** instalación editable y verificación con `pmomo doctor` en menos de 5 minutos en Windows o Linux.
