"""Filtrado determinista (Code Mode) y constructor de bitácoras para Segundo Cerebro."""

from __future__ import annotations

from collections.abc import Iterable
import json
from pathlib import Path
import re
import subprocess
from typing import Any, Literal
from urllib.parse import urlsplit, urlunsplit

from pmomo.state import init_or_load_state

EstadoBitacora = Literal["en-curso", "bloqueado", "terminado"]

_NOTE_HEADER_RE: re.Pattern[str] = re.compile(r"^={5}\s+\S.*?\s+={5}$")
_TABLE_SEP_RE: re.Pattern[str] = re.compile(r"^[\s|:-]+$")
_EMPTY_MARKERS: frozenset[str] = frozenset({"", "(ninguno)", "(ninguna)"})


def _dedupe_preserve_order(items: Iterable[str]) -> list[str]:
    """Elimina duplicados preservando el orden de primera aparición."""
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        if item not in seen:
            seen.add(item)
            result.append(item)
    return result


def _tail_limit(items: list[str], limit: int) -> list[str]:
    """Devuelve los últimos `limit` elementos (o lista vacía si `limit <= 0`)."""
    if limit <= 0:
        return []
    return items[-limit:]


def _single_line(text: str) -> str:
    """Normaliza saltos de línea internos a espacios simples."""
    return " ".join(text.splitlines()).strip()


def parse_obsidian_digest(
    raw_markdown: str,
    max_pendientes: int = 8,
    max_decisiones: int = 5,
    max_commits: int = 5,
) -> dict[str, Any]:
    """Parsea notas Markdown devueltas por `ver_avances` sin consumir tokens LLM."""
    if not raw_markdown or not raw_markdown.strip():
        return {
            "notes_count": 0,
            "pendientes_abiertos": [],
            "ultimas_decisiones": [],
            "ultimos_commits": [],
            "archivos_clave": [],
        }

    notes_count = 0
    saw_known_section = False
    section: str | None = None

    pendientes: list[str] = []
    decisiones: list[str] = []
    commits: list[str] = []
    archivos: list[str] = []

    for raw_line in raw_markdown.splitlines():
        stripped = raw_line.strip()
        if not stripped:
            continue

        if _NOTE_HEADER_RE.match(stripped):
            notes_count += 1
            section = None
            continue

        if stripped.startswith("## "):
            header_name = stripped[3:].strip().lower()
            if header_name in {"pendientes", "decisiones", "commits y archivos"}:
                section = header_name
                saw_known_section = True
            else:
                section = None
            continue

        if section == "pendientes":
            if stripped.startswith("- [ ] "):
                item = stripped[6:].strip()
                if item.lower() not in _EMPTY_MARKERS:
                    pendientes.append(item)
        elif section == "decisiones":
            if stripped.startswith("- "):
                item = stripped[2:].strip()
                if item.lower() not in _EMPTY_MARKERS:
                    decisiones.append(item)
        elif section == "commits y archivos":
            if stripped.startswith("- "):
                item = stripped[2:].strip()
                if item.lower().startswith("archivo:"):
                    file_path = item[8:].strip()
                    if file_path and file_path.lower() not in _EMPTY_MARKERS:
                        archivos.append(file_path)
                elif item.lower() not in _EMPTY_MARKERS:
                    commits.append(item)

    if notes_count == 0 and saw_known_section:
        notes_count = 1

    return {
        "notes_count": notes_count,
        "pendientes_abiertos": _tail_limit(_dedupe_preserve_order(pendientes), max_pendientes),
        "ultimas_decisiones": _tail_limit(_dedupe_preserve_order(decisiones), max_decisiones),
        "ultimos_commits": _tail_limit(_dedupe_preserve_order(commits), max_commits),
        "archivos_clave": _tail_limit(_dedupe_preserve_order(archivos), 8),
    }


def _append_compact_block(
    lines: list[str],
    header: str,
    items: list[str],
    limit: int,
    prefix: str,
    empty_label: str,
) -> None:
    """Agrega un bloque compacto con tope de ítems o marcador vacío."""
    lines.append(header)
    if not items:
        lines.append(f"  {empty_label}")
        return
    for item in _tail_limit(items, limit):
        lines.append(f"  {prefix}{_single_line(item)}")


def format_digest_compact(digest: dict[str, Any]) -> str:
    """Genera un resumen compacto de máximo 15 líneas para inyectar en E0."""
    notes_count = int(digest.get("notes_count", 0) or 0)
    pendientes = [str(x) for x in digest.get("pendientes_abiertos", [])]
    decisiones = [str(x) for x in digest.get("ultimas_decisiones", [])]
    commits = [str(x) for x in digest.get("ultimos_commits", [])]

    lines: list[str] = [
        f"[momo-cerebro] Resumen Obsidian ({notes_count} notas analizadas)",
    ]
    _append_compact_block(
        lines,
        f"Pendientes abiertos ({len(pendientes)}):",
        pendientes,
        5,
        "- [ ] ",
        "(ninguno)",
    )
    _append_compact_block(
        lines,
        f"Últimas decisiones ({len(decisiones)}):",
        decisiones,
        4,
        "- ",
        "(ninguna)",
    )
    _append_compact_block(
        lines,
        f"Últimos commits ({len(commits)}):",
        commits,
        3,
        "- ",
        "(ninguno)",
    )
    return "\n".join(lines[:15])


def _parse_decisions_log(log_path: Path) -> list[str]:
    """Extrae decisiones desde la tabla Markdown de `docs/DECISIONS_LOG.md`."""
    if not log_path.is_file():
        return []

    decisions: list[str] = []
    for raw_line in log_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        stripped = raw_line.strip()
        if not stripped.startswith("|") or _TABLE_SEP_RE.match(stripped):
            continue
        cells = [cell.strip() for cell in stripped.strip("|").split("|")]
        if len(cells) < 3:
            continue
        if cells[0].lower() == "timestamp" or cells[2].lower().startswith("decisi"):
            continue
        contexto = cells[1]
        decision_yagni = cells[2]
        if contexto and decision_yagni:
            decisions.append(f"{contexto}: {decision_yagni}")
        elif decision_yagni:
            decisions.append(decision_yagni)
    return decisions


def _sanitize_remote_url(remote_url: str) -> str:
    """Elimina credenciales embebidas (`user:pass@`) de URLs remotas HTTP/HTTPS/Git."""
    cleaned = remote_url.strip()
    if not cleaned:
        return ""
    parsed = urlsplit(cleaned)
    if parsed.scheme in {"http", "https", "git", "ssh"} and "@" in parsed.netloc:
        host_port = parsed.netloc.rsplit("@", 1)[-1]
        return urlunsplit((parsed.scheme, host_port, parsed.path, parsed.query, parsed.fragment))
    return cleaned


def _run_git(project_dir: Path, args: list[str]) -> list[str]:
    """Ejecuta un subcomando git de solo lectura sin shell intermedia."""
    try:
        proc = subprocess.run(
            ["git", "-C", str(project_dir), *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="ignore",
            check=False,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return []

    if proc.returncode != 0:
        return []
    return [line.strip() for line in proc.stdout.splitlines() if line.strip()]


def build_bitacora_payload(
    project_dir: Path | str = ".",
    proyecto: str = "ninguno",
    tema: str | None = None,
    estado: EstadoBitacora = "terminado",
    save_file: bool = True,
) -> dict[str, Any]:
    """Construye el payload exacto para la herramienta MCP `guardar_bitacora`."""
    root = Path(project_dir)
    state = init_or_load_state(root)

    log_decisions = _parse_decisions_log(root / "docs" / "DECISIONS_LOG.md")
    all_decisions = _dedupe_preserve_order([*state.decisions, *log_decisions])

    done_tasks = [f"{t.id}: {t.title}" for t in state.tasks if t.status == "done"]
    approved_gates = [f"Gate aprobado: {gate}" for gate in state.gates_passed]
    que_se_hizo = [*done_tasks, *approved_gates]
    if not que_se_hizo:
        que_se_hizo = [f"Sesión en {state.project} (modo {state.mode})"]

    pendientes = [f"{t.id}: {t.title}" for t in state.tasks if t.status != "done"]

    touched_files: list[str] = []
    for task in state.tasks:
        touched_files.extend(task.files)
    archivos_clave = _dedupe_preserve_order(touched_files)[:10]

    commits = _run_git(root, ["log", "--oneline", "-n", "8"])
    remote_lines = _run_git(root, ["remote", "get-url", "origin"])
    sanitized_remote = _sanitize_remote_url(remote_lines[0]) if remote_lines else ""
    repo = sanitized_remote or root.resolve().name or state.project

    gates_label = ",".join(state.gates_passed) or "ninguno"
    resolved_tema = tema or (
        f"Avance {state.project} (Etapa E{state.current_stage}, Gates: {gates_label})"
    )

    payload: dict[str, Any] = {
        "proyecto": proyecto,
        "tema": resolved_tema,
        "fuente": "antigravity",
        "estado": estado,
        "que_se_hizo": que_se_hizo,
        "decisiones": all_decisions,
        "pendientes": pendientes,
        "commits": commits,
        "archivos_clave": archivos_clave,
        "repo": repo,
    }

    if save_file:
        out_path = root / ".agents" / "last_bitacora_payload.json"
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    return payload
