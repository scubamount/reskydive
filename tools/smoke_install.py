"""Exercise an installed wheel, not the source tree, without desktop access."""

import json
import os
import subprocess
import sys
import sysconfig
from importlib.metadata import distribution
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory

import scubadive


def main() -> None:
    checkout = Path(__file__).resolve().parents[1]
    package = Path(scubadive.__file__).resolve()
    dist = distribution("scubadive")
    assert not Path.cwd().resolve().is_relative_to(checkout), "run outside checkout"
    assert not package.is_relative_to(checkout), package
    installed = dist.locate_file("scubadive/__init__.py")
    assert package == Path(str(installed)).resolve(), package
    assert dist.version == scubadive.__version__ and not dist.requires, dist.metadata
    assert find_spec("scubadive.tests") is None, "tests shipped in wheel"

    script = Path(sysconfig.get_path("scripts")) / (
        "scubadive.exe" if os.name == "nt" else "scubadive"
    )
    commands = "circle 80,60,12 red\nclick 80,60\nclick 80,60"
    with TemporaryDirectory() as tmp:
        config = Path(tmp) / "config.toml"
        config.touch()
        env = dict(os.environ, PYTHONPATH="", SCUBADIVE_CONFIG=str(config))
        for launcher in ([script], [sys.executable, "-I", "-m", "scubadive"]):
            proc = subprocess.run(
                [*launcher, "exec", "--platform", "memory"],
                input=commands,
                text=True,
                capture_output=True,
                check=False,
                env=env,
                timeout=15,
            )
            assert proc.returncode == 0, proc
            rows = [line.split("\t", 2) for line in proc.stdout.splitlines()]
            expected = [["ok", c] for c in commands.splitlines()]
            assert [row[:2] for row in rows] == expected, rows
            drawing, first, second = (json.loads(row[2]) for row in rows)
            assert first["dismissed"] == [drawing["id"]], first
            assert second["button"] == "left" and second["count"] == 1, second
    print(f"scubadive {dist.version} at {package}: console and module memory execution passed")


if __name__ == "__main__":
    main()
