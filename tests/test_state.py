"""Tests unitarios TDD para src/pmomo/state.py (Estado Unificado y Hot Handoff)."""

from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path

import pytest

from pmomo.state import (
    PmomoState,
    SpanRecord,
    TaskRecord,
    _atomic_write_text,
    get_status_summary,
    init_or_load_state,
    mark_gate_passed,
    record_span,
    render_status_markdown,
    save_state,
    state_file_path,
    switch_mode,
    update_task_status,
)


def _assert_valid_utc_iso(ts: str) -> None:
    parsed = datetime.fromisoformat(ts)
    assert parsed.tzinfo is not None
    assert parsed.utcoffset() is not None
    assert parsed.utcoffset().total_seconds() == 0


def test_state_file_path_returns_agents_json(tmp_project: Path) -> None:
    expected = tmp_project / ".agents" / "pmomo_state.json"
    assert state_file_path(tmp_project) == expected
    assert state_file_path(str(tmp_project)) == expected


def test_init_or_load_creates_new_state_and_markdown(tmp_project: Path) -> None:
    state = init_or_load_state(tmp_project, project_name="demo-app", mode="vivo")

    assert isinstance(state, PmomoState)
    assert state.schema_version == "2.0"
    assert state.project == "demo-app"
    assert state.mode == "vivo"
    assert state.current_stage == 0
    assert state.gates_passed == []
    assert state.tasks == []
    assert state.spans == []
    assert state.decisions == []
    _assert_valid_utc_iso(state.updated_at)

    json_path = state_file_path(tmp_project)
    md_path = tmp_project / "docs" / "PROJECT_STATUS.md"
    assert json_path.is_file()
    assert md_path.is_file()

    raw = json.loads(json_path.read_text(encoding="utf-8"))
    assert raw["project"] == "demo-app"
    assert raw["mode"] == "vivo"

    # Segunda llamada debe cargar el existente sin sobrescribir el modo ni el proyecto
    loaded = init_or_load_state(tmp_project, project_name="otro-nombre", mode="solo")
    assert loaded.project == "demo-app"
    assert loaded.mode == "vivo"


def test_init_defaults_project_name_to_dir_name(tmp_project: Path) -> None:
    state = init_or_load_state(tmp_project)
    assert state.project == tmp_project.name


def test_save_state_without_markdown_sync(tmp_project: Path) -> None:
    state = PmomoState(
        project="no-md-sync",
        mode="solo",
        updated_at="2026-01-01T00:00:00+00:00",
    )
    saved_path = save_state(tmp_project, state, sync_markdown=False)
    assert saved_path == state_file_path(tmp_project)
    assert saved_path.is_file()
    assert not (tmp_project / "docs" / "PROJECT_STATUS.md").exists()
    # updated_at debe haberse refrescado al guardar
    assert state.updated_at != "2026-01-01T00:00:00+00:00"
    _assert_valid_utc_iso(state.updated_at)


def test_state_hot_handoff_vivo_to_solo_preserves_all_progress(tmp_project: Path) -> None:
    state = init_or_load_state(tmp_project, project_name="handoff-proj", mode="vivo")
    state.current_stage = 3
    state.gates_passed = ["G0", "G1", "G2"]
    state.worktree_base = ".worktrees/momo-main"
    state.decisions = ["Usar SQLite local para desarrollo"]
    state.tasks = [
        TaskRecord(
            id="T1",
            title="Auth API",
            files=["src/auth.py"],
            wave=1,
            status="done",
            worker="worker-1",
            commit="a1b2c3d",
        ),
        TaskRecord(
            id="T2",
            title="UI Login",
            files=["src/ui.py"],
            depends_on=["T1"],
            wave=2,
            status="in_progress",
            worker="worker-2",
        ),
    ]
    save_state(tmp_project, state)

    switched = switch_mode(tmp_project, "solo", reason="user_stepping_out")

    assert switched.mode == "solo"
    assert switched.current_stage == 3
    assert switched.gates_passed == ["G0", "G1", "G2"]
    assert switched.worktree_base == ".worktrees/momo-main"
    assert switched.decisions == ["Usar SQLite local para desarrollo"]
    assert len(switched.tasks) == 2
    assert switched.tasks[0].commit == "a1b2c3d"
    assert switched.tasks[0].status == "done"
    assert switched.tasks[1].status == "in_progress"
    assert len(switched.spans) == 1
    handoff_span = switched.spans[-1]
    assert handoff_span.stage == "mode_handoff"
    assert handoff_span.status == "vivo->solo"
    assert handoff_span.details == {"reason": "user_stepping_out"}
    _assert_valid_utc_iso(handoff_span.ts)

    # Regreso en caliente solo -> vivo
    switched_back = switch_mode(tmp_project, "vivo")
    assert switched_back.mode == "vivo"
    assert switched_back.spans[-1].status == "solo->vivo"
    assert switched_back.spans[-1].details == {"reason": "hot_handoff"}


def test_record_span_and_mark_gate_passed(tmp_project: Path) -> None:
    init_or_load_state(tmp_project, project_name="gates-proj")

    after_span = record_span(
        tmp_project,
        stage="E1_goldfish",
        status="APPROVED",
        details={"rounds": 2},
    )
    assert len(after_span.spans) == 1
    assert after_span.spans[0].stage == "E1_goldfish"
    assert after_span.spans[0].status == "APPROVED"
    assert after_span.spans[0].details == {"rounds": 2}
    _assert_valid_utc_iso(after_span.spans[0].ts)

    after_gate = mark_gate_passed(tmp_project, "G0", next_stage=1)
    assert after_gate.gates_passed == ["G0"]
    assert after_gate.current_stage == 1

    # Idempotente si se marca el mismo gate dos veces
    after_dup = mark_gate_passed(tmp_project, "G0", next_stage=1)
    assert after_dup.gates_passed == ["G0"]

    with pytest.raises(ValueError, match="next_stage"):
        mark_gate_passed(tmp_project, "G1", next_stage=9)


def test_update_task_status_updates_worker_and_commit(tmp_project: Path) -> None:
    state = init_or_load_state(tmp_project, project_name="tasks-proj")
    state.tasks = [
        TaskRecord(id="T1", title="Core Config", files=["src/config.py"], wave=1),
    ]
    save_state(tmp_project, state)

    in_prog = update_task_status(tmp_project, "T1", "in_progress", worker="coder-1")
    assert in_prog.tasks[0].status == "in_progress"
    assert in_prog.tasks[0].worker == "coder-1"
    assert in_prog.tasks[0].commit is None

    done_state = update_task_status(tmp_project, "T1", "done", commit="deadbeef")
    assert done_state.tasks[0].status == "done"
    assert done_state.tasks[0].worker == "coder-1"
    assert done_state.tasks[0].commit == "deadbeef"

    with pytest.raises(ValueError, match="T999"):
        update_task_status(tmp_project, "T999", "done")


def test_render_status_markdown_includes_all_6_canonical_stages(tmp_project: Path) -> None:
    state = PmomoState(
        project="render-proj",
        mode="solo",
        current_stage=2,
        gates_passed=["G0", "G1"],
        tasks=[
            TaskRecord(id="T1", title="Módulo A", wave=1, status="done", commit="1234abc"),
            TaskRecord(id="T2", title="Módulo B", wave=2, status="pending"),
        ],
        spans=[
            SpanRecord(
                stage="E1_goldfish",
                status="APPROVED",
                details={"rounds": 1},
                ts="2026-11-24T20:00:00+00:00",
            )
        ],
        updated_at="2026-11-24T20:05:00+00:00",
    )
    md = render_status_markdown(state)

    for stage_label in (
        "E0 Spec",
        "E1 Pez Dorado",
        "E2 Worktree & DAG",
        "E3 Escuadrón TDD",
        "E4 Certificación momo-qa",
        "E5 Integración & Bitácora",
    ):
        assert stage_label in md

    assert "solo" in md
    assert "T1" in md and "1234abc" in md
    assert "T2" in md


def test_get_status_summary_missing_and_existing(tmp_project: Path) -> None:
    missing_summary = get_status_summary(tmp_project)
    assert missing_summary["exists"] is False
    assert missing_summary["tasks_done"] == 0
    assert missing_summary["tasks_total"] == 0
    assert missing_summary["last_span"] is None

    state = init_or_load_state(tmp_project, project_name="summary-proj", mode="vivo")
    state.tasks = [
        TaskRecord(id="T1", title="Uno", status="done"),
        TaskRecord(id="T2", title="Dos", status="in_progress"),
    ]
    save_state(tmp_project, state)
    mark_gate_passed(tmp_project, "G0", next_stage=1)
    record_span(tmp_project, stage="E0", status="OK", details={"doc": "SPEC.md"})

    summary = get_status_summary(tmp_project)
    assert summary["exists"] is True
    assert summary["project"] == "summary-proj"
    assert summary["mode"] == "vivo"
    assert summary["current_stage"] == 1
    assert summary["gates_passed"] == ["G0"]
    assert summary["tasks_done"] == 1
    assert summary["tasks_total"] == 2
    assert summary["last_span"] is not None
    assert summary["last_span"]["stage"] == "E0"
    assert summary["last_span"]["status"] == "OK"


def test_atomic_write_text_uses_fsync_replace_and_cleans_tmp_on_error(
    tmp_project: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    target = tmp_project / ".agents" / "pmomo_state.json"
    _atomic_write_text(target, '{"ok": true}\n')
    assert target.read_text(encoding="utf-8") == '{"ok": true}\n'
    assert list(target.parent.glob("*.tmp")) == []

    # Verificar que save_state usa _atomic_write_text tanto para JSON como para PROJECT_STATUS.md
    written_targets: list[Path] = []
    real_atomic = _atomic_write_text

    def _spy_atomic(path: Path, content: str) -> None:
        written_targets.append(path)
        real_atomic(path, content)

    monkeypatch.setattr("pmomo.state._atomic_write_text", _spy_atomic)
    state = PmomoState(project="atomic-check", mode="vivo")
    save_state(tmp_project, state, sync_markdown=True)
    assert state_file_path(tmp_project) in written_targets
    assert (tmp_project / "docs" / "PROJECT_STATUS.md") in written_targets

    # Si os.replace falla, el archivo previo queda intacto y el .tmp temporal se limpia
    previous_json = state_file_path(tmp_project).read_text(encoding="utf-8")

    def _boom_replace(src: str | os.PathLike[str], dst: str | os.PathLike[str]) -> None:
        raise OSError("Simulated crash during atomic replace")

    monkeypatch.setattr("pmomo.state._atomic_write_text", real_atomic)
    monkeypatch.setattr(os, "replace", _boom_replace)

    with pytest.raises(OSError, match="Simulated crash"):
        _atomic_write_text(state_file_path(tmp_project), '{"corrupted": true}')

    assert state_file_path(tmp_project).read_text(encoding="utf-8") == previous_json
    assert list(state_file_path(tmp_project).parent.glob("*.tmp")) == []


def test_render_status_markdown_escapes_pipes_in_title_and_worker() -> None:
    state = PmomoState(
        project="escape-proj",
        mode="vivo",
        tasks=[
            TaskRecord(
                id="T1",
                title="Auth | OAuth2 | JWT",
                wave=1,
                status="in_progress",
                worker="coder-1 | shard-a",
                commit="abc1234",
            )
        ],
    )
    md = render_status_markdown(state)
    task_row = next(line for line in md.splitlines() if "`T1`" in line)
    assert r"Auth \| OAuth2 \| JWT" in task_row
    assert r"coder-1 \| shard-a" in task_row
    # Al dividir por pipes NO escapados (precedidos de espacio o inicio/fin), mantiene 6 columnas
    unescaped_splits = [
        col
        for col in task_row.replace(r"\|", "<ESCAPED_PIPE>").strip("|").split("|")
    ]
    assert len(unescaped_splits) == 6


def test_state_tier_defaults_updates_and_backward_compatibility(tmp_project: Path) -> None:
    """Soporta `tier` (1|2|3), retrocompatibilidad sin `tier` y actualización explícita."""
    # Archivo legacy sin clave `tier` debe cargar con tier=1 por defecto
    legacy_path = state_file_path(tmp_project)
    legacy_path.parent.mkdir(parents=True, exist_ok=True)
    legacy_path.write_text(
        json.dumps({"schema_version": "2.0", "project": "legacy-app", "mode": "vivo"}),
        encoding="utf-8",
    )

    loaded_legacy = init_or_load_state(tmp_project)
    assert loaded_legacy.tier == 1

    # Pasar tier=None mantiene el existente; pasar tier=3 actualiza y persiste en JSON/MD
    unchanged = init_or_load_state(tmp_project, tier=None)
    assert unchanged.tier == 1

    updated = init_or_load_state(tmp_project, tier=3)
    assert updated.tier == 3
    raw = json.loads(legacy_path.read_text(encoding="utf-8"))
    assert raw["tier"] == 3
    md = (tmp_project / "docs" / "PROJECT_STATUS.md").read_text(encoding="utf-8")
    assert "Nivel de Riesgo: L3" in md
    assert get_status_summary(tmp_project)["tier"] == 3

    # Creación nueva con tier=2 explícito
    fresh_dir = tmp_project / "fresh_tier2"
    fresh_state = init_or_load_state(fresh_dir, project_name="tier2-app", tier=2)
    assert fresh_state.tier == 2
    assert "Nivel de Riesgo: L2" in render_status_markdown(fresh_state)
