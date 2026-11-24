"""Unit and integration tests for pmomo.qa (Security, Ley 21.719, REA & 3-Actor Preflight)."""

from __future__ import annotations

from pathlib import Path

import pytest

from pmomo.qa import (
    calculate_shannon_entropy,
    generate_chilean_rut,
    run_preflight,
    run_qa,
    scan_security,
    validate_chilean_rut,
)


def test_rut_generator_and_modulo11_validator() -> None:
    """Verify Chilean RUT Modulo 11 generation and validation (-5, -K, -0, and random)."""
    # Classic Modulo 11 reference: 12345678 -> DV 5
    rut_num = generate_chilean_rut(12345678)
    assert rut_num == "12345678-5"
    assert validate_chilean_rut(rut_num) is True
    assert validate_chilean_rut("12.345.678-5") is True

    # DV '0' case: 10000004 -> 4*2 + 1*3 = 11 -> 11 - (11 % 11) = 11 -> '0'
    rut_zero = generate_chilean_rut(10000004)
    assert rut_zero.endswith("-0")
    assert validate_chilean_rut(rut_zero) is True

    # DV 'K' case: 10000013 -> 3*2 + 1*3 + 1*3 = 12 -> 11 - (12 % 11) = 10 -> 'K'
    rut_k = generate_chilean_rut(10000013)
    assert rut_k.endswith("-K")
    assert validate_chilean_rut(rut_k) is True
    assert validate_chilean_rut(rut_k.lower()) is True

    # Random / small seed generation produces valid RUTs
    for seed in (None, 1, 42, 99):
        generated = generate_chilean_rut(seed)
        assert validate_chilean_rut(generated) is True

    # Invalid RUTs must fail validation
    assert validate_chilean_rut("12345678-9") is False
    assert validate_chilean_rut("12345678-K") is False
    assert validate_chilean_rut("not-a-rut") is False
    assert validate_chilean_rut("") is False

    with pytest.raises(ValueError):
        generate_chilean_rut(-5)


def test_shannon_entropy_bounds() -> None:
    """Verify Shannon entropy stays within [0.0, 8.0] rounded to 2 decimals."""
    assert calculate_shannon_entropy(b"") == 0.0
    assert calculate_shannon_entropy(b"A" * 512) == 0.0
    assert calculate_shannon_entropy(b"AB" * 256) == 1.0

    full_byte_spectrum = bytes(range(256)) * 4
    assert calculate_shannon_entropy(full_byte_spectrum) == 8.0

    sample = b"pmomo 2.0 forensic entropy check"
    ent = calculate_shannon_entropy(sample)
    assert 0.0 < ent < 8.0
    assert round(ent, 2) == ent


def test_scan_security_detects_exposed_secret_and_unignored_env(tmp_path: Path) -> None:
    """Detect hardcoded credentials, unignored .env, SAST vulns, and packed REA binaries."""
    # Construct fake tokens dynamically so this test file stays clean on repo-wide scans
    fake_gh_token = "ghp_" + ("x9A7b2C4" * 5)
    fake_aws_key = "AKIA" + "IOSFODNN7EXAMPLE"
    fake_api_assign = 'api_key = "' + ("secretValue9876543210") + '"'
    placeholder_assign = 'api_key = "${STIRLING_PDF_API_KEY}"'

    fake_db_url = "postgresql://admin:" + "RealDbPass987654" + "@db.internal:5432/prod"
    placeholder_db_url = "postgresql://admin:${DB_PASSWORD}@db.internal:5432/prod"

    src_dir = tmp_path / "app"
    src_dir.mkdir()
    (src_dir / "config.py").write_text(
        "\n".join(
            [
                f'GITHUB_TOKEN = "{fake_gh_token}"',
                f'AWS_ID = "{fake_aws_key}"',
                f'DATABASE_URL = "{fake_db_url}"',
                f'TEMPLATE_DB = "{placeholder_db_url}"',
                fake_api_assign,
                placeholder_assign,
                "import os, pickle, subprocess",
                "subprocess.run('ls', shell=" + "True)",
                "os." + "system('whoami')",
                "pickle." + "loads(b'data')",
            ]
        ),
        encoding="utf-8",
    )
    (src_dir / "widget.js").write_text(
        "// Safe comment mentioning ev" + "al(x)\n" + "ev" + "al(untrustedInput);\n",
        encoding="utf-8",
    )

    # Create non-empty .env without .gitignore protection
    (tmp_path / ".env").write_text("DB_PASS=supersecret\n", encoding="utf-8")
    (tmp_path / ".gitignore").write_text("__pycache__/\n*.pyc\n", encoding="utf-8")

    # Create high-entropy packed PE binary and low-entropy ELF binary for REA bridge
    pe_payload = b"MZ" + (bytes(range(256)) * 16)
    (src_dir / "agent_helper.exe").write_bytes(pe_payload)
    (src_dir / "libhelper.so").write_bytes(b"\x7fELF" + (b"\x00" * 256))

    result = scan_security(tmp_path, enable_rea=True, check_private_ips=False)

    assert len(result["secrets"]) == 4
    assert len(result["gitignore_issues"]) == 1
    assert result["gitignore_issues"][0]["severity"] == "CRITICAL"
    assert len(result["code_vulns"]) == 4
    assert len(result["binaries_rea"]) == 2
    formats = {b["format"]: b["is_packed"] for b in result["binaries_rea"]}
    assert formats["PE"] is True
    assert formats["ELF"] is False
    assert result["score"] == 0
    assert result["rating"] == "F"


def test_scan_security_self_audit_catches_hardcoded_lan_ip_and_user_path(tmp_path: Path) -> None:
    """Verify check_private_ips=True flags LAN IPs and OS user paths in source files."""
    lan_ip = "192." + "168.31.41"
    win_path = "C:\\" + "Users\\alice\\tools\\graphify.exe"
    linux_path = "/" + "home/ubuntu/secrets/token.txt"

    target_file = tmp_path / "connector.py"
    target_file.write_text(
        "\n".join(
            [
                f'SERVER_URL = "http://{lan_ip}:8088"',
                f'WIN_BIN = r"{win_path}"',
                f'LINUX_FILE = "{linux_path}"',
            ]
        ),
        encoding="utf-8",
    )

    # Disabled by default
    normal_scan = scan_security(tmp_path, check_private_ips=False)
    assert normal_scan["private_ip_hits"] == []

    # Enabled in self-audit mode
    audit_scan = scan_security(tmp_path, check_private_ips=True)
    hit_kinds = {hit["type"] for hit in audit_scan["private_ip_hits"]}
    assert "private_ip" in hit_kinds
    assert "user_path" in hit_kinds
    assert len(audit_scan["private_ip_hits"]) == 3
    assert audit_scan["score"] == 85
    assert audit_scan["rating"] == "B"


def test_scan_security_passes_clean_on_pmomo_qa_itself() -> None:
    """Self-audit src/pmomo/qa.py (and tests/test_qa.py) with self_audit=True -> 0 findings."""
    repo_root = Path(__file__).resolve().parents[1]
    qa_module_path = repo_root / "src" / "pmomo" / "qa.py"
    assert qa_module_path.is_file()

    sec_self = scan_security(qa_module_path, enable_rea=True, check_private_ips=True)
    assert sec_self["secrets"] == []
    assert sec_self["gitignore_issues"] == []
    assert sec_self["code_vulns"] == []
    assert sec_self["private_ip_hits"] == []
    assert sec_self["score"] == 100
    assert sec_self["rating"] == "A"

    qa_entry = run_qa(qa_module_path, mode="security", self_audit=True)
    assert qa_entry["ok"] is True
    assert qa_entry["secrets_count"] == 0
    assert qa_entry["vulns_count"] == 0
    assert qa_entry["private_ip_hits"] == []

    # Also ensure this test file itself triggers 0 findings
    test_self = scan_security(Path(__file__).resolve(), enable_rea=True, check_private_ips=True)
    assert test_self["secrets"] == []
    assert test_self["code_vulns"] == []
    assert test_self["private_ip_hits"] == []


def test_run_qa_modes_and_html_report(tmp_path: Path) -> None:
    """Verify run_preflight 3-actor pipeline, backlog opt-in, and run_qa modes + HTML report."""
    # Set up a valid clean project structure
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "SPEC.md").write_text(
        "# Project Specification\n\nComplete functional specification with I/O contracts.\n",
        encoding="utf-8",
    )
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_sample.py").write_text(
        "def test_ok() -> None:\n    assert True\n",
        encoding="utf-8",
    )
    (tmp_path / ".gitignore").write_text(".env\n__pycache__/\n", encoding="utf-8")
    (tmp_path / ".env").write_text("APP_ENV=local\n", encoding="utf-8")
    (tmp_path / "main.py").write_text("def greet() -> str:\n    return 'hola'\n", encoding="utf-8")

    # 1. Read-only preflight does NOT write SUBSANACION_BACKLOG.md by default
    pf_readonly = run_preflight(tmp_path, action="full", write_backlog=False)
    assert len(pf_readonly["auditor"]["synthetic_dataset"]) == 3
    for profile in pf_readonly["auditor"]["synthetic_dataset"]:
        assert validate_chilean_rut(profile["rut"]) is True
    assert pf_readonly["triage"]["counts"]["P0"] == 0
    assert not (tmp_path / "docs" / "SUBSANACION_BACKLOG.md").exists()

    # 2. Full QA with HTML report and explicit write_backlog=True
    full_res = run_qa(
        tmp_path,
        mode="full",
        self_audit=True,
        save_html=True,
        write_backlog=True,
    )
    assert full_res["ok"] is True
    assert full_res["score"] == 100
    assert full_res["rating"] == "A"
    assert full_res["p0_count"] == 0
    assert (tmp_path / "reports" / "momo_qa_report.html").is_file()
    assert (tmp_path / "docs" / "SUBSANACION_BACKLOG.md").is_file()

    html_content = (tmp_path / "reports" / "momo_qa_report.html").read_text(encoding="utf-8")
    assert "momo-qa" in html_content
    assert "100" in html_content

    # 3. Lite and preflight modes execute cleanly
    lite_res = run_qa(tmp_path, mode="lite", self_audit=False)
    assert lite_res["ok"] is True

    pf_mode_res = run_qa(tmp_path, mode="preflight", self_audit=False)
    assert pf_mode_res["ok"] is True
    assert pf_mode_res["preflight"] is not None

    # 4. Missing tests/ and exposed secret trigger P0 + P1 remediation actions
    broken_dir = tmp_path / "broken_proj"
    broken_dir.mkdir()
    (broken_dir / "leak.py").write_text(
        'STRIPE_KEY = "sk_live_' + ("9a8B7c6D5e4F3g2H1i0J") + '"\n',
        encoding="utf-8",
    )
    broken_res = run_qa(broken_dir, mode="full", self_audit=True)
    assert broken_res["ok"] is False
    assert broken_res["secrets_count"] >= 1
    assert broken_res["p0_count"] >= 1
    assert len(broken_res["preflight"]["remediator"]["actions"]) >= 2


def test_gitignore_with_only_env_example_is_p0_hard_gate(tmp_path: Path) -> None:
    """CRITICAL #2 regression: .env.example/.env.local in .gitignore must NOT protect .env."""
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "SPEC.md").write_text(
        "# Specification\n\nDetailed functional specification with valid contracts.\n",
        encoding="utf-8",
    )
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_app.py").write_text(
        "def test_smoke() -> None:\n    assert True\n",
        encoding="utf-8",
    )
    (tmp_path / ".env").write_text("APP_MODE=production\n", encoding="utf-8")
    (tmp_path / ".gitignore").write_text(".env.example\n.env.local\n", encoding="utf-8")

    pf = run_preflight(tmp_path, action="full", write_backlog=False)
    p0_ids = [item["id"] for item in pf["triage"]["by_severity"]["P0"]]
    assert "ENV-P0-001" in p0_ids
    assert pf["triage"]["counts"]["P0"] >= 1
    assert all(
        item["category"] != "unignored_env"
        for item in pf["triage"]["by_severity"]["P1"]
    )

    for mode in ("security", "preflight", "lite", "full"):
        qa_res = run_qa(tmp_path, mode=mode)  # type: ignore[arg-type]
        assert qa_res["ok"] is False, f"Expected ok=False for unprotected .env in mode={mode}"
        assert qa_res["p0_count"] >= 1

    # Once a real rule like `**/.env` is added, all modes pass
    (tmp_path / ".gitignore").write_text(".env.example\n**/.env\n", encoding="utf-8")
    assert run_qa(tmp_path, mode="full")["ok"] is True


def test_generic_windows_placeholder_prose_and_agents_dir_exclusions(tmp_path: Path) -> None:
    """CRITICAL #1 regression: C:\\Users\\..., .md prose, and .agents/ avoid false positives."""
    lan_ip = "192." + "168.10.25"
    real_win_path = "C:\\" + "Users\\bob\\project"

    # Generic placeholder path in Python code must NOT match _WIN_USER_PATH_RE
    (tmp_path / "cli_help.py").write_text(
        'EXAMPLE_WIN_PATH = r"C:\\Users\\..."\n',
        encoding="utf-8",
    )
    # Historical prose .md with LAN IP and OS user path must be ignored by check_private_ips
    (tmp_path / "HISTORY.md").write_text(
        f"Legacy note referencing {lan_ip} and {real_win_path}.\n",
        encoding="utf-8",
    )
    # Internal .agents/ directory must be pruned completely
    agents_dir = tmp_path / ".agents" / "briefs"
    agents_dir.mkdir(parents=True)
    (agents_dir / "worker.py").write_text(
        'API_KEY = "' + ("RealHardcodedKey987654321") + '"\n'
        f'HOST = "{lan_ip}"\n',
        encoding="utf-8",
    )

    clean_scan = scan_security(tmp_path, enable_rea=True, check_private_ips=True)
    assert clean_scan["secrets"] == []
    assert clean_scan["private_ip_hits"] == []
    assert clean_scan["score"] == 100

    # Config files (.toml and .env.example) MUST still be scanned for private IPs
    (tmp_path / "pmomo.toml").write_text(f'url = "http://{lan_ip}:8080"\n', encoding="utf-8")
    (tmp_path / ".env.example").write_text(f"TOOL_DIR={real_win_path}\n", encoding="utf-8")
    flagged_scan = scan_security(tmp_path, enable_rea=True, check_private_ips=True)
    assert len(flagged_scan["private_ip_hits"]) == 2


def test_balanced_placeholders_raw_strings_and_rea_real_size(tmp_path: Path) -> None:
    """IMPORTANT #7 regression: balanced placeholders, non-regex r-strings, and REA st_size."""
    unbalanced_secret = "RealSecretPass12345}"
    raw_stripe = "sk_live_" + ("AbCdEfGhIjKlMnOp1234")

    (tmp_path / "sample.py").write_text(
        "\n".join(
            [
                "api_" + f'key = "{unbalanced_secret}"',
                'secret_key = "${BALANCED_ENV_VAR}"',
                'auth_token = "test_placeholder_value_1234"',
                'stirling_pdf_key = "dummy_token_value_123456"',
                "LEAKED_TUPLE = (",
                f'    r"{raw_stripe}",',
                ")",
                "SAFE_TOKEN_RE = (",
                f'    r"{raw_stripe}",',
                ")",
            ]
        ),
        encoding="utf-8",
    )

    # Create a > 4 MiB binary to verify stat().st_size vs 4 MiB capped read
    big_size = (4 * 1024 * 1024) + 1024
    big_bin = tmp_path / "large_module.bin"
    with big_bin.open("wb") as fh:
        fh.write(b"MZ" + (b"\x00" * (big_size - 2)))

    sec = scan_security(tmp_path, enable_rea=True, check_private_ips=False)
    secret_types = [s["type"] for s in sec["secrets"]]
    assert secret_types.count("hardcoded_api_secret") == 1
    assert secret_types.count("stripe_secret_key") == 1
    assert len(sec["secrets"]) == 2

    assert len(sec["binaries_rea"]) == 1
    assert sec["binaries_rea"][0]["format"] == "PE"
    assert sec["binaries_rea"][0]["size_bytes"] == big_size


def test_dogfooding_full_repo_root_passes_100_percent() -> None:
    """CRITICAL #1 dogfooding gate: run_qa on full repo root with self_audit=True -> 100/A."""
    repo_root = Path(__file__).resolve().parents[1]
    res = run_qa(repo_root, mode="full", self_audit=True)
    assert res["ok"] is True, f"Dogfooding failed: {res['security']}"
    assert res["score"] == 100
    assert res["rating"] == "A"
    assert res["p0_count"] == 0
    assert res["secrets_count"] == 0
    assert res["vulns_count"] == 0
    assert res["private_ip_hits"] == []
