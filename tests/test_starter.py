import subprocess
import sys
from pathlib import Path


def test_starter() -> None:
    subprocess.run(
        [sys.executable, "scripts/validate_starter.py"],
        cwd=Path(__file__).resolve().parents[1],
        check=True,
    )
