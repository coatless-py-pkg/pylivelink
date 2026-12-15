"""The pylivelink command."""

import io
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest
from test_links import packed, query

import pylivelink as ll
from pylivelink._cli import main

ROOT = Path(__file__).parents[1]


def run(args: list[str], capsys: pytest.CaptureFixture[str]) -> tuple[int, str, str]:
    code = main(args)
    out, err = capsys.readouterr()
    return code, out, err


def test_link_prints_the_same_link_as_the_function(tmp_path: Path, capsys):
    script = tmp_path / "analysis.py"
    script.write_text("import cowsay", encoding="utf-8")
    code, out, _ = run(
        ["link", str(script), "--run", "--package", "cowsay", "--panels", "editor-terminal"], capsys
    )
    expected = ll.pyodide_repl_link(
        script, autorun=True, packages="cowsay", panels="editor-terminal"
    )
    assert (code, out) == (0, expected.url + "\n")


def test_link_reads_code_piped_in(capsys, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(sys, "stdin", io.StringIO("print(1)\n"))
    code, out, _ = run(["link", "-", "--filename", "one.py"], capsys)
    assert code == 0
    assert packed(out.strip())[0] == [{"name": "one.py", "text": "print(1)\n"}]


def test_project_takes_a_folder_or_files(tmp_path: Path, capsys):
    (tmp_path / "main.py").write_text("import helpers", encoding="utf-8")
    (tmp_path / "helpers.py").write_text("x = 1", encoding="utf-8")
    _, out, _ = run(["project", str(tmp_path)], capsys)
    assert out == ll.pyodide_repl_project(tmp_path).url + "\n"
    _, out, _ = run(
        ["project", str(tmp_path / "main.py"), str(tmp_path / "helpers.py"), "--run"], capsys
    )
    assert packed(out.strip())[0][0]["name"] == "main.py"
    assert query(out.strip()) == {"run": "true"}


def test_folder_prints_a_line_per_script(tmp_path: Path, capsys):
    for name in ("lab_1.py", "lab_2.py", "notes.py"):
        (tmp_path / name).write_text("1", encoding="utf-8")
    code, out, _ = run(["folder", str(tmp_path), "--pattern", "lab_*.py"], capsys)
    links = ll.pyodide_repl_directory(tmp_path, pattern="lab_*.py")
    assert code == 0
    assert out == "".join(f"{name}\t{link.url}\n" for name, link in links.items())


def test_exercise_prints_both_links(tmp_path: Path, capsys):
    (tmp_path / "task.py").write_text("x = ...", encoding="utf-8")
    (tmp_path / "answer.py").write_text("x = 1", encoding="utf-8")
    _, out, _ = run(
        ["exercise", str(tmp_path / "task.py"), str(tmp_path / "answer.py"), "--name", "x"], capsys
    )
    pair = ll.pyodide_repl_exercise(tmp_path / "task.py", tmp_path / "answer.py", name="x")
    assert out == f"exercise\t{pair.exercise.url}\nsolution\t{pair.solution.url}\n"


def test_read_lists_what_a_link_holds_and_writes_it(tmp_path: Path, capsys):
    url = ll.pyodide_repl_project(
        {"main.py": "a\nb\n", "x.png": b"\x89PNG\x00"}, autorun=True, packages="cowsay"
    ).url
    _, out, _ = run(["read", url], capsys)
    assert out == "main.py, 2 lines, runs when the link opens\nx.png, 5 bytes\nPackages: cowsay\n"
    _, out, _ = run(["read", url, "--write", str(tmp_path / "back")], capsys)
    assert (tmp_path / "back/main.py").read_text(encoding="utf-8") == "a\nb\n"
    assert "main.py" in out


def test_read_counts_one_line_and_one_byte(capsys):
    link = ll.pyodide_repl_project({"one.py": "x = 1", "b.bin": b"\0"})
    assert run(["read", link.url], capsys)[1] == "one.py, 1 line\nb.bin, 1 byte\n"


def test_open_opens_the_link(tmp_path: Path, capsys, monkeypatch: pytest.MonkeyPatch):
    opened = []
    monkeypatch.setattr("webbrowser.open", opened.append)
    script = tmp_path / "a.py"
    script.write_text("1", encoding="utf-8")
    _, out, _ = run(["link", str(script), "--open"], capsys)
    assert opened == [out.strip()]


def test_a_mistake_is_one_line_and_exit_code_1(tmp_path: Path, capsys):
    code, out, err = run(["folder", str(tmp_path)], capsys)
    assert (code, out) == (1, "")
    assert err == f"pylivelink: no file in {tmp_path} matches *.py\n"


def test_it_is_installed_as_a_command_and_a_module():
    scripts = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"][
        "scripts"
    ]
    assert scripts == {"pylivelink": "pylivelink._cli:main", "pyll": "pylivelink._cli:main"}
    done = subprocess.run(
        [sys.executable, "-m", "pylivelink", "--version"], capture_output=True, text=True
    )
    assert (done.returncode, done.stdout.strip()) == (0, "pylivelink 0.1.0")
