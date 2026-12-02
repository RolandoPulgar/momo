"""Suite TDD para el CLI unificado pmomo 2.0 (comandos momo-* y aliases legacy)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import types
from pathlib import Path
from typing import Any

import pytest

from pmomo.cli import main

VALID_SPEC_CONTENT = """# Especificación Técnica — Proyecto Demo

## 1. Objetivo y Problema
Automatizar el despacho de órdenes internas reduciendo errores manuales en un 80% medible.

## 2. Invariantes y Líneas Rojas
Nunca persistir credenciales en texto plano ni ejecutar subprocesos con shell habilitado.

## 3. Alcance (In-Scope / Out-of-Scope)
- **IN-SCOPE:** API REST de órdenes, validador de esquemas y persistencia transaccional.
- **OUT-OF-SCOPE:** Pasarela de pagos internacional y facturación electrónica externa.

## 4. Modelos de Datos y Contratos
Modelo `OrderPayload(order_id: str, items: list[str], priority: int)` validado con Pydantic v2.

## 5. Casos Borde y Resiliencia
Reintentos exponenciales con timeout estricto de 3 segundos y rollback atómico ante fallos.

## 6. Criterios de Aceptación y Plan de Tests
- [x] `test_order_validation_rejects_empty_items` verifica rechazo determinista HTTP 422.
"""

SAMPLE_PLAN_MARKDOWN = """# Plan MVP Demo

## Task T1: Motor de autenticación
- Files: src/auth.py
- Tests: tests/test_auth.py
- Depends on: none
Implementar validación de sesiones sin dependencias externas.

## Task T2: Motor de facturación
- Files: src/billing.py
- Tests: tests/test_billing.py
- Depends on: none
Implementar cálculo de totales aislado de auth.

## Task T3: Endpoint integrador
- Files: src/api.py, src/auth.py
- Tests: tests/test_api.py
- Depends on: T1, T2
Integrar autenticación y facturación en el router principal.
"""


def test_cli_help_and_no_args_returns_zero(capsys: pytest.CaptureFixture[str]) -> None:
    """Sin argumentos o con --help muestra el panel momo 2.0 y devuelve 0."""
    rc_empty = main([])
    out_empty = capsys.readouterr().out
    assert rc_empty == 0
    assert "momo" in out_empty.lower()
    assert "init" in out_empty
    assert "vivo" in out_empty
    assert "solo" in out_empty
    assert "qa" in out_empty

    rc_help = main(["--help"])
    out_help = capsys.readouterr().out
    assert rc_help == 0
    assert "init" in out_help
    assert "qa" in out_help


def test_cli_spec_and_review_rejects_blank_then_approves_valid(
    tmp_project: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """`pmomo spec` crea plantilla que `review` rechaza (1) hasta completarla y sellarla (0)."""
    rc_spec = main(["spec", "SPEC.md", "--path", str(tmp_project)])
    assert rc_spec == 0
    spec_file = tmp_project / "docs" / "SPEC.md"
    assert spec_file.is_file()
    _ = capsys.readouterr()

    rc_rejected = main(["review", str(spec_file)])
    out_rejected = capsys.readouterr().out
    assert rc_rejected == 1
    assert "REJECTED" in out_rejected

    spec_file.write_text(VALID_SPEC_CONTENT, encoding="utf-8")
    rc_approved = main(["review", str(spec_file), "--seal"])
    out_approved = capsys.readouterr().out
    assert rc_approved == 0
    assert "APPROVED" in out_approved
    assert "GOLDFISH SEAL: APPROVED" in spec_file.read_text(encoding="utf-8")


def test_cli_vivo_to_solo_hot_handoff_and_status(
    tmp_project: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Verifica arranque en `vivo`, Hot Handoff a `solo` (y vuelta a `vivo`) y `status`."""
    (tmp_project / "docs").mkdir(parents=True, exist_ok=True)
    (tmp_project / "docs" / "SPEC.md").write_text(VALID_SPEC_CONTENT, encoding="utf-8")
    plan_path = tmp_project / "docs" / "PLAN_MVP.md"
    plan_path.write_text(SAMPLE_PLAN_MARKDOWN, encoding="utf-8")

    # 1. Inicia en modo vivo
    rc_vivo = main(["vivo", str(tmp_project), "--plan", str(plan_path)])
    out_vivo = capsys.readouterr().out
    assert rc_vivo == 0
    assert "vivo" in out_vivo.lower()

    state_path = tmp_project / ".agents" / "pmomo_state.json"
    assert state_path.is_file()
    state_vivo = json.loads(state_path.read_text(encoding="utf-8"))
    assert state_vivo["mode"] == "vivo"

    # 2. Hot Handoff vivo -> solo generando briefs autónomos
    rc_solo = main(["solo", str(tmp_project)])
    out_solo = capsys.readouterr().out
    assert rc_solo == 0
    assert "/momo-solo" in out_solo

    state_solo = json.loads(state_path.read_text(encoding="utf-8"))
    assert state_solo["mode"] == "solo"
    assert any(
        s["stage"] == "mode_handoff"
        and s["status"] == "vivo->solo"
        and s["details"].get("reason") == "cli_solo"
        for s in state_solo["spans"]
    )
    assert (tmp_project / ".agents" / "briefs" / "task-T1.md").is_file()
    assert (tmp_project / ".agents" / "briefs" / "task-T2.md").is_file()
    assert (tmp_project / ".agents" / "briefs" / "task-T3.md").is_file()

    # 3. Consulta status en modo solo
    rc_status = main(["status", str(tmp_project)])
    out_status = capsys.readouterr().out
    assert rc_status == 0
    assert "solo" in out_status

    # 4. Hot Handoff de regreso solo -> vivo mediante alias legacy `orchestrator`
    rc_orch = main(["orchestrator", str(tmp_project)])
    _ = capsys.readouterr()
    assert rc_orch == 0
    state_back = json.loads(state_path.read_text(encoding="utf-8"))
    assert state_back["mode"] == "vivo"
    assert any(
        s["stage"] == "mode_handoff"
        and s["status"] == "solo->vivo"
        and s["details"].get("reason") == "cli_vivo"
        for s in state_back["spans"]
    )


def test_cli_dag_plans_waves_and_writes_briefs(
    tmp_project: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """`pmomo dag` calcula olas paralelas sin colisión, escribe briefs y detecta ciclos."""
    plan_file = tmp_project / "PLAN.md"
    plan_file.write_text(SAMPLE_PLAN_MARKDOWN, encoding="utf-8")

    rc = main(
        [
            "dag",
            str(plan_file),
            "--project",
            str(tmp_project),
            "--max-workers",
            "4",
            "--write-briefs",
        ]
    )
    out = capsys.readouterr().out
    assert rc == 0
    assert "Ola 1: [T1, T2] (paralelo)" in out
    assert "Ola 2: [T3]" in out
    assert (tmp_project / ".agents" / "briefs" / "task-T1.md").is_file()
    assert (tmp_project / ".agents" / "briefs" / "task-T3.md").is_file()

    # Ciclo inválido devuelve código de salida 1
    cyclic_plan = tmp_project / "CYCLIC.md"
    cyclic_plan.write_text(
        "## Task A: Uno\n- Files: a.py\n- Depends on: B\n\n"
        "## Task B: Dos\n- Files: b.py\n- Depends on: A\n",
        encoding="utf-8",
    )
    rc_cycle = main(["dag", str(cyclic_plan), "--project", str(tmp_project)])
    _ = capsys.readouterr()
    assert rc_cycle == 1


def test_cli_qa_returns_nonzero_on_secret_and_zero_when_clean(
    tmp_project: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """`pmomo qa` bloquea con exit code 1 ante secretos expuestos y pasa con 0 al limpiar."""
    (tmp_project / "tests").mkdir(parents=True, exist_ok=True)
    (tmp_project / "docs").mkdir(parents=True, exist_ok=True)
    (tmp_project / "docs" / "SPEC.md").write_text(VALID_SPEC_CONTENT, encoding="utf-8")
    (tmp_project / ".gitignore").write_text(".env\n__pycache__/\n", encoding="utf-8")

    app_py = tmp_project / "app.py"
    synthetic_token = "ghp" + "_" + ("X" * 28)
    app_py.write_text(f'TOKEN = "{synthetic_token}"\n', encoding="utf-8")

    rc_dirty = main(["qa", str(tmp_project), "--mode", "full", "--html", "--backlog"])
    out_dirty = capsys.readouterr().out
    assert rc_dirty == 1
    assert "False" in out_dirty or "BLOCKED" in out_dirty
    assert (tmp_project / "reports" / "momo_qa_report.html").is_file()
    assert (tmp_project / "docs" / "SUBSANACION_BACKLOG.md").is_file()

    # Alias legacy `audit` también bloquea con 1 mientras exista el secreto
    assert main(["audit", str(tmp_project)]) == 1
    _ = capsys.readouterr()

    # Limpiamos el secreto y verificamos exit code 0 en `qa` y `preflight`
    app_py.write_text('TOKEN = "${APP_TOKEN}"\n', encoding="utf-8")
    rc_clean = main(["qa", str(tmp_project), "--mode", "full"])
    out_clean = capsys.readouterr().out
    assert rc_clean == 0
    assert "100" in out_clean

    assert main(["preflight", str(tmp_project)]) == 0
    _ = capsys.readouterr()


def test_cli_init_invokes_smart_init(
    tmp_project: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """`pmomo init` y alias `pmomo adopt` invocan perezosamente `smart_init` con firma exacta."""
    calls: list[dict[str, Any]] = []

    def fake_smart_init(
        *,
        project_dir: Path | str,
        project_name: str | None = None,
        mode: str = "auto",
        with_gitea: bool = False,
    ) -> dict[str, Any]:
        resolved_mode = "adopt" if mode == "adopt" else "new"
        calls.append(
            {
                "project_dir": Path(project_dir),
                "project_name": project_name,
                "mode": mode,
                "with_gitea": with_gitea,
            }
        )
        return {
            "ok": True,
            "mode": resolved_mode,
            "project": project_name or Path(project_dir).name,
        }

    fake_mod = types.ModuleType("pmomo.init_adopt")
    fake_mod.smart_init = fake_smart_init  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "pmomo.init_adopt", fake_mod)

    rc_init = main(["init", str(tmp_project), "--mode", "new", "--name", "demo-app", "--gitea"])
    out_init = capsys.readouterr().out
    assert rc_init == 0
    assert len(calls) == 1
    assert calls[0] == {
        "project_dir": tmp_project,
        "project_name": "demo-app",
        "mode": "new",
        "with_gitea": True,
    }
    assert "demo-app" in out_init

    rc_adopt = main(["adopt", str(tmp_project)])
    out_adopt = capsys.readouterr().out
    assert rc_adopt == 0
    assert len(calls) == 2
    assert calls[1]["mode"] == "adopt"
    assert "adopt" in out_adopt.lower()


def test_cli_doctor_map_graph_pdf_and_module_entrypoint(
    tmp_project: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Cubre subcomandos auxiliares `doctor`, `map`, `graph`, `pdf` y `python -m pmomo`."""
    import pmomo.doctor as doctor_mod
    import pmomo.pdf_client as pdf_mod

    monkeypatch.setattr(
        doctor_mod,
        "run_doctor",
        lambda path=None, verbose=True: {"ok": True, "online_count": 5, "total_checks": 10},
    )
    assert main(["doctor", str(tmp_project)]) == 0

    mapper_calls: list[tuple[str, Path]] = []
    fake_mapper = types.ModuleType("pmomo.mapper")
    fake_mapper.map_project = lambda *, project_dir: (  # type: ignore[attr-defined]
        mapper_calls.append(("map", Path(project_dir))) or {"ok": True, "files": 3}
    )
    fake_mapper.build_graph = lambda *, project_dir: (  # type: ignore[attr-defined]
        mapper_calls.append(("graph", Path(project_dir))) or {"ok": True, "nodes": 7}
    )
    monkeypatch.setitem(sys.modules, "pmomo.mapper", fake_mapper)

    assert main(["map", str(tmp_project)]) == 0
    assert main(["graph", str(tmp_project)]) == 0
    assert mapper_calls == [("map", tmp_project), ("graph", tmp_project)]

    md_file = tmp_project / "doc.md"
    md_file.write_text("# Hola\n", encoding="utf-8")
    out_pdf = tmp_project / "doc.pdf"
    monkeypatch.setattr(
        pdf_mod,
        "compile_pdf",
        lambda input_path, output_path=None: {
            "ok": True,
            "output_path": str(output_path or out_pdf),
            "bytes": 512,
        },
    )
    assert main(["pdf", str(md_file), "-o", str(out_pdf)]) == 0
    _ = capsys.readouterr()

    # Ejecución real de `python -m pmomo --help`
    src_dir = str(Path(__file__).resolve().parents[1] / "src")
    proc = subprocess.run(
        [sys.executable, "-m", "pmomo", "--help"],
        capture_output=True,
        text=True,
        check=False,
        env={**os.environ, "PYTHONPATH": src_dir},
    )
    assert proc.returncode == 0
    assert "momo" in proc.stdout.lower()


def test_cli_dag_docs_plans_writes_briefs_at_project_root_and_solo_resolves_plan(
    tmp_project: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """`pmomo dag docs/plans/plan.md --write-briefs` escribe en la raíz del proyecto."""
    plans_dir = tmp_project / "docs" / "plans"
    plans_dir.mkdir(parents=True, exist_ok=True)
    plan_file = plans_dir / "plan.md"
    plan_file.write_text(SAMPLE_PLAN_MARKDOWN, encoding="utf-8")

    rc_dag = main(["dag", str(plan_file), "--write-briefs"])
    _ = capsys.readouterr()
    assert rc_dag == 0
    assert (tmp_project / ".agents" / "briefs" / "task-T1.md").is_file()
    assert not (plans_dir / ".agents").exists()

    # `pmomo solo` sin --plan detecta docs/plans/plan.md automáticamente
    rc_solo = main(["solo", str(tmp_project)])
    out_solo = capsys.readouterr().out
    assert rc_solo == 0
    assert "Olas DAG    : 2 ola(s)" in out_solo


def test_cli_gate_and_task_update_state_and_status_md(
    tmp_project: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """`pmomo gate` y `pmomo task` actualizan pmomo_state.json y PROJECT_STATUS.md."""
    plans_dir = tmp_project / "docs" / "plans"
    plans_dir.mkdir(parents=True, exist_ok=True)
    (plans_dir / "plan.md").write_text(SAMPLE_PLAN_MARKDOWN, encoding="utf-8")

    assert main(["solo", str(tmp_project)]) == 0
    assert main(["gate", "G0", "--path", str(tmp_project)]) == 0
    assert (
        main(
            [
                "task",
                "T1",
                "done",
                "--worker",
                "coder-1",
                "--commit",
                "abc1234",
                "--path",
                str(tmp_project),
            ]
        )
        == 0
    )
    _ = capsys.readouterr()

    st = json.loads((tmp_project / ".agents" / "pmomo_state.json").read_text(encoding="utf-8"))
    assert "G0" in st["gates_passed"]
    assert st["current_stage"] == 1
    t1 = next(t for t in st["tasks"] if t["id"] == "T1")
    assert t1["status"] == "done"
    assert t1["worker"] == "coder-1"
    assert t1["commit"] == "abc1234"
    status_md = (tmp_project / "docs" / "PROJECT_STATUS.md").read_text(encoding="utf-8")
    assert "abc1234" in status_md


def test_cli_cerebro_digest_and_payload(
    tmp_project: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """`momo cerebro digest` y `payload` filtran notas Obsidian y arman payload JSON."""
    notes_file = tmp_project / "notas_obsidian.md"
    notes_file.write_text(
        "===== Nota 1 =====\n"
        "## Pendientes\n"
        "- [ ] Configurar backup semanal\n"
        "## Decisiones\n"
        "- Usar SSH sin root directo\n"
        "## Commits y Archivos\n"
        "- abc1234 feat: hardened sshd\n"
        "- Archivo: docs/SPEC.md\n",
        encoding="utf-8",
    )

    rc_digest = main(["cerebro", "digest", "--input", str(notes_file)])
    out_digest = capsys.readouterr().out
    assert rc_digest == 0
    assert "[momo-cerebro] Resumen Obsidian" in out_digest
    assert "Configurar backup semanal" in out_digest

    rc_payload = main(
        [
            "cerebro",
            "payload",
            "--path",
            str(tmp_project),
            "--proyecto",
            "servidores",
            "--tema",
            "Demo",
            "--json",
        ]
    )
    out_payload = capsys.readouterr().out
    assert rc_payload == 0
    assert "[momo-cerebro] Payload generado para proyecto: servidores" in out_payload
    payload_file = tmp_project / ".agents" / "last_bitacora_payload.json"
    assert payload_file.is_file()
    saved = json.loads(payload_file.read_text(encoding="utf-8"))
    assert saved["proyecto"] == "servidores"
    assert saved["tema"] == "Demo"


def test_cli_tier_flag_and_version_3_0_0(
    tmp_project: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Valida `--tier`/`-L` en `init`, `vivo`, `solo`, `status` y versión `3.0.0`."""
    rc_ver = main(["--version"])
    assert rc_ver == 0
    assert "3.0.0" in capsys.readouterr().out

    # `init --tier 2` crea el estado con tier=2
    rc_init = main(["init", str(tmp_project), "--mode", "new", "--tier", "2"])
    out_init = capsys.readouterr().out
    assert rc_init == 0
    assert "L2" in out_init
    st = json.loads((tmp_project / ".agents" / "pmomo_state.json").read_text(encoding="utf-8"))
    assert st["tier"] == 2

    # `status` muestra `Nivel: L2`
    rc_status = main(["status", str(tmp_project)])
    out_status = capsys.readouterr().out
    assert rc_status == 0
    assert "Nivel: L2" in out_status

    # `vivo -L 3` y `solo -L 1` actualizan el nivel en el estado
    assert main(["vivo", str(tmp_project), "-L", "3"]) == 0
    out_vivo = capsys.readouterr().out
    assert "Nivel: L3" in out_vivo
    assert json.loads((tmp_project / ".agents" / "pmomo_state.json").read_text("utf-8"))["tier"] == 3

    assert main(["solo", str(tmp_project), "--tier", "1"]) == 0
    out_solo = capsys.readouterr().out
    assert "Nivel: L1" in out_solo
    assert json.loads((tmp_project / ".agents" / "pmomo_state.json").read_text("utf-8"))["tier"] == 1
