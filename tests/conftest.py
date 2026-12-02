"""Fixtures compartidos para la suite de tests de pmomo 2.0."""

from pathlib import Path

import pytest


@pytest.fixture
def tmp_project(tmp_path: Path) -> Path:
    """Crea un directorio temporal aislado para simular un proyecto."""
    proj = tmp_path / "sample_project"
    proj.mkdir(parents=True, exist_ok=True)
    return proj
