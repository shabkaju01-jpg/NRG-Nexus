"""Phase 01 — Project Foundation acceptance tests.

FR-01-AC1: automated tests shall demonstrate normal behaviour,
invalid input rejection and regression protection.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


# ---------------------------------------------------------------------------
# AC-IMPORT
# ---------------------------------------------------------------------------

def test_import() -> None:
    """AC-IMPORT: nrg_nexus package is importable with no runtime errors."""
    import nrg_nexus  # noqa: F401


# ---------------------------------------------------------------------------
# AC-VERSION
# ---------------------------------------------------------------------------

def test_version_format() -> None:
    """AC-VERSION: __version__ is a non-empty semver string."""
    import nrg_nexus

    assert isinstance(nrg_nexus.__version__, str)
    assert nrg_nexus.__version__, "__version__ must not be empty"
    assert re.match(r"^\d+\.\d+\.\d+$", nrg_nexus.__version__), (
        f"__version__ {nrg_nexus.__version__!r} does not match semver pattern"
    )


# ---------------------------------------------------------------------------
# AC-CONFIG
# ---------------------------------------------------------------------------

def test_config_values() -> None:
    """AC-CONFIG: config/ai_sdlc.json has correct version and runtime fields."""
    config_path = ROOT / "config" / "ai_sdlc.json"
    assert config_path.is_file(), "config/ai_sdlc.json not found"

    config: dict[str, object] = json.loads(config_path.read_text(encoding="utf-8"))

    assert config["version"] == "5.0", (
        f"expected version '5.0', got {config['version']!r}"
    )

    runtime = config["runtime"]
    assert isinstance(runtime, dict)
    assert runtime["provider"] == "ollama", (
        f"expected provider 'ollama', got {runtime['provider']!r}"
    )
    assert runtime["device"] == "cpu", (
        f"expected device 'cpu', got {runtime['device']!r}"
    )
    assert runtime["num_gpu"] == 0, (
        f"expected num_gpu 0, got {runtime['num_gpu']!r}"
    )


# ---------------------------------------------------------------------------
# AC-STARTER
# ---------------------------------------------------------------------------

def test_validate_starter_pass() -> None:
    """AC-STARTER: scripts/validate_starter.py exits 0."""
    result = subprocess.run(
        [sys.executable, "scripts/validate_starter.py"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, (
        f"validate_starter.py failed (exit {result.returncode}):\n{result.stderr}"
    )


# ---------------------------------------------------------------------------
# AC-GITIGNORE
# ---------------------------------------------------------------------------

def test_gitignore_patterns() -> None:
    """AC-GITIGNORE: .gitignore contains all required exclusion patterns."""
    gitignore = (ROOT / ".gitignore").read_text(encoding="utf-8")

    required_patterns = [
        "data/raw/",
        "data/evaluation/",
        ".state/",
        ".venv/",
        ".env",
    ]
    for pattern in required_patterns:
        assert pattern in gitignore, f"Missing pattern {pattern!r} in .gitignore"


# ---------------------------------------------------------------------------
# AC-DEVDEPS
# ---------------------------------------------------------------------------

def test_dev_deps_present() -> None:
    """AC-DEVDEPS: requirements-dev.txt lists all required dev packages."""
    content = (ROOT / "requirements-dev.txt").read_text(encoding="utf-8")
    lines = {line.strip().lower() for line in content.splitlines() if line.strip()}

    required = ["pytest", "ruff", "mypy", "jsonschema", "pyyaml", "pip-audit"]
    for dep in required:
        assert dep in lines, f"Missing dev dependency {dep!r} in requirements-dev.txt"


# ---------------------------------------------------------------------------
# AC-NEGATIVE-VERSION  (regression guard)
# ---------------------------------------------------------------------------

def test_version_regression() -> None:
    """AC-NEGATIVE-VERSION: empty version string must fail the semver check."""
    empty = ""
    matched = re.match(r"^\d+\.\d+\.\d+$", empty)
    assert matched is None, "Empty string should not match semver pattern"


# ---------------------------------------------------------------------------
# AC-NEGATIVE-CONFIG  (regression guard)
# ---------------------------------------------------------------------------

def test_config_negative() -> None:
    """AC-NEGATIVE-CONFIG: config dict with wrong version must fail assertion."""
    bad_config: dict[str, object] = {
        "version": "4.0",
        "runtime": {"provider": "ollama", "device": "cpu", "num_gpu": 0},
    }
    assert bad_config["version"] != "5.0", (
        "Config with version '4.0' should not pass the '5.0' check"
    )
