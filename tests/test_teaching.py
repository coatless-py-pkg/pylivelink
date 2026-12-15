"""Exercise pairs, a folder of scripts and a whole folder in one link."""

from pathlib import Path

import pytest
from test_links import packed, query

import pylivelink as ll


def folder(root: Path, files: dict[str, str]) -> Path:
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text, encoding="utf-8", newline="")
    return root


def test_an_exercise_is_two_links_and_only_the_solution_runs():
    pair = ll.pyodide_repl_exercise("mean = ...", "print(4)", name="mean-price")
    assert packed(pair.exercise.url) == (
        [{"name": "mean-price_exercise.py", "text": "mean = ..."}],
        "mz",
    )
    assert packed(pair.solution.url) == (
        [{"name": "mean-price_solution.py", "text": "print(4)"}],
        "mz",
    )
    assert query(pair.exercise.url) == {}
    assert query(pair.solution.url) == {"run": "true"}


def test_an_exercise_can_come_from_scripts(tmp_path: Path):
    folder(tmp_path, {"task.py": "x = ...\r\n", "answer.py": "x = 1\r\n"})
    pair = ll.pyodide_repl_exercise(tmp_path / "task.py", str(tmp_path / "answer.py"), name="x")
    assert packed(pair.exercise.url)[0] == [{"name": "x_exercise.py", "text": "x = ...\n"}]
    assert packed(pair.solution.url)[0] == [{"name": "x_solution.py", "text": "x = 1\n"}]


def test_an_exercise_passes_its_settings_to_both_links():
    pair = ll.pyodide_repl_exercise(
        "import cowsay",
        "import cowsay",
        name="moo",
        packages="cowsay",
        panels="editor-terminal",
        base_url="https://example.org/site/",
    )
    for link in (pair.exercise, pair.solution):
        assert link.url.startswith("https://example.org/site/?")
        assert query(link.url)["packages"] == "cowsay"
        assert query(link.url)["panels"] == "editor-terminal"


@pytest.mark.parametrize("name", ["", "week/1", "week\\1"])
def test_an_exercise_name_is_a_plain_name(name: str):
    with pytest.raises(ValueError, match="name"):
        ll.pyodide_repl_exercise("1", "1", name=name)


def test_an_exercise_shows_both_links_in_a_notebook():
    pair = ll.pyodide_repl_exercise("1", "2", name="one")
    shown = pair._repr_markdown_()
    assert f"[Open the exercise in pyodidarian]({pair.exercise.url})" in shown
    assert f"[Open the solution in pyodidarian]({pair.solution.url})" in shown


def test_a_folder_gives_one_link_per_script(tmp_path: Path):
    folder(
        tmp_path, {"b.py": "2", "a.py": "1", "data.csv": "x", ".secret.py": "s", "sub/c.py": "3"}
    )
    links = ll.pyodide_repl_directory(tmp_path)
    assert list(links) == ["a.py", "b.py"]
    assert packed(links["a.py"].url) == ([{"name": "a.py", "text": "1"}], "mz")
    assert links["b.py"].files == ("b.py",)


def test_a_folder_can_be_read_with_its_subfolders(tmp_path: Path):
    folder(tmp_path, {"a.py": "1", "sub/c.py": "3", "__pycache__/a.py": "x", ".hidden/d.py": "4"})
    links = ll.pyodide_repl_directory(tmp_path, recursive=True)
    assert list(links) == ["a.py", "sub/c.py"]
    assert links["sub/c.py"].files == ("c.py",)


def test_a_pattern_chooses_the_scripts(tmp_path: Path):
    folder(tmp_path, {"lab_1.py": "1", "notes.py": "2", ".lab_2.py": "3"})
    assert list(ll.pyodide_repl_directory(tmp_path, pattern="lab_*.py")) == ["lab_1.py"]
    assert list(ll.pyodide_repl_directory(tmp_path, pattern=".lab_*.py")) == [".lab_2.py"]


def test_folder_links_share_their_settings(tmp_path: Path):
    folder(tmp_path, {"a.py": "1", "b.py": "2"})
    links = ll.pyodide_repl_directory(
        tmp_path, autorun=True, packages=["cowsay"], panels=["editor"]
    )
    for link in links.values():
        assert query(link.url) == {"run": "true", "packages": "cowsay", "panels": "editor"}


def test_a_folder_with_no_script_is_an_error(tmp_path: Path):
    folder(tmp_path, {"data.csv": "x"})
    with pytest.raises(ValueError, match=r"\*\.py"):
        ll.pyodide_repl_directory(tmp_path)
    with pytest.raises(NotADirectoryError):
        ll.pyodide_repl_directory(tmp_path / "data.csv")


def test_folder_links_show_as_a_list_in_a_notebook(tmp_path: Path):
    folder(tmp_path, {"a.py": "1", "b.py": "2"})
    links = ll.pyodide_repl_directory(tmp_path)
    assert (
        links._repr_markdown_() == f"- [a.py]({links['a.py'].url})\n- [b.py]({links['b.py'].url})"
    )


def test_a_project_can_be_a_whole_folder(tmp_path: Path):
    week = folder(
        tmp_path / "week-1",
        {
            "main.py": "import helpers",
            "helpers.py": "x = 1",
            "data/cars.csv": "mpg",
            ".env": "TOKEN=1",
            ".git/config": "x",
            "__pycache__/helpers.pyc": "x",
        },
    )
    link = ll.pyodide_repl_project(week)
    assert link.files == ("data/cars.csv", "helpers.py", "main.py")
    assert ll.pyodide_repl_project(str(week)).files == link.files
    assert ll.pyodide_repl_project(week, base_dir=tmp_path).files[0] == "week-1/data/cars.csv"


def test_a_project_folder_needs_files(tmp_path: Path):
    folder(tmp_path, {".env": "TOKEN=1"})
    with pytest.raises(ValueError, match="no files"):
        ll.pyodide_repl_project(tmp_path)
    with pytest.raises(TypeError, match="folder"):
        ll.pyodide_repl_project(str(tmp_path / "missing"))
