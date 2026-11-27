"""Inicializador Inteligente `/momo-init`: auto-detección de proyecto nuevo vs adopción."""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import subprocess
from typing import Any, Literal
import urllib.error
import urllib.request

from pmomo.config import PmomoConfig, load_config
from pmomo.egm import generate_spec
from pmomo.mapper import map_project
from pmomo.state import init_or_load_state, save_state

InitModeType = Literal["auto", "new", "adopt"]

DEFAULT_GITIGNORE_ENTRIES: list[str] = [
    ".env",
    "pmomo.toml",
    ".worktrees/",
    "reports/",
    "__pycache__/",
]

_DETECT_IGNORED_DIRS: frozenset[str] = frozenset(
    {
        ".git",
        ".agents",
        "docs",
        "reports",
        "node_modules",
        ".venv",
        "venv",
        "__pycache__",
        ".pytest_cache",
        ".ruff_cache",
        ".worktrees",
        "dist",
        "build",
        ".next",
    }
)

_DETECT_IGNORED_FILES: frozenset[str] = frozenset(
    {
        ".gitignore",
        "readme.md",
        "pmomo.toml",
        "pmomo.example.toml",
        ".env",
        ".env.example",
        "license",
    }
)

_CODE_EXTENSIONS: frozenset[str] = frozenset(
    {
        ".py",
        ".ts",
        ".tsx",
        ".js",
        ".jsx",
        ".mjs",
        ".cjs",
        ".go",
        ".rs",
        ".vue",
        ".svelte",
        ".java",
        ".cs",
        ".rb",
        ".php",
        ".c",
        ".cpp",
        ".h",
        ".prisma",
        ".sql",
    }
)

_MANIFEST_FILENAMES: frozenset[str] = frozenset(
    {
        "package.json",
        "pyproject.toml",
        "cargo.toml",
        "schema.prisma",
        "go.mod",
        "requirements.txt",
        "composer.json",
        "pom.xml",
        "gemfile",
        "makefile",
        "dockerfile",
        "docker-compose.yml",
        "compose.yml",
    }
)

PMOMO_RULES_TEMPLATE = """# Reglas Operativas del Proyecto (`pmomo 2.1`)

Este proyecto opera bajo la arquitectura agéntica **pmomo 2.1** con **Dynamic Skill Discovery**
(las skills globales se invocan bajo demanda desde el catálogo central sin duplicar carpetas).

## 1. Los 3 Pilares Operativos

1. **Elefante (Contexto, Obsidian y Diseño)**:
   - En `E0` consulta `segundo-cerebro` (`listar_proyectos` / `ver_avances`) y resume con `momo cerebro digest`
     antes de explorar archivos. Antes de `momo gate G5`, ejecuta `momo cerebro payload --proyecto <nombre>`
     e invoca `guardar_bitacora`.
   - Sintetiza contexto, arquitectura y redacta `docs/SPEC.md` antes de escribir código.
   - Nunca programa el proyecto completo en una sola ventana de contexto.
2. **Pez Dorado (Revisión Cero-Contexto — Protocolo EGM en 1 Ronda)**:
   - Corre `momo review docs/SPEC.md` localmente (0 tokens) y audita `docs/SPEC.md` con **1 ronda**
     de subagente aislado (`Model: "inherit"`). Si solo hay aclaraciones menores, corrige y sella con
     `momo review docs/SPEC.md --seal` sin lanzar una 2ª ronda (Circuit Breaker máx 3 rondas).
3. **Gatekeeper (Calidad, Seguridad y Certificación)**:
   - Impone TDD estricto (`Red -> Green -> Refactor`), cero secretos o IPs privadas en código,
     cumplimiento Ley 21.719, triaje REA y certificación `/momo-qa` (`momo qa`).

## 2. Modos de Permanencia, Comandos y Hot Handoff

- **`/momo-init`** (`momo init`), **`/momo-vivo`** (`momo vivo`), **`/momo-solo`** (`momo solo`), **`/momo-qa`** (`momo qa`).
- Control de flujo y memoria: `momo status`, `momo gate <G0..G5>`, `momo task <id> done --commit <sha>`,
  `momo cerebro digest | payload`.
- Ambos modos (`/momo-vivo` y `/momo-solo`) comparten estado único en `.agents/pmomo_state.json`
  permitiendo cambio en caliente (*Hot Handoff*).

## 3. Despacho Multi-Agente y Ahorro de Tokens

- El Director calcula el DAG de archivos (`momo dag`) para despachar **Workers paralelos** en tareas
  disjuntas y **Workers secuenciales frescos** cuando existen dependencias.
- **Ahorro de Tokens (`Model: "flash"` + 1 Revisor por Ola)**:
  - Usa **`Model: "flash"`** por defecto para Workers TDD acotados (1–2 archivos) y para el Revisor de Ola;
    reserva `Model: "inherit"` para el Director, el Pez Dorado (`E1`), tareas multi-módulo complejas o
    reintentos tras fallo de un Worker `flash`.
  - **Contrato No-Subagents para Workers**: cada Worker implementa su tarea con TDD y entrega su reporte.
    Tras cada Worker el Director corre `pytest` local (0 tokens); al terminar la ola completa lanza
    **1 único Revisor por Ola** (`Model: "flash"`) sobre `SPEC.md` y el `git diff` consolidado (`BASE_OLA..HEAD`).

## 4. Criterio Pragmático (Anti-Código Inflado)

- **YAGNI estricto:** implementa solo lo que exige `docs/SPEC.md`, sin flags ni features especulativas.
- **Cero abstracciones prematuras:** no crees fábricas, interfaces o wrappers para un solo uso.
- **Cero código muerto o relleno:** elimina imports sin usar, código comentado y bloques duplicados.
- **Comentarios solo del porqué:** no expliques qué hace una línea evidente; documenta únicamente invariantes o decisiones no obvias.
- **Cambios quirúrgicos:** funciones cortas, retorno temprano y reutilización de los helpers existentes del proyecto.
"""


def _prd_template(project_name: str) -> str:
    return (
        f"# PRD — {project_name}\n\n"
        "## 1. Visión y Problema\n"
        "Describir el problema de negocio, usuarios objetivo y métricas de éxito.\n\n"
        "## 2. Alcance Funcional\n"
        "- Flujos principales del producto.\n"
        "- Restricciones operativas y acuerdos de nivel de servicio.\n"
    )


def _architecture_template(project_name: str) -> str:
    return (
        f"# Arquitectura del Sistema — {project_name}\n\n"
        "## 1. Componentes y Capas\n"
        "Documentar módulos principales, límites de dominio y contratos de integración.\n\n"
        "## 2. Persistencia, Seguridad y Despliegue\n"
        "- Gestión de configuración vía variables de entorno y `pmomo.toml`.\n"
        "- Estrategia de pruebas automatizadas y observabilidad.\n"
    )


def _design_template(project_name: str) -> str:
    return (
        f"# Sistema de Diseño — {project_name}\n\n"
        "## 1. Identidad Visual y Tokens\n"
        "Definir tipografía, escala espacial, paleta semántica y contraste accesible (WCAG AA).\n\n"
        "## 2. Patrones de Interfaz\n"
        "Documentar componentes reutilizables, estados vacíos, carga y manejo de errores.\n"
    )


def _readme_template(project_name: str) -> str:
    return (
        f"# {project_name}\n\n"
        "Proyecto gestionado con arquitectura agéntica **pmomo 2.0** "
        "(`/momo-init`, `/momo-vivo`, `/momo-solo`, `/momo-qa`).\n"
    )


def detect_existing_code(project_dir: Path | str) -> bool:
    """Retorna True si `project_dir` contiene código fuente o manifiestos previos."""
    root = Path(project_dir)
    if not root.is_dir():
        return False

    stack: list[Path] = [root]
    while stack:
        current = stack.pop()
        try:
            entries = sorted(current.iterdir(), key=lambda p: p.name)
        except OSError:
            continue

        for entry in entries:
            if entry.is_symlink():
                continue
            if entry.is_dir():
                if entry.name not in _DETECT_IGNORED_DIRS:
                    stack.append(entry)
            elif entry.is_file():
                lower_name = entry.name.lower()
                if lower_name in _DETECT_IGNORED_FILES:
                    continue
                if lower_name in _MANIFEST_FILENAMES or entry.suffix.lower() in _CODE_EXTENSIONS:
                    return True
    return False


def merge_gitignore(gitignore_path: Path, entries: list[str]) -> bool:
    """Crea o fusiona entradas faltantes en `.gitignore` preservando reglas existentes."""
    path = Path(gitignore_path)
    existing_text = ""
    existed = path.is_file()
    if existed:
        existing_text = path.read_text(encoding="utf-8")

    existing_rules = {
        line.strip()
        for line in existing_text.splitlines()
        if line.strip() and not line.strip().startswith("#")
    }

    missing: list[str] = []
    for raw_entry in entries:
        cleaned = raw_entry.strip()
        if cleaned and cleaned not in existing_rules:
            existing_rules.add(cleaned)
            missing.append(cleaned)

    if existed and not missing:
        return False

    path.parent.mkdir(parents=True, exist_ok=True)
    if not existing_text:
        new_content = "\n".join(missing) + ("\n" if missing else "")
    else:
        separator = "" if existing_text.endswith("\n") else "\n"
        new_content = existing_text + separator + "\n".join(missing) + "\n"

    path.write_text(new_content, encoding="utf-8")
    return True


def _try_git_init(project_root: Path) -> None:
    """Inicializa repositorio Git local de forma segura si `.git` no existe."""
    if (project_root / ".git").exists():
        return
    git_bin = shutil.which("git")
    if not git_bin:
        return
    try:
        subprocess.run(
            [git_bin, "init"],
            cwd=str(project_root),
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return


def _try_create_gitea_repo(project_name: str, cfg: PmomoConfig) -> bool:
    """Intenta crear repositorio privado en Gitea vía API REST capturando fallos limpiamente."""
    token = cfg.services.gitea_token.strip()
    base_url = cfg.services.gitea_url.strip().rstrip("/")
    if not token or not base_url:
        return False

    endpoint = f"{base_url}/api/v1/user/repos"
    payload = json.dumps(
        {
            "name": project_name,
            "private": True,
            "auto_init": False,
        }
    ).encode("utf-8")

    request = urllib.request.Request(
        endpoint,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Authorization": f"token {token}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=10) as resp:
            status_code = getattr(resp, "status", 200)
            return 200 <= int(status_code) < 300
    except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, OSError, ValueError):
        return False


def smart_init(
    project_dir: Path | str = ".",
    project_name: str | None = None,
    mode: InitModeType = "auto",
    with_gitea: bool = False,
    config: PmomoConfig | None = None,
) -> dict[str, Any]:
    """Inicializa un proyecto nuevo o adopta código preexistente sin sobrescribir archivos."""
    if mode not in ("auto", "new", "adopt"):
        raise ValueError(f"Modo inválido para smart_init: {mode!r}")

    root = Path(project_dir)
    root.mkdir(parents=True, exist_ok=True)
    resolved_root = root.resolve()
    name = project_name or resolved_root.name or "project"
    cfg = config or load_config(root)

    if mode == "auto":
        effective_mode: Literal["new", "adopt"] = "adopt" if detect_existing_code(root) else "new"
    else:
        effective_mode = mode

    action: Literal["adopted", "initialized"] = (
        "adopted" if effective_mode == "adopt" else "initialized"
    )

    created_files: list[str] = []
    preserved_files: list[str] = []

    def _ensure_file(rel_posix: str, content: str) -> None:
        file_path = root / rel_posix
        if file_path.exists():
            preserved_files.append(rel_posix)
            return
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text(content, encoding="utf-8")
        created_files.append(rel_posix)

    # Dynamic Skill Discovery: solo reglas ligeras en .agents/rules/pmomo.md
    _ensure_file(".agents/rules/pmomo.md", PMOMO_RULES_TEMPLATE)

    # Documentos base respetando archivos existentes (overwrite=False)
    _ensure_file("docs/PRD.md", _prd_template(name))
    _ensure_file("docs/ARCHITECTURE.md", _architecture_template(name))
    _ensure_file("docs/DESIGN.md", _design_template(name))

    spec_rel = "docs/SPEC.md"
    spec_existed = (root / spec_rel).exists()
    generate_spec(root, overwrite=False)
    if spec_existed:
        preserved_files.append(spec_rel)
    else:
        created_files.append(spec_rel)

    _ensure_file("README.md", _readme_template(name))

    # Fusión no destructiva de .gitignore
    gitignore_rel = ".gitignore"
    gitignore_existed = (root / gitignore_rel).exists()
    merge_gitignore(root / gitignore_rel, DEFAULT_GITIGNORE_ENTRIES)
    if gitignore_existed:
        preserved_files.append(gitignore_rel)
    else:
        created_files.append(gitignore_rel)

    # Estado unificado y vista PROJECT_STATUS.md
    state_rel = ".agents/pmomo_state.json"
    status_rel = "docs/PROJECT_STATUS.md"
    state_existed = (root / state_rel).exists()
    status_existed = (root / status_rel).exists()

    state = init_or_load_state(root, project_name=name)
    if not (root / status_rel).exists():
        save_state(root, state, sync_markdown=True)

    if state_existed:
        preserved_files.append(state_rel)
    else:
        created_files.append(state_rel)

    if status_existed:
        preserved_files.append(status_rel)
    else:
        created_files.append(status_rel)

    # Git init seguro si aún no es repositorio
    _try_git_init(root)

    # Mapeo estructural automático en modo adopción
    mapped = False
    if action == "adopted":
        map_rel = "docs/knowledge_base/APP_MAP.md"
        map_existed = (root / map_rel).exists()
        map_res = map_project(root)
        mapped = bool(map_res.get("ok"))
        if not map_existed and (root / map_rel).exists():
            created_files.append(map_rel)

    # Creación opcional de repositorio privado en Gitea
    if with_gitea and cfg.services.gitea_token.strip():
        _try_create_gitea_repo(name, cfg)

    return {
        "ok": True,
        "action": action,
        "project": name,
        "created_files": created_files,
        "preserved_files": preserved_files,
        "mapped": mapped,
    }


__all__ = [
    "DEFAULT_GITIGNORE_ENTRIES",
    "PMOMO_RULES_TEMPLATE",
    "detect_existing_code",
    "merge_gitignore",
    "smart_init",
]
