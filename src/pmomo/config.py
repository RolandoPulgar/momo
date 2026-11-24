"""Configuración centralizada y sin hardcode para pmomo 2.0."""

from __future__ import annotations

import os
from pathlib import Path
import re
import shutil
import tomllib
from typing import Any

from pydantic import BaseModel, Field

_ENV_VAR_PATTERN = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}")
_TRUE_ENV_VALUES = frozenset({"true", "1", "yes"})
_FALSE_ENV_VALUES = frozenset({"false", "0", "no"})


class ServicesConfig(BaseModel):
    """Endpoints y credenciales de servicios externos (defaults seguros en localhost)."""

    gitea_url: str = "http://localhost:3001"
    gitea_token: str = ""
    stirling_pdf_url: str = "http://localhost:8088"
    stirling_pdf_key: str = ""
    segundo_cerebro_url: str = "http://localhost:8765/mcp"
    segundo_cerebro_token: str = ""
    ollama_url: str = "http://localhost:11434"


class PathsConfig(BaseModel):
    """Nombres o rutas de binarios auxiliares resueltos dinámicamente."""

    graphify_bin: str = "graphify"
    inkscape_bin: str = "inkscape"


class OrchestrationConfig(BaseModel):
    """Parámetros del bucle de orquestación agéntica y protocolo EGM."""

    max_goldfish_rounds: int = 3
    max_task_fix_rounds: int = 3
    max_parallel_workers: int = 4
    enable_rea: bool = True
    enable_e2e: bool = True


class PmomoConfig(BaseModel):
    """Modelo raíz de configuración de pmomo 2.0."""

    services: ServicesConfig = Field(default_factory=ServicesConfig)
    paths: PathsConfig = Field(default_factory=PathsConfig)
    orchestration: OrchestrationConfig = Field(default_factory=OrchestrationConfig)

    def resolve_binary(self, name_or_path: str) -> str | None:
        """Resuelve un ejecutable en el PATH del sistema o ruta explícita."""
        if not name_or_path:
            return None
        return shutil.which(name_or_path)


def _expand_env_placeholders(value: Any) -> Any:
    """Expande cadenas con formato '${VAR_NAME}' usando os.environ."""
    if isinstance(value, str):
        return _ENV_VAR_PATTERN.sub(lambda m: os.environ.get(m.group(1), ""), value)
    if isinstance(value, dict):
        return {k: _expand_env_placeholders(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_expand_env_placeholders(item) for item in value]
    return value


def _first_non_empty_env(*names: str) -> str | None:
    """Devuelve el primer valor definido y no vacío entre una lista de variables."""
    for name in names:
        val = os.environ.get(name)
        if val is not None and val.strip() != "":
            return val
    return None


def _parse_env_bool(env_name: str, raw_value: str) -> bool:
    """Interpreta variables booleanas de entorno (`true/1/yes` vs `false/0/no`)."""
    normalized = raw_value.strip().lower()
    if normalized in _TRUE_ENV_VALUES:
        return True
    if normalized in _FALSE_ENV_VALUES:
        return False
    raise ValueError(
        f"Valor booleano inválido para {env_name}: {raw_value!r} "
        "(use true/1/yes o false/0/no)"
    )


def load_config(project_dir: Path | str | None = None) -> PmomoConfig:
    """Carga configuración aplicando precedencia: ENV > pmomo.toml > defaults."""
    base_dir = Path(project_dir) if project_dir is not None else Path.cwd()
    toml_path = base_dir / "pmomo.toml"

    merged: dict[str, dict[str, Any]] = {
        "services": ServicesConfig().model_dump(),
        "paths": PathsConfig().model_dump(),
        "orchestration": OrchestrationConfig().model_dump(),
    }

    if toml_path.is_file():
        raw_toml = tomllib.loads(toml_path.read_text(encoding="utf-8"))
        expanded_toml = _expand_env_placeholders(raw_toml)
        for section in ("services", "paths", "orchestration"):
            section_data = expanded_toml.get(section)
            if isinstance(section_data, dict):
                merged[section].update(section_data)

    service_env_mappings: tuple[tuple[str, tuple[str, ...]], ...] = (
        ("gitea_url", ("PMOMO_GITEA_URL", "GITEA_URL")),
        ("gitea_token", ("PMOMO_GITEA_TOKEN", "GITEA_TOKEN", "GITEA_ACCESS_TOKEN")),
        ("stirling_pdf_url", ("PMOMO_STIRLING_PDF_URL", "STIRLING_PDF_URL")),
        ("stirling_pdf_key", ("PMOMO_STIRLING_PDF_KEY", "STIRLING_PDF_API_KEY")),
        ("segundo_cerebro_url", ("PMOMO_SEGUNDO_CEREBRO_URL", "SEGUNDO_CEREBRO_URL")),
        (
            "segundo_cerebro_token",
            ("PMOMO_SEGUNDO_CEREBRO_TOKEN", "SEGUNDO_CEREBRO_TOKEN"),
        ),
        ("ollama_url", ("PMOMO_OLLAMA_URL", "OLLAMA_URL")),
    )

    for field_name, env_keys in service_env_mappings:
        override = _first_non_empty_env(*env_keys)
        if override is not None:
            merged["services"][field_name] = override

    path_env_mappings: tuple[tuple[str, str], ...] = (
        ("graphify_bin", "PMOMO_GRAPHIFY_BIN"),
        ("inkscape_bin", "PMOMO_INKSCAPE_BIN"),
    )
    for field_name, env_key in path_env_mappings:
        override = _first_non_empty_env(env_key)
        if override is not None:
            merged["paths"][field_name] = override

    int_orchestration_mappings: tuple[tuple[str, str], ...] = (
        ("max_goldfish_rounds", "PMOMO_MAX_GOLDFISH_ROUNDS"),
        ("max_task_fix_rounds", "PMOMO_MAX_TASK_FIX_ROUNDS"),
        ("max_parallel_workers", "PMOMO_MAX_PARALLEL_WORKERS"),
    )
    for field_name, env_key in int_orchestration_mappings:
        override = _first_non_empty_env(env_key)
        if override is not None:
            merged["orchestration"][field_name] = int(override)

    bool_orchestration_mappings: tuple[tuple[str, str], ...] = (
        ("enable_rea", "PMOMO_ENABLE_REA"),
        ("enable_e2e", "PMOMO_ENABLE_E2E"),
    )
    for field_name, env_key in bool_orchestration_mappings:
        override = _first_non_empty_env(env_key)
        if override is not None:
            merged["orchestration"][field_name] = _parse_env_bool(env_key, override)

    return PmomoConfig.model_validate(merged)
