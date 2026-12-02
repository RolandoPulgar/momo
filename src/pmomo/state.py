"""Fuente única de estado (.agents/pmomo_state.json) y Hot Handoff (vivo <-> solo)."""

from __future__ import annotations

import json
import os
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field

ModeType = Literal["vivo", "solo"]
TierType = Literal[1, 2, 3]
TaskStatusType = Literal["pending", "in_progress", "done", "failed"]

CANONICAL_STAGES: tuple[tuple[int, str, str], ...] = (
    (0, "E0 Spec", "G0"),
    (1, "E1 Pez Dorado", "G1"),
    (2, "E2 Worktree & DAG", "G2"),
    (3, "E3 Escuadrón TDD", "G3"),
    (4, "E4 Certificación momo-qa", "G4"),
    (5, "E5 Integración & Bitácora", "G5"),
)


def _utc_now_iso() -> str:
    """Genera timestamp ISO-8601 con zona horaria UTC explícita."""
    return datetime.now(UTC).isoformat()


class TaskRecord(BaseModel):
    """Registro persistente de una tarea dentro del estado unificado."""

    id: str
    title: str
    files: list[str] = Field(default_factory=list)
    depends_on: list[str] = Field(default_factory=list)
    wave: int = 1
    status: TaskStatusType = "pending"
    worker: str | None = None
    commit: str | None = None


class SpanRecord(BaseModel):
    """Evento de trazabilidad estructurada por etapa o transición."""

    stage: str
    status: str
    details: dict[str, Any] = Field(default_factory=dict)
    ts: str = Field(default_factory=_utc_now_iso)


class PmomoState(BaseModel):
    """Modelo raíz de .agents/pmomo_state.json."""

    schema_version: str = "2.0"
    project: str
    mode: ModeType = "vivo"
    tier: TierType = 1
    current_stage: int = Field(default=0, ge=0, le=5)
    gates_passed: list[str] = Field(default_factory=list)
    worktree_base: str | None = None
    tasks: list[TaskRecord] = Field(default_factory=list)
    spans: list[SpanRecord] = Field(default_factory=list)
    decisions: list[str] = Field(default_factory=list)
    updated_at: str = Field(default_factory=_utc_now_iso)


def state_file_path(project_dir: Path | str) -> Path:
    """Devuelve la ruta canónica hacia .agents/pmomo_state.json."""
    return Path(project_dir) / ".agents" / "pmomo_state.json"


def init_or_load_state(
    project_dir: Path | str,
    project_name: str | None = None,
    mode: ModeType = "vivo",
    tier: TierType | None = None,
) -> PmomoState:
    """Carga .agents/pmomo_state.json si existe; si no, lo inicializa y sincroniza Markdown."""
    root = Path(project_dir)
    path = state_file_path(root)
    if path.is_file():
        raw = json.loads(path.read_text(encoding="utf-8"))
        state = PmomoState.model_validate(raw)
        if tier is not None:
            state.tier = tier
            save_state(root, state, sync_markdown=True)
        return state

    resolved_name = project_name or root.resolve().name or "project"
    state = PmomoState(
        project=resolved_name,
        mode=mode,
        tier=tier or 1,
        updated_at=_utc_now_iso(),
    )
    save_state(root, state, sync_markdown=True)
    return state


def _atomic_write_text(path: Path, content: str) -> None:
    """Escribe contenido de texto de forma atómica y crash-safe (NamedTemporaryFile + fsync + replace)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_name: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            "w",
            encoding="utf-8",
            dir=path.parent,
            delete=False,
            suffix=".tmp",
        ) as f:
            tmp_name = f.name
            f.write(content)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_name, path)
    except BaseException:
        if tmp_name is not None:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
        raise


def _escape_md_cell(value: str) -> str:
    """Escapa pipes y saltos de línea para no romper celdas de tablas Markdown."""
    return value.replace("|", r"\|").replace("\r\n", " ").replace("\n", " ")


def save_state(
    project_dir: Path | str,
    state: PmomoState,
    sync_markdown: bool = True,
) -> Path:
    """Actualiza updated_at en UTC, persiste el JSON y opcionalmente regenera PROJECT_STATUS.md."""
    root = Path(project_dir)
    path = state_file_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)

    state.updated_at = _utc_now_iso()
    payload = state.model_dump(mode="json")
    _atomic_write_text(
        path,
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
    )

    if sync_markdown:
        md_path = root / "docs" / "PROJECT_STATUS.md"
        md_path.parent.mkdir(parents=True, exist_ok=True)
        _atomic_write_text(md_path, render_status_markdown(state))

    return path


def switch_mode(
    project_dir: Path | str,
    new_mode: ModeType,
    reason: str = "hot_handoff",
) -> PmomoState:
    """Cambia en caliente entre modo vivo y solo preservando progreso, tareas y commits."""
    state = init_or_load_state(project_dir)
    old_mode = state.mode
    state.mode = new_mode
    state.spans.append(
        SpanRecord(
            stage="mode_handoff",
            status=f"{old_mode}->{new_mode}",
            details={"reason": reason},
            ts=_utc_now_iso(),
        )
    )
    save_state(project_dir, state, sync_markdown=True)
    return state


def record_span(
    project_dir: Path | str,
    stage: str,
    status: str,
    details: dict[str, Any] | None = None,
) -> PmomoState:
    """Registra un span de observabilidad en UTC y guarda el estado."""
    state = init_or_load_state(project_dir)
    state.spans.append(
        SpanRecord(
            stage=stage,
            status=status,
            details=dict(details) if details is not None else {},
            ts=_utc_now_iso(),
        )
    )
    save_state(project_dir, state, sync_markdown=True)
    return state


def mark_gate_passed(
    project_dir: Path | str,
    gate_id: str,
    next_stage: int | None = None,
) -> PmomoState:
    """Marca un Hard Gate como aprobado y opcionalmente avanza current_stage."""
    if next_stage is not None and not (0 <= next_stage <= 5):
        raise ValueError(f"next_stage fuera de rango permitido (0..5): {next_stage}")

    state = init_or_load_state(project_dir)
    if gate_id not in state.gates_passed:
        state.gates_passed.append(gate_id)
    if next_stage is not None:
        state.current_stage = next_stage

    save_state(project_dir, state, sync_markdown=True)
    return state


def update_task_status(
    project_dir: Path | str,
    task_id: str,
    status: TaskStatusType,
    worker: str | None = None,
    commit: str | None = None,
) -> PmomoState:
    """Actualiza estado, worker o commit de una tarea existente en pmomo_state.json."""
    state = init_or_load_state(project_dir)
    for task in state.tasks:
        if task.id == task_id:
            task.status = status
            if worker is not None:
                task.worker = worker
            if commit is not None:
                task.commit = commit
            save_state(project_dir, state, sync_markdown=True)
            return state

    raise ValueError(f"Tarea '{task_id}' no encontrada en pmomo_state.json")


def render_status_markdown(state: PmomoState) -> str:
    """Genera la vista Markdown legible docs/PROJECT_STATUS.md a partir de PmomoState."""
    mode_badge = (
        "vivo (Presencial paso a paso)"
        if state.mode == "vivo"
        else "solo (Autónomo desatendido)"
    )
    gates_str = ", ".join(state.gates_passed) if state.gates_passed else "Ninguno"

    lines: list[str] = [
        f"# Estado del Proyecto: {state.project}",
        "",
        f"- **Esquema**: `{state.schema_version}`",
        f"- **Modo Activo**: `{state.mode}` — {mode_badge}",
        f"- **Nivel de Riesgo: L{state.tier}**",
        f"- **Etapa Actual**: `{state.current_stage}`",
        f"- **Gates Aprobados**: {gates_str}",
        f"- **Worktree Base**: `{state.worktree_base or 'N/A'}`",
        f"- **Última Actualización (UTC)**: `{state.updated_at}`",
        "",
        "## Pipeline Canónico (6 Etapas)",
        "",
        "| # | Etapa | Gate | Estado |",
        "|:-:|-------|:----:|--------|",
    ]

    for idx, label, gate in CANONICAL_STAGES:
        if gate in state.gates_passed or idx < state.current_stage:
            stage_state = "Completada"
        elif idx == state.current_stage:
            stage_state = "En curso"
        else:
            stage_state = "Pendiente"
        lines.append(f"| {idx} | {label} | `{gate}` | {stage_state} |")

    lines.extend(["", "## Resumen de Tareas por Ola", ""])
    if not state.tasks:
        lines.append("_No hay tareas registradas todavía._")
    else:
        lines.extend(
            [
                "| Ola | ID | Título | Estado | Worker | Commit |",
                "|:---:|:--:|--------|:------:|--------|--------|",
            ]
        )
        for task in sorted(state.tasks, key=lambda t: (t.wave, t.id)):
            title_col = _escape_md_cell(task.title)
            worker_col = _escape_md_cell(task.worker) if task.worker else "-"
            commit_col = f"`{task.commit}`" if task.commit else "-"
            lines.append(
                f"| {task.wave} | `{task.id}` | {title_col} "
                f"| `{task.status}` | {worker_col} | {commit_col} |"
            )

    if state.decisions:
        lines.extend(["", "## Decisiones Registradas", ""])
        for decision in state.decisions:
            lines.append(f"- {decision}")

    lines.append("")
    return "\n".join(lines)


def get_status_summary(project_dir: Path | str) -> dict[str, Any]:
    """Devuelve diccionario estructurado para el comando CLI `pmomo status`."""
    root = Path(project_dir)
    path = state_file_path(root)
    if not path.is_file():
        return {
            "exists": False,
            "project": root.resolve().name or "project",
            "mode": None,
            "tier": None,
            "current_stage": None,
            "gates_passed": [],
            "tasks_done": 0,
            "tasks_total": 0,
            "last_span": None,
        }

    state = init_or_load_state(root)
    tasks_done = sum(1 for t in state.tasks if t.status == "done")
    last_span = state.spans[-1].model_dump(mode="json") if state.spans else None
    return {
        "exists": True,
        "project": state.project,
        "mode": state.mode,
        "tier": state.tier,
        "current_stage": state.current_stage,
        "gates_passed": list(state.gates_passed),
        "tasks_done": tasks_done,
        "tasks_total": len(state.tasks),
        "last_span": last_span,
    }
