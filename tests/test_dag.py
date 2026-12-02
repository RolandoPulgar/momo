"""Tests unitarios TDD para src/pmomo/dag.py (Escáner de Conflictos y Olas Multi-Agente)."""

from __future__ import annotations

from pathlib import Path

import pytest

from pmomo.dag import (
    TaskSpec,
    normalize_rel_path,
    parse_plan_markdown,
    paths_collide,
    plan_execution_waves,
    write_task_briefs,
)


def test_normalize_rel_path_cross_platform() -> None:
    assert normalize_rel_path(r".\src\pmomo\State.py") == "src/pmomo/state.py"
    assert normalize_rel_path("./tests/Test_DAG.py") == "tests/test_dag.py"
    assert normalize_rel_path("`./src\\Utils\\Helper.PY`") == "src/utils/helper.py"
    assert normalize_rel_path("src//pmomo///cli.py") == "src/pmomo/cli.py"
    assert normalize_rel_path("src/./pmomo/cli.py") == "src/pmomo/cli.py"
    assert normalize_rel_path("/src/pmomo/cli.py") == "src/pmomo/cli.py"
    assert normalize_rel_path("//src/pmomo/cli.py") == "src/pmomo/cli.py"
    assert normalize_rel_path("src/x/../pmomo/cli.py") == "src/pmomo/cli.py"
    assert normalize_rel_path("") == ""
    assert normalize_rel_path("./") == ""


def test_paths_collide_exact_hierarchy_and_wildcards() -> None:
    # Exacta (con normalización jerárquica)
    assert paths_collide({"src/./pmomo/cli.py"}, {"/src/x/../pmomo/cli.py"}) is True
    # Ancestro directorio vs archivo hijo (ambas direcciones)
    assert paths_collide({"src/pmomo"}, {"src/pmomo/cli.py"}) is True
    assert paths_collide({"src/pmomo/cli.py"}, {"src/pmomo/"}) is True
    # Prefijo de nombre similar que NO es directorio ancestro no colisiona
    assert paths_collide({"src/pmomo"}, {"src/pmomo_extra/cli.py"}) is False
    # Comodines (* y ?) colisionan por seguridad
    assert paths_collide({"src/*.py"}, {"docs/readme.md"}) is True
    assert paths_collide({"docs/readme.md"}, {"tests/test_?.py"}) is True
    # Conjuntos disjuntos y conjuntos vacíos
    assert paths_collide({"src/a.py"}, {"src/b.py"}) is False
    assert paths_collide({"src/*.py"}, set()) is False
    assert paths_collide(set(), {"src/a.py"}) is False


def test_dag_groups_disjoint_tasks_parallel_and_serializes_collisions() -> None:
    tasks = [
        TaskSpec(
            id="T1",
            title="Config",
            files=["src/pmomo/config.py"],
            tests=["tests/test_config.py"],
        ),
        TaskSpec(
            id="T2",
            title="State",
            files=[r".\src\pmomo\state.py"],
            tests=["tests/test_state.py"],
        ),
        TaskSpec(
            id="T3",
            title="Config Extension (colisiona con T1 en Windows case-insensitive)",
            files=["SRC/PMOMO/CONFIG.PY"],
            tests=["tests/test_config_ext.py"],
        ),
    ]

    waves = plan_execution_waves(tasks, max_parallel_workers=4)
    assert len(waves) == 2
    assert [t.id for t in waves[0]] == ["T1", "T2"]
    assert [t.id for t in waves[1]] == ["T3"]


def test_dag_respects_depends_on_and_max_parallel_workers() -> None:
    tasks = [
        TaskSpec(id="T1", title="Base A", files=["a.py"]),
        TaskSpec(id="T2", title="Base B", files=["b.py"]),
        TaskSpec(id="T3", title="Base C", files=["c.py"]),
        TaskSpec(id="T4", title="Integration", files=["d.py"], depends_on=["T1", "T3"]),
    ]

    waves = plan_execution_waves(tasks, max_parallel_workers=2)
    assert [[t.id for t in w] for w in waves] == [
        ["T1", "T2"],
        ["T3"],
        ["T4"],
    ]


def test_dag_isolates_task_with_empty_files_into_its_own_wave() -> None:
    tasks = [
        TaskSpec(id="T1", title="Safe A", files=["src/a.py"]),
        TaskSpec(id="T2", title="Global Unscoped Refactor", files=[]),
        TaskSpec(id="T3", title="Safe B", files=["src/b.py"]),
    ]

    waves = plan_execution_waves(tasks, max_parallel_workers=4)
    # T1 y T3 pueden compartir la primera ola; T2 (sin files declarados) va sola
    assert [[t.id for t in w] for w in waves] == [
        ["T1", "T3"],
        ["T2"],
    ]

    # Si la primera tarea lista tiene files=[], va sola en la ola 1 y no admite acompañantes
    waves_first = plan_execution_waves([tasks[1], tasks[0], tasks[2]], max_parallel_workers=4)
    assert [[t.id for t in w] for w in waves_first] == [
        ["T2"],
        ["T1", "T3"],
    ]


def test_dag_detects_missing_dependency_and_cycles() -> None:
    with pytest.raises(ValueError, match="T99"):
        plan_execution_waves(
            [TaskSpec(id="T1", title="Broken", files=["a.py"], depends_on=["T99"])]
        )

    with pytest.raises(ValueError, match="(?i)ciclo|circular|cycle"):
        plan_execution_waves(
            [
                TaskSpec(id="T1", title="Uno", files=["a.py"], depends_on=["T2"]),
                TaskSpec(id="T2", title="Dos", files=["b.py"], depends_on=["T1"]),
            ]
        )

    with pytest.raises(ValueError, match="(?i)duplicad|duplicate"):
        plan_execution_waves(
            [
                TaskSpec(id="T1", title="Uno", files=["a.py"]),
                TaskSpec(id="T1", title="Clon", files=["b.py"]),
            ]
        )

    assert plan_execution_waves([]) == []
    with pytest.raises(ValueError, match="max_parallel_workers"):
        plan_execution_waves([TaskSpec(id="T1", title="Uno", files=["a.py"])], 0)


def test_dag_collision_detected_on_shared_test_file() -> None:
    tasks = [
        TaskSpec(id="T1", title="Mod 1", files=["src/m1.py"], tests=["tests/test_shared.py"]),
        TaskSpec(id="T2", title="Mod 2", files=["src/m2.py"], tests=["tests/test_shared.py"]),
    ]
    waves = plan_execution_waves(tasks, max_parallel_workers=4)
    assert [[t.id for t in w] for w in waves] == [["T1"], ["T2"]]


def test_dag_serializes_directory_ancestor_and_wildcard_collisions() -> None:
    tasks = [
        TaskSpec(id="T1", title="Package dir refactor", files=["src/pmomo"]),
        TaskSpec(id="T2", title="Child file edit", files=["src/x/../pmomo/cli.py"]),
        TaskSpec(id="T3", title="Sibling unrelated dir", files=["src/pmomo_tools/run.py"]),
        TaskSpec(id="T4", title="Glob cleanup", files=["docs/*.md"]),
    ]
    waves = plan_execution_waves(tasks, max_parallel_workers=4)
    # T1 y T3 no colisionan; T2 colisiona con su ancestro T1; T4 colisiona por wildcard
    assert [[t.id for t in w] for w in waves] == [
        ["T1", "T3"],
        ["T2"],
        ["T4"],
    ]


def test_parse_plan_markdown_supports_colon_inside_bold_and_nested_subheadings() -> None:
    plan_md = """# Plan Maestro

## Task T1: Motor Principal
Descripción inicial de T1.

### Notas de diseño
Considerar compatibilidad Windows.

#### Detalles técnicos
- **Files:** `src/pmomo/dag.py`, **src/pmomo/models.py**
- **Depends on:** -
- **Tests:** *tests/test_dag.py*

## Sección Intermedia No-Tarea
- **Files:** `src/ignorado/fuera_de_tarea.py`

### Task T2: Persistencia Atómica
- **Files**: `/src/./pmomo/state.py`
- **Depends_on:** **T1**
- Tests: `tests/test_state.py`
#### Criterios extra
Garantizar fsync.
"""
    tasks = parse_plan_markdown(plan_md)
    assert [t.id for t in tasks] == ["T1", "T2"]

    assert tasks[0].files == ["src/pmomo/dag.py", "src/pmomo/models.py"]
    assert tasks[0].depends_on == []
    assert tasks[0].tests == ["tests/test_dag.py"]
    assert "### Notas de diseño" in tasks[0].description
    assert "#### Detalles técnicos" in tasks[0].description
    assert "fuera_de_tarea.py" not in tasks[0].files

    assert tasks[1].files == ["/src/./pmomo/state.py"]
    assert tasks[1].depends_on == ["T1"]
    assert tasks[1].tests == ["tests/test_state.py"]
    assert "#### Criterios extra" in tasks[1].description
    assert "Garantizar fsync." in tasks[1].description


def test_parse_plan_markdown_extracts_headers_bullets_and_descriptions() -> None:
    plan_md = """# Plan de Implementación

## Introducción
Contexto general que no es una tarea.

## Task T1: Configurar entorno y modelos
- Files: `src/pmomo/config.py`, `src/pmomo/models.py`
- Tests: `tests/test_config.py`
Implementar carga desde TOML y variables de entorno.
Validar rutas multiplataforma.

### T2: Motor de estado
- Archivos: `src/pmomo/state.py`
- Depende: T1
- Tests: tests/test_state.py
Persistir `.agents/pmomo_state.json` con soporte Hot Handoff.

### Task 3: Integración CLI
- **Files**: `src/pmomo/cli.py`
- **Depends**: T1, T2
Conectar subcomandos principales.
"""
    tasks = parse_plan_markdown(plan_md)
    assert [t.id for t in tasks] == ["T1", "T2", "3"]
    assert tasks[0].title == "Configurar entorno y modelos"
    assert tasks[0].files == ["src/pmomo/config.py", "src/pmomo/models.py"]
    assert tasks[0].tests == ["tests/test_config.py"]
    assert tasks[0].depends_on == []
    assert "Implementar carga desde TOML" in tasks[0].description

    assert tasks[1].title == "Motor de estado"
    assert tasks[1].files == ["src/pmomo/state.py"]
    assert tasks[1].depends_on == ["T1"]
    assert tasks[1].tests == ["tests/test_state.py"]

    assert tasks[2].id == "3"
    assert tasks[2].depends_on == ["T1", "T2"]
    assert tasks[2].files == ["src/pmomo/cli.py"]


def test_write_task_briefs_generates_isolated_worker_contracts(tmp_project: Path) -> None:
    t1 = TaskSpec(
        id="T1",
        title="State Engine",
        description="Crear modelos Pydantic y persistencia JSON.",
        files=["src/pmomo/state.py"],
        tests=["tests/test_state.py"],
    )
    t2 = TaskSpec(
        id="T2",
        title="CLI Status",
        description="Conectar comando status.",
        files=["src/pmomo/cli.py"],
        depends_on=["T1"],
        tests=["tests/test_cli.py"],
    )
    waves = plan_execution_waves([t1, t2], max_parallel_workers=4)
    paths = write_task_briefs(
        tmp_project,
        waves,
        global_constraints="Usar Python 3.12+ y timestamps UTC.",
    )

    assert len(paths) == 2
    assert paths[0] == tmp_project / ".agents" / "briefs" / "task-T1.md"
    assert paths[1] == tmp_project / ".agents" / "briefs" / "task-T2.md"

    brief1 = paths[0].read_text(encoding="utf-8")
    assert "Wave 1" in brief1 or "Ola 1" in brief1
    assert "src/pmomo/state.py" in brief1
    assert "tests/test_state.py" in brief1
    assert "no-subagents" in brief1
    assert ".agents/reports/task-T1-report.md" in brief1
    assert "Usar Python 3.12+ y timestamps UTC." in brief1

    brief2 = paths[1].read_text(encoding="utf-8")
    assert "Wave 2" in brief2 or "Ola 2" in brief2
    assert ".agents/reports/task-T2-report.md" in brief2
