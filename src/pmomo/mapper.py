"""Mapeador estructural de proyectos (AST/Heurístico) e integración opcional con Graphify."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import re
import subprocess
from typing import Any

from pmomo.config import PmomoConfig, load_config

MAPPER_IGNORED_DIRS: frozenset[str] = frozenset(
    {
        "node_modules",
        ".git",
        ".next",
        "dist",
        "build",
        "__pycache__",
        ".venv",
        "venv",
        ".pytest_cache",
        ".ruff_cache",
        ".worktrees",
        "reports",
    }
)

_FRONTEND_ROUTE_FILES: frozenset[str] = frozenset(
    {"page.tsx", "page.jsx", "route.ts", "index.html"}
)
_UI_COMPONENT_EXTENSIONS: frozenset[str] = frozenset({".tsx", ".jsx", ".vue", ".svelte"})
_MODULE_EXTENSIONS: frozenset[str] = frozenset({".py", ".ts", ".js"})
_ENDPOINT_SCAN_EXTENSIONS: frozenset[str] = frozenset(
    {".py", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs"}
)
_TEST_SUFFIXES: tuple[str, ...] = (
    ".test.ts",
    ".spec.ts",
    ".test.tsx",
    ".spec.tsx",
    ".test.js",
    ".spec.js",
    ".test.jsx",
    ".spec.jsx",
)

_SERVICE_OR_CONTROLLER_RE: re.Pattern[str] = re.compile(
    r"\.(?:service|controller)\.[A-Za-z0-9]+$",
    re.IGNORECASE,
)
_EXPRESS_ROUTE_RE: re.Pattern[str] = re.compile(
    r"""(?<!@)(?:app|router)\.(get|post|put|delete|patch)\s*\(\s*['"]([^'"]+)['"]""",
    re.IGNORECASE,
)
_FASTAPI_ROUTE_RE: re.Pattern[str] = re.compile(
    r"""@(?:app|router)\.(get|post|put|delete|patch)\s*\(\s*['"]([^'"]+)['"]""",
    re.IGNORECASE,
)
_PRISMA_MODEL_RE: re.Pattern[str] = re.compile(
    r"^\s*model\s+([A-Za-z_][A-Za-z0-9_]*)\b",
    re.MULTILINE,
)


def _iter_scannable_files(root: Path) -> list[Path]:
    """Recorre recursivamente `root` excluyendo `MAPPER_IGNORED_DIRS` y enlaces simbólicos."""
    if not root.is_dir():
        return []

    collected: list[Path] = []
    stack: list[Path] = [root]
    while stack:
        current = stack.pop()
        try:
            entries = sorted(current.iterdir(), key=lambda p: p.name)
        except OSError:
            continue

        dirs_to_visit: list[Path] = []
        for entry in entries:
            if entry.is_symlink():
                continue
            if entry.is_dir():
                if entry.name not in MAPPER_IGNORED_DIRS:
                    dirs_to_visit.append(entry)
            elif entry.is_file():
                collected.append(entry)

        for sub in reversed(dirs_to_visit):
            stack.append(sub)
    return collected


def _is_test_file(lower_name: str) -> bool:
    """Identifica suites de tests Python y TypeScript/JavaScript."""
    if lower_name.endswith(".py") and (
        lower_name.startswith("test_") or lower_name.endswith("_test.py")
    ):
        return True
    return lower_name.endswith(_TEST_SUFFIXES)


def _is_comment_line(line: str, suffix: str) -> bool:
    """Descarta líneas de comentario simples al buscar endpoints."""
    stripped = line.strip()
    if not stripped:
        return True
    if suffix == ".py" and stripped.startswith("#"):
        return True
    if suffix != ".py" and stripped.startswith(("//", "/*", "*")):
        return True
    return False


def _render_app_map_markdown(
    project_name: str,
    generated_utc: str,
    frontend_routes: list[str],
    ui_components: list[str],
    modules: list[str],
    api_endpoints: list[tuple[str, str, str]],
    prisma_models: list[str],
    test_suites: list[str],
) -> str:
    """Construye el documento Markdown estructurado `docs/knowledge_base/APP_MAP.md`."""
    total_ui = len(frontend_routes) + len(ui_components)
    lines: list[str] = [
        f"# Mapa Estructural de Aplicación: {project_name}",
        "",
        f"- **Generado (UTC)**: `{generated_utc}`",
        "- **Generador**: `pmomo 2.0 (mapper)`",
        "",
        "## Resumen Cuantitativo",
        "",
        "| Categoría | Cantidad |",
        "|-----------|---------:|",
        f"| Modelos Prisma (`models`) | {len(prisma_models)} |",
        f"| Servicios y Módulos (`modules`) | {len(modules)} |",
        f"| Endpoints API (`endpoints`) | {len(api_endpoints)} |",
        f"| Rutas y Componentes UI (`ui`) | {total_ui} |",
        f"| Suites de Tests (`tests`) | {len(test_suites)} |",
        "",
    ]

    def _append_list_section(title: str, items: list[str]) -> None:
        lines.extend([f"## {title} ({len(items)})", ""])
        if not items:
            lines.append("_Sin elementos detectados._")
        else:
            for item in sorted(items):
                lines.append(f"- `{item}`")
        lines.append("")

    _append_list_section("1. Rutas Frontend", frontend_routes)
    _append_list_section("2. Componentes UI", ui_components)
    _append_list_section("3. Servicios y Módulos", modules)

    lines.extend([f"## 4. Endpoints API ({len(api_endpoints)})", ""])
    if not api_endpoints:
        lines.append("_Sin endpoints detectados._")
    else:
        for method, route_path, rel_file in sorted(api_endpoints):
            lines.append(f"- **`{method} {route_path}`** — `{rel_file}`")
    lines.append("")

    _append_list_section("5. Modelos Prisma", prisma_models)
    _append_list_section("6. Suites de Pruebas", test_suites)

    return "\n".join(lines)


def map_project(project_dir: Path | str = ".") -> dict[str, Any]:
    """Escanea la arquitectura del proyecto y escribe `docs/knowledge_base/APP_MAP.md`."""
    resolved_root = Path(project_dir).resolve()
    project_name = resolved_root.name or "project"

    frontend_routes: list[str] = []
    ui_components: list[str] = []
    modules: list[str] = []
    endpoint_set: set[tuple[str, str, str]] = set()
    prisma_models_set: set[str] = set()
    test_suites: list[str] = []

    for file_path in _iter_scannable_files(resolved_root):
        rel_posix = file_path.relative_to(resolved_root).as_posix()
        rel_parts = rel_posix.split("/")
        lower_name = file_path.name.lower()
        suffix = file_path.suffix.lower()

        is_test = _is_test_file(lower_name)
        is_front_route = lower_name in _FRONTEND_ROUTE_FILES

        if is_test:
            test_suites.append(rel_posix)
        elif is_front_route:
            frontend_routes.append(rel_posix)
        elif suffix in _UI_COMPONENT_EXTENSIONS:
            ui_components.append(rel_posix)

        if not is_test and not is_front_route:
            under_src = "src" in rel_parts[:-1]
            is_svc_or_ctrl = bool(_SERVICE_OR_CONTROLLER_RE.search(lower_name))
            if (suffix in _MODULE_EXTENSIONS and under_src) or is_svc_or_ctrl:
                modules.append(rel_posix)

        if lower_name == "schema.prisma":
            try:
                prisma_text = file_path.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                prisma_text = ""
            for match in _PRISMA_MODEL_RE.finditer(prisma_text):
                prisma_models_set.add(match.group(1))

        if suffix in _ENDPOINT_SCAN_EXTENSIONS and not is_test:
            try:
                code_text = file_path.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                code_text = ""

            for line in code_text.splitlines():
                if _is_comment_line(line, suffix):
                    continue
                for regex in (_FASTAPI_ROUTE_RE, _EXPRESS_ROUTE_RE):
                    for ep_match in regex.finditer(line):
                        method, route_str = ep_match.groups()
                        endpoint_set.add((method.upper(), route_str, rel_posix))

    prisma_models = sorted(prisma_models_set)
    api_endpoints = sorted(endpoint_set)
    generated_utc = datetime.now(timezone.utc).isoformat()

    report_path = resolved_root / "docs" / "knowledge_base" / "APP_MAP.md"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_md = _render_app_map_markdown(
        project_name=project_name,
        generated_utc=generated_utc,
        frontend_routes=frontend_routes,
        ui_components=ui_components,
        modules=modules,
        api_endpoints=api_endpoints,
        prisma_models=prisma_models,
        test_suites=test_suites,
    )
    report_path.write_text(report_md, encoding="utf-8")

    return {
        "ok": True,
        "project": project_name,
        "counts": {
            "models": len(prisma_models),
            "modules": len(modules),
            "endpoints": len(api_endpoints),
            "ui": len(frontend_routes) + len(ui_components),
            "tests": len(test_suites),
        },
        "report_path": str(report_path),
    }


def build_graph(
    project_dir: Path | str = ".",
    config: PmomoConfig | None = None,
) -> dict[str, Any]:
    """Ejecuta `graphify update` de forma segura si el binario está disponible en PATH."""
    cfg = config or load_config(project_dir)
    bin_path = cfg.resolve_binary(cfg.paths.graphify_bin)
    if not bin_path:
        return {"ok": False, "detail": "graphify no encontrado en PATH"}

    resolved_target = str(Path(project_dir).resolve())
    try:
        res = subprocess.run(
            [bin_path, "update", resolved_target],
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError as exc:
        return {"ok": False, "detail": f"Error al invocar graphify: {exc}"}

    output = (res.stdout or "").strip() or (res.stderr or "").strip()
    if not output:
        output = (
            "graphify actualizado correctamente"
            if res.returncode == 0
            else f"graphify finalizó con código {res.returncode}"
        )

    return {
        "ok": res.returncode == 0,
        "detail": output,
    }


__all__ = [
    "MAPPER_IGNORED_DIRS",
    "build_graph",
    "map_project",
]
