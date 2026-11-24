"""Unified QA, Security, Ley 21.719 Synthetic Data, REA & 3-Actor Preflight Engine (/momo-qa)."""

from __future__ import annotations

from collections import Counter
from datetime import UTC, datetime
import html
import math
from pathlib import Path
import random
import re
from typing import Any, Literal

IGNORED_DIRS: frozenset[str] = frozenset(
    {
        ".git",
        ".agents",
        "__pycache__",
        "node_modules",
        ".venv",
        "venv",
        "dist",
        "build",
        ".pytest_cache",
        ".ruff_cache",
        "reports",
        ".worktrees",
    }
)

REA_BINARY_EXTENSIONS: frozenset[str] = frozenset({".exe", ".dll", ".so", ".bin"})

SKIP_TEXT_EXTENSIONS: frozenset[str] = REA_BINARY_EXTENSIONS | frozenset(
    {
        ".png",
        ".jpg",
        ".jpeg",
        ".gif",
        ".webp",
        ".ico",
        ".pdf",
        ".zip",
        ".tar",
        ".gz",
        ".7z",
        ".whl",
        ".pyc",
        ".pyd",
        ".pyo",
        ".woff",
        ".woff2",
        ".ttf",
        ".otf",
        ".sqlite",
        ".db",
    }
)

CODE_EXTENSIONS: frozenset[str] = frozenset(
    {".py", ".js", ".ts", ".jsx", ".tsx", ".mjs", ".cjs"}
)

PRIVATE_IP_SCAN_EXTENSIONS: frozenset[str] = frozenset(
    {
        ".py",
        ".toml",
        ".json",
        ".yaml",
        ".yml",
        ".sh",
        ".ps1",
        ".cmd",
        ".bat",
        ".js",
        ".ts",
    }
)

PROTECTED_ENV_GITIGNORE_RULES: frozenset[str] = frozenset(
    {".env", ".env*", "*.env", "**/.env", "**/.env*", "/.env"}
)

_REA_MAX_SAMPLE_BYTES: int = 4 * 1024 * 1024

PLACEHOLDER_MARKERS: tuple[str, ...] = (
    "your_api_key",
    "your_secret",
    "your_token",
    "changeme",
    "test_placeholder",
    "placeholder",
    "example",
    "replace_me",
    "dummy",
    "todo",
    "***",
    "xxx",
)

# Compiled patterns designed without literal secrets, private IPs, or OS user paths
_SECRET_RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "pem_private_key",
        re.compile(r"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVAT[E] KEY-----"),
    ),
    (
        "github_token",
        re.compile(r"\b(?:gh[po]_[A-Za-z0-9_]{20,}|github_pat_[A-Za-z0-9_]{20,})\b"),
    ),
    (
        "aws_access_key",
        re.compile(r"\bAK[I]A[0-9A-Z]{16}\b"),
    ),
    (
        "google_api_key",
        re.compile(r"\bAI[z]a[0-9A-Za-z\-_]{30,}\b"),
    ),
    (
        "stripe_secret_key",
        re.compile(r"\bsk_(?:live|test)_[0-9A-Za-z]{16,}\b"),
    ),
    (
        "openai_or_sk_token",
        re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9\-_]{20,}\b"),
    ),
)

_DB_CRED_RE: re.Pattern[str] = re.compile(
    r"\b(?:postgres(?:ql)?|mysql|mariadb|mongodb(?:\+srv)?|redis)://"
    r"([^/\s:@\"']+):([^/\s@\"']+)@[^\s\"']+"
)

_GENERIC_SECRET_ASSIGN_RE: re.Pattern[str] = re.compile(
    r"(?i)(?:[a-z0-9_]*?(?:api_key|secret_key|auth_token|stirling_pdf_key)|x-api-key)"
    r"\s*[:=]\s*[\"']([^\"'\r\n]{16,})[\"']"
)

_SAST_RULES: tuple[tuple[str, str, str, re.Pattern[str]], ...] = (
    (
        "subprocess_shell_true",
        "HIGH",
        "Command injection risk via subprocess with shell execution enabled",
        re.compile(r"\bshell\s*=\s*True\b"),
    ),
    (
        "os_system_call",
        "HIGH",
        "Unsafe OS command execution via os.system",
        re.compile(r"\bos\.system\s*\("),
    ),
    (
        "dynamic_code_eval",
        "HIGH",
        "Arbitrary code execution risk via eval/exec",
        re.compile(r"(?<![.\w])(?:eval|exec)\s*\("),
    ),
    (
        "unsafe_pickle_deserialization",
        "HIGH",
        "Insecure deserialization via pickle.load/loads",
        re.compile(r"\bpickle\.loads?\s*\("),
    ),
)

_PRIVATE_LAN_IP_RE: re.Pattern[str] = re.compile(
    r"\b(?:192\.168|10\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}\b"
)

_WIN_USER_PATH_RE: re.Pattern[str] = re.compile(
    r"[A-Za-z]:(?:\\|/)U[s]ers(?:\\|/)[A-Za-z0-9][A-Za-z0-9._-]*"
)

_POSIX_USER_PATH_RE: re.Pattern[str] = re.compile(
    r"(?<![A-Za-z0-9_])/(?:h)ome/[A-Za-z0-9][A-Za-z0-9._-]*(?:/[^\s\"']*)?"
)

_REGEX_CALL_RE: re.Pattern[str] = re.compile(
    r"\bre\.(?:compile|search|match|fullmatch|findall|finditer|sub)\s*\("
)

_REGEX_CONST_ASSIGN_RE: re.Pattern[str] = re.compile(
    r"^[A-Za-z_][A-Za-z0-9_]*(?:_RE|_PATTERNS)\b(?:\s*:[^=]+)?\s*="
)

_QUOTED_LITERAL_RE: re.Pattern[str] = re.compile(
    r'(?:[rRbBfFuU]{0,2})(?:"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\')'
)

_RUT_CLEAN_RE: re.Pattern[str] = re.compile(r"^(\d{1,9})-([\dkK])$")


def calculate_shannon_entropy(data: bytes) -> float:
    """Calculate byte-level Shannon entropy in the range [0.0, 8.0] rounded to 2 decimals."""
    if not data:
        return 0.0
    total = len(data)
    counts = Counter(data)
    entropy = -sum((count / total) * math.log2(count / total) for count in counts.values())
    return round(min(8.0, max(0.0, entropy)), 2)


def _compute_modulo11_dv(body: int) -> str:
    """Compute Chilean Modulo 11 check digit ('0'-'9' or 'K') for a positive integer."""
    total = 0
    multiplier = 2
    digits = str(body)
    for ch in reversed(digits):
        total += int(ch) * multiplier
        multiplier = 2 if multiplier == 7 else multiplier + 1
    rem = 11 - (total % 11)
    if rem == 11:
        return "0"
    if rem == 10:
        return "K"
    return str(rem)


def generate_chilean_rut(seed_num: int | None = None) -> str:
    """Generate a valid Chilean RUT with Modulo 11 check digit (Ley 21.719 synthetic data).

    If `seed_num >= 1_000_000`, uses `seed_num` directly as the RUT numeric body
    (e.g. `12345678 -> '12345678-5'`). If `0 <= seed_num < 1_000_000`, derives a
    deterministic 8-digit RUT body from a seeded RNG. If `None`, generates a random RUT.
    """
    if seed_num is None:
        body = random.randint(10_000_000, 79_999_999)
    elif seed_num < 0:
        raise ValueError("seed_num must be a non-negative integer or None")
    elif seed_num >= 1_000_000:
        body = seed_num
    else:
        rng = random.Random(seed_num)
        body = rng.randint(10_000_000, 79_999_999)
    dv = _compute_modulo11_dv(body)
    return f"{body}-{dv}"


def validate_chilean_rut(rut: str) -> bool:
    """Validate a Chilean RUT string (with or without dots) against Modulo 11."""
    if not rut or not isinstance(rut, str):
        return False
    normalized = rut.strip().replace(".", "").upper()
    match = _RUT_CLEAN_RE.match(normalized)
    if not match:
        return False
    body_str, dv_given = match.groups()
    body = int(body_str)
    if body <= 0:
        return False
    return _compute_modulo11_dv(body) == dv_given


def _is_placeholder_value(val: str) -> bool:
    """Return True if a candidate credential value is an env template or placeholder."""
    cleaned = val.strip()
    if not cleaned:
        return True
    if (
        (cleaned.startswith("${") and cleaned.endswith("}"))
        or (cleaned.startswith("{{") and cleaned.endswith("}}"))
        or (cleaned.startswith("<") and cleaned.endswith(">"))
    ):
        return True
    lower = cleaned.lower()
    return any(marker in lower for marker in PLACEHOLDER_MARKERS)


def _net_bracket_delta(line: str) -> int:
    """Compute net `( [ {` minus `) ] }` outside quoted string literals on a single line."""
    scrubbed = _QUOTED_LITERAL_RE.sub('""', line)
    opens = scrubbed.count("(") + scrubbed.count("[") + scrubbed.count("{")
    closes = scrubbed.count(")") + scrubbed.count("]") + scrubbed.count("}")
    return opens - closes


def _is_regex_definition_start(stripped: str) -> bool:
    """Return True if `stripped` explicitly compiles a regex or assigns `*_RE` / `*_PATTERNS`."""
    return bool(_REGEX_CALL_RE.search(stripped) or _REGEX_CONST_ASSIGN_RE.match(stripped))


def _is_comment_or_regex_definition(
    line: str,
    suffix: str,
    in_regex_block: bool = False,
) -> bool:
    """Return True if a source line is a comment or part of an explicit regex pattern definition."""
    stripped = line.strip()
    if not stripped:
        return True
    if suffix == ".py" and stripped.startswith("#"):
        return True
    if suffix in {".js", ".ts", ".jsx", ".tsx", ".mjs", ".cjs"} and stripped.startswith(
        ("//", "/*", "*")
    ):
        return True
    if _is_regex_definition_start(stripped):
        return True
    if in_regex_block and stripped.startswith(('r"', "r'", '(r"', "(r'")):
        return True
    return False


def _iter_project_files(target: Path) -> list[Path]:
    """Collect candidate files under `target`, pruning `IGNORED_DIRS`."""
    if target.is_file():
        return [target]
    if not target.exists():
        return []

    collected: list[Path] = []
    stack: list[Path] = [target]
    while stack:
        current = stack.pop()
        try:
            entries = sorted(current.iterdir(), key=lambda p: p.name)
        except OSError:
            continue
        dirs_to_visit: list[Path] = []
        for entry in entries:
            if entry.is_symlink():
                continue
            if entry.is_dir():
                if entry.name not in IGNORED_DIRS:
                    dirs_to_visit.append(entry)
            elif entry.is_file():
                collected.append(entry)
        for d in reversed(dirs_to_visit):
            stack.append(d)
    return collected


def _check_gitignore_env(project_dir: Path) -> list[dict[str, Any]]:
    """Verify `.env` is ignored by `.gitignore` when `.env` exists and is non-empty."""
    if not project_dir.is_dir():
        return []
    env_file = project_dir / ".env"
    if not env_file.is_file():
        return []
    try:
        env_content = env_file.read_text(encoding="utf-8", errors="ignore").strip()
    except OSError:
        return []
    if not env_content:
        return []

    gitignore_file = project_dir / ".gitignore"
    env_ignored = False
    if gitignore_file.is_file():
        try:
            lines = gitignore_file.read_text(encoding="utf-8", errors="ignore").splitlines()
            for raw in lines:
                rule = raw.strip()
                if not rule or rule.startswith("#"):
                    continue
                if rule in {"!.env", "!/.env"}:
                    env_ignored = False
                elif rule in PROTECTED_ENV_GITIGNORE_RULES:
                    env_ignored = True
        except OSError:
            env_ignored = False

    if not env_ignored:
        return [
            {
                "file": ".env",
                "severity": "CRITICAL",
                "issue": "Non-empty .env file exists without a matching rule in .gitignore",
            }
        ]
    return []


def _inspect_binary_rea(file_path: Path, rel_path: str) -> dict[str, Any] | None:
    """Inspect a native binary (.exe, .dll, .so, .bin) for format and packing entropy."""
    try:
        real_size = file_path.stat().st_size
        with file_path.open("rb") as fh:
            sample = fh.read(_REA_MAX_SAMPLE_BYTES)
    except OSError:
        return None
    entropy = calculate_shannon_entropy(sample)
    if sample.startswith(b"MZ"):
        fmt = "PE"
    elif sample.startswith(b"\x7fELF"):
        fmt = "ELF"
    else:
        fmt = "RAW"
    return {
        "file": rel_path,
        "format": fmt,
        "size_bytes": real_size,
        "entropy": entropy,
        "is_packed": entropy >= 7.2,
    }


def _compute_rating(score: int) -> str:
    """Map numeric security score [0..100] to letter grade A/B/C/F."""
    if score >= 90:
        return "A"
    if score >= 75:
        return "B"
    if score >= 50:
        return "C"
    return "F"


def scan_security(
    project_dir: Path | str,
    enable_rea: bool = True,
    check_private_ips: bool = False,
) -> dict[str, Any]:
    """Scan a directory or file for secrets, unignored .env, SAST vulns, IPs, and REA binaries."""
    target = Path(project_dir).resolve()
    base_dir = target if target.is_dir() else target.parent

    secrets: list[dict[str, Any]] = []
    code_vulns: list[dict[str, Any]] = []
    private_ip_hits: list[dict[str, Any]] = []
    binaries_rea: list[dict[str, Any]] = []
    gitignore_issues = _check_gitignore_env(target)

    files = _iter_project_files(target)
    scanned_files = 0

    for file_path in files:
        rel_path = file_path.relative_to(base_dir).as_posix()
        suffix = file_path.suffix.lower()

        if suffix in REA_BINARY_EXTENSIONS:
            if enable_rea:
                rea_info = _inspect_binary_rea(file_path, rel_path)
                if rea_info is not None:
                    binaries_rea.append(rea_info)
            continue

        if suffix in SKIP_TEXT_EXTENSIONS or file_path.name == ".env":
            continue

        try:
            raw_bytes = file_path.read_bytes()
        except OSError:
            continue

        if b"\x00" in raw_bytes[:4096]:
            continue

        text = raw_bytes.decode("utf-8", errors="ignore")
        scanned_files += 1
        is_code = suffix in CODE_EXTENSIONS
        fname_lower = file_path.name.lower()
        scan_private_ips_here = check_private_ips and (
            suffix in PRIVATE_IP_SCAN_EXTENSIONS
            or fname_lower == ".env.example"
            or fname_lower.endswith(".env.example")
        )
        regex_block_depth = 0

        for line_no, line in enumerate(text.splitlines(), start=1):
            stripped = line.strip()
            in_regex_block = regex_block_depth > 0
            skip_meta = _is_comment_or_regex_definition(line, suffix, in_regex_block=in_regex_block)
            if in_regex_block:
                regex_block_depth = max(0, regex_block_depth + _net_bracket_delta(stripped))
            elif suffix == ".py" and not stripped.startswith("#") and _is_regex_definition_start(stripped):
                regex_block_depth = max(0, _net_bracket_delta(stripped))

            if not skip_meta:
                for rule_name, pattern in _SECRET_RULES:
                    if pattern.search(line):
                        secrets.append(
                            {
                                "file": rel_path,
                                "line": line_no,
                                "type": rule_name,
                                "severity": "CRITICAL",
                            }
                        )

                for db_match in _DB_CRED_RE.finditer(line):
                    _user, db_pass = db_match.groups()
                    if not _is_placeholder_value(db_pass):
                        secrets.append(
                            {
                                "file": rel_path,
                                "line": line_no,
                                "type": "database_url_credentials",
                                "severity": "CRITICAL",
                            }
                        )

                for assign_match in _GENERIC_SECRET_ASSIGN_RE.finditer(line):
                    candidate_val = assign_match.group(1)
                    if not _is_placeholder_value(candidate_val):
                        secrets.append(
                            {
                                "file": rel_path,
                                "line": line_no,
                                "type": "hardcoded_api_secret",
                                "severity": "CRITICAL",
                            }
                        )

            if is_code and not skip_meta:
                for vuln_id, severity, desc, vuln_re in _SAST_RULES:
                    if vuln_re.search(line):
                        code_vulns.append(
                            {
                                "file": rel_path,
                                "line": line_no,
                                "rule": vuln_id,
                                "severity": severity,
                                "description": desc,
                            }
                        )

            if scan_private_ips_here and not skip_meta:
                for ip_match in _PRIVATE_LAN_IP_RE.finditer(line):
                    private_ip_hits.append(
                        {
                            "file": rel_path,
                            "line": line_no,
                            "type": "private_ip",
                            "match": ip_match.group(0),
                            "severity": "MEDIUM",
                        }
                    )
                for win_match in _WIN_USER_PATH_RE.finditer(line):
                    private_ip_hits.append(
                        {
                            "file": rel_path,
                            "line": line_no,
                            "type": "user_path",
                            "match": win_match.group(0),
                            "severity": "MEDIUM",
                        }
                    )
                for posix_match in _POSIX_USER_PATH_RE.finditer(line):
                    private_ip_hits.append(
                        {
                            "file": rel_path,
                            "line": line_no,
                            "type": "user_path",
                            "match": posix_match.group(0),
                            "severity": "MEDIUM",
                        }
                    )

    high_vulns = sum(1 for v in code_vulns if v["severity"] == "HIGH")
    medium_vulns = sum(1 for v in code_vulns if v["severity"] == "MEDIUM")

    raw_score = (
        100
        - 30 * (len(secrets) + len(gitignore_issues))
        - 15 * high_vulns
        - 5 * (medium_vulns + len(private_ip_hits))
    )
    score = max(0, min(100, raw_score))
    rating = _compute_rating(score)

    return {
        "score": score,
        "rating": rating,
        "secrets": secrets,
        "gitignore_issues": gitignore_issues,
        "code_vulns": code_vulns,
        "private_ip_hits": private_ip_hits,
        "binaries_rea": binaries_rea,
        "scanned_files": scanned_files,
    }


def _build_synthetic_pyme_dataset() -> list[dict[str, Any]]:
    """Build 3 Ley 21.719 compliant synthetic PYME profiles with valid Modulo-11 RUTs."""
    specs = (
        (76_123_456, "Comercial Andina SpA", "Comercio Minorista", "pyme1@sintetico.invalid"),
        (
            77_234_567,
            "Servicios Australes Ltda.",
            "Servicios Profesionales",
            "pyme2@sintetico.invalid",
        ),
        (
            78_345_678,
            "Logística Pacífico EIRL",
            "Transporte y Logística",
            "pyme3@sintetico.invalid",
        ),
    )
    return [
        {
            "rut": generate_chilean_rut(seed),
            "razon_social": name,
            "giro": giro,
            "email": email,
            "synthetic": True,
            "ley_21719_compliant": True,
        }
        for seed, name, giro, email in specs
    ]


def _render_backlog_markdown(
    by_severity: dict[str, list[dict[str, Any]]],
    remediation_actions: list[dict[str, str]],
) -> str:
    """Render `docs/SUBSANACION_BACKLOG.md` content for opt-in persistence."""
    ts = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    lines = [
        "# Backlog de Subsanación (`/momo-qa`)",
        "",
        f"- **Generado (UTC):** `{ts}`",
        "",
        "## Resumen por Severidad",
        "",
    ]
    for sev in ("P0", "P1", "P2", "P3"):
        items = by_severity[sev]
        lines.append(f"- **{sev}:** {len(items)} hallazgo(s)")
    lines.append("")

    for sev in ("P0", "P1", "P2", "P3"):
        items = by_severity[sev]
        if not items:
            continue
        lines.append(f"## Hallazgos {sev}")
        lines.append("")
        for item in items:
            lines.append(f"- **[{item['id']}] {item['title']}** — {item['detail']}")
        lines.append("")

    if remediation_actions:
        lines.append("## Plan de Remediación (Actor 3)")
        lines.append("")
        for act in remediation_actions:
            lines.append(
                f"- **[{act['severity']} / {act['finding_id']}]** {act['recommendation']}"
            )
        lines.append("")

    return "\n".join(lines)


def run_preflight(
    project_dir: Path | str,
    action: Literal["lite", "audit", "triage", "full"] = "full",
    write_backlog: bool = False,
    save_files: bool = False,
    _precomputed_security: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Execute the 3-Actor Preflight certification pipeline (Auditor -> Triage -> Remediator)."""
    target = Path(project_dir).resolve()
    root = target if target.is_dir() else target.parent

    # Actor 1: Auditor
    findings: list[dict[str, Any]] = []
    sec = (
        _precomputed_security
        if _precomputed_security is not None
        else scan_security(root, enable_rea=(action != "lite"), check_private_ips=False)
    )

    for idx, secret in enumerate(sec["secrets"], start=1):
        findings.append(
            {
                "id": f"SEC-P0-{idx:03d}",
                "severity": "P0",
                "category": "secret_exposure",
                "title": f"Secret exposed ({secret['type']})",
                "detail": f"{secret['file']}:{secret['line']}",
            }
        )

    for idx, git_issue in enumerate(sec["gitignore_issues"], start=1):
        findings.append(
            {
                "id": f"ENV-P0-{idx:03d}",
                "severity": "P0",
                "category": "unignored_env",
                "title": "Unprotected .env file",
                "detail": git_issue["issue"],
            }
        )

    tests_dir = root / "tests"
    if not tests_dir.is_dir():
        findings.append(
            {
                "id": "TST-P1-001",
                "severity": "P1",
                "category": "missing_tests",
                "title": "Missing tests/ directory",
                "detail": "No tests/ folder found at project root.",
            }
        )

    for idx, vuln in enumerate(sec["code_vulns"], start=1):
        sev = "P1" if vuln["severity"] == "HIGH" else "P3"
        findings.append(
            {
                "id": f"SAST-{sev}-{idx:03d}",
                "severity": sev,
                "category": "code_vulnerability",
                "title": f"SAST {vuln['rule']}",
                "detail": f"{vuln['file']}:{vuln['line']} — {vuln['description']}",
            }
        )

    spec_file = root / "docs" / "SPEC.md"
    readme_file = root / "README.md"
    has_valid_spec = (
        spec_file.is_file()
        and len(spec_file.read_text(encoding="utf-8", errors="ignore").strip()) >= 20
    )
    has_valid_readme = (
        readme_file.is_file()
        and len(readme_file.read_text(encoding="utf-8", errors="ignore").strip()) >= 20
    )

    if not has_valid_spec:
        findings.append(
            {
                "id": "DOC-P2-001",
                "severity": "P2",
                "category": "missing_spec",
                "title": "Missing or empty docs/SPEC.md",
                "detail": (
                    "README.md exists, but docs/SPEC.md is missing or incomplete."
                    if has_valid_readme
                    else "Neither docs/SPEC.md nor a valid README.md was found."
                ),
            }
        )

    if not (root / ".gitignore").is_file() and not sec["gitignore_issues"]:
        findings.append(
            {
                "id": "CFG-P3-001",
                "severity": "P3",
                "category": "missing_gitignore",
                "title": "Missing .gitignore",
                "detail": "Add a .gitignore file to prevent accidental artifact commits.",
            }
        )

    for idx, bin_item in enumerate(sec["binaries_rea"], start=1):
        if bin_item["is_packed"]:
            findings.append(
                {
                    "id": f"REA-P3-{idx:03d}",
                    "severity": "P3",
                    "category": "packed_binary",
                    "title": f"High-entropy binary ({bin_item['format']})",
                    "detail": f"{bin_item['file']} (entropy={bin_item['entropy']})",
                }
            )

    synthetic_dataset = _build_synthetic_pyme_dataset()
    auditor_report: dict[str, Any] = {
        "has_spec": has_valid_spec,
        "has_readme": has_valid_readme,
        "has_tests_dir": tests_dir.is_dir(),
        "has_gitignore": (root / ".gitignore").is_file(),
        "findings": findings,
        "synthetic_dataset": synthetic_dataset,
    }

    # Actor 2: Triage
    by_severity: dict[str, list[dict[str, Any]]] = {"P0": [], "P1": [], "P2": [], "P3": []}
    for f in findings:
        by_severity[f["severity"]].append(f)

    counts = {
        "P0": len(by_severity["P0"]),
        "P1": len(by_severity["P1"]),
        "P2": len(by_severity["P2"]),
        "P3": len(by_severity["P3"]),
        "total": len(findings),
    }

    # Actor 3: Remediator plan (actionable recommendations for P0 and P1)
    remediation_actions: list[dict[str, str]] = []
    if action in {"full", "triage"}:
        for urgent in [*by_severity["P0"], *by_severity["P1"]]:
            cat = urgent["category"]
            if cat == "secret_exposure":
                rec = (
                    f"Revoke and rotate the credential at {urgent['detail']}, move it to "
                    "environment variables / pmomo.toml `${VAR}`, and purge git history."
                )
            elif cat == "unignored_env":
                rec = "Add `.env` and `.env.*` to `.gitignore` and untrack any staged `.env`."
            elif cat == "missing_tests":
                rec = "Create `tests/` with pytest unit tests before merging (`Red -> Green`)."
            else:
                rec = (
                    f"Refactor unsafe call at {urgent['detail']} to parameterized APIs "
                    "(avoid shell execution, eval/exec, or untrusted pickle)."
                )
            remediation_actions.append(
                {
                    "finding_id": urgent["id"],
                    "severity": urgent["severity"],
                    "title": urgent["title"],
                    "recommendation": rec,
                }
            )

    backlog_path_str: str | None = None
    if write_backlog or save_files:
        backlog_path = root / "docs" / "SUBSANACION_BACKLOG.md"
        backlog_path.parent.mkdir(parents=True, exist_ok=True)
        backlog_path.write_text(
            _render_backlog_markdown(by_severity, remediation_actions),
            encoding="utf-8",
        )
        backlog_path_str = str(backlog_path)

    return {
        "action": action,
        "auditor": auditor_report,
        "triage": {
            "by_severity": by_severity,
            "counts": counts,
            "backlog_file": backlog_path_str,
        },
        "remediator": {
            "actions": remediation_actions if action == "full" else [],
        },
        "security_snapshot": sec,
    }


def _render_html_report(
    project_name: str,
    mode: str,
    score: int,
    rating: str,
    ok: bool,
    sec_result: dict[str, Any],
    pf_result: dict[str, Any] | None,
) -> str:
    """Render a clean, self-contained HTML certification report for `/momo-qa`."""
    ts = datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S UTC")
    status_text = "PASSED" if ok else "BLOCKED"
    status_color = "#15803d" if ok else "#b91c1c"
    escaped_name = html.escape(project_name)

    secret_rows = "".join(
        f"<li><code>{html.escape(s['file'])}:{s['line']}</code> — "
        f"{html.escape(s['type'])}</li>"
        for s in sec_result.get("secrets", [])
    ) or "<li>0 exposed secrets detected.</li>"

    vuln_rows = "".join(
        f"<li><code>{html.escape(v['file'])}:{v['line']}</code> [{html.escape(v['severity'])}] — "
        f"{html.escape(v['rule'])}</li>"
        for v in sec_result.get("code_vulns", [])
    ) or "<li>0 SAST vulnerabilities detected.</li>"

    pf_summary = ""
    if pf_result is not None:
        c = pf_result["triage"]["counts"]
        pf_summary = (
            f"<section><h2>Preflight 3-Actor Summary</h2>"
            f"<p>P0: <strong>{c['P0']}</strong> | P1: <strong>{c['P1']}</strong> | "
            f"P2: <strong>{c['P2']}</strong> | P3: <strong>{c['P3']}</strong></p></section>"
        )

    return (
        "<!DOCTYPE html>\n"
        '<html lang="es">\n'
        "<head>\n"
        '  <meta charset="utf-8">\n'
        f"  <title>momo-qa Certification Report — {escaped_name}</title>\n"
        "  <style>\n"
        "    body { font-family: system-ui, sans-serif; max-width: 880px; "
        "margin: 2rem auto; color: #1e293b; }\n"
        "    header { border-bottom: 2px solid #e2e8f0; padding-bottom: 1rem; "
        "margin-bottom: 1.5rem; }\n"
        "    .badge { display: inline-block; padding: 0.25rem 0.75rem; border-radius: 999px; "
        f"color: #fff; background: {status_color}; font-weight: 700; }}\n"
        "    section { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; "
        "padding: 1rem 1.25rem; margin-bottom: 1rem; }\n"
        "    code { background: #e2e8f0; padding: 0.1rem 0.3rem; border-radius: 4px; }\n"
        "  </style>\n"
        "</head>\n"
        "<body>\n"
        "  <header>\n"
        "    <h1>momo-qa Unified Certification Report</h1>\n"
        f"    <p>Project: <strong>{escaped_name}</strong> | "
        f"Mode: <code>{html.escape(mode)}</code> | Generated: {ts}</p>\n"
        f'    <p><span class="badge">{status_text}</span> &nbsp; '
        f"Score: <strong>{score}/100</strong> "
        f"(Rating: <strong>{html.escape(rating)}</strong>)</p>\n"
        "  </header>\n"
        "  <section>\n"
        "    <h2>Secrets &amp; Credential Hygiene</h2>\n"
        f"    <ul>{secret_rows}</ul>\n"
        "  </section>\n"
        "  <section>\n"
        "    <h2>OWASP / SAST Code Findings</h2>\n"
        f"    <ul>{vuln_rows}</ul>\n"
        "  </section>\n"
        f"  {pf_summary}\n"
        "</body>\n"
        "</html>\n"
    )


def run_qa(
    project_dir: Path | str,
    mode: Literal["lite", "security", "preflight", "full"] = "full",
    self_audit: bool = False,
    save_html: bool = False,
    write_backlog: bool = False,
) -> dict[str, Any]:
    """Master `/momo-qa` entrypoint unifying `scan_security` and `run_preflight`."""
    target = Path(project_dir).resolve()
    report_root = target if target.is_dir() else target.parent

    if mode == "security":
        sec_result = scan_security(target, enable_rea=True, check_private_ips=self_audit)
        pf_result = None
        p0_count = len(sec_result["secrets"]) + len(sec_result["gitignore_issues"])
    elif mode == "preflight":
        sec_result = scan_security(target, enable_rea=True, check_private_ips=self_audit)
        pf_result = run_preflight(
            target,
            action="full",
            write_backlog=write_backlog,
            _precomputed_security=sec_result,
        )
        p0_count = pf_result["triage"]["counts"]["P0"]
    elif mode == "lite":
        sec_result = scan_security(target, enable_rea=False, check_private_ips=self_audit)
        pf_result = run_preflight(
            target,
            action="lite",
            write_backlog=write_backlog,
            _precomputed_security=sec_result,
        )
        p0_count = pf_result["triage"]["counts"]["P0"]
    elif mode == "full":
        sec_result = scan_security(target, enable_rea=True, check_private_ips=self_audit)
        pf_result = run_preflight(
            target,
            action="full",
            write_backlog=write_backlog,
            _precomputed_security=sec_result,
        )
        p0_count = pf_result["triage"]["counts"]["P0"]
    else:
        raise ValueError(f"Unsupported QA mode: {mode!r}")

    secrets_count = len(sec_result["secrets"])
    gitignore_issues_count = len(sec_result["gitignore_issues"])
    vulns_count = len(sec_result["code_vulns"])
    private_ip_hits = sec_result["private_ip_hits"]
    score = sec_result["score"]
    rating = sec_result["rating"]

    ok = (
        secrets_count == 0
        and gitignore_issues_count == 0
        and p0_count == 0
        and (not self_audit or (len(private_ip_hits) == 0 and vulns_count == 0))
    )

    if save_html:
        html_path = report_root / "reports" / "momo_qa_report.html"
        html_path.parent.mkdir(parents=True, exist_ok=True)
        html_path.write_text(
            _render_html_report(
                project_name=report_root.name,
                mode=mode,
                score=score,
                rating=rating,
                ok=ok,
                sec_result=sec_result,
                pf_result=pf_result,
            ),
            encoding="utf-8",
        )

    return {
        "ok": ok,
        "score": score,
        "rating": rating,
        "p0_count": p0_count,
        "secrets_count": secrets_count,
        "vulns_count": vulns_count,
        "private_ip_hits": private_ip_hits,
        "security": sec_result,
        "preflight": pf_result,
    }
