"""Suite TDD para src/pmomo/init_adopt.py (/momo-init inteligente)."""

from __future__ import annotations

import io
import json
import urllib.error
from pathlib import Path
from typing import Any, Self
from unittest.mock import patch

import pytest

from pmomo.config import PmomoConfig, ServicesConfig
from pmomo.init_adopt import detect_existing_code, merge_gitignore, smart_init


def test_detect_existing_code_ignores_metadata_and_docs(tmp_project: Path) -> None:
    """Un directorio vacío o solo con metadatos de pmomo/git no se considera código previo."""
    assert detect_existing_code(tmp_project) is False

    (tmp_project / ".git").mkdir()
    (tmp_project / ".git" / "HEAD").write_text("ref: refs/heads/main\n", "utf-8")
    (tmp_project / ".agents" / "rules").mkdir(parents=True)
    (tmp_project / ".agents" / "rules" / "pmomo.md").write_text("# Rules\n", "utf-8")
    (tmp_project / "docs").mkdir()
    (tmp_project / "docs" / "SPEC.md").write_text("# Spec\n", "utf-8")
    (tmp_project / "reports").mkdir()
    (tmp_project / "reports" / "audit.py").write_text("x = 1\n", "utf-8")
    (tmp_project / ".gitignore").write_text(".env\n", "utf-8")
    (tmp_project / "README.md").write_text("# Demo\n", "utf-8")
    (tmp_project / "pmomo.toml").write_text("[services]\n", "utf-8")

    assert detect_existing_code(tmp_project) is False


@pytest.mark.parametrize(
    "rel_file,content",
    [
        ("src/app.py", "def main(): pass\n"),
        ("package.json", '{"name": "web"}\n'),
        ("pyproject.toml", '[project]\nname = "demo"\n'),
        ("Cargo.toml", '[package]\nname = "demo"\n'),
        ("prisma/schema.prisma", "model Item { id Int @id }\n"),
        ("cmd/main.go", "package main\n"),
    ],
)
def test_detect_existing_code_recognizes_sources_and_manifests(
    tmp_path: Path, rel_file: str, content: str
) -> None:
    """Detecta código fuente o manifiestos de proyecto previos."""
    proj = tmp_path / "case_proj"
    target = proj / rel_file
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, "utf-8")

    assert detect_existing_code(proj) is True


def test_merge_gitignore_creates_preserves_and_is_idempotent(tmp_project: Path) -> None:
    """Crea o fusiona entradas en .gitignore sin borrar reglas previas del usuario."""
    gitignore = tmp_project / ".gitignore"
    entries = [".env", "pmomo.toml", ".worktrees/", "reports/", "__pycache__/"]

    gitignore.write_text("# Reglas del usuario\n*.log\n.env\n", encoding="utf-8")

    changed_first = merge_gitignore(gitignore, entries)
    assert changed_first is True

    text = gitignore.read_text(encoding="utf-8")
    assert "# Reglas del usuario" in text
    assert "*.log" in text
    assert text.splitlines().count(".env") == 1
    for entry in entries:
        assert entry in text.splitlines()

    changed_second = merge_gitignore(gitignore, entries)
    assert changed_second is False


def test_smart_init_new_project_with_dynamic_skill_discovery(tmp_project: Path) -> None:
    """En carpeta vacía crea estructura base y reglas ligeras sin copiar carpetas de skills."""
    res = smart_init(tmp_project, project_name="alpha-app", mode="auto")

    assert res["ok"] is True
    assert res["action"] == "initialized"
    assert res["project"] == "alpha-app"
    assert res["mapped"] is False

    # Dynamic Skill Discovery: solo reglas ligeras, CERO carpetas pesadas en .agents/skills
    rules_path = tmp_project / ".agents" / "rules" / "pmomo.md"
    assert rules_path.is_file()
    rules_text = rules_path.read_text(encoding="utf-8")
    assert "Elefante" in rules_text
    assert "Pez Dorado" in rules_text
    assert "Gatekeeper" in rules_text
    assert "/momo-vivo" in rules_text
    assert "/momo-solo" in rules_text
    assert "YAGNI estricto" in rules_text
    assert "Cero abstracciones prematuras" in rules_text
    assert "momo 3.0" in rules_text
    assert "L1" in rules_text and "L2" in rules_text and "L3" in rules_text
    assert res["tier"] == 1
    assert not (tmp_project / ".agents" / "skills").exists()

    expected_created = {
        ".agents/rules/pmomo.md",
        "docs/PRD.md",
        "docs/ARCHITECTURE.md",
        "docs/DESIGN.md",
        "docs/SPEC.md",
        "README.md",
        ".gitignore",
        ".agents/pmomo_state.json",
        "docs/PROJECT_STATUS.md",
    }
    assert expected_created.issubset(set(res["created_files"]))
    for rel in expected_created:
        assert (tmp_project / rel).is_file()


def test_init_auto_detects_existing_code(tmp_project: Path) -> None:
    """Auto-detecta código previo, ejecuta flujo adopt + mapeo y preserva archivos existentes."""
    (tmp_project / "src").mkdir(parents=True)
    (tmp_project / "src" / "api.py").write_text(
        '@app.get("/v1/items")\ndef get_items():\n    return []\n',
        encoding="utf-8",
    )
    original_readme = "# Proyecto Existente Intacto\nContenido original del equipo.\n"
    original_spec = "# Especificación Previa del Cliente\nNo sobrescribir jamás.\n"
    (tmp_project / "README.md").write_text(original_readme, encoding="utf-8")
    (tmp_project / "docs").mkdir(parents=True)
    (tmp_project / "docs" / "SPEC.md").write_text(original_spec, encoding="utf-8")

    res = smart_init(tmp_project, mode="auto")

    assert res["ok"] is True
    assert res["action"] == "adopted"
    assert res["mapped"] is True
    assert "README.md" in res["preserved_files"]
    assert "docs/SPEC.md" in res["preserved_files"]

    assert (tmp_project / "README.md").read_text(encoding="utf-8") == original_readme
    assert (tmp_project / "docs" / "SPEC.md").read_text(encoding="utf-8") == original_spec

    app_map = tmp_project / "docs" / "knowledge_base" / "APP_MAP.md"
    assert app_map.is_file()
    assert "/v1/items" in app_map.read_text(encoding="utf-8")


def test_smart_init_explicit_modes_and_validation(tmp_project: Path) -> None:
    """Soporta forzar mode='new' o mode='adopt' y rechaza modos desconocidos."""
    res_adopt = smart_init(tmp_project, mode="adopt")
    assert res_adopt["action"] == "adopted"
    assert res_adopt["mapped"] is True

    with pytest.raises(ValueError):
        smart_init(tmp_project, mode="invalid_mode")  # type: ignore[arg-type]

    proj_l2 = tmp_project / "proj_l2"
    res_l2 = smart_init(proj_l2, project_name="app-l2", mode="new", tier=2)
    assert res_l2["tier"] == 2
    saved_state = json.loads((proj_l2 / ".agents" / "pmomo_state.json").read_text(encoding="utf-8"))
    assert saved_state["tier"] == 2


def test_smart_init_with_gitea_and_graceful_error_handling(tmp_project: Path) -> None:
    """Crea repositorio privado en Gitea vía urllib.request y captura fallos de red limpiamente."""
    cfg = PmomoConfig(
        services=ServicesConfig(
            gitea_url="http://localhost:3001",
            gitea_token="placeholder_gitea_token_value",
        )
    )

    captured_req: dict[str, Any] = {}

    class _DummyResponse(io.BytesIO):
        status = 201

        def __enter__(self) -> Self:
            return self

        def __exit__(self, *args: object) -> None:
            self.close()

    def _fake_urlopen(req: Any, timeout: float = 10) -> _DummyResponse:
        captured_req["url"] = req.full_url
        captured_req["method"] = req.get_method()
        captured_req["headers"] = dict(req.header_items())
        captured_req["body"] = json.loads(req.data.decode("utf-8"))
        return _DummyResponse(b'{"id": 1, "private": true}')

    with patch("pmomo.init_adopt.urllib.request.urlopen", side_effect=_fake_urlopen):
        res = smart_init(tmp_project, project_name="repo-privado", with_gitea=True, config=cfg)

    assert res["ok"] is True
    assert captured_req["url"] == "http://localhost:3001/api/v1/user/repos"
    assert captured_req["method"] == "POST"
    assert captured_req["body"]["name"] == "repo-privado"
    assert captured_req["body"]["private"] is True

    # Fallo de red no debe abortar smart_init
    proj2 = tmp_project.parent / "proj_offline_gitea"
    with patch(
        "pmomo.init_adopt.urllib.request.urlopen",
        side_effect=urllib.error.URLError("offline"),
    ):
        res_offline = smart_init(proj2, project_name="repo-offline", with_gitea=True, config=cfg)

    assert res_offline["ok"] is True
