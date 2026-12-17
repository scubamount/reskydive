import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WIKI = ROOT / "llm-wiki"


def test_wiki_is_generated_and_current():
    proc = subprocess.run(
        [sys.executable, str(ROOT / "tools" / "build_wiki.py"), "--check"],
        capture_output=True,
        text=True,
        cwd=ROOT,
    )
    assert proc.returncode == 0, proc.stderr


def test_site_is_generated_and_current():
    proc = subprocess.run(
        [sys.executable, str(ROOT / "tools" / "build_site.py"), "--check"],
        capture_output=True,
        text=True,
        cwd=ROOT,
    )
    assert proc.returncode == 0, proc.stderr


def test_site_has_no_home_paths():
    dist = ROOT / "site" / "dist"
    for path in dist.rglob("*"):
        if path.suffix in (".html", ".css", ".js"):
            text = path.read_text(encoding="utf-8")
            assert "/Users/" not in text and "/home/" not in text, path


def test_wiki_manifest_and_links():
    manifest = json.loads((WIKI / "manifest.json").read_text(encoding="utf-8"))
    pages = {p["path"] for p in manifest["pages"]}
    assert "index.md" in pages and "overview.md" in pages
    for p in manifest["pages"]:
        assert (WIKI / p["path"]).exists(), p["path"]
        assert p["bytes"] == len((WIKI / p["path"]).read_bytes())
    index = (WIKI / "index.md").read_text(encoding="utf-8")
    for p in manifest["pages"]:
        if p["path"] == "index.md":
            continue
        assert f"[`{p['path']}`]({p['path']})" in index


def test_symbol_rows_have_no_dangling_space_for_undocumented_classes():
    from tools.build_wiki import build_reference_symbols

    rows = [line for line in build_reference_symbols().splitlines() if line.startswith("- Line ")]
    assert rows and all(line == line.rstrip() for line in rows)
