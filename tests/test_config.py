"""Tests unitarios para pmomo.config (TDD)."""

from __future__ import annotations

from pathlib import Path

import pytest

from pmomo.config import (
    OrchestrationConfig,
    PathsConfig,
    PmomoConfig,
    ServicesConfig,
    load_config,
)

ALL_ENV_KEYS = [
    "PMOMO_GITEA_URL",
    "GITEA_URL",
    "PMOMO_GITEA_TOKEN",
    "GITEA_TOKEN",
    "GITEA_ACCESS_TOKEN",
    "PMOMO_STIRLING_PDF_URL",
    "STIRLING_PDF_URL",
    "PMOMO_STIRLING_PDF_KEY",
    "STIRLING_PDF_API_KEY",
    "PMOMO_SEGUNDO_CEREBRO_URL",
    "SEGUNDO_CEREBRO_URL",
    "PMOMO_SEGUNDO_CEREBRO_TOKEN",
    "SEGUNDO_CEREBRO_TOKEN",
    "PMOMO_OLLAMA_URL",
    "OLLAMA_URL",
    "PMOMO_GRAPHIFY_BIN",
    "PMOMO_INKSCAPE_BIN",
    "PMOMO_MAX_GOLDFISH_ROUNDS",
    "PMOMO_MAX_TASK_FIX_ROUNDS",
    "PMOMO_MAX_PARALLEL_WORKERS",
    "PMOMO_ENABLE_REA",
    "PMOMO_ENABLE_E2E",
]


@pytest.fixture(autouse=True)
def clean_pmomo_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Asegura que variables del entorno del host no contaminen los tests."""
    for key in ALL_ENV_KEYS:
        monkeypatch.delenv(key, raising=False)


def test_default_config_is_safe_and_localhost(tmp_project: Path) -> None:
    cfg = load_config(tmp_project)

    assert isinstance(cfg, PmomoConfig)
    assert isinstance(cfg.services, ServicesConfig)
    assert isinstance(cfg.paths, PathsConfig)
    assert isinstance(cfg.orchestration, OrchestrationConfig)

    assert cfg.services.gitea_url == "http://localhost:3001"
    assert cfg.services.gitea_token == ""
    assert cfg.services.stirling_pdf_url == "http://localhost:8088"
    assert cfg.services.stirling_pdf_key == ""
    assert cfg.services.segundo_cerebro_url == "http://localhost:8765/mcp"
    assert cfg.services.segundo_cerebro_token == ""
    assert cfg.services.ollama_url == "http://localhost:11434"

    assert cfg.paths.graphify_bin == "graphify"
    assert cfg.paths.inkscape_bin == "inkscape"

    assert cfg.orchestration.max_goldfish_rounds == 3
    assert cfg.orchestration.max_task_fix_rounds == 3
    assert cfg.orchestration.max_parallel_workers == 4
    assert cfg.orchestration.enable_rea is True
    assert cfg.orchestration.enable_e2e is True


def test_load_config_from_toml_merges_partial_values(tmp_project: Path) -> None:
    toml_file = tmp_project / "pmomo.toml"
    toml_file.write_text(
        '[services]\n'
        'gitea_url = "http://localhost:4000"\n'
        '\n'
        '[paths]\n'
        'graphify_bin = "custom-graphify"\n'
        '\n'
        '[orchestration]\n'
        'max_parallel_workers = 8\n'
        'enable_e2e = false\n',
        encoding="utf-8",
    )

    cfg = load_config(tmp_project)
    assert cfg.services.gitea_url == "http://localhost:4000"
    assert cfg.services.ollama_url == "http://localhost:11434"
    assert cfg.paths.graphify_bin == "custom-graphify"
    assert cfg.paths.inkscape_bin == "inkscape"
    assert cfg.orchestration.max_parallel_workers == 8
    assert cfg.orchestration.enable_e2e is False
    assert cfg.orchestration.enable_rea is True


def test_toml_env_placeholder_expansion(
    tmp_project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TEST_GITEA_SECRET", "tok_from_env_123")
    monkeypatch.delenv("TEST_MISSING_SECRET", raising=False)

    (tmp_project / "pmomo.toml").write_text(
        '[services]\n'
        'gitea_token = "${TEST_GITEA_SECRET}"\n'
        'stirling_pdf_key = "${TEST_MISSING_SECRET}"\n',
        encoding="utf-8",
    )

    cfg = load_config(tmp_project)
    assert cfg.services.gitea_token == "tok_from_env_123"
    assert cfg.services.stirling_pdf_key == ""


def test_env_variables_override_toml_and_defaults(
    tmp_project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_project / "pmomo.toml").write_text(
        '[services]\n'
        'gitea_url = "http://localhost:3001"\n'
        'gitea_token = "toml_token"\n'
        '[orchestration]\n'
        'max_parallel_workers = 2\n',
        encoding="utf-8",
    )

    monkeypatch.setenv("PMOMO_GITEA_URL", "http://gitea.local:3001")
    monkeypatch.setenv("PMOMO_GITEA_TOKEN", "env_pmomo_token")
    monkeypatch.setenv("PMOMO_STIRLING_PDF_URL", "http://pdf.local:8088")
    monkeypatch.setenv("PMOMO_STIRLING_PDF_KEY", "pdf_key_xyz")
    monkeypatch.setenv("PMOMO_SEGUNDO_CEREBRO_URL", "http://brain.local:8765/mcp")
    monkeypatch.setenv("PMOMO_SEGUNDO_CEREBRO_TOKEN", "brain_tok_xyz")
    monkeypatch.setenv("PMOMO_OLLAMA_URL", "http://ollama.local:11434")
    monkeypatch.setenv("PMOMO_MAX_PARALLEL_WORKERS", "6")

    cfg = load_config(tmp_project)
    assert cfg.services.gitea_url == "http://gitea.local:3001"
    assert cfg.services.gitea_token == "env_pmomo_token"
    assert cfg.services.stirling_pdf_url == "http://pdf.local:8088"
    assert cfg.services.stirling_pdf_key == "pdf_key_xyz"
    assert cfg.services.segundo_cerebro_url == "http://brain.local:8765/mcp"
    assert cfg.services.segundo_cerebro_token == "brain_tok_xyz"
    assert cfg.services.ollama_url == "http://ollama.local:11434"
    assert cfg.orchestration.max_parallel_workers == 6


def test_fallback_env_aliases_and_empty_ignore(
    tmp_project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_project / "pmomo.toml").write_text(
        '[services]\n'
        'ollama_url = "http://toml-ollama:11434"\n',
        encoding="utf-8",
    )

    monkeypatch.setenv("GITEA_URL", "http://alias-gitea:3001")
    monkeypatch.setenv("GITEA_ACCESS_TOKEN", "access_tok_fallback")
    monkeypatch.setenv("STIRLING_PDF_API_KEY", "stirling_alias_key")
    monkeypatch.setenv("SEGUNDO_CEREBRO_URL", "http://alias-brain:8765/mcp")
    monkeypatch.setenv("SEGUNDO_CEREBRO_TOKEN", "alias_brain_tok")
    monkeypatch.setenv("OLLAMA_URL", "")  # Vacío: no debe pisar pmomo.toml

    cfg = load_config(tmp_project)
    assert cfg.services.gitea_url == "http://alias-gitea:3001"
    assert cfg.services.gitea_token == "access_tok_fallback"
    assert cfg.services.stirling_pdf_key == "stirling_alias_key"
    assert cfg.services.segundo_cerebro_url == "http://alias-brain:8765/mcp"
    assert cfg.services.segundo_cerebro_token == "alias_brain_tok"
    assert cfg.services.ollama_url == "http://toml-ollama:11434"

    # PMOMO_* tiene prioridad sobre GITEA_TOKEN, y GITEA_TOKEN sobre GITEA_ACCESS_TOKEN
    monkeypatch.setenv("GITEA_TOKEN", "gitea_tok_mid")
    assert load_config(tmp_project).services.gitea_token == "gitea_tok_mid"
    monkeypatch.setenv("PMOMO_GITEA_TOKEN", "pmomo_tok_top")
    assert load_config(tmp_project).services.gitea_token == "pmomo_tok_top"


def test_load_config_uses_cwd_when_project_dir_is_none(
    tmp_project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_project / "pmomo.toml").write_text(
        '[services]\ngitea_url = "http://cwd-gitea:3001"\n',
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_project)
    cfg = load_config()
    assert cfg.services.gitea_url == "http://cwd-gitea:3001"


def test_resolve_binary_uses_shutil_which(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "pmomo.config.shutil.which",
        lambda name: "/usr/bin/git" if name == "git" else None,
    )
    cfg = PmomoConfig()
    assert cfg.resolve_binary("git") == "/usr/bin/git"
    assert cfg.resolve_binary("missing-tool") is None


def test_full_paths_and_orchestration_env_overrides(
    tmp_project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Regresión #8: soporta overrides de entorno para paths y parámetros de orquestación."""
    (tmp_project / "pmomo.toml").write_text(
        '[paths]\n'
        'graphify_bin = "toml-graphify"\n'
        'inkscape_bin = "toml-inkscape"\n'
        '[orchestration]\n'
        'max_goldfish_rounds = 2\n'
        'max_task_fix_rounds = 2\n'
        'enable_rea = true\n'
        'enable_e2e = true\n',
        encoding="utf-8",
    )

    monkeypatch.setenv("PMOMO_GRAPHIFY_BIN", "/opt/bin/graphify-pro")
    monkeypatch.setenv("PMOMO_INKSCAPE_BIN", "/opt/bin/inkscape-cli")
    monkeypatch.setenv("PMOMO_MAX_GOLDFISH_ROUNDS", "5")
    monkeypatch.setenv("PMOMO_MAX_TASK_FIX_ROUNDS", "4")
    monkeypatch.setenv("PMOMO_ENABLE_REA", "false")
    monkeypatch.setenv("PMOMO_ENABLE_E2E", "0")

    cfg = load_config(tmp_project)
    assert cfg.paths.graphify_bin == "/opt/bin/graphify-pro"
    assert cfg.paths.inkscape_bin == "/opt/bin/inkscape-cli"
    assert cfg.orchestration.max_goldfish_rounds == 5
    assert cfg.orchestration.max_task_fix_rounds == 4
    assert cfg.orchestration.enable_rea is False
    assert cfg.orchestration.enable_e2e is False


@pytest.mark.parametrize(
    ("raw_true", "raw_false"),
    [
        ("true", "false"),
        ("1", "0"),
        ("yes", "no"),
        ("YES", "NO"),
        (" True ", " False "),
    ],
)
def test_boolean_env_variants_and_invalid_rejected(
    tmp_project: Path,
    monkeypatch: pytest.MonkeyPatch,
    raw_true: str,
    raw_false: str,
) -> None:
    """Regresión #8: parsea true/1/yes vs false/0/no y rechaza valores booleanos inválidos."""
    (tmp_project / "pmomo.toml").write_text(
        "[orchestration]\nenable_rea = false\nenable_e2e = true\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("PMOMO_ENABLE_REA", raw_true)
    monkeypatch.setenv("PMOMO_ENABLE_E2E", raw_false)

    cfg = load_config(tmp_project)
    assert cfg.orchestration.enable_rea is True
    assert cfg.orchestration.enable_e2e is False

    monkeypatch.setenv("PMOMO_ENABLE_REA", "talvez")
    with pytest.raises(ValueError, match="PMOMO_ENABLE_REA"):
        load_config(tmp_project)


def test_no_dead_env_metadata_settings_left_in_config_module() -> None:
    """Regresión #8: verifica eliminación de instanciación muerta sin efecto."""
    import pmomo.config as config_mod

    assert not hasattr(config_mod, "_EnvMetadataSettings")


def test_doctor_output_is_ascii_safe_for_windows_codepages(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Regresión #9: `doctor.py` usa `-` ASCII en lugar de `—` para consolas cp1252/cp437."""
    import urllib.error

    from pmomo.doctor import run_doctor

    def offline_urlopen(req: object, timeout: float = 2.0) -> object:
        raise urllib.error.URLError("offline")

    monkeypatch.setattr("pmomo.doctor.urlopen", offline_urlopen)
    monkeypatch.setattr("pmomo.config.shutil.which", lambda name: None)
    monkeypatch.setattr("pmomo.doctor.importlib.util.find_spec", lambda mod: None)

    run_doctor(config=PmomoConfig(), verbose=True)
    stdout = capsys.readouterr().out
    assert "\u2014" not in stdout
    assert "pmomo 2.0 Doctor - Estado del Ecosistema" in stdout
    # Debe codificarse sin UnicodeEncodeError tanto en cp1252 como en cp437
    stdout.encode("cp1252")
    stdout.encode("cp437")


def test_pdf_client_multipart_sanitizes_crlf_quotes_and_backslash() -> None:
    """Regresión #9: `build_multipart_body` neutraliza `\\r`, `\\n`, `\"` y `\\\\` en filename."""
    from pmomo.pdf_client import build_multipart_body

    malicious_name = 'informe"2026\\\r\nX-Injected-Header: pwned.md'
    body, boundary = build_multipart_body(
        field_name="fileInput",
        filename=malicious_name,
        file_bytes=b"# Test\n",
        content_type="text/markdown",
    )

    header_blob = body.split(b"\r\n\r\n", 1)[0].decode("utf-8")
    header_lines = header_blob.split("\r\n")
    # Exactamente 3 líneas en el preámbulo MIME: --boundary, Content-Disposition, Content-Type
    assert len(header_lines) == 3
    assert header_lines[0] == f"--{boundary}"
    assert header_lines[2] == "Content-Type: text/markdown"
    assert not any(line.lower().startswith("x-injected-header:") for line in header_lines)

    disp = header_lines[1]
    assert disp.startswith('Content-Disposition: form-data; name="fileInput"; filename="')
    assert disp.endswith('"')
    extracted_fn = disp.split('filename="', 1)[1][:-1]
    assert '"' not in extracted_fn
    assert "\\" not in extracted_fn
    assert "\r" not in extracted_fn
    assert "\n" not in extracted_fn
