"""Suite TDD para src/pmomo/mapper.py (AST/Heurístico & Graphify)."""

from __future__ import annotations

from pathlib import Path
from subprocess import CompletedProcess
from unittest.mock import patch

from pmomo.config import PathsConfig, PmomoConfig
from pmomo.mapper import build_graph, map_project


def test_map_project_full_stack_detection(tmp_project: Path) -> None:
    """Detecta rutas frontend, UI, módulos/servicios, endpoints, modelos Prisma y tests."""
    # 1. Frontend routes (4)
    (tmp_project / "app").mkdir(parents=True)
    (tmp_project / "app" / "page.tsx").write_text("export default function Home() {}", "utf-8")
    (tmp_project / "app" / "dashboard").mkdir(parents=True)
    (tmp_project / "app" / "dashboard" / "page.jsx").write_text(
        "export default function Dash() {}", "utf-8"
    )
    (tmp_project / "app" / "api" / "ping").mkdir(parents=True)
    (tmp_project / "app" / "api" / "ping" / "route.ts").write_text(
        "export async function GET() {}", "utf-8"
    )
    (tmp_project / "public").mkdir(parents=True)
    (tmp_project / "public" / "index.html").write_text("<html></html>", "utf-8")

    # 2. UI components (4) -> total ui = 8
    comp_dir = tmp_project / "components"
    comp_dir.mkdir(parents=True)
    (comp_dir / "Button.tsx").write_text("export const Button = () => null;", "utf-8")
    (comp_dir / "Card.jsx").write_text("export const Card = () => null;", "utf-8")
    (comp_dir / "Widget.vue").write_text("<template><div/></template>", "utf-8")
    (comp_dir / "Modal.svelte").write_text("<div>Modal</div>", "utf-8")

    # 3. Services / modules (4) + API endpoints (6)
    src_dir = tmp_project / "src"
    src_dir.mkdir(parents=True)
    (src_dir / "auth.py").write_text(
        "@app.post('/auth/login')\n"
        "def login():\n"
        "    return {'ok': True}\n\n"
        '@router.get("/auth/me")\n'
        "def me():\n"
        "    return {}\n\n"
        '@app.patch("/auth/profile")\n'
        "def profile():\n"
        "    return {}\n",
        "utf-8",
    )
    (src_dir / "orders.ts").write_text(
        'app.get("/api/orders", listOrders);\n'
        "router.post('/api/orders', createOrder);\n"
        'router.delete("/api/orders/:id", removeOrder);\n',
        "utf-8",
    )

    backend_dir = tmp_project / "backend"
    backend_dir.mkdir(parents=True)
    (backend_dir / "billing.service.ts").write_text("export class BillingService {}", "utf-8")
    (backend_dir / "users.controller.js").write_text("module.exports = {};", "utf-8")

    # 4. Prisma models (2)
    prisma_dir = tmp_project / "prisma"
    prisma_dir.mkdir(parents=True)
    (prisma_dir / "schema.prisma").write_text(
        "datasource db {\n  provider = \"postgresql\"\n}\n\n"
        "model User {\n  id Int @id\n}\n\n"
        "model Order {\n  id Int @id\n}\n",
        "utf-8",
    )

    # 5. Test suites (4)
    tests_dir = tmp_project / "tests"
    tests_dir.mkdir(parents=True)
    (tests_dir / "test_auth.py").write_text("def test_ok(): assert True\n", "utf-8")
    (tests_dir / "orders_test.py").write_text("def test_ord(): assert True\n", "utf-8")
    (tests_dir / "orders.test.ts").write_text("test('orders', () => {});\n", "utf-8")
    e2e_dir = tmp_project / "e2e"
    e2e_dir.mkdir(parents=True)
    (e2e_dir / "checkout.spec.ts").write_text("test('checkout', () => {});\n", "utf-8")

    # 6. Ignored directories (must NOT be counted)
    for ignored in (
        "node_modules",
        ".git",
        ".next",
        "dist",
        "build",
        "__pycache__",
        ".venv",
        "venv",
        ".pytest_cache",
        ".ruff_cache",
        ".worktrees",
        "reports",
    ):
        ig_dir = tmp_project / ignored / "src"
        ig_dir.mkdir(parents=True)
        (ig_dir / "decoy.service.ts").write_text('app.get("/decoy", fn);\n', "utf-8")
        (ig_dir / "page.tsx").write_text("export default () => null;", "utf-8")
        (ig_dir / "test_decoy.py").write_text("def test_x(): pass\n", "utf-8")

    result = map_project(tmp_project)

    assert result["ok"] is True
    assert result["project"] == tmp_project.name
    assert result["counts"] == {
        "models": 2,
        "modules": 4,
        "endpoints": 6,
        "ui": 8,
        "tests": 4,
    }

    report_path = Path(result["report_path"])
    assert report_path == tmp_project / "docs" / "knowledge_base" / "APP_MAP.md"
    assert report_path.is_file()

    content = report_path.read_text(encoding="utf-8")
    assert "User" in content
    assert "Order" in content
    assert "/auth/login" in content
    assert "/api/orders" in content
    assert "decoy" not in content
    assert not (tmp_project / ".agents" / "skills").exists()


def test_map_project_empty_directory(tmp_project: Path) -> None:
    """En un directorio vacío genera APP_MAP.md limpio con todos los conteos en cero."""
    result = map_project(tmp_project)

    assert result["ok"] is True
    assert result["counts"] == {
        "models": 0,
        "modules": 0,
        "endpoints": 0,
        "ui": 0,
        "tests": 0,
    }
    assert Path(result["report_path"]).is_file()


def test_build_graph_missing_binary_returns_graceful_false(tmp_project: Path) -> None:
    """Si graphify no está en PATH, devuelve ok=False sin lanzar excepción."""
    cfg = PmomoConfig(paths=PathsConfig(graphify_bin="graphify_nonexistent_bin_999"))
    res = build_graph(tmp_project, config=cfg)

    assert res == {"ok": False, "detail": "graphify no encontrado en PATH"}


def test_build_graph_executes_resolved_binary_safely(tmp_project: Path) -> None:
    """Cuando graphify existe, ejecuta subprocess.run con lista de argumentos y captura estado."""
    cfg = PmomoConfig(paths=PathsConfig(graphify_bin="graphify"))

    with (
        patch.object(PmomoConfig, "resolve_binary", return_value="/usr/local/bin/graphify"),
        patch(
            "pmomo.mapper.subprocess.run",
            return_value=CompletedProcess(
                args=["/usr/local/bin/graphify", "update", str(tmp_project.resolve())],
                returncode=0,
                stdout="Graph updated: 12 nodes\n",
                stderr="",
            ),
        ) as mock_run,
    ):
        res = build_graph(tmp_project, config=cfg)

    assert res["ok"] is True
    assert "Graph updated" in res["detail"]
    mock_run.assert_called_once_with(
        ["/usr/local/bin/graphify", "update", str(tmp_project.resolve())],
        capture_output=True,
        text=True,
        check=False,
    )


def test_build_graph_reports_nonzero_exit_code(tmp_project: Path) -> None:
    """Si graphify retorna código distinto de cero, devuelve ok=False con el detalle de error."""
    cfg = PmomoConfig()

    with (
        patch.object(PmomoConfig, "resolve_binary", return_value="/usr/local/bin/graphify"),
        patch(
            "pmomo.mapper.subprocess.run",
            return_value=CompletedProcess(
                args=["/usr/local/bin/graphify", "update", str(tmp_project.resolve())],
                returncode=2,
                stdout="",
                stderr="Parse failure in AST",
            ),
        ),
    ):
        res = build_graph(tmp_project, config=cfg)

    assert res["ok"] is False
    assert "Parse failure in AST" in res["detail"]
