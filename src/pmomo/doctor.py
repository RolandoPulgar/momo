"""Diagnóstico de entorno, binarios y conectores para pmomo 2.0."""

from __future__ import annotations

import importlib.util
import urllib.error
from pathlib import Path
from typing import Any
from urllib.request import Request, urlopen

from pmomo.config import PmomoConfig, load_config

_OPTIONAL_PDF_LIBS: tuple[str, ...] = ("pypdf", "pdfplumber", "reportlab")


def check_http_service(
    name: str,
    url: str,
    timeout: float = 2.0,
    headers: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Verifica disponibilidad HTTP sin lanzar excepciones hacia afuera."""
    try:
        req = Request(url, headers=headers or {}, method="GET")
        with urlopen(req, timeout=timeout) as resp:
            status = int(getattr(resp, "status", 200))
            ok = 200 <= status < 400
            return {
                "name": name,
                "kind": "http",
                "ok": ok,
                "detail": f"HTTP {status}",
                "url": url,
            }
    except urllib.error.HTTPError as exc:
        return {
            "name": name,
            "kind": "http",
            "ok": False,
            "detail": f"HTTP {exc.code}: {exc.reason}",
            "url": url,
        }
    except urllib.error.URLError as exc:
        return {
            "name": name,
            "kind": "http",
            "ok": False,
            "detail": str(exc.reason),
            "url": url,
        }
    except Exception as exc:  # noqa: BLE001
        return {
            "name": name,
            "kind": "http",
            "ok": False,
            "detail": str(exc) or exc.__class__.__name__,
            "url": url,
        }


def _check_binary(cfg: PmomoConfig, name: str, target: str) -> dict[str, Any]:
    resolved = cfg.resolve_binary(target)
    return {
        "name": name,
        "kind": "binary",
        "ok": resolved is not None,
        "detail": resolved if resolved is not None else f"not found ({target})",
    }


def _check_python_lib(module_name: str) -> dict[str, Any]:
    spec = importlib.util.find_spec(module_name)
    return {
        "name": module_name,
        "kind": "python_lib",
        "ok": spec is not None,
        "detail": "installed" if spec is not None else "missing (optional)",
    }


def _print_doctor_table(
    checks: list[dict[str, Any]], online_count: int, total_checks: int, ok: bool
) -> None:
    print("pmomo 2.0 Doctor - Estado del Ecosistema")
    print("-" * 72)
    print(f"{'ESTADO':<8} {'TIPO':<12} {'COMPONENTE':<18} {'DETALLE'}")
    print("-" * 72)
    for item in checks:
        badge = "[OK]" if item["ok"] else "[WARN]"
        print(
            f"{badge:<8} {item['kind']:<12} {item['name']:<18} {item['detail']}"
        )
    print("-" * 72)
    mode = "LISTO" if ok else "BLOQUEADO (falta git)"
    print(f"Resultado: {mode} ({online_count}/{total_checks} checks activos)")


def run_doctor(
    project_dir: Path | str | None = None,
    config: PmomoConfig | None = None,
    verbose: bool = True,
) -> dict[str, Any]:
    """Ejecuta las verificaciones de servicios HTTP, binarios y librerías PDF."""
    cfg = config or load_config(project_dir)

    brain_headers = (
        {"Authorization": f"Bearer {cfg.services.segundo_cerebro_token}"}
        if cfg.services.segundo_cerebro_token
        else None
    )
    stirling_headers = (
        {"X-API-KEY": cfg.services.stirling_pdf_key}
        if cfg.services.stirling_pdf_key
        else None
    )

    ollama_tags_url = f"{cfg.services.ollama_url.rstrip('/')}/api/tags"
    stirling_status_url = (
        f"{cfg.services.stirling_pdf_url.rstrip('/')}/api/v1/info/status"
    )

    checks: list[dict[str, Any]] = [
        check_http_service("Gitea", cfg.services.gitea_url),
        check_http_service(
            "Segundo Cerebro", cfg.services.segundo_cerebro_url, headers=brain_headers
        ),
        check_http_service("Ollama", ollama_tags_url),
        check_http_service(
            "Stirling-PDF", stirling_status_url, headers=stirling_headers
        ),
        _check_binary(cfg, "git", "git"),
        _check_binary(cfg, "graphify", cfg.paths.graphify_bin),
        _check_binary(cfg, "inkscape", cfg.paths.inkscape_bin),
    ]

    for lib_name in _OPTIONAL_PDF_LIBS:
        checks.append(_check_python_lib(lib_name))

    git_ok = any(c["name"] == "git" and c["ok"] for c in checks)
    online_count = sum(1 for c in checks if c["ok"])
    total_checks = len(checks)

    if verbose:
        _print_doctor_table(checks, online_count, total_checks, git_ok)

    return {
        "ok": git_ok,
        "online_count": online_count,
        "total_checks": total_checks,
        "checks": checks,
    }
