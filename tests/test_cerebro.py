"""Tests unitarios TDD para pmomo.cerebro (Code Mode Obsidian & Bitacora)."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
from typing import Any

import pytest

from pmomo.cerebro import (
    build_bitacora_payload,
    format_digest_compact,
    parse_obsidian_digest,
)
from pmomo.qa import scan_security
from pmomo.state import TaskRecord, init_or_load_state, save_state


def test_parse_obsidian_digest_extracts_open_pendientes_decisions_and_commits() -> None:
    """Extrae notas, pendientes abiertos, decisiones, commits y archivos sin duplicar."""
    sample_md = "\n".join(
        [
            "===== 01-proyectos/demo/2026-11-25.md =====",
            "## Decisiones",
            "- Usar SQLite local — cero dependencias externas",
            "- Validar payloads con Pydantic v2",
            "## Pendientes",
            "- [x] Inicializar repositorio base",
            "- [ ] Implementar parser Obsidian",
            "- [ ] Configurar CI en Gitea",
            "## Commits y archivos",
            "- abc1111 feat: bootstrap project",
            "- Archivo: src/pmomo/state.py",
            "- Archivo: src/pmomo/cli.py",
            "",
            "===== 01-proyectos/demo/2026-11-26.md =====",
            "## Decisiones",
            "- Usar SQLite local — cero dependencias externas",
            "- Limitar digest a 15 lineas para E0",
            "## Pendientes",
            "- [ ] Implementar parser Obsidian",
            "- [ ] Agregar pruebas de sanitizacion",
            "- (ninguno)",
            "## Commits y archivos",
            "- abc1111 feat: bootstrap project",
            "- def2222 feat: add cerebro parser",
            "- Archivo: src/pmomo/cerebro.py",
            "- Archivo: src/pmomo/state.py",
        ]
    )

    digest = parse_obsidian_digest(
        sample_md,
        max_pendientes=2,
        max_decisiones=2,
        max_commits=2,
    )

    assert digest["notes_count"] == 2
    assert digest["pendientes_abiertos"] == [
        "Configurar CI en Gitea",
        "Agregar pruebas de sanitizacion",
    ]
    assert digest["ultimas_decisiones"] == [
        "Validar payloads con Pydantic v2",
        "Limitar digest a 15 lineas para E0",
    ]
    assert digest["ultimos_commits"] == [
        "abc1111 feat: bootstrap project",
        "def2222 feat: add cerebro parser",
    ]
    assert digest["archivos_clave"] == [
        "src/pmomo/state.py",
        "src/pmomo/cli.py",
        "src/pmomo/cerebro.py",
    ]

    empty_digest = parse_obsidian_digest("   \n  ")
    assert empty_digest == {
        "notes_count": 0,
        "pendientes_abiertos": [],
        "ultimas_decisiones": [],
        "ultimos_commits": [],
        "archivos_clave": [],
    }


def test_parse_obsidian_digest_caps_archivos_clave_to_last_8() -> None:
    """Recorta archivos_clave deduplicados a los ultimos 8."""
    lines = ["===== nota.md =====", "## Commits y archivos"]
    for idx in range(1, 11):
        lines.append(f"- Archivo: src/mod_{idx}.py")
    digest = parse_obsidian_digest("\n".join(lines))
    assert len(digest["archivos_clave"]) == 8
    assert digest["archivos_clave"][0] == "src/mod_3.py"
    assert digest["archivos_clave"][-1] == "src/mod_10.py"


def test_format_digest_compact_stays_under_15_lines() -> None:
    """Formatea un resumen compacto de maximo 15 lineas tanto lleno como vacio."""
    full_digest: dict[str, Any] = {
        "notes_count": 4,
        "pendientes_abiertos": [f"Pendiente {i}" for i in range(1, 9)],
        "ultimas_decisiones": [f"Decision {i}" for i in range(1, 6)],
        "ultimos_commits": [f"c0000{i} msg {i}" for i in range(1, 6)],
        "archivos_clave": ["a.py", "b.py"],
    }
    compact = format_digest_compact(full_digest)
    lines = compact.splitlines()

    assert len(lines) <= 15
    assert lines[0] == "[momo-cerebro] Resumen Obsidian (4 notas analizadas)"
    assert "Pendientes abiertos (8):" in lines
    assert "Últimas decisiones (5):" in lines
    assert "Últimos commits (5):" in lines

    empty_compact = format_digest_compact(
        {
            "notes_count": 0,
            "pendientes_abiertos": [],
            "ultimas_decisiones": [],
            "ultimos_commits": [],
        }
    )
    empty_lines = empty_compact.splitlines()
    assert len(empty_lines) <= 15
    assert "  (ninguno)" in empty_lines
    assert "  (ninguna)" in empty_lines


def test_build_bitacora_payload_reads_state_decisions_log_and_sanitizes_git_remote(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Construye payload desde pmomo_state, DECISIONS_LOG.md y git sanitizado."""
    state = init_or_load_state(tmp_path, project_name="agentemomo", mode="solo")
    state.current_stage = 3
    state.gates_passed = ["G0", "G1", "G2"]
    state.decisions = ["E0: Usar Pydantic v2"]
    state.tasks = [
        TaskRecord(
            id="T1",
            title="Parser Obsidian",
            files=[f"src/file_{i}.py" for i in range(6)],
            status="done",
        ),
        TaskRecord(
            id="T2",
            title="Bitacora Builder",
            files=[f"src/file_{i}.py" for i in range(4, 12)],
            status="pending",
        ),
        TaskRecord(
            id="T3",
            title="QA Check",
            files=["tests/test_cerebro.py"],
            status="failed",
        ),
    ]
    save_state(tmp_path, state, sync_markdown=False)

    docs_dir = tmp_path / "docs"
    docs_dir.mkdir(parents=True, exist_ok=True)
    (docs_dir / "DECISIONS_LOG.md").write_text(
        "\n".join(
            [
                "# Decisions Log",
                "",
                "| Timestamp | Contexto | Decisión YAGNI | Alternativa |",
                "|---|---|---|---|",
                "| 2026-11-27T10:00Z | E0 | Usar Pydantic v2 | Dataclasses |",
                "| 2026-11-27T11:00Z | E2 | Cero dependencias externas | LangChain |",
            ]
        ),
        encoding="utf-8",
    )

    remote_with_creds = "http://" + "alice:pass123" + "@git.example.com/team/agentemomo.git"

    def _fake_subprocess_run(
        cmd: list[str],
        **kwargs: Any,
    ) -> subprocess.CompletedProcess[str]:
        assert kwargs.get("shell") is not True
        if "log" in cmd:
            return subprocess.CompletedProcess(
                cmd,
                0,
                stdout="a1b2c3d feat: add parser\ne4f5a6b test: add tdd suite\n",
                stderr="",
            )
        if "remote" in cmd:
            return subprocess.CompletedProcess(
                cmd,
                0,
                stdout=f"{remote_with_creds}\n",
                stderr="",
            )
        return subprocess.CompletedProcess(cmd, 1, stdout="", stderr="unexpected")

    monkeypatch.setattr(subprocess, "run", _fake_subprocess_run)

    payload = build_bitacora_payload(
        project_dir=tmp_path,
        proyecto="agentemomo",
        estado="en-curso",
        save_file=True,
    )

    assert payload["proyecto"] == "agentemomo"
    assert payload["fuente"] == "antigravity"
    assert payload["estado"] == "en-curso"
    assert "agentemomo" in payload["tema"]
    assert "Etapa E3" in payload["tema"]
    assert "G0,G1,G2" in payload["tema"]
    assert "T1: Parser Obsidian" in payload["que_se_hizo"]
    assert any("G0" in item for item in payload["que_se_hizo"])
    assert payload["decisiones"] == [
        "E0: Usar Pydantic v2",
        "E2: Cero dependencias externas",
    ]
    assert payload["pendientes"] == [
        "T2: Bitacora Builder",
        "T3: QA Check",
    ]
    assert payload["commits"] == [
        "a1b2c3d feat: add parser",
        "e4f5a6b test: add tdd suite",
    ]
    assert len(payload["archivos_clave"]) == 10
    assert payload["repo"] == "http://git.example.com/team/agentemomo.git"
    assert "alice" not in payload["repo"]
    assert "pass123" not in payload["repo"]

    saved_file = tmp_path / ".agents" / "last_bitacora_payload.json"
    assert saved_file.is_file()
    saved_data = json.loads(saved_file.read_text(encoding="utf-8"))
    assert saved_data == payload


def test_build_bitacora_payload_fallback_without_git_or_tasks(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Cuando no hay git ni tareas, usa fallbacks limpios y no guarda si save_file=False."""
    init_or_load_state(tmp_path, project_name="empty-proj", mode="vivo")

    def _boom_run(cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        raise FileNotFoundError("git not found")

    monkeypatch.setattr(subprocess, "run", _boom_run)

    payload = build_bitacora_payload(
        project_dir=tmp_path,
        proyecto="ninguno",
        tema="Tema manual",
        estado="terminado",
        save_file=False,
    )

    assert payload["tema"] == "Tema manual"
    assert payload["que_se_hizo"] == ["Sesión en empty-proj (modo vivo)"]
    assert payload["commits"] == []
    assert payload["repo"] == tmp_path.name
    assert not (tmp_path / ".agents" / "last_bitacora_payload.json").exists()


def test_cerebro_module_passes_qa_self_audit() -> None:
    """Verifica con pmomo.qa.scan_security que cerebro.py y test_cerebro.py tienen 0 hallazgos."""
    repo_root = Path(__file__).resolve().parents[1]
    cerebro_path = repo_root / "src" / "pmomo" / "cerebro.py"
    test_path = Path(__file__).resolve()

    assert cerebro_path.is_file()
    for target in (cerebro_path, test_path):
        report = scan_security(target, enable_rea=True, check_private_ips=True)
        assert report["secrets"] == []
        assert report["gitignore_issues"] == []
        assert report["code_vulns"] == []
        assert report["private_ip_hits"] == []
        assert report["score"] == 100
