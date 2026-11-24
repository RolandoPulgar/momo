"""Tests TDD para el Protocolo EGM (Linter Estructural de SPEC y Circuit Breaker Pez Dorado)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from pmomo.egm import (
    DOCS_SPEC_TEMPLATE,
    build_goldfish_prompt,
    generate_spec,
    lint_spec,
    run_goldfish_circuit_breaker,
    stamp_goldfish_seal,
)

COMPLETE_SPEC_CONTENT = """# Especificación Técnica — Servicio de Pagos

## 1. Objetivo y Problema
Reducir la tasa de fallos silenciosos en cobros recurrentes del 4.2% a menos del 0.1% mediante idempotencia estricta y reconciliación asíncrona.

## 2. Invariantes y Líneas Rojas
- Ningún cargo puede ejecutarse dos veces con la misma `idempotency_key`.
- Prohibido almacenar PAN o CVV en texto plano o en logs de aplicación.
- Todo acceso a pasarela externa exige timeout explícito de 5 segundos.

## 3. Alcance (In-Scope / Out-of-Scope)
- **IN-SCOPE:** Creación de cobros idempotentes, webhook firmado HMAC-SHA256 y consulta de estado.
- **OUT-OF-SCOPE:** Panel administrativo frontend, facturación tributaria PDF y devoluciones parciales.

## 4. Modelos de Datos y Contratos
- Entrada `POST /v1/charges`: `{"amount_cents": int, "currency": "CLP", "idempotency_key": str}`.
- Respuesta `201 Created`: `{"charge_id": UUID, "status": "AUTHORIZED" | "DECLINED", "created_at": datetime}`.

## 5. Casos Borde y Resiliencia
- Si la pasarela responde HTTP 503 o timeout, se marca estado `PENDING_RECONCILIATION` y se reintenta con backoff exponencial hasta 3 veces sin duplicar cobro.
- Concurrencia de requests idénticos resuelta con `UNIQUE (idempotency_key)` en PostgreSQL.

## 6. Criterios de Aceptación y Plan de Tests
- [x] `test_duplicate_idempotency_key_returns_cached_charge`: dos POST simultáneos generan un único cobro.
- [x] `test_gateway_timeout_schedules_reconciliation`: timeout de red activa estado pendiente sin crash.
"""


def test_generate_spec_creates_and_preserves_existing(tmp_project: Path) -> None:
    """Verifica creación de docs/SPEC.md, normalización de extensión y preservación sin overwrite."""
    spec_path = generate_spec(tmp_project)
    assert spec_path == tmp_project / "docs" / "SPEC.md"
    assert spec_path.is_file()
    assert spec_path.read_text(encoding="utf-8") == DOCS_SPEC_TEMPLATE

    # Modificar contenido y verificar que overwrite=False NO lo pisa
    custom_text = "# Spec personalizada que no debe perderse\n"
    spec_path.write_text(custom_text, encoding="utf-8")

    preserved_path = generate_spec(tmp_project, overwrite=False)
    assert preserved_path == spec_path
    assert spec_path.read_text(encoding="utf-8") == custom_text

    # Con overwrite=True sí restaura la plantilla
    overwritten_path = generate_spec(tmp_project, overwrite=True)
    assert overwritten_path == spec_path
    assert spec_path.read_text(encoding="utf-8") == DOCS_SPEC_TEMPLATE

    # Verifica que agrega .md si filename no lo trae
    alt_path = generate_spec(tmp_project, filename="AUTH_SPEC")
    assert alt_path == tmp_project / "docs" / "AUTH_SPEC.md"
    assert alt_path.is_file()


def test_lint_spec_rejects_fresh_unedited_template(tmp_project: Path) -> None:
    """Regresión crítica pmomo 1.0: una plantilla recién creada sin rellenar DEBE ser rechazada."""
    spec_path = generate_spec(tmp_project)
    result = lint_spec(spec_path)

    assert result["status"] == "REJECTED"
    assert result["total"] == 6
    assert result["passed"] < 6
    assert len(result["issues"]) >= 6
    assert result["has_goldfish_seal"] is False


def test_lint_spec_rejects_short_sections_and_placeholders(tmp_project: Path) -> None:
    """Rechaza secciones vacías (< 25 chars reales), comentarios HTML de relleno, TODO: y TBD."""
    spec_path = tmp_project / "docs" / "SPEC.md"
    spec_path.parent.mkdir(parents=True, exist_ok=True)
    spec_path.write_text(
        """# Spec Incompleta
## 1. Objetivo
Corto.
<!-- Comentario largo para intentar engañar el conteo de caracteres reales del linter -->

## 2. Invariantes
TODO: definir las líneas rojas de seguridad más adelante en el sprint.

## 3. Scope
IN-SCOPE: TBD cuando hablemos con operaciones sobre el flujo completo.

## 4. API y Contratos
Contrato válido con suficientes caracteres reales y tipos explícitos documentados aquí.

## 5. Resiliencia
Manejo detallado de timeouts de red, reintentos con jitter y rollback transaccional seguro.
""",
        encoding="utf-8",
    )

    result = lint_spec(spec_path)
    assert result["status"] == "REJECTED"
    assert result["passed"] == 2
    assert result["total"] == 6
    assert len(result["issues"]) >= 4


def test_lint_spec_approves_complete_spec(tmp_project: Path) -> None:
    """Aprueba 6/6 una especificación completa, incluso usando prosa en español con la palabra 'todo'."""
    spec_path = tmp_project / "docs" / "SPEC.md"
    spec_path.parent.mkdir(parents=True, exist_ok=True)
    spec_path.write_text(COMPLETE_SPEC_CONTENT, encoding="utf-8")

    result = lint_spec(spec_path)
    assert result["status"] == "APPROVED"
    assert result["passed"] == 6
    assert result["total"] == 6
    assert result["issues"] == []
    assert result["has_goldfish_seal"] is False


def test_lint_spec_accepts_reasonable_heading_variations(tmp_project: Path) -> None:
    """Acepta variaciones razonables en encabezados ## para los 6 pilares."""
    spec_path = tmp_project / "docs" / "SPEC.md"
    spec_path.parent.mkdir(parents=True, exist_ok=True)
    spec_path.write_text(
        """# Spec con Variaciones de Títulos

## Propósito y Problema a Resolver
Automatizar la sincronización nocturna de inventarios reduciendo discrepancias manuales a cero.

## Líneas Rojas de Seguridad
Jamás exponer credenciales de base de datos ni permitir borrados masivos sin respaldo previo verificado.

## Scope del Módulo
Incluye sincronizador incremental por lotes de 500 filas; excluye reportes contables históricos.

## Esquemas y API Pública
Función `sync_inventory(batch_size: int = 500) -> SyncResult` con validación estricta en Pydantic v2.

## Manejo de Fallos y Edge Cases
Ante desconexión del servidor remoto se aborta la transacción activa y se registra evento estructurado.

## Plan de Pruebas Verificables
Suite unitaria e integración validando lotes vacíos, reconexión limpia e idempotencia ante reintentos.
""",
        encoding="utf-8",
    )

    result = lint_spec(spec_path)
    assert result["status"] == "APPROVED"
    assert result["passed"] == 6
    assert result["issues"] == []


def test_lint_spec_missing_file(tmp_project: Path) -> None:
    """Retorna estructura exacta de rechazo cuando el archivo no existe."""
    missing = tmp_project / "docs" / "NO_EXISTE.md"
    result = lint_spec(missing)

    assert result == {
        "status": "REJECTED",
        "passed": 0,
        "total": 6,
        "issues": ["No existe el archivo SPEC"],
        "has_goldfish_seal": False,
    }


def test_stamp_goldfish_seal_idempotent(tmp_project: Path) -> None:
    """Estampa el sello UTC una sola vez y es idempotente en llamadas repetidas."""
    spec_path = tmp_project / "docs" / "SPEC.md"
    spec_path.parent.mkdir(parents=True, exist_ok=True)
    spec_path.write_text(COMPLETE_SPEC_CONTENT, encoding="utf-8")

    assert lint_spec(spec_path)["has_goldfish_seal"] is False

    stamp_goldfish_seal(spec_path, reviewer_note="Aprobado en ronda 1")
    first_stamped = spec_path.read_text(encoding="utf-8")
    assert "GOLDFISH SEAL: APPROVED" in first_stamped
    assert "Aprobado en ronda 1" in first_stamped
    assert first_stamped.count("GOLDFISH SEAL: APPROVED") == 1

    lint_after = lint_spec(spec_path)
    assert lint_after["status"] == "APPROVED"
    assert lint_after["has_goldfish_seal"] is True

    # Segunda llamada: idempotente, no duplica el sello
    stamp_goldfish_seal(spec_path, reviewer_note="Segunda llamada")
    second_stamped = spec_path.read_text(encoding="utf-8")
    assert second_stamped.count("GOLDFISH SEAL: APPROVED") == 1
    assert second_stamped == first_stamped


def test_build_goldfish_prompt_contains_zero_context_rules() -> None:
    """Construye prompt adversario cero-contexto con contrato de salida explícito."""
    prompt = build_goldfish_prompt(COMPLETE_SPEC_CONTENT)

    assert COMPLETE_SPEC_CONTENT in prompt
    assert "GOLDFISH SEAL: APPROVED" in prompt
    assert "ISSUE:" in prompt
    assert "seguridad" in prompt.lower()
    assert "casos borde" in prompt.lower()


def test_circuit_breaker_approves_after_fixer_repairs_spec(tmp_project: Path) -> None:
    """Si la ronda 1 falla y fixer_fn repara la spec, aprueba en ronda 2."""
    spec_path = generate_spec(tmp_project)
    fixer_calls: list[tuple[int, int]] = []

    def fixer(path: Path, issues: list[str], round_num: int) -> None:
        fixer_calls.append((round_num, len(issues)))
        path.write_text(COMPLETE_SPEC_CONTENT, encoding="utf-8")

    outcome = run_goldfish_circuit_breaker(spec_path, fixer_fn=fixer, max_rounds=3)

    assert outcome == {"status": "APPROVED", "rounds": 2, "issues": []}
    assert len(fixer_calls) == 1
    assert fixer_calls[0][0] == 1
    assert fixer_calls[0][1] >= 6


def test_circuit_breaker_escalates_after_max_rounds(tmp_project: Path) -> None:
    """Dispara ESCALATED tras agotar max_rounds cuando fixer_fn no logra resolver los problemas."""
    spec_path = generate_spec(tmp_project)
    rounds_seen: list[int] = []

    def ineffective_fixer(path: Path, issues: list[str], round_num: int) -> None:
        rounds_seen.append(round_num)
        # Deja la plantilla todavía incompleta
        path.write_text("# Sigue incompleta\n## 1. Objetivo\nTODO: pendiente\n", encoding="utf-8")

    outcome = run_goldfish_circuit_breaker(spec_path, fixer_fn=ineffective_fixer, max_rounds=3)

    assert outcome["status"] == "ESCALATED"
    assert outcome["rounds"] == 3
    assert len(outcome["issues"]) > 0
    # fixer_fn solo se invoca entre rondas (r < max_rounds): rondas 1 y 2
    assert rounds_seen == [1, 2]


def test_circuit_breaker_stops_early_without_fixer(tmp_project: Path) -> None:
    """Sin fixer_fn corta inmediatamente en ronda 1 devolviendo REJECTED sin ciclar en vano."""
    spec_path = generate_spec(tmp_project)
    review_calls = 0

    def spy_reviewer(path: Path, round_num: int) -> dict[str, Any]:
        nonlocal review_calls
        review_calls += 1
        return lint_spec(path)

    outcome = run_goldfish_circuit_breaker(
        spec_path,
        reviewer_fn=spy_reviewer,
        fixer_fn=None,
        max_rounds=3,
    )

    assert outcome["status"] == "REJECTED"
    assert outcome["rounds"] == 1
    assert len(outcome["issues"]) >= 6
    assert review_calls == 1


def test_circuit_breaker_rejects_invalid_max_rounds(tmp_project: Path) -> None:
    """Valida que max_rounds debe ser al menos 1."""
    spec_path = generate_spec(tmp_project)
    with pytest.raises(ValueError):
        run_goldfish_circuit_breaker(spec_path, max_rounds=0)


def test_extract_sections_ignores_h2_inside_fenced_code_blocks(tmp_project: Path) -> None:
    """Regresión #6: líneas `## ...` dentro de ``` o ~~~ no parten secciones en dos."""
    spec_path = tmp_project / "docs" / "SPEC.md"
    spec_path.parent.mkdir(parents=True, exist_ok=True)
    spec_path.write_text(
        """# Spec con Ejemplos Cercados

## 1. Objetivo y Problema
Evitar que ejemplos Markdown o comentarios bash dentro de bloques cercados rompan el parser EGM.

## 2. Invariantes y Líneas Rojas
Ningún bloque de código cercado debe interpretarse como encabezado estructural del documento.

## 3. Alcance (In-Scope / Out-of-Scope)
- **IN-SCOPE:** Bloques cercados con triple backtick y triple virgulilla.
- **OUT-OF-SCOPE:** Renderizado HTML completo externo.

## 4. Modelos de Datos y Contratos
Ejemplo:
```markdown
## Subtítulo interno que NO es sección real
## Casos de Uso Falsos
```
~~~bash
## Comentario bash con doble numeral dentro de bloque tilde
echo "ok"
~~~
Contrato real de salida JSON verificable con tipos estrictos y validación completa de campos.

## 5. Casos Borde y Resiliencia
Si un archivo trae múltiples bloques cercados seguidos, la sección conserva íntegro su cuerpo útil.

## 6. Criterios de Aceptación y Plan de Tests
- [x] `test_fenced_code_blocks`: verifica que el conteo y cuerpo de la sección 4 no se trunquen.
""",
        encoding="utf-8",
    )

    result = lint_spec(spec_path)
    assert result["status"] == "APPROVED"
    assert result["passed"] == 6
    assert result["issues"] == []


def test_pillar_word_boundaries_reject_substring_and_casos_de_uso(tmp_project: Path) -> None:
    """Regresión #6: 'api' no coincide con 'Rápido'/'Capítulo' y 'Casos de Uso' no aprueba pilar 5."""
    spec_path = tmp_project / "docs" / "SPEC.md"
    spec_path.parent.mkdir(parents=True, exist_ok=True)
    spec_path.write_text(
        """# Spec con Encabezados Engañosos

## 1. Objetivo y Problema
Validar precisión léxica por límites de palabra en la clasificación de los seis pilares EGM.

## 2. Invariantes y Líneas Rojas
Prohibido aprobar secciones por coincidencias accidentales de subcadenas dentro de otras palabras.

## 3. Alcance (In-Scope / Out-of-Scope)
- **IN-SCOPE:** Validación léxica con expresiones regulares y bordes de palabra.
- **OUT-OF-SCOPE:** Traducción automática de encabezados arbitrarios.

## Diagnóstico Rápido del Capítulo
Esta sección tiene 'api' como subcadena en 'Rápido' y 'Capítulo', pero NO define modelos ni API.

## Casos de Uso del Usuario Final
Esta sección describe flujos felices del usuario, pero NO cubre casos borde ni resiliencia ante fallos.

## 6. Criterios de Aceptación y Plan de Tests
- [x] Verificar rechazo explícito de los pilares 4 y 5 cuando solo hay encabezados engañosos.
""",
        encoding="utf-8",
    )

    result = lint_spec(spec_path)
    assert result["status"] == "REJECTED"
    assert result["passed"] == 4
    issues_text = "\n".join(result["issues"])
    assert "4. Modelos de Datos y Contratos" in issues_text
    assert "5. Casos Borde y Resiliencia" in issues_text


def test_goldfish_seal_ignores_inline_backticks_and_fenced_examples(tmp_project: Path) -> None:
    """Regresión #6: menciones en backticks o código cercado no cuentan como sello real ni bloquean stamp."""
    spec_path = tmp_project / "docs" / "SPEC.md"
    spec_path.parent.mkdir(parents=True, exist_ok=True)
    prose_with_backticks = (
        COMPLETE_SPEC_CONTENT
        + "\nNota: el revisor estampa `GOLDFISH SEAL: APPROVED` al certificar.\n"
        + "```markdown\n> **GOLDFISH SEAL: APPROVED**\n```\n"
    )
    spec_path.write_text(prose_with_backticks, encoding="utf-8")

    before_stamp = lint_spec(spec_path)
    assert before_stamp["status"] == "APPROVED"
    assert before_stamp["has_goldfish_seal"] is False

    # stamp_goldfish_seal NO debe omitir el estampado por culpa del texto entre backticks
    stamp_goldfish_seal(spec_path, reviewer_note="Sello real tras prosa con backticks")
    after_stamp = lint_spec(spec_path)
    assert after_stamp["status"] == "APPROVED"
    assert after_stamp["has_goldfish_seal"] is True
    stamped_text = spec_path.read_text(encoding="utf-8")
    assert "Sello real tras prosa con backticks" in stamped_text

    # Idempotencia tras tener sello real
    stamp_goldfish_seal(spec_path, reviewer_note="No duplicar")
    assert spec_path.read_text(encoding="utf-8") == stamped_text


def test_repository_docs_spec_md_stays_approved_6_of_6() -> None:
    """Verifica que docs/SPEC.md real del repositorio siga aprobando 6/6 con sello válido."""
    repo_spec = Path(__file__).resolve().parents[1] / "docs" / "SPEC.md"
    result = lint_spec(repo_spec)
    assert result["status"] == "APPROVED"
    assert result["passed"] == 6
    assert result["total"] == 6
    assert result["issues"] == []
    assert result["has_goldfish_seal"] is True
