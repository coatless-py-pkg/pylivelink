"""The README's examples run."""

import re
from pathlib import Path

import pytest

import pylivelink as ll

README = Path(__file__).parents[1] / "README.md"


def test_the_examples_run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.chdir(tmp_path)
    Path("data").mkdir()
    Path("week-1").mkdir()
    files = ("analysis.py", "main.py", "helpers.py", "data/cars.csv", "app.py", "app.R")
    for name in (*files, "week-1/lab_1.py", "week-1/lab_2.py"):
        Path(name).write_text("1", encoding="utf-8")
    blocks = re.findall(r"```python\n(.*?)```", README.read_text(encoding="utf-8"), re.DOTALL)
    assert len(blocks) >= 8
    url = ll.pyodide_repl_project({"main.py": "1"}, packages="cowsay").url
    for block in blocks:
        exec(block, {"ll": ll, "url": url})
    assert Path("from-link/main.py").read_text(encoding="utf-8") == "1"
