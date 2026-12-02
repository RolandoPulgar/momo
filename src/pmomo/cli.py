"""CLI unificado momo 3.0: protocolo por nivel de riesgo (L1/L2/L3 + solo) y utilidades."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Literal

from pmomo import __version__, cerebro, config, dag, doctor, egm, pdf_client, qa, state

QaMode = Literal["lite", "security", "preflight", "full"]

MOMO_BANNER = f"""momo 3.0 (pmomo {__version__}) — Protocolo Agéntico por Nivel de Riesgo
========================================================================
Niveles de Riesgo (--tier 1|2|3 o -L 1|2|3):
  L1  Personal / Interno    Spec 1p + pruebas reales + /bitacora (0 subagentes)
  L2  Usuarios / Datos      L1 + pytest + momo qa security + 1 Pez Dorado diff
  L3  Crítico (HW/Prod/$)   L2 + validación real + rollback + healthcheck 1x

Flujo Principal (4 Comandos Maestros):
  momo init [path] [-L 1|2|3]  Inicializa o adopta código existente
  momo vivo [path] [-L 1|2|3]  Modo presencial paso a paso con Hard Gates
  momo solo [path] [-L 1|2|3]  Modo autónomo desatendido (worktree + YAGNI)
  momo qa   [path]             Certificación seguridad + Ley 21.719 + Preflight

Herramientas de Soporte y Diagnóstico:
  momo spec [name]          Genera plantilla docs/SPEC.md (Protocolo EGM)
  momo review [spec_file]   Ejecuta linter Pez Dorado sobre SPEC.md (--seal)
  momo dag <plan_file>      Planifica olas paralelas sin colisión de archivos
  momo gate <gate_id>       Marca un Hard Gate (G0..G5) y avanza etapa en el estado
  momo task <id> <status>   Actualiza estado/worker/commit de una tarea del plan
  momo status [path]        Muestra estado unificado (modo, nivel L1-L3, etapa, gates)
  momo doctor [path]        Diagnostica binarios, librerías PDF y servicios HTTP
  momo map [path]           Mapea arquitectura y módulos del repositorio
  momo graph [path]         Construye grafo de conocimiento del proyecto
  momo pdf <file>           Compila Markdown/HTML a PDF vía Stirling-PDF
  momo cerebro <accion>     Filtra notas Obsidian (digest) o arma bitácora (payload)

Aliases de Retrocompatibilidad:
  adopt -> init --mode adopt | orchestrator -> vivo | audit / preflight -> qa
"""


def _format_waves_lines(waves: list[list[dag.TaskSpec]]) -> list[str]:
    """Formatea las olas del DAG con el formato canónico `Ola k: [T1, T2] (paralelo)`."""
    if not waves:
        return ["  (Sin tareas detectadas en el plan)"]
    lines: list[str] = []
    for idx, wave in enumerate(waves, start=1):
        ids_str = ", ".join(t.id for t in wave)
        suffix = " (paralelo)" if len(wave) > 1 else ""
        lines.append(f"  Ola {idx}: [{ids_str}]{suffix}")
        for task in wave:
            lines.append(f"    - {task.id}: {task.title}")
    return lines


def _pending_gate_label(st: state.PmomoState) -> str:
    """Obtiene el próximo Hard Gate pendiente según las etapas canónicas."""
    for _idx, label, gate in state.CANONICAL_STAGES:
        if gate not in st.gates_passed:
            return f"{gate} ({label})"
    return "Ninguno (G0..G5 superados)"


def _sync_plan_tasks_into_state(
    st: state.PmomoState,
    waves: list[list[dag.TaskSpec]],
) -> None:
    """Sincroniza tareas del DAG en PmomoState preservando estado/worker/commit previos."""
    existing_by_id = {t.id: t for t in st.tasks}
    merged: list[state.TaskRecord] = []
    seen_ids: set[str] = set()

    for wave_idx, wave in enumerate(waves, start=1):
        for spec_task in wave:
            seen_ids.add(spec_task.id)
            prev = existing_by_id.get(spec_task.id)
            if prev is not None:
                prev.title = spec_task.title
                prev.files = list(spec_task.files)
                prev.depends_on = list(spec_task.depends_on)
                prev.wave = wave_idx
                merged.append(prev)
            else:
                merged.append(
                    state.TaskRecord(
                        id=spec_task.id,
                        title=spec_task.title,
                        files=list(spec_task.files),
                        depends_on=list(spec_task.depends_on),
                        wave=wave_idx,
                    )
                )

    for leftover in st.tasks:
        if leftover.id not in seen_ids:
            merged.append(leftover)

    st.tasks = merged


def _resolve_plan_path(root: Path, explicit_plan: str | None) -> Path | None:
    """Resuelve ruta explícita `--plan` o fallback `docs/plans/plan.md` / `docs/PLAN_MVP.md`."""
    if explicit_plan:
        direct = Path(explicit_plan)
        if direct.is_file():
            return direct
        candidate = root / explicit_plan
        if candidate.is_file():
            return candidate
        return direct
    for rel_candidate in (Path("docs") / "plans" / "plan.md", Path("docs") / "PLAN_MVP.md"):
        candidate = root / rel_candidate
        if candidate.is_file():
            return candidate
    return None


def _infer_project_dir_from_plan(plan_path: Path) -> Path:
    """Infiere la raíz del proyecto a partir de la ubicación de `plan_path`."""
    resolved = plan_path.resolve()
    parent = resolved.parent
    if parent.name.lower() == "plans" and parent.parent.name.lower() == "docs":
        return parent.parent.parent
    if parent.name.lower() == "docs":
        return parent.parent
    for ancestor in resolved.parents:
        if (ancestor / ".agents").is_dir() or (ancestor / ".git").exists():
            return ancestor
    return parent


def _cmd_init(args: argparse.Namespace) -> int:
    """Ejecuta `smart_init` (inicialización limpia o adopción de repositorio existente)."""
    from pmomo.init_adopt import smart_init

    effective_mode = "adopt" if args.command == "adopt" else args.mode
    target_dir = Path(args.path)
    tier_arg = getattr(args, "tier", None)
    init_kwargs: dict[str, Any] = {
        "project_dir": target_dir,
        "project_name": args.name,
        "mode": effective_mode,
        "with_gitea": args.gitea,
    }
    if tier_arg is not None:
        init_kwargs["tier"] = tier_arg
    res = smart_init(**init_kwargs)

    resolved_mode = effective_mode
    project_label = args.name or target_dir.resolve().name
    resolved_tier = tier_arg or 1
    ok = True
    if isinstance(res, dict):
        resolved_mode = str(res.get("mode") or res.get("detected_mode") or effective_mode)
        project_label = str(res.get("project") or project_label)
        resolved_tier = int(res.get("tier") or resolved_tier)
        ok = bool(res.get("ok", True))

    action_desc = (
        "Código existente adoptado (modo adopt)"
        if resolved_mode == "adopt"
        else "Proyecto inicializado desde cero (modo new)"
    )
    print(f"[momo-init] Proyecto: {project_label} | Nivel: L{resolved_tier}")
    print(f"[momo-init] Resultado: {action_desc}")
    if args.gitea:
        print("[momo-init] Integración Gitea solicitada: activa")
    return 0 if ok else 1


def _cmd_vivo(args: argparse.Namespace) -> int:
    """Activa Modo Presencial (`vivo`) con Hot Handoff automático desde `solo`."""
    root = Path(args.path)
    tier_arg = getattr(args, "tier", None)
    handoff_executed = False
    if state.state_file_path(root).is_file():
        st = state.init_or_load_state(root, mode="vivo", tier=tier_arg)
        if st.mode == "solo":
            st = state.switch_mode(root, "vivo", reason="cli_vivo")
            handoff_executed = True
    else:
        st = state.init_or_load_state(root, mode="vivo", tier=tier_arg)

    spec_path = root / "docs" / "SPEC.md"
    spec_res = egm.lint_spec(spec_path)
    pending_gate = _pending_gate_label(st)

    print(f"[momo-vivo] Proyecto: {st.project} | Modo activo: {st.mode} | Nivel: L{st.tier}")
    if handoff_executed:
        print("[momo-vivo] Hot Handoff ejecutado: solo -> vivo (progreso preservado)")
    print(f"[momo-vivo] Etapa actual: E{st.current_stage} | Gate pendiente: {pending_gate}")
    print(
        f"[momo-vivo] SPEC EGM: {spec_res['status']} "
        f"({spec_res['passed']}/{spec_res['total']} pilares)"
    )

    if args.plan:
        plan_file = _resolve_plan_path(root, args.plan)
        if plan_file is not None and plan_file.is_file():
            tasks = dag.parse_plan_markdown(plan_file.read_text(encoding="utf-8"))
            cfg = config.load_config(root)
            waves = dag.plan_execution_waves(
                tasks,
                max_parallel_workers=cfg.orchestration.max_parallel_workers,
            )
            print("[momo-vivo] Olas del DAG detectadas:")
            for line in _format_waves_lines(waves):
                print(line)

    return 0


def _cmd_solo(args: argparse.Namespace) -> int:
    """Activa Modo Autónomo (`solo`), ejecuta Hot Handoff y genera briefs por ola."""
    root = Path(args.path)
    tier_arg = getattr(args, "tier", None)
    handoff_executed = False
    if state.state_file_path(root).is_file():
        st = state.init_or_load_state(root, mode="solo", tier=tier_arg)
        if st.mode == "vivo":
            st = state.switch_mode(root, "solo", reason="cli_solo")
            handoff_executed = True
    else:
        st = state.init_or_load_state(root, mode="solo", tier=tier_arg)

    waves: list[list[dag.TaskSpec]] = []
    briefs_written: list[Path] = []
    plan_file = _resolve_plan_path(root, args.plan)

    if plan_file is not None and plan_file.is_file():
        tasks = dag.parse_plan_markdown(plan_file.read_text(encoding="utf-8"))
        if tasks:
            cfg = config.load_config(root)
            try:
                waves = dag.plan_execution_waves(
                    tasks,
                    max_parallel_workers=cfg.orchestration.max_parallel_workers,
                )
            except ValueError as exc:
                print(f"[momo-solo] Error en el DAG del plan: {exc}")
                return 1
            briefs_written = dag.write_task_briefs(root, waves)
            _sync_plan_tasks_into_state(st, waves)
            state.save_state(root, st, sync_markdown=True)

    print("========================================================================")
    print(f"[momo-solo] TABLERO DE EJECUCIÓN AUTÓNOMA — {st.project}")
    print("========================================================================")
    if handoff_executed:
        print("Transición: Hot Handoff vivo -> solo completado sin pérdida de estado.")
    print(f"Modo activo : {st.mode} | Nivel: L{st.tier}")
    print(f"Etapa actual: E{st.current_stage} | Gates aprobados: {st.gates_passed or ['Ninguno']}")
    if waves:
        print(f"Olas DAG    : {len(waves)} ola(s) | Briefs generados: {len(briefs_written)}")
        for line in _format_waves_lines(waves):
            print(line)
    else:
        print("Olas DAG    : Sin plan cargado (usa --plan o crea docs/plans/plan.md)")
    print("Listo para lanzar en sesión desatendida: /goal /momo-solo")
    return 0


def _cmd_qa(args: argparse.Namespace) -> int:
    """Ejecuta certificación unificada `/momo-qa` con Hard Gate en el código de salida."""
    if args.command == "audit":
        qa_mode: QaMode = "security"
    elif args.command == "preflight":
        qa_mode = "preflight"
    else:
        qa_mode = args.mode

    res = qa.run_qa(
        project_dir=Path(args.path),
        mode=qa_mode,
        self_audit=args.self_check,
        save_html=args.html,
        write_backlog=args.backlog,
    )

    gate_label = "PASSED" if res["ok"] else "BLOCKED"
    print(f"[momo-qa] Estado Hard Gate : {gate_label} (ok={res['ok']})")
    print(f"[momo-qa] Score / Rating   : {res['score']}/100 ({res['rating']})")
    print(
        f"[momo-qa] Hallazgos        : secrets_count={res['secrets_count']} | "
        f"p0_count={res['p0_count']} | vulns={res['vulns_count']}"
    )
    return 0 if res["ok"] else 1


def _cmd_review(args: argparse.Namespace) -> int:
    """Valida los 6 pilares EGM de un SPEC.md y opcionalmente estampa el sello Pez Dorado."""
    candidate = Path(args.spec_file)
    spec_path = candidate / "docs" / "SPEC.md" if candidate.is_dir() else candidate

    res = egm.lint_spec(spec_path)
    status = res["status"]
    print(
        f"[momo-review] Resultado: {status} "
        f"({res['passed']}/{res['total']} pilares superados)"
    )
    for issue in res["issues"]:
        print(f"  - ISSUE: {issue}")

    if status == "APPROVED":
        if args.seal:
            egm.stamp_goldfish_seal(spec_path)
            print(f"[momo-review] Sello estampado: {egm.GOLDFISH_SEAL_MARKER}")
        return 0
    return 1


def _cmd_spec(args: argparse.Namespace) -> int:
    """Genera una plantilla `docs/<name>` bajo el protocolo Elefante-Pez Dorado."""
    spec_path = egm.generate_spec(
        args.path,
        filename=args.name,
        overwrite=args.overwrite,
    )
    print(f"[momo-spec] Plantilla EGM disponible en: {spec_path}")
    return 0


def _cmd_dag(args: argparse.Namespace) -> int:
    """Analiza un plan Markdown, planifica olas paralelas y opcionalmente emite briefs."""
    plan_path = Path(args.plan_file)
    if not plan_path.is_file():
        print(f"[momo-dag] Error: no existe el archivo de plan '{plan_path}'")
        return 1

    if args.project is not None:
        project_dir = Path(args.project)
    else:
        project_dir = _infer_project_dir_from_plan(plan_path)

    max_workers = (
        args.max_workers
        if args.max_workers is not None
        else config.load_config(project_dir).orchestration.max_parallel_workers
    )

    try:
        tasks = dag.parse_plan_markdown(plan_path.read_text(encoding="utf-8"))
        waves = dag.plan_execution_waves(tasks, max_parallel_workers=max_workers)
    except ValueError as exc:
        print(f"[momo-dag] Error de validación DAG: {exc}")
        return 1

    print(f"[momo-dag] Plan: {plan_path.name} | Tareas: {len(tasks)} | Olas: {len(waves)}")
    for line in _format_waves_lines(waves):
        print(line)

    if args.write_briefs:
        written = dag.write_task_briefs(project_dir, waves)
        print(f"[momo-dag] Briefs escritos en .agents/briefs/: {len(written)}")

    return 0


def _cmd_status(args: argparse.Namespace) -> int:
    """Muestra el resumen estructurado del estado unificado `.agents/pmomo_state.json`."""
    summary = state.get_status_summary(args.path)
    if not summary["exists"]:
        print(f"[momo-status] Proyecto: {summary['project']} (estado aún no inicializado)")
        return 0

    gates_str = ", ".join(summary["gates_passed"]) if summary["gates_passed"] else "Ninguno"
    print(f"[momo-status] Proyecto     : {summary['project']}")
    print(f"[momo-status] Modo activo  : {summary['mode']}")
    print(f"[momo-status] Nivel: L{summary.get('tier', 1)}")
    print(f"[momo-status] Etapa actual : E{summary['current_stage']}")
    print(f"[momo-status] Gates pasados: {gates_str}")
    print(
        f"[momo-status] Avance tareas: {summary['tasks_done']}/{summary['tasks_total']} "
        "completadas"
    )
    if summary["last_span"]:
        span = summary["last_span"]
        print(f"[momo-status] Último evento: {span['stage']} -> {span['status']}")
    return 0


def _cmd_gate(args: argparse.Namespace) -> int:
    """Marca un Hard Gate como aprobado en `.agents/pmomo_state.json`."""
    gate_id = str(args.gate_id).upper()
    next_stage = args.stage
    if next_stage is None and gate_id in {"G0", "G1", "G2", "G3", "G4"}:
        next_stage = int(gate_id[1:]) + 1
    try:
        st = state.mark_gate_passed(args.path, gate_id, next_stage=next_stage)
    except ValueError as exc:
        print(f"[momo-gate] Error: {exc}")
        return 1
    print(f"[momo-gate] Gate {gate_id} aprobado | Etapa actual: E{st.current_stage}")
    return 0


def _cmd_task(args: argparse.Namespace) -> int:
    """Actualiza estado, worker y commit de una tarea en `.agents/pmomo_state.json`."""
    try:
        state.update_task_status(
            args.path,
            args.task_id,
            args.status,
            worker=args.worker,
            commit=args.commit,
        )
    except ValueError as exc:
        print(f"[momo-task] Error: {exc}")
        return 1
    print(f"[momo-task] {args.task_id} -> {args.status}")
    return 0


def _cmd_doctor(args: argparse.Namespace) -> int:
    """Ejecuta el diagnóstico integral de entorno y conectores."""
    res = doctor.run_doctor(args.path, verbose=True)
    return 0 if res["ok"] else 1


def _cmd_map(args: argparse.Namespace) -> int:
    """Ejecuta mapeo arquitectónico (`map`) o construcción de grafo (`graph`)."""
    from pmomo.mapper import build_graph, map_project

    target_dir = Path(args.path)
    if args.command == "graph":
        res: Any = build_graph(project_dir=target_dir)
        label = "Grafo de conocimiento generado"
    else:
        res = map_project(project_dir=target_dir)
        label = "Mapa arquitectónico generado"

    ok = res.get("ok", True) if isinstance(res, dict) else True
    print(f"[momo-{args.command}] {label} para: {target_dir}")
    return 0 if ok else 1


def _cmd_pdf(args: argparse.Namespace) -> int:
    """Compila un archivo Markdown/HTML a PDF mediante Stirling-PDF."""
    res = pdf_client.compile_pdf(args.file, output_path=args.output)
    if res.get("ok"):
        print(f"[momo-pdf] PDF generado: {res['output_path']} ({res['bytes']} bytes)")
        return 0
    print(f"[momo-pdf] Error al compilar PDF: {res.get('error', 'desconocido')}")
    return 1


def _cmd_cerebro(args: argparse.Namespace) -> int:
    """Filtra notas Obsidian (`digest`) o construye payload de bitácora (`payload`)."""
    if args.action == "digest":
        if args.input is not None:
            input_path = Path(args.input)
            if not input_path.is_file():
                print(f"[momo-cerebro] Error: no existe el archivo '{input_path}'")
                return 1
            raw_text = input_path.read_text(encoding="utf-8")
        else:
            raw_text = sys.stdin.read()
        digest = cerebro.parse_obsidian_digest(raw_text)
        print(cerebro.format_digest_compact(digest))
        return 0

    payload = cerebro.build_bitacora_payload(
        project_dir=args.path,
        proyecto=args.proyecto,
        tema=args.tema,
        estado=args.estado,
        save_file=True,
    )
    out_file = Path(args.path) / ".agents" / "last_bitacora_payload.json"
    print(f"[momo-cerebro] Payload generado para proyecto: {payload['proyecto']}")
    print(f"[momo-cerebro] Archivo: {out_file}")
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


def _add_tier_argument(subparser: argparse.ArgumentParser) -> None:
    """Agrega la opción compartida `--tier` / `-L` (1, 2 o 3)."""
    subparser.add_argument(
        "-L",
        "--tier",
        type=int,
        choices=[1, 2, 3],
        default=None,
        help="Nivel de riesgo (1=Personal, 2=Usuarios/Datos, 3=Crítico)",
    )


def _build_parser() -> argparse.ArgumentParser:
    """Construye el parser declarativo de argumentos para `momo 3.0`."""
    parser = argparse.ArgumentParser(
        prog="momo",
        description=MOMO_BANNER,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "-V",
        "--version",
        action="version",
        version=f"pmomo {__version__}",
    )

    sub = parser.add_subparsers(dest="command", metavar="<comando>")

    # 1. init & adopt
    p_init = sub.add_parser("init", help="Inicializa proyecto nuevo o adopta código existente")
    p_init.add_argument("path", nargs="?", default=".", help="Directorio del proyecto")
    p_init.add_argument(
        "--mode",
        choices=("auto", "new", "adopt"),
        default="auto",
        help="Modo de inicialización (default: auto)",
    )
    p_init.add_argument("--name", default=None, help="Nombre explícito del proyecto")
    p_init.add_argument("--gitea", action="store_true", help="Configurar remoto Gitea")
    _add_tier_argument(p_init)
    p_init.set_defaults(handler=_cmd_init)

    p_adopt = sub.add_parser("adopt", help="Alias de `pmomo init --mode adopt`")
    p_adopt.add_argument("path", nargs="?", default=".", help="Directorio del proyecto")
    p_adopt.add_argument("--name", default=None, help="Nombre explícito del proyecto")
    p_adopt.add_argument("--gitea", action="store_true", help="Configurar remoto Gitea")
    _add_tier_argument(p_adopt)
    p_adopt.set_defaults(handler=_cmd_init)

    # 2. vivo & orchestrator
    for cmd_name, help_txt in (
        ("vivo", "Modo presencial paso a paso con Hard Gates"),
        ("orchestrator", "Alias legacy de `pmomo vivo`"),
    ):
        p_vivo = sub.add_parser(cmd_name, help=help_txt)
        p_vivo.add_argument("path", nargs="?", default=".", help="Directorio del proyecto")
        p_vivo.add_argument("--plan", default=None, help="Ruta opcional a archivo de plan")
        _add_tier_argument(p_vivo)
        p_vivo.set_defaults(handler=_cmd_vivo)

    # 3. solo
    p_solo = sub.add_parser("solo", help="Modo desatendido autónomo con olas DAG")
    p_solo.add_argument("path", nargs="?", default=".", help="Directorio del proyecto")
    p_solo.add_argument("--plan", default=None, help="Ruta opcional a archivo de plan")
    _add_tier_argument(p_solo)
    p_solo.set_defaults(handler=_cmd_solo)

    # 4. qa & aliases legacy (audit, preflight)
    p_qa = sub.add_parser("qa", help="Certificación unificada Seguridad + Preflight + REA")
    p_qa.add_argument("path", nargs="?", default=".", help="Directorio o archivo a auditar")
    p_qa.add_argument(
        "--mode",
        choices=("full", "lite", "security", "preflight"),
        default="full",
        help="Alcance de auditoría (default: full)",
    )
    p_qa.add_argument("--self", dest="self_check", action="store_true", help="Auto-auditoría")
    p_qa.add_argument("--html", action="store_true", help="Guardar reporte HTML")
    p_qa.add_argument("--backlog", action="store_true", help="Escribir SUBSANACION_BACKLOG.md")
    p_qa.set_defaults(handler=_cmd_qa)

    for alias_name, alias_help in (
        ("audit", "Alias legacy de `pmomo qa --mode security`"),
        ("preflight", "Alias legacy de `pmomo qa --mode preflight`"),
    ):
        p_alias = sub.add_parser(alias_name, help=alias_help)
        p_alias.add_argument("path", nargs="?", default=".", help="Directorio del proyecto")
        p_alias.add_argument("--self", dest="self_check", action="store_true")
        p_alias.add_argument("--html", action="store_true")
        p_alias.add_argument("--backlog", action="store_true")
        p_alias.set_defaults(handler=_cmd_qa)

    # 5. review
    p_rev = sub.add_parser("review", help="Audita SPEC.md con el linter Pez Dorado")
    p_rev.add_argument("spec_file", nargs="?", default="docs/SPEC.md", help="Ruta al SPEC.md")
    p_rev.add_argument("--seal", action="store_true", help="Estampar sello si es aprobado")
    p_rev.set_defaults(handler=_cmd_review)

    # 6. spec
    p_spec = sub.add_parser("spec", help="Genera plantilla docs/SPEC.md")
    p_spec.add_argument("name", nargs="?", default="SPEC.md", help="Nombre del archivo SPEC")
    p_spec.add_argument("--path", default=".", help="Directorio raíz del proyecto")
    p_spec.add_argument("--overwrite", action="store_true", help="Sobrescribir si ya existe")
    p_spec.set_defaults(handler=_cmd_spec)

    # 7. dag
    p_dag = sub.add_parser("dag", help="Planifica olas paralelas desde un plan Markdown")
    p_dag.add_argument("plan_file", help="Ruta al archivo Markdown del plan")
    p_dag.add_argument("--project", default=None, help="Directorio raíz del proyecto")
    p_dag.add_argument("--max-workers", type=int, default=None, help="Máximo de workers por ola")
    p_dag.add_argument("--write-briefs", action="store_true", help="Generar briefs por tarea")
    p_dag.set_defaults(handler=_cmd_dag)

    # 8. status, gate, task
    p_status = sub.add_parser("status", help="Muestra estado activo del proyecto")
    p_status.add_argument("path", nargs="?", default=".", help="Directorio del proyecto")
    p_status.set_defaults(handler=_cmd_status)

    p_gate = sub.add_parser("gate", help="Marca un Hard Gate como aprobado en pmomo_state.json")
    p_gate.add_argument("gate_id", help="Identificador del Gate (ej. G0..G5)")
    p_gate.add_argument("--stage", type=int, default=None, help="Etapa siguiente (0..5)")
    p_gate.add_argument("--path", default=".", help="Directorio del proyecto")
    p_gate.set_defaults(handler=_cmd_gate)

    p_task = sub.add_parser("task", help="Actualiza una tarea en pmomo_state.json")
    p_task.add_argument("task_id", help="ID de la tarea (ej. T1)")
    p_task.add_argument(
        "status",
        choices=["pending", "in_progress", "done", "failed"],
        help="Nuevo estado",
    )
    p_task.add_argument("--worker", default=None, help="Nombre del worker asignado")
    p_task.add_argument("--commit", default=None, help="Hash del commit asociado")
    p_task.add_argument("--path", default=".", help="Directorio del proyecto")
    p_task.set_defaults(handler=_cmd_task)

    # 9. doctor
    p_doc = sub.add_parser("doctor", help="Ejecuta diagnóstico de entorno y servicios")
    p_doc.add_argument("path", nargs="?", default=".", help="Directorio del proyecto")
    p_doc.set_defaults(handler=_cmd_doctor)

    # 10. map, graph, pdf
    p_map = sub.add_parser("map", help="Genera mapa arquitectónico del proyecto")
    p_map.add_argument("path", nargs="?", default=".", help="Directorio del proyecto")
    p_map.set_defaults(handler=_cmd_map)

    p_graph = sub.add_parser("graph", help="Construye grafo de conocimiento del repositorio")
    p_graph.add_argument("path", nargs="?", default=".", help="Directorio del proyecto")
    p_graph.set_defaults(handler=_cmd_map)

    p_pdf = sub.add_parser("pdf", help="Convierte Markdown/HTML a PDF vía Stirling-PDF")
    p_pdf.add_argument("file", help="Archivo de entrada (.md / .html)")
    p_pdf.add_argument("-o", "--output", default=None, help="Ruta de salida del PDF")
    p_pdf.set_defaults(handler=_cmd_pdf)

    # 11. cerebro
    p_cer = sub.add_parser(
        "cerebro",
        help="Filtra notas Obsidian (digest) o arma payload de bitácora (payload)",
    )
    p_cer.add_argument(
        "action",
        choices=["digest", "payload"],
        help="Acción a ejecutar (digest o payload)",
    )
    p_cer.add_argument(
        "-i",
        "--input",
        default=None,
        help="Archivo Markdown de entrada para digest",
    )
    p_cer.add_argument(
        "--path",
        default=".",
        help="Directorio del proyecto para payload",
    )
    p_cer.add_argument(
        "--proyecto",
        default="ninguno",
        help="Nombre del proyecto en Obsidian",
    )
    p_cer.add_argument(
        "--tema",
        default=None,
        help="Título opcional de una línea",
    )
    p_cer.add_argument(
        "--estado",
        choices=["en-curso", "bloqueado", "terminado"],
        default="terminado",
        help="Estado de la bitácora",
    )
    p_cer.add_argument(
        "--json",
        action="store_true",
        help="Imprimir payload completo en formato JSON",
    )
    p_cer.set_defaults(handler=_cmd_cerebro)

    return parser


def main(argv: list[str] | None = None) -> int:
    """Punto de entrada principal del CLI `pmomo` (`0` éxito, `1` bloqueo de Gate/QA/Linter)."""
    effective_argv = list(sys.argv[1:]) if argv is None else list(argv)
    parser = _build_parser()

    if not effective_argv:
        print(MOMO_BANNER)
        return 0

    try:
        args = parser.parse_args(effective_argv)
    except SystemExit as exc:
        if exc.code in (0, None):
            return 0
        return 1

    handler = getattr(args, "handler", None)
    if handler is None:
        print(MOMO_BANNER)
        return 0

    return int(handler(args))
