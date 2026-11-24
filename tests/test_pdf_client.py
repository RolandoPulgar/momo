"""Tests unitarios para pmomo.pdf_client (TDD)."""

from __future__ import annotations

import inspect
from pathlib import Path
from typing import Any
import urllib.error
import pytest

import pmomo.pdf_client as pdf_client_mod
from pmomo.config import PmomoConfig, ServicesConfig
from pmomo.pdf_client import build_multipart_body, compile_pdf


class _DummyPDFResponse:
    def __init__(self, payload: bytes) -> None:
        self._payload = payload
        self.status = 200

    def read(self) -> bytes:
        return self._payload

    def __enter__(self) -> "_DummyPDFResponse":
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> bool:
        return False


def test_build_multipart_body_constructs_valid_rfc7578_payload() -> None:
    raw = b"# Hola Mundo\nContenido en UTF-8.\n"
    body, boundary = build_multipart_body(
        field_name="fileInput",
        filename="documento.md",
        file_bytes=raw,
        content_type="text/markdown",
    )

    assert isinstance(body, bytes)
    assert isinstance(boundary, str)
    assert len(boundary) >= 16
    assert body.startswith(f"--{boundary}\r\n".encode("utf-8"))
    assert (
        b'Content-Disposition: form-data; name="fileInput"; filename="documento.md"\r\n'
        in body
    )
    assert b"Content-Type: text/markdown\r\n\r\n" in body
    assert raw in body
    assert body.endswith(f"\r\n--{boundary}--\r\n".encode("utf-8"))


def test_compile_pdf_missing_input_returns_error(tmp_project: Path) -> None:
    missing = tmp_project / "no_existe.md"
    res = compile_pdf(missing)
    assert res["ok"] is False
    assert "error" in res
    assert "no_existe.md" in res["error"]


def test_compile_pdf_markdown_sends_post_and_writes_default_pdf(
    tmp_project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    md_file = tmp_project / "informe.md"
    md_file.write_text("# Informe\nTexto de prueba.", encoding="utf-8")
    fake_pdf = b"%PDF-1.7\n1 0 obj\n<<>>\nendobj\n%%EOF"
    captured: dict[str, Any] = {}

    def fake_urlopen(req: Any, timeout: float = 30.0) -> _DummyPDFResponse:
        captured["url"] = req.full_url
        captured["method"] = req.get_method()
        captured["headers"] = {k.lower(): v for k, v in req.header_items()}
        captured["data"] = req.data
        return _DummyPDFResponse(fake_pdf)

    monkeypatch.setattr("pmomo.pdf_client.urlopen", fake_urlopen)

    placeholder_tok = "placeholder_" + "tok"
    cfg = PmomoConfig(
        services=ServicesConfig(
            stirling_pdf_url="http://localhost:8088/",
            stirling_pdf_key=placeholder_tok,
        )
    )

    res = compile_pdf(md_file, config=cfg)
    expected_out = tmp_project / "informe.pdf"

    assert res["ok"] is True
    assert Path(res["output_path"]) == expected_out
    assert res["bytes"] == len(fake_pdf)
    assert expected_out.exists()
    assert expected_out.read_bytes() == fake_pdf

    assert captured["method"] == "POST"
    assert captured["url"] == "http://localhost:8088/api/v1/convert/markdown/pdf"
    assert captured["headers"].get("x-api-key") == placeholder_tok
    assert captured["headers"].get("content-type", "").startswith(
        "multipart/form-data; boundary="
    )
    assert b'filename="informe.md"' in captured["data"]


@pytest.mark.parametrize(
    ("filename", "expected_endpoint"),
    [
        ("notas.markdown", "/api/v1/convert/markdown/pdf"),
        ("pagina.html", "/api/v1/convert/html/pdf"),
        ("pagina.HTM", "/api/v1/convert/html/pdf"),
        ("anexo.txt", "/api/v1/convert/file/pdf"),
    ],
)
def test_compile_pdf_selects_endpoint_by_extension_and_custom_output(
    tmp_project: Path,
    monkeypatch: pytest.MonkeyPatch,
    filename: str,
    expected_endpoint: str,
) -> None:
    src = tmp_project / filename
    src.write_bytes(b"sample content")
    custom_out = tmp_project / "out" / "resultado.pdf"
    seen_urls: list[str] = []
    seen_headers: list[dict[str, str]] = []

    def fake_urlopen(req: Any, timeout: float = 30.0) -> _DummyPDFResponse:
        seen_urls.append(req.full_url)
        seen_headers.append({k.lower(): v for k, v in req.header_items()})
        return _DummyPDFResponse(b"%PDF-1.4")

    monkeypatch.setattr("pmomo.pdf_client.urlopen", fake_urlopen)

    cfg = PmomoConfig(services=ServicesConfig(stirling_pdf_key=""))
    res = compile_pdf(src, output_path=custom_out, config=cfg)

    assert res["ok"] is True
    assert Path(res["output_path"]) == custom_out
    assert custom_out.read_bytes() == b"%PDF-1.4"
    assert seen_urls == [f"http://localhost:8088{expected_endpoint}"]
    assert "x-api-key" not in seen_headers[0]


def test_compile_pdf_handles_network_error_cleanly(
    tmp_project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    src = tmp_project / "doc.md"
    src.write_text("# Doc", encoding="utf-8")

    def broken_urlopen(req: Any, timeout: float = 30.0) -> Any:
        raise urllib.error.URLError("Stirling-PDF unreachable")

    monkeypatch.setattr("pmomo.pdf_client.urlopen", broken_urlopen)

    res = compile_pdf(src, config=PmomoConfig())
    assert res["ok"] is False
    assert "Stirling-PDF unreachable" in res["error"]


def test_pdf_client_has_no_subprocess_or_curl_dependency() -> None:
    source = inspect.getsource(pdf_client_mod)
    assert "subprocess" not in source
    assert "curl.exe" not in source
