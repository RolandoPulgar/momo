"""Escáner de conflictos de archivos y planificador de olas DAG para pmomo 2.0."""

from __future__ import annotations

from pathlib import Path
import posixpath
import re

from pydantic import BaseModel, Field

_PLACEHOLDER_VALUES = frozenset({"", "-", "none", "n/a", "ninguna", "ninguno", "null"})

_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
_EXPLICIT_TASK_RE = re.compile(
    r"^(?:task|tarea)\s+([A-Za-z0-9_-]+)\s*[:\-–]\s*(.+)$",
    re.IGNORECASE,
)
_IMPLICIT_TASK_RE = re.compile(
    r"^([A-Za-z]*\d+[A-Za-z0-9_-]*)\s*[:\-–]\s*(.+)$",
)
_BULLET_RE = re.compile(
    r"^\s*[-*]\s+(?:\*{1,2}|`)?([A-Za-zÁÉÍÓÚáéíóú_ ]+?)(?:\*{1,2}|`)?\s*:(?:\*{1,2})?\s*(.*)$",
)


class TaskSpec(BaseModel):
    """Especificación declarativa de una tarea atómica en el plan de ejecución."""

    id: str
    title: str
    description: str = ""
    files: list[str] = Field(default_factory=list)
    depends_on: list[str] = Field(default_factory=list)
    tests: list[str] = Field(default_factory=list)


def normalize_rel_path(p: str) -> str:
    """Normaliza rutas relativas para detección cross-platform (Windows/Linux)."""
    cleaned = p.strip().strip("`").strip().replace("\\", "/")
    if not cleaned:
        return ""
    cleaned = posixpath.normpath(cleaned)
    cleaned = cleaned.lstrip("/")
    while cleaned.startswith("./"):
        cleaned = cleaned[2:]
    if cleaned == ".":
        return ""
    return cleaned.rstrip("/").lower()


def _single_path_collides(a: str, b: str) -> bool:
    """Determina si dos rutas normalizadas no vacías colisionan."""
    if "*" in a or "?" in a or "*" in b or "?" in b:
        return True
    if a == b:
        return True
    return a.startswith(b + "/") or b.startswith(a + "/")


def paths_collide(set_a: set[str], set_b: set[str]) -> bool:
    """Evalúa si dos conjuntos de rutas tienen colisión exacta, ancestro/hijo o comodín."""
    norm_a = {normalize_rel_path(p) for p in set_a}
    norm_a.discard("")
    norm_b = {normalize_rel_path(p) for p in set_b}
    norm_b.discard("")
    if not norm_a or not norm_b:
        return False
    for a in norm_a:
        for b in norm_b:
            if _single_path_collides(a, b):
                return True
    return False


def _validate_task_graph(tasks: list[TaskSpec]) -> None:
    """Verifica unicidad de IDs, existencia de dependencias y ausencia de ciclos."""
    by_id: dict[str, TaskSpec] = {}
    for task in tasks:
        if task.id in by_id:
            raise ValueError(f"ID de tarea duplicado en el plan: '{task.id}'")
        by_id[task.id] = task

    for task in tasks:
        for dep in task.depends_on:
            if dep not in by_id:
                raise ValueError(
                    f"La tarea '{task.id}' depende de un ID inexistente: '{dep}'"
                )

    # Detección determinista de ciclos mediante DFS de 3 colores (0=nuevo, 1=activo, 2=cerrado)
    visit_state: dict[str, int] = {t.id: 0 for t in tasks}
    trail: list[str] = []

    def _dfs(node_id: str) -> None:
        visit_state[node_id] = 1
        trail.append(node_id)
        for dep_id in by_id[node_id].depends_on:
            dep_state = visit_state[dep_id]
            if dep_state == 1:
                cycle_start = trail.index(dep_id)
                cycle_path = " -> ".join([*trail[cycle_start:], dep_id])
                raise ValueError(f"Dependencia circular detectada en el DAG: {cycle_path}")
            if dep_state == 0:
                _dfs(dep_id)
        trail.pop()
        visit_state[node_id] = 2

    for task in tasks:
        if visit_state[task.id] == 0:
            _dfs(task.id)


def _normalized_footprint(task: TaskSpec) -> tuple[bool, set[str]]:
    """Devuelve (tiene_archivos_declarados, conjunto_normalizado_de_files_y_tests)."""
    norm_files = {normalize_rel_path(f) for f in task.files if normalize_rel_path(f)}
    if not norm_files:
        return False, set()
    norm_tests = {normalize_rel_path(t) for t in task.tests if normalize_rel_path(t)}
    return True, norm_files | norm_tests


def plan_execution_waves(
    tasks: list[TaskSpec],
    max_parallel_workers: int = 4,
) -> list[list[TaskSpec]]:
    """Agrupa tareas en olas paralelas libres de conflictos de archivos y dependencias."""
    if max_parallel_workers < 1:
        raise ValueError("max_parallel_workers debe ser al menos 1")
    if not tasks:
        return []

    _validate_task_graph(tasks)

    completed_ids: set[str] = set()
    remaining: list[TaskSpec] = list(tasks)
    waves: list[list[TaskSpec]] = []

    while remaining:
        ready = [
            task
            for task in remaining
            if all(dep in completed_ids for dep in task.depends_on)
        ]
        if not ready:
            raise ValueError("Dependencia circular detectada: ninguna tarea pendiente está lista")

        current_wave: list[TaskSpec] = []
        occupied_paths: set[str] = set()

        for candidate in ready:
            if len(current_wave) >= max_parallel_workers:
                break

            has_declared_files, footprint = _normalized_footprint(candidate)
            if not has_declared_files:
                # Tarea sin files declarados: por seguridad corre aislada en su propia ola
                if not current_wave:
                    current_wave.append(candidate)
                    break
                continue

            if not paths_collide(footprint, occupied_paths):
                current_wave.append(candidate)
                occupied_paths.update(footprint)

        selected_ids = {t.id for t in current_wave}
        completed_ids.update(selected_ids)
        remaining = [t for t in remaining if t.id not in selected_ids]
        waves.append(current_wave)

    return waves


def _clean_csv_token(chunk: str) -> str:
    """Limpia backticks y asteriscos residuales de énfasis Markdown preservando comodines glob."""
    s = chunk.strip()
    changed = True
    while changed and s:
        changed = False
        if len(s) >= 2 and s.startswith("`") and s.endswith("`"):
            s = s[1:-1].strip()
            changed = True
            continue
        if s.startswith("`") or s.endswith("`"):
            s = s.strip("`").strip()
            changed = True
            continue
        if s == "**":
            s = ""
            break
        if (
            len(s) >= 4
            and s.startswith("**")
            and s.endswith("**")
            and not (s.startswith("**/") or s.endswith("/**"))
        ):
            s = s[2:-2].strip()
            changed = True
            continue
        if (
            len(s) >= 3
            and s.startswith("*")
            and s.endswith("*")
            and not (s.startswith("*/") or s.endswith("/*"))
        ):
            s = s[1:-1].strip()
            changed = True
            continue
        if s.startswith("**") and not s.startswith("**/"):
            s = s[2:].strip()
            changed = True
            continue
        if s.endswith("**") and not s.endswith("/**"):
            s = s[:-2].strip()
            changed = True
            continue
        if len(s) >= 2 and s[0] == "*" and s[1].isspace():
            s = s[1:].strip()
            changed = True
            continue
        if len(s) >= 2 and s[-1] == "*" and s[-2].isspace():
            s = s[:-1].strip()
            changed = True
            continue
    return s


def _split_csv_items(raw_value: str) -> list[str]:
    """Extrae ítems limpios de una lista separada por comas ignorando backticks, énfasis y placeholders."""
    items: list[str] = []
    for chunk in raw_value.split(","):
        cleaned = _clean_csv_token(chunk)
        if cleaned.lower() in _PLACEHOLDER_VALUES:
            continue
        items.append(cleaned)
    return items


def _match_task_heading(heading_body: str, level: int = 2) -> tuple[str, str] | None:
    """Extrae (id, title) si el encabezado corresponde a una tarea."""
    if level >= 2:
        explicit = _EXPLICIT_TASK_RE.match(heading_body)
        if explicit:
            return explicit.group(1).strip(), explicit.group(2).strip()

    if 2 <= level <= 4:
        implicit = _IMPLICIT_TASK_RE.match(heading_body)
        if implicit:
            return implicit.group(1).strip(), implicit.group(2).strip()

    return None


def parse_plan_markdown(markdown_text: str) -> list[TaskSpec]:
    """Parsea un documento Markdown de plan extrayendo la lista ordenada de TaskSpec."""
    tasks: list[TaskSpec] = []
    current_id: str | None = None
    current_level: int = 0
    current_title: str = ""
    current_files: list[str] = []
    current_depends: list[str] = []
    current_tests: list[str] = []
    current_desc_lines: list[str] = []

    def _flush_current() -> None:
        nonlocal current_id, current_level
        if current_id is None:
            return
        tasks.append(
            TaskSpec(
                id=current_id,
                title=current_title,
                description="\n".join(current_desc_lines).strip(),
                files=current_files,
                depends_on=current_depends,
                tests=current_tests,
            )
        )
        current_id = None
        current_level = 0

    for line in markdown_text.splitlines():
        heading_match = _HEADING_RE.match(line)
        if heading_match:
            level = len(heading_match.group(1))
            parsed_task = _match_task_heading(heading_match.group(2), level=level)
            if parsed_task is not None:
                _flush_current()
                current_id, current_title = parsed_task
                current_level = level
                current_files = []
                current_depends = []
                current_tests = []
                current_desc_lines = []
                continue

            if current_id is not None and level <= current_level:
                _flush_current()
                continue

            if current_id is None:
                continue

            current_desc_lines.append(line)
            continue

        if current_id is None:
            continue

        bullet_match = _BULLET_RE.match(line)
        if bullet_match:
            key = bullet_match.group(1).strip().lower()
            raw_val = bullet_match.group(2).strip()
            if key in {"files", "file", "archivos", "archivo"}:
                current_files.extend(_split_csv_items(raw_val))
                continue
            if key in {"depends", "depends on", "depends_on", "depende", "depende de"}:
                current_depends.extend(_split_csv_items(raw_val))
                continue
            if key in {"tests", "test", "pruebas", "prueba"}:
                current_tests.extend(_split_csv_items(raw_val))
                continue

        current_desc_lines.append(line)

    _flush_current()
    return tasks


def write_task_briefs(
    project_dir: Path | str,
    waves: list[list[TaskSpec]],
    global_constraints: str = "",
) -> list[Path]:
    """Escribe briefs quirúrgicos en .agents/briefs/task-<id>.md para cada worker."""
    root = Path(project_dir)
    briefs_dir = root / ".agents" / "briefs"
    briefs_dir.mkdir(parents=True, exist_ok=True)

    created_paths: list[Path] = []
    constraints_block = global_constraints.strip()

    for wave_idx, wave in enumerate(waves, start=1):
        parallel_mode = "Paralela" if len(wave) > 1 else "Aislada / Secuencial"
        for task in wave:
            brief_path = briefs_dir / f"task-{task.id}.md"
            report_rel_path = f".agents/reports/task-{task.id}-report.md"

            files_lines = (
                "\n".join(f"- `{f}`" for f in task.files)
                if task.files
                else "- _(Sin archivos predeclarados — ejecución aislada en ola exclusiva)_"
            )
            tests_lines = (
                "\n".join(f"- `{t}`" for t in task.tests)
                if task.tests
                else "- _(Definir tests unitarios correspondientes según TDD)_"
            )
            deps_str = (
                ", ".join(f"`{d}`" for d in task.depends_on) if task.depends_on else "Ninguna"
            )
            contract_line = (
                "- **Contrato de Ejecución**: `no-subagents` "
                "(PROHIBIDO invocar subagentes desde este worker)"
            )
            ownership_note = (
                "Solo puedes crear o modificar los siguientes archivos "
                "(más tus tests asignados y tu reporte):"
            )

            sections: list[str] = [
                f"# Task Brief `{task.id}`: {task.title}",
                "",
                f"- **Ola asignada**: Wave {wave_idx} (Ola {wave_idx} — {parallel_mode})",
                f"- **Dependencias previas**: {deps_str}",
                contract_line,
                f"- **Reporte de Entrega Obligatorio**: `{report_rel_path}`",
                "",
                "## Descripción de la Tarea",
                "",
                task.description or "_Implementar según especificación del proyecto._",
                "",
                "## Propiedad Exclusiva de Archivos Permitidos",
                "",
                ownership_note,
                files_lines,
                "",
                "## Tests Requeridos (TDD Estricto: Red -> Green -> Refactor)",
                "",
                tests_lines,
            ]

            if constraints_block:
                sections.extend(
                    [
                        "",
                        "## Restricciones Globales del Proyecto",
                        "",
                        constraints_block,
                    ]
                )

            sections.extend(
                [
                    "",
                    "## Criterio de Cierre",
                    "",
                    "1. Escribir primero los tests y verificar que fallen en fase roja.",
                    "2. Implementar respetando la propiedad exclusiva de archivos.",
                    "3. Ejecutar `pytest` hasta lograr 100% en verde.",
                    f"4. Documentar evidencia y salida de tests en `{report_rel_path}`.",
                    "",
                ]
            )

            brief_path.write_text("\n".join(sections), encoding="utf-8")
            created_paths.append(brief_path)

    return created_paths
