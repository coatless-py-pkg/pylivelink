"""What a link holds, read with zlib, msgpack and lzstring alone, the way each page reads it."""

import base64
import json
import zlib
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

import lzstring
import msgpack
import pytest

import pylivelink as ll

PNG = b"\x89PNG\x00\x01"


def packed(url):
    """The files and flags in a webR or Pyodide link."""
    code, _, flags = urlsplit(url).fragment.removeprefix("code=").partition("&")
    return msgpack.unpackb(zlib.decompress(base64.b64decode(unquote(code)))), flags


def query(url):
    return {key: value[0] for key, value in parse_qs(urlsplit(url).query).items()}


def test_a_script_becomes_a_link_to_the_empty_pyodidarian_page():
    link = ll.pyodide_repl_link("print('héllo')")
    assert str(link) == link.url
    assert link.url.startswith("https://coatless-wasm.github.io/pyodidarian/repl/#code=")
    assert packed(link.url) == ([{"name": "script.py", "text": "print('héllo')"}], "mz")
    assert link.files == ("script.py",)


def test_the_fragment_has_no_characters_a_url_would_change():
    url = ll.pyodide_repl_link("".join(chr(i) for i in range(32, 600))).url
    assert not set("+/ ") & set(urlsplit(url).fragment)


def test_settings_travel_in_the_query():
    link = ll.pyodide_repl_link(
        "import tabulate",
        autorun=True,
        packages=["tabulate", "cowsay", "tabulate"],
        panels=["plot", "editor"],
    )
    assert query(link.url) == {
        "run": "true",
        "packages": "tabulate,cowsay",
        "panels": "editor-plot",
    }


def test_every_panel_is_the_same_as_no_panel_setting():
    panels = ["editor", "terminal", "files", "plot", "environment"]
    assert query(ll.pyodide_repl_link("1", panels=panels).url) == {}


@pytest.mark.parametrize(
    ("settings", "message"),
    [
        ({"panels": ["console"]}, "console"),
        ({"panels": []}, "panels"),
        ({"packages": ["../evil"]}, "evil"),
        ({"packages": ["numpy==2"]}, "numpy==2"),
        ({"filename": ""}, "name"),
    ],
)
def test_bad_settings_are_named(settings, message):
    with pytest.raises(ValueError, match=message):
        ll.pyodide_repl_link("1", **settings)


def test_one_name_is_not_read_as_letters():
    assert query(ll.pyodide_repl_link("1", packages="tabulate").url) == {"packages": "tabulate"}
    assert query(ll.pyodide_repl_link("1", panels="editor-plot").url) == {"panels": "editor-plot"}


def test_code_can_come_from_a_file(tmp_path: Path):
    script = tmp_path / "analysis.py"
    script.write_text("x = 1\nprint(x)\n", encoding="utf-8")
    for given in (script, str(script)):
        link = ll.pyodide_repl_link(given)
        assert packed(link.url)[0] == [{"name": "analysis.py", "text": "x = 1\nprint(x)\n"}]
    assert ll.pyodide_repl_link(script, filename="main.py").files == ("main.py",)


def test_a_script_saved_on_windows_gets_plain_line_endings(tmp_path: Path):
    (tmp_path / "main.R").write_bytes(b"x <- 1\r\nx\r\n")
    (tmp_path / "a.csv").write_bytes(b"x\r\n1\r\n")
    script = {"name": "main.R", "path": "/home/web_user/main.R", "text": "x <- 1\nx\n"}
    data = {"name": "a.csv", "path": "/home/web_user/a.csv", "text": "x\r\n1\r\n"}
    assert packed(ll.webr_repl_link(tmp_path / "main.R").url)[0] == [script]
    project = ll.webr_repl_project([tmp_path / "main.R", tmp_path / "a.csv"])
    assert packed(project.url)[0] == [script, data]


def test_a_mistyped_file_name_is_not_shared_as_code():
    with pytest.raises(FileNotFoundError, match="analysys.py"):
        ll.pyodide_repl_link("analysys.py")
    assert ll.pyodide_repl_link("import os.path").files == ("script.py",)


def test_autorun_needs_a_script():
    with pytest.warns(UserWarning, match="x.csv"):
        link = ll.pyodide_repl_link("a,b", filename="x.csv", autorun=True)
    assert query(link.url) == {}


def test_a_project_keeps_its_folders_and_bytes(tmp_path: Path):
    (tmp_path / "data").mkdir()
    (tmp_path / "main.py").write_text("import helpers", encoding="utf-8")
    (tmp_path / "data/dot.png").write_bytes(PNG)
    link = ll.pyodide_repl_project([tmp_path / "main.py", tmp_path / "data/dot.png"])
    assert packed(link.url)[0] == [
        {"name": "main.py", "text": "import helpers"},
        {"name": "data/dot.png", "data": PNG},
    ]


def test_a_project_can_start_at_a_folder_the_caller_names(tmp_path: Path):
    (tmp_path / "data").mkdir()
    (tmp_path / "data/a.csv").write_text("1", encoding="utf-8")
    paths = [tmp_path / "data/a.csv"]
    assert ll.pyodide_repl_project(paths).files == ("a.csv",)
    assert ll.pyodide_repl_project(paths, base_dir=tmp_path).files == ("data/a.csv",)
    with pytest.raises(ValueError, match="a.csv"):
        ll.pyodide_repl_project(paths, base_dir=tmp_path / "elsewhere")


def test_a_project_can_be_a_mapping():
    link = ll.pyodide_repl_project({"main.py": "print(1)", "dot.png": PNG}, autorun=True)
    assert link.files == ("main.py", "dot.png")
    assert query(link.url) == {"run": "true"}
    with pytest.raises(ValueError, match="no files"):
        ll.pyodide_repl_project({})
    with pytest.raises(TypeError, match="main.py"):
        ll.pyodide_repl_project({"main.py": 1})


def test_links_can_open_a_site_of_your_own():
    url = ll.pyodide_repl_link(
        "1", base_url="https://example.org/lab/?theme=dark", autorun=True
    ).url
    assert url.startswith("https://example.org/lab/?theme=dark&run=true#code=")


def test_r_code_goes_to_webr():
    link = ll.webr_repl_link("plot(1:10)", autorun=True, panels=["plot", "editor"])
    assert link.url.startswith("https://webr.r-wasm.org/latest/?mode='plot-editor'#code=")
    items, flags = packed(link.url)
    assert flags == "mz"
    assert items == [
        {
            "name": "script.R",
            "path": "/home/web_user/script.R",
            "text": "plot(1:10)",
            "autorun": True,
        }
    ]


def test_a_webr_project_runs_only_the_named_scripts():
    link = ll.webr_repl_project({"a.R": "1", "b.R": "2", "c.csv": "3"}, autorun=["a.R"])
    items, flags = packed(link.url)
    assert [item.get("autorun", False) for item in items] == [True, False, False]
    assert flags == "mz"  # with an "a" here, webR runs every R file
    everything = packed(ll.webr_repl_project({"a.R": "1", "c.csv": "3"}, autorun=True).url)[0]
    assert [item.get("autorun", False) for item in everything] == [True, False]
    with pytest.raises(ValueError, match="d.R"):
        ll.webr_repl_project({"a.R": "1"}, autorun=["d.R"])


def test_webr_makes_no_folders_so_a_link_to_it_cannot_have_any():
    files = {"main.R": "1", "data/x.csv": "2"}
    with pytest.raises(ValueError, match="data/x.csv"):
        ll.webr_repl_project(files)
    link = ll.webr_repl_project(files, base_url="https://example.org/")
    assert link.files == ("main.R", "data/x.csv")


def test_shiny_apps_go_to_shinylive():
    link = ll.shinylive_py_link("from shiny import App", mode="app", header=False)
    assert link.url.startswith("https://shinylive.io/py/app/#h=0&code=")
    code = link.url.partition("code=")[2]
    text = lzstring.LZString().decompressFromEncodedURIComponent(code)
    assert json.loads(text) == [
        {"name": "app.py", "content": "from shiny import App", "type": "text"}
    ]
    assert ll.shinylive_r_link("library(shiny)").url.startswith(
        "https://shinylive.io/r/editor/#code="
    )


def test_a_shinylive_project_needs_its_app_file():
    link = ll.shinylive_project({"app.py": "1", "dot.png": PNG}, engine="python")
    text = lzstring.LZString().decompressFromEncodedURIComponent(link.url.partition("code=")[2])
    assert json.loads(text)[1] == {
        "name": "dot.png",
        "content": base64.b64encode(PNG).decode(),
        "type": "binary",
    }
    with pytest.raises(ValueError, match="app.R"):
        ll.shinylive_project({"app.py": "1"}, engine="r")


def test_a_notebook_shows_a_link():
    link = ll.pyodide_repl_link("1")
    assert link._repr_markdown_() == f"[Open in pyodidarian]({link.url})"
    assert ll.webr_repl_link("1")._repr_markdown_().startswith("[Open in webR](")
    assert ll.shinylive_py_link("1")._repr_markdown_().startswith("[Open in Shinylive](")


def test_a_large_binary_file_gets_a_warning():
    with pytest.warns(UserWarning, match="photo.png"):
        ll.pyodide_repl_project({"photo.png": b"\0" * 40_000})
