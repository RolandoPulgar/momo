"""Protocolo EGM (Elefante–Pez Dorado): Linter estructural de SPEC y Circuit Breaker."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

GOLDFISH_SEAL_MARKER = "GOLDFISH SEAL: APPROVED"
MIN_SECTION_CHARS = 25

DOCS_SPEC_TEMPLATE = """# Especificación Técnica (Protocolo Elefante-Pez Dorado)

## 1. Objetivo y Problema
[COMPLETAR: Describir problema y valor medible]

## 2. Invariantes y Líneas Rojas
[COMPLETAR: Definir invariantes inquebrantables]

## 3. Alcance (In-Scope / Out-of-Scope)
- **IN-SCOPE:** [COMPLETAR]
- **OUT-OF-SCOPE:** [COMPLETAR]

## 4. Modelos de Datos y Contratos
[COMPLETAR: Esquemas, tipos o firmas públicas]

## 5. Casos Borde y Resiliencia
[COMPLETAR: Fallos de red, concurrencia, timeouts, rollback]

## 6. Criterios de Aceptación y Plan de Tests
- [ ] [COMPLETAR: Test verificable 1]
"""

def _compile_pillar_pattern(keywords: tuple[str, ...]) -> re.Pattern[str]:
    joined = "|".join(re.escape(kw) for kw in keywords)
    return re.compile(rf"\b(?:{joined})\b")


_PILLARS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "1. Objetivo y Problema",
        _compile_pillar_pattern(
            (
                "objetivo",
                "objetivos",
                "problema",
                "problemas",
                "proposito",
                "propositos",
                "goal",
                "goals",
                "motivacion",
                "motivaciones",
            )
        ),
    ),
    (
        "2. Invariantes y Líneas Rojas",
        _compile_pillar_pattern(
            (
                "invariante",
                "invariantes",
                "lineas rojas",
                "linea roja",
                "red line",
                "red lines",
                "restriccion",
                "restricciones",
            )
        ),
    ),
    (
        "3. Alcance (In-Scope / Out-of-Scope)",
        _compile_pillar_pattern(
            ("alcance", "alcances", "scope", "in-scope", "out-of-scope")
        ),
    ),
    (
        "4. Modelos de Datos y Contratos",
        _compile_pillar_pattern(
            (
                "modelo",
                "modelos",
                "datos",
                "contrato",
                "contratos",
                "api",
                "apis",
                "esquema",
                "esquemas",
                "schema",
                "schemas",
                "interfaz",
                "interfaces",
            )
        ),
    ),
    (
        "5. Casos Borde y Resiliencia",
        _compile_pillar_pattern(
            (
                "casos borde",
                "caso borde",
                "casos de borde",
                "caso de borde",
                "edge cases",
                "edge case",
                "resiliencia",
                "fallos",
                "fallo",
                "errores",
                "error",
                "contingencia",
                "contingencias",
            )
        ),
    ),
    (
        "6. Criterios de Aceptación y Plan de Tests",
        _compile_pillar_pattern(
            (
                "criterio",
                "criterios",
                "aceptacion",
                "test",
                "tests",
                "testing",
                "prueba",
                "pruebas",
                "verificacion",
                "verificaciones",
            )
        ),
    ),
)

_FENCE_OPEN_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
_HEADING_H2_LINE_RE = re.compile(r"^##(?!#)\s+(.+?)\s*$")
_INLINE_CODE_RE = re.compile(r"`+[^`\n]*`+")
_HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
_SEAL_BLOCK_RE = re.compile(
    r"<!--\s*GOLDFISH_SEAL_START\s*-->.*?<!--\s*GOLDFISH_SEAL_END\s*-->",
    re.DOTALL,
)
_SEAL_META_LINE_RE = re.compile(
    r"^\s*(?:>\s*)*(?:[-*]\s+)?"
    r"(?:[*_]{0,3}(?i:status|estado|seal|sello)[*_]{0,3}\s*:\s*)?"
    r"[*_]{0,3}GOLDFISH SEAL: APPROVED[*_]{0,3}"
    r"(?:\s*(?:[-—|([]|:|\d{4}-).*|\s*)$"
)
_HR_RE = re.compile(r"^\s*[-*_]{3,}\s*$", re.MULTILINE)

_PLACEHOLDER_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("[COMPLETAR]", re.compile(r"\[COMPLETAR\b", re.IGNORECASE)),
    ("[POR DEFINIR]", re.compile(r"\[POR\s+DEFINIR\b", re.IGNORECASE)),
    ("TODO:", re.compile(r"\bTODO\s*:", re.IGNORECASE)),
    ("TODO", re.compile(r"\bTODO\b")),
    ("TBD", re.compile(r"\bTBD\b", re.IGNORECASE)),
    ("FIXME", re.compile(r"\bFIXME\b", re.IGNORECASE)),
)


def _normalize_text(text: str) -> str:
    """Convierte a minúsculas y elimina tildes para comparación tolerante de encabezados."""
    decomposed = unicodedata.normalize("NFKD", text)
    stripped = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", stripped.lower()).strip()


def _iter_markdown_regions(text: str) -> list[tuple[bool, str]]:
    """Particiona Markdown en regiones `(is_fenced, chunk)` preservando el texto exacto."""
    regions: list[tuple[bool, str]] = []
    buf: list[str] = []
    fence_char: str | None = None
    fence_len = 0

    for raw_line in text.splitlines(keepends=True):
        line = raw_line.rstrip("\r\n")
        if fence_char is None:
            m = _FENCE_OPEN_RE.match(line)
            if m and not (m.group(1)[0] == "`" and "`" in m.group(2)):
                if buf:
                    regions.append((False, "".join(buf)))
                    buf = []
                fence_char = m.group(1)[0]
                fence_len = len(m.group(1))
                buf.append(raw_line)
            else:
                buf.append(raw_line)
        else:
            buf.append(raw_line)
            stripped_lead = line.lstrip(" ")
            if (
                len(line) - len(stripped_lead) <= 3
                and stripped_lead.startswith(fence_char * fence_len)
                and stripped_lead.rstrip(" \t")
                == fence_char * len(stripped_lead.rstrip(" \t"))
            ):
                regions.append((True, "".join(buf)))
                buf = []
                fence_char = None
                fence_len = 0

    if buf:
        regions.append((fence_char is not None, "".join(buf)))
    return regions


def _is_seal_line(line: str) -> bool:
    """Indica si una línea declara un sello real (fuera de código inline o prosa explicativa)."""
    without_inline_code = _INLINE_CODE_RE.sub("", line)
    if GOLDFISH_SEAL_MARKER not in without_inline_code:
        return False
    return bool(_SEAL_META_LINE_RE.match(without_inline_code))


def _has_valid_goldfish_seal(content: str) -> bool:
    """Verifica si existe un sello Goldfish real en bloque/comentario/metadatos fuera de código."""
    unfenced = "\n".join(
        chunk for is_fenced, chunk in _iter_markdown_regions(content) if not is_fenced
    )

    for seal_match in _SEAL_BLOCK_RE.finditer(unfenced):
        block_no_code = _INLINE_CODE_RE.sub("", seal_match.group(0))
        if GOLDFISH_SEAL_MARKER in block_no_code:
            return True

    for comment_match in _HTML_COMMENT_RE.finditer(unfenced):
        inner = comment_match.group(0)[4:-3]
        if any(_is_seal_line(line) for line in inner.splitlines()):
            return True

    without_comments = _HTML_COMMENT_RE.sub("", unfenced)
    return any(_is_seal_line(line) for line in without_comments.splitlines())


def _strip_unfenced_seal_blocks(text: str) -> str:
    """Remueve bloques de sello EGM únicamente fuera de bloques de código cercados."""
    return "".join(
        chunk if is_fenced else _SEAL_BLOCK_RE.sub("", chunk)
        for is_fenced, chunk in _iter_markdown_regions(text)
    )


def _strip_comments_and_seal(text: str) -> str:
    """Remueve el bloque de sello EGM y comentarios HTML fuera de bloques de código cercados."""
    return "".join(
        chunk if is_fenced else _HTML_COMMENT_RE.sub("", _SEAL_BLOCK_RE.sub("", chunk))
        for is_fenced, chunk in _iter_markdown_regions(text)
    )


def _clean_body_for_length(body: str) -> str:
    """Obtiene el texto útil de una sección descontando comentarios HTML, reglas y líneas vacías."""
    cleaned = _strip_comments_and_seal(body)
    cleaned = _HR_RE.sub("", cleaned)
    lines = [
        line.strip()
        for line in cleaned.splitlines()
        if line.strip() and not _is_seal_line(line)
    ]
    return " ".join(lines)


def _find_placeholders(text: str) -> list[str]:
    """Detecta placeholders sin rellenar evitando falsos positivos con 'todo'."""
    cleaned = _strip_comments_and_seal(text)
    found: list[str] = []
    for label, pattern in _PLACEHOLDER_PATTERNS:
        if pattern.search(cleaned):
            if label == "TODO" and "TODO:" in found:
                continue
            found.append(label)
    return found


def _extract_h2_sections(content: str) -> tuple[str, list[tuple[str, str]]]:
    """Separa el preámbulo y devuelve pares (titulo_h2, cuerpo) ignorando bloques cercados."""
    clean_doc = _strip_unfenced_seal_blocks(content)
    headings: list[tuple[int, int, str]] = []
    offset = 0

    for is_fenced, chunk in _iter_markdown_regions(clean_doc):
        if is_fenced:
            offset += len(chunk)
            continue
        for raw_line in chunk.splitlines(keepends=True):
            line_start = offset
            line_end = offset + len(raw_line)
            offset = line_end
            m = _HEADING_H2_LINE_RE.match(raw_line.rstrip("\r\n"))
            if m:
                headings.append((line_start, line_end, m.group(1).strip()))

    if not headings:
        return clean_doc, []

    preamble = clean_doc[: headings[0][0]]
    sections: list[tuple[str, str]] = []
    for idx, (_start, body_start, heading) in enumerate(headings):
        body_end = headings[idx + 1][0] if idx + 1 < len(headings) else len(clean_doc)
        sections.append((heading, clean_doc[body_start:body_end]))
    return preamble, sections


def generate_spec(
    project_dir: Path | str,
    filename: str = "SPEC.md",
    overwrite: bool = False,
) -> Path:
    """Crea `<project_dir>/docs/<filename>` con plantilla EGM sin sobrescribir por defecto."""
    normalized_name = filename if filename.lower().endswith(".md") else f"{filename}.md"
    docs_dir = Path(project_dir) / "docs"
    docs_dir.mkdir(parents=True, exist_ok=True)

    spec_path = docs_dir / normalized_name
    if spec_path.exists() and not overwrite:
        return spec_path

    spec_path.write_text(DOCS_SPEC_TEMPLATE, encoding="utf-8")
    return spec_path


def lint_spec(spec_path: Path | str) -> dict[str, Any]:
    """Valida los 6 pilares de SPEC.md y rechaza plantillas vacías o con placeholders."""
    path = Path(spec_path)
    if not path.is_file():
        return {
            "status": "REJECTED",
            "passed": 0,
            "total": 6,
            "issues": ["No existe el archivo SPEC"],
            "has_goldfish_seal": False,
        }

    content = path.read_text(encoding="utf-8")
    has_goldfish_seal = _has_valid_goldfish_seal(content)
    preamble, sections = _extract_h2_sections(content)

    issues: list[str] = []
    passed = 0
    claimed_indices: set[int] = set()

    for pillar_label, pillar_re in _PILLARS:
        matched_idx: int | None = None
        for idx, (heading, _) in enumerate(sections):
            if idx in claimed_indices:
                continue
            norm_heading = _normalize_text(heading)
            if pillar_re.search(norm_heading):
                matched_idx = idx
                break

        if matched_idx is None:
            issues.append(f"Falta sección obligatoria: {pillar_label}")
            continue

        claimed_indices.add(matched_idx)
        heading, raw_body = sections[matched_idx]
        section_ok = True

        placeholders = _find_placeholders(raw_body)
        if placeholders:
            markers = ", ".join(placeholders)
            issues.append(f"Sección '{heading}' contiene marcadores sin resolver ({markers})")
            section_ok = False

        useful_body = _clean_body_for_length(raw_body)
        if len(useful_body) < MIN_SECTION_CHARS:
            issues.append(
                f"Sección '{heading}' es demasiado corta "
                f"({len(useful_body)}/{MIN_SECTION_CHARS} caracteres útiles)"
            )
            section_ok = False

        if section_ok:
            passed += 1

    # Verificar marcadores residuales en preámbulo o secciones adicionales no reclamadas
    extra_chunks = [preamble] + [
        body for idx, (_, body) in enumerate(sections) if idx not in claimed_indices
    ]
    extra_placeholders = _find_placeholders("\n".join(extra_chunks))
    if extra_placeholders:
        markers = ", ".join(extra_placeholders)
        issues.append(
            f"El documento contiene marcadores pendientes fuera de secciones base ({markers})"
        )

    total = len(_PILLARS)
    status = "APPROVED" if (passed == total and not issues) else "REJECTED"
    return {
        "status": status,
        "passed": passed,
        "total": total,
        "issues": issues,
        "has_goldfish_seal": has_goldfish_seal,
    }


def stamp_goldfish_seal(
    spec_path: Path | str,
    reviewer_note: str = "Validado por Pez Dorado",
) -> None:
    """Estampa de forma idempotente el sello `GOLDFISH SEAL: APPROVED` con timestamp UTC."""
    path = Path(spec_path)
    if not path.is_file():
        raise FileNotFoundError(f"No existe el archivo SPEC: {path}")

    content = path.read_text(encoding="utf-8")
    if _has_valid_goldfish_seal(content):
        return

    utc_now = datetime.now(timezone.utc).isoformat()
    seal_block = (
        "\n<!-- GOLDFISH_SEAL_START -->\n"
        "---\n"
        f"> **{GOLDFISH_SEAL_MARKER}**\n"
        f"> - **Fecha UTC:** {utc_now}\n"
        f"> - **Nota:** {reviewer_note}\n"
        "<!-- GOLDFISH_SEAL_END -->\n"
    )
    updated = content.rstrip() + "\n" + seal_block
    path.write_text(updated, encoding="utf-8")


def build_goldfish_prompt(spec_content: str) -> str:
    """Construye el prompt adversario cero-contexto para el revisor Pez Dorado."""
    return (
        "Eres el Revisor Pez Dorado (Zero-Context Adversarial Spec Reviewer) del protocolo EGM.\n"
        "NO tienes contexto previo de conversaciones ni intenciones implícitas del autor.\n"
        "Debes auditar rigurosamente la siguiente especificación técnica buscando:\n"
        "1. Ambigüedades, placeholders ocultos o contratos de entrada/salida incompletos.\n"
        "2. Riesgos de seguridad, fugas de secretos, validación o violación de invariantes.\n"
        "3. Casos borde no cubiertos (timeouts, concurrencia, fallos de red, rollback).\n"
        "4. Criterios de aceptación imposibles de verificar mediante tests automatizados.\n\n"
        "CONTRATO ESTRICTO DE RESPUESTA:\n"
        "- Responde con `GOLDFISH SEAL: APPROVED` ÚNICAMENTE si un programador aislado puede "
        "implementar el 100% de la especificación sin adivinar absolutamente nada.\n"
        "- En caso contrario, rechaza la especificación y enumera cada bloqueo con el prefijo "
        "exacto `ISSUE:` describiendo qué falta y en qué sección.\n\n"
        "=== INICIO DE SPEC.md ===\n"
        f"{spec_content.strip()}\n"
        "=== FIN DE SPEC.md ===\n"
    )


def run_goldfish_circuit_breaker(
    spec_path: Path | str,
    reviewer_fn: Callable[[Path, int], dict[str, Any]] | None = None,
    fixer_fn: Callable[[Path, list[str], int], None] | None = None,
    max_rounds: int = 3,
) -> dict[str, Any]:
    """Ejecuta el ciclo Maker-Checker Pez Dorado con corte temprano sin fixer y escalamiento."""
    if max_rounds < 1:
        raise ValueError("max_rounds debe ser mayor o igual a 1")

    path = Path(spec_path)
    active_reviewer: Callable[[Path, int], dict[str, Any]] = (
        reviewer_fn if reviewer_fn is not None else lambda p, _round: lint_spec(p)
    )

    last_issues: list[str] = []
    for round_num in range(1, max_rounds + 1):
        result = active_reviewer(path, round_num)
        last_issues = list(result.get("issues", []))

        if result.get("status") == "APPROVED":
            return {
                "status": "APPROVED",
                "rounds": round_num,
                "issues": [],
            }

        if fixer_fn is None:
            return {
                "status": "REJECTED",
                "rounds": round_num,
                "issues": last_issues,
            }

        if round_num < max_rounds:
            fixer_fn(path, last_issues, round_num)

    return {
        "status": "ESCALATED",
        "rounds": max_rounds,
        "issues": last_issues,
    }


__all__ = [
    "DOCS_SPEC_TEMPLATE",
    "GOLDFISH_SEAL_MARKER",
    "MIN_SECTION_CHARS",
    "build_goldfish_prompt",
    "generate_spec",
    "lint_spec",
    "run_goldfish_circuit_breaker",
    "stamp_goldfish_seal",
]
