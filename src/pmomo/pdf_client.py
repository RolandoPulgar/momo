"""Cliente HTTP 100% Python para conversión documental vía Stirling-PDF."""

from __future__ import annotations

import uuid
from pathlib import Path
from typing import Any
from urllib.request import Request, urlopen

from pmomo.config import PmomoConfig, load_config


def _sanitize_mime_param(value: str) -> str:
    """Neutraliza CRLF, comillas dobles y barras invertidas para prevenir inyección MIME."""
    return (
        value.replace("\r", "_")
        .replace("\n", "_")
        .replace('"', "_")
        .replace("\\", "_")
    )


def build_multipart_body(
    field_name: str,
    filename: str,
    file_bytes: bytes,
    content_type: str = "application/octet-stream",
) -> tuple[bytes, str]:
    """Construye un cuerpo multipart/form-data (RFC 7578) y devuelve (body, boundary)."""
    boundary = f"pmomo-{uuid.uuid4().hex}"
    base_filename = filename.rsplit("/", 1)[-1]
    safe_filename = _sanitize_mime_param(base_filename) or "upload.bin"
    safe_field = _sanitize_mime_param(field_name)
    safe_content_type = content_type.replace("\r", "").replace("\n", "")

    header_lines = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="{safe_field}"; filename="{safe_filename}"\r\n'
        f"Content-Type: {safe_content_type}\r\n\r\n"
    ).encode()
    footer_lines = f"\r\n--{boundary}--\r\n".encode()

    body_bytes = header_lines + file_bytes + footer_lines
    return body_bytes, boundary


def _select_conversion_target(suffix: str) -> tuple[str, str]:
    ext = suffix.lower()
    if ext in {".md", ".markdown"}:
        return "/api/v1/convert/markdown/pdf", "text/markdown"
    if ext in {".html", ".htm"}:
        return "/api/v1/convert/html/pdf", "text/html"
    return "/api/v1/convert/file/pdf", "application/octet-stream"


def compile_pdf(
    input_path: Path | str,
    output_path: Path | str | None = None,
    config: PmomoConfig | None = None,
) -> dict[str, Any]:
    """Convierte un archivo a PDF enviándolo por HTTP POST a Stirling-PDF."""
    in_path = Path(input_path)
    if not in_path.exists() or not in_path.is_file():
        return {"ok": False, "error": f"Input file does not exist: {in_path}"}

    cfg = config or load_config()
    endpoint, content_type = _select_conversion_target(in_path.suffix)
    out_path = Path(output_path) if output_path is not None else in_path.with_suffix(".pdf")

    try:
        raw_bytes = in_path.read_bytes()
        body, boundary = build_multipart_body(
            field_name="fileInput",
            filename=in_path.name,
            file_bytes=raw_bytes,
            content_type=content_type,
        )

        headers: dict[str, str] = {
            "Content-Type": f"multipart/form-data; boundary={boundary}",
        }
        if cfg.services.stirling_pdf_key:
            headers["X-API-KEY"] = cfg.services.stirling_pdf_key

        target_url = f"{cfg.services.stirling_pdf_url.rstrip('/')}{endpoint}"
        req = Request(target_url, data=body, headers=headers, method="POST")

        with urlopen(req, timeout=30.0) as resp:
            pdf_data: bytes = resp.read()

        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(pdf_data)
        return {
            "ok": True,
            "output_path": str(out_path),
            "bytes": len(pdf_data),
        }
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)}
