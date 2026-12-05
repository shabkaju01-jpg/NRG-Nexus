import json
import subprocess
import sys


def test_cli_commands_and_exit_codes(tmp_path, manifest_path, entry) -> None:
    def run(*arguments):
        return subprocess.run(
            [
                sys.executable,
                "-m",
                "nrg_nexus.ingestion.cli",
                "--root",
                str(tmp_path),
                *arguments,
            ],
            capture_output=True,
            text=True,
            check=False,
        )

    assert run("bad-command").returncode == 2
    assert run("show-report").returncode == 1
    discover = run("discover")
    assert discover.returncode == 0
    assert json.loads(discover.stdout)["eligible"] == ["REPORT"]
    assert run("discover", "--directory", "data/raw/synthetic").returncode == 0
    assert run("validate").returncode == 0
    assert run("dry-run").returncode == 0
    assert not (tmp_path / "data/databases").exists()
    assert run("ingest-one", "MISSING").returncode == 1
    assert run("ingest-one", "REPORT").returncode == 0
    assert json.loads(run("ingest-dataset").stdout)["unchanged_count"] == 1
    assert json.loads(run("list-documents").stdout)[0]["document_id"] == "REPORT"
    assert json.loads(run("show-report").stdout)["failed_count"] == 0
    (tmp_path / entry.path).write_bytes(b"Modified")
    assert run("validate").returncode == 1
    assert run("ingest-dataset").returncode == 1
