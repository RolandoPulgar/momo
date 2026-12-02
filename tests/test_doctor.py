"""Tests unitarios para pmomo.doctor (TDD)."""

from __future__ import annotations

import urllib.error
from pathlib import Path
from typing import Any, Self

import pytest

from pmomo.config import PmomoConfig, ServicesConfig
from pmomo.doctor import check_http_service, run_doctor


class _DummyHTTPResponse:
    def __init__(self, status: int = 200, body: bytes = b"OK") -> None:
        self.status = status
        self._body = body

    def read(self) -> bytes:
        return self._body

    def __enter__(self) -> Self:
        return self

    def __exit__(self, exc_type: object, exc: object, tb: object) -> bool:
        return False


def test_check_http_service_success(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, Any] = {}

    def fake_urlopen(req: Any, timeout: float = 2.0) -> _DummyHTTPResponse:
        captured["url"] = req.full_url
        captured["timeout"] = timeout
        captured["headers"] = dict(req.header_items())
        return _DummyHTTPResponse(status=200)

    monkeypatch.setattr("pmomo.doctor.urlopen", fake_urlopen)

    res = check_http_service(
        "Stirling-PDF",
        "http://localhost:8088/api/v1/info/status",
        timeout=1.5,
        headers={"X-API-KEY": "test_key"},
    )

    assert res["name"] == "Stirling-PDF"
    assert res["kind"] == "http"
    assert res["ok"] is True
    assert res["url"] == "http://localhost:8088/api/v1/info/status"
    assert "200" in res["detail"]
    assert captured["timeout"] == 1.5
    # urllib normalizes header keys to Title-case (X-api-key)
    header_map = {k.lower(): v for k, v in captured["headers"].items()}
    assert header_map.get("x-api-key") == "test_key"


def test_check_http_service_never_raises_on_errors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def raise_url_error(req: Any, timeout: float = 2.0) -> Any:
        raise urllib.error.URLError("Connection refused")

    monkeypatch.setattr("pmomo.doctor.urlopen", raise_url_error)
    res_url = check_http_service("Gitea", "http://localhost:3001")
    assert res_url["ok"] is False
    assert res_url["kind"] == "http"
    assert res_url["url"] == "http://localhost:3001"
    assert "Connection refused" in res_url["detail"]

    def raise_http_error(req: Any, timeout: float = 2.0) -> Any:
        raise urllib.error.HTTPError(
            url=req.full_url, code=503, msg="Service Unavailable", hdrs=None, fp=None  # type: ignore[arg-type]
        )

    monkeypatch.setattr("pmomo.doctor.urlopen", raise_http_error)
    res_http = check_http_service("Ollama", "http://localhost:11434/api/tags")
    assert res_http["ok"] is False
    assert "503" in res_http["detail"]

    def raise_timeout(req: Any, timeout: float = 2.0) -> Any:
        raise TimeoutError("timed out")

    monkeypatch.setattr("pmomo.doctor.urlopen", raise_timeout)
    res_timeout = check_http_service("Segundo Cerebro", "http://localhost:8765/mcp")
    assert res_timeout["ok"] is False
    assert res_timeout["detail"] != ""


def test_run_doctor_checks_all_targets_without_twenty_crm(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    seen_requests: list[tuple[str, dict[str, str]]] = []

    def fake_urlopen(req: Any, timeout: float = 2.0) -> _DummyHTTPResponse:
        headers = {k.lower(): v for k, v in req.header_items()}
        seen_requests.append((req.full_url, headers))
        return _DummyHTTPResponse(status=200)

    monkeypatch.setattr("pmomo.doctor.urlopen", fake_urlopen)
    monkeypatch.setattr(
        "pmomo.config.shutil.which",
        lambda name: f"/mock/bin/{name}" if name in {"git", "graphify"} else None,
    )
    monkeypatch.setattr(
        "pmomo.doctor.importlib.util.find_spec",
        lambda mod: object() if mod == "pypdf" else None,
    )

    placeholder_brain_tok = "placeholder_" + "brain_tok"
    placeholder_stirling_tok = "placeholder_" + "stirling_tok"
    cfg = PmomoConfig(
        services=ServicesConfig(
            segundo_cerebro_token=placeholder_brain_tok,
            stirling_pdf_key=placeholder_stirling_tok,
        )
    )

    report = run_doctor(config=cfg, verbose=True)

    assert report["ok"] is True
    assert report["total_checks"] == 10
    # 4 HTTP OK + 2 binaries OK (git, graphify) + 1 python lib OK (pypdf) = 7
    assert report["online_count"] == 7

    names = [c["name"] for c in report["checks"]]
    assert "Gitea" in names
    assert "Segundo Cerebro" in names
    assert "Ollama" in names
    assert "Stirling-PDF" in names
    assert "git" in names
    assert "graphify" in names
    assert "inkscape" in names
    assert "pypdf" in names
    assert "pdfplumber" in names
    assert "reportlab" in names
    assert all("twenty" not in n.lower() for n in names)

    url_headers = dict(seen_requests)
    assert "http://localhost:3001" in url_headers
    assert "http://localhost:11434/api/tags" in url_headers
    assert (
        url_headers["http://localhost:8765/mcp"].get("authorization")
        == f"Bearer {placeholder_brain_tok}"
    )
    assert (
        url_headers["http://localhost:8088/api/v1/info/status"].get("x-api-key")
        == placeholder_stirling_tok
    )

    stdout = capsys.readouterr().out
    assert "Gitea" in stdout
    assert "Stirling-PDF" in stdout


def test_run_doctor_degrades_gracefully_and_requires_git(
    tmp_project: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def offline_urlopen(req: Any, timeout: float = 2.0) -> Any:
        raise urllib.error.URLError("offline")

    monkeypatch.setattr("pmomo.doctor.urlopen", offline_urlopen)
    monkeypatch.setattr("pmomo.doctor.importlib.util.find_spec", lambda mod: None)

    # Con git disponible pero servicios HTTP caídos => ok=True (modo degradado)
    monkeypatch.setattr(
        "pmomo.config.shutil.which",
        lambda name: "/usr/bin/git" if name == "git" else None,
    )
    rep_degraded = run_doctor(project_dir=tmp_project, verbose=False)
    assert rep_degraded["ok"] is True
    assert rep_degraded["online_count"] == 1
    assert capsys.readouterr().out == ""

    # Sin git disponible => ok=False
    monkeypatch.setattr("pmomo.config.shutil.which", lambda name: None)
    rep_no_git = run_doctor(project_dir=tmp_project, verbose=False)
    assert rep_no_git["ok"] is False
    assert rep_no_git["online_count"] == 0
