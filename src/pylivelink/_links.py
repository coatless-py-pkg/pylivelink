"""Building links."""

import base64
import json
import os
import re
import warnings
import zlib
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal
from urllib.parse import quote, urlencode

import lzstring
import msgpack

from ._files import Content, Files, folder_files, read_files, read_script

PYODIDE_URL = "https://coatless-wasm.github.io/pyodidarian/repl/"
WEBR_URL = "https://webr.r-wasm.org/{version}/"
SHINYLIVE_URL = "https://shinylive.io/{engine}/{mode}/"

PYODIDE_PANELS = ("editor", "terminal", "files", "plot", "environment")
WEBR_PANELS = ("editor", "terminal", "files", "plot")

_PACKAGE_NAME = re.compile(r"[A-Za-z0-9]([A-Za-z0-9._-]*[A-Za-z0-9])?")


@dataclass(frozen=True)
class Link:
    """A link that opens code in the browser.

    ``str(link)`` is the address. As the last value of a notebook cell, it shows as a link.

    Attributes:
        url: The address.
        files: The names of the files in the link.
        opens_in: What the link opens, as its text in a notebook says it.
    """

    url: str
    files: tuple[str, ...]
    opens_in: str

    def __str__(self) -> str:
        return self.url

    def _repr_markdown_(self) -> str:
        return f"[Open in {self.opens_in}]({self.url})"


@dataclass(frozen=True)
class Exercise:
    """An exercise and its solution, as two links.

    As the last value of a notebook cell, it shows both links.

    Attributes:
        exercise: The link to the exercise, which opens without running.
        solution: The link to the solution, which runs when it opens.
    """

    exercise: Link
    solution: Link

    def _repr_markdown_(self) -> str:
        return (
            f"- [Open the exercise in {self.exercise.opens_in}]({self.exercise.url})\n"
            f"- [Open the solution in {self.solution.opens_in}]({self.solution.url})"
        )


class Links(dict[str, Link]):
    """Links by the path of the script each one holds.

    As the last value of a notebook cell, it shows as a list of links.
    """

    def _repr_markdown_(self) -> str:
        return "\n".join(f"- [{name}]({link.url})" for name, link in self.items())


def pyodide_repl_link(
    code: str | os.PathLike[str],
    *,
    filename: str | None = None,
    autorun: bool = False,
    packages: str | Iterable[str] = (),
    panels: str | Iterable[str] | None = None,
    base_url: str = PYODIDE_URL,
) -> Link:
    """Make a link that opens Python code in a pyodidarian page.

    Args:
        code: Python code, or the path of a file that holds it.
        filename: The script's name in the page. Defaults to the file's own name, or
            ``script.py`` for code.
        autorun: Run the code when the link opens.
        packages: Packages to install from PyPI first, by name. Packages that come with
            Pyodide, such as numpy and pandas, install when the code imports them.
        panels: The panels to show, from ``editor``, ``terminal``, ``files``, ``plot`` and
            ``environment``. All of them by default.
        base_url: The address of a pyodidarian site.
    """
    files = read_script(code, filename, "script.py")
    return _pyodide(files, autorun, packages, panels, base_url)


def pyodide_repl_project(
    files: Files,
    *,
    base_dir: str | os.PathLike[str] | None = None,
    autorun: bool = False,
    packages: str | Iterable[str] = (),
    panels: str | Iterable[str] | None = None,
    base_url: str = PYODIDE_URL,
) -> Link:
    """Make a link that opens several files in a pyodidarian page.

    The files land in the folder Python starts in, so ``import utils`` finds ``utils.py``.

    Args:
        files: A folder, names and contents, such as ``{"main.py": "import utils", ...}``, or
            a list of paths. Every file in a folder goes in, except names that start with a
            dot, such as ``.env``, and ``__pycache__``.
        base_dir: The folder paths are named from. Defaults to the folder given, or to the
            deepest folder that holds all the paths.
        autorun: Run the Python files, in the order given, when the link opens. A site built
            with pyodidarian 0.1.1 or earlier tries to run every file, so a data file prints
            an error there.
        packages: As in `pyodide_repl_link`.
        panels: As in `pyodide_repl_link`.
        base_url: As in `pyodide_repl_link`.
    """
    return _pyodide(read_files(files, base_dir), autorun, packages, panels, base_url)


def pyodide_repl_exercise(
    exercise: str | os.PathLike[str],
    solution: str | os.PathLike[str],
    *,
    name: str,
    packages: str | Iterable[str] = (),
    panels: str | Iterable[str] | None = None,
    base_url: str = PYODIDE_URL,
) -> Exercise:
    """Make an exercise and its solution, as two links to a pyodidarian page.

    The exercise opens without running, so a student starts from your code. The solution
    opens and runs.

    Args:
        exercise: The exercise's Python code, or the path of a file that holds it.
        solution: The solution's Python code, or the path of a file that holds it.
        name: The files' name in the page: ``<name>_exercise.py`` and ``<name>_solution.py``.
        packages: As in `pyodide_repl_link`.
        panels: As in `pyodide_repl_link`.
        base_url: As in `pyodide_repl_link`.
    """
    if not name or "/" in name or "\\" in name:
        raise ValueError(f"name must be a plain file name, such as 'week-1', not {name!r}")
    task = read_script(exercise, f"{name}_exercise.py", "script.py")
    answer = read_script(solution, f"{name}_solution.py", "script.py")
    return Exercise(
        _pyodide(task, False, packages, panels, base_url),
        _pyodide(answer, True, packages, panels, base_url),
    )


def pyodide_repl_directory(
    path: str | os.PathLike[str],
    *,
    pattern: str = "*.py",
    recursive: bool = False,
    autorun: bool = False,
    packages: str | Iterable[str] = (),
    panels: str | Iterable[str] | None = None,
    base_url: str = PYODIDE_URL,
) -> Links:
    """Make one link for each script in a folder, to a pyodidarian page.

    To put the whole folder in one link, pass it to `pyodide_repl_project`.

    Args:
        path: The folder.
        pattern: The scripts to take, as a file name pattern such as ``lab_*.py``. A name that
            starts with a dot matches only a pattern that starts with one.
        recursive: Read the folders inside it too. Folders that start with a dot and
            ``__pycache__`` are never read.
        autorun: Run each script when its link opens.
        packages: As in `pyodide_repl_link`, for every link.
        panels: As in `pyodide_repl_link`, for every link.
        base_url: As in `pyodide_repl_link`.

    Returns:
        The links, by each script's path in the folder, in order.
    """
    root = Path(path)
    if not root.is_dir():
        raise NotADirectoryError(f"{root} is not a folder")
    scripts = folder_files(root, pattern, recursive)
    if not scripts:
        raise ValueError(f"no file in {root} matches {pattern}")
    return Links(
        (
            script.relative_to(root).as_posix(),
            _pyodide(read_script(script, None, "script.py"), autorun, packages, panels, base_url),
        )
        for script in scripts
    )


def webr_repl_link(
    code: str | os.PathLike[str],
    *,
    filename: str | None = None,
    autorun: bool = False,
    panels: str | Iterable[str] | None = None,
    version: str = "latest",
    base_url: str | None = None,
) -> Link:
    """Make a link that opens R code in the webR REPL.

    Args:
        code: R code, or the path of a file that holds it.
        filename: The script's name in the page. Defaults to the file's own name, or
            ``script.R`` for code.
        autorun: Run the code when the link opens.
        panels: The panels to show, from ``editor``, ``terminal``, ``files`` and ``plot``. All
            of them by default.
        version: The webR version, such as ``v0.6.0``.
        base_url: The address of another webR REPL, in place of ``version``.
    """
    files = read_script(code, filename, "script.R")
    return _webr(files, autorun, panels, version, base_url)


def webr_repl_project(
    files: Files,
    *,
    base_dir: str | os.PathLike[str] | None = None,
    autorun: bool | Iterable[str] = False,
    panels: str | Iterable[str] | None = None,
    version: str = "latest",
    base_url: str | None = None,
) -> Link:
    """Make a link that opens several files in the webR REPL.

    webR puts them in one folder and makes no others, so a name such as ``data/cars.csv`` is
    refused. A webrarian site makes folders: name it in ``base_url``.

    Args:
        files: As in `pyodide_repl_project`.
        base_dir: As in `pyodide_repl_project`.
        autorun: The R files to run when the link opens, or ``True`` for all of them.
        panels: As in `webr_repl_link`.
        version: As in `webr_repl_link`.
        base_url: As in `webr_repl_link`.
    """
    return _webr(read_files(files, base_dir), autorun, panels, version, base_url)


def shinylive_py_link(
    code: str | os.PathLike[str],
    *,
    mode: Literal["editor", "app"] = "editor",
    header: bool = True,
    base_url: str | None = None,
) -> Link:
    """Make a link that opens a Shiny for Python app in Shinylive.

    Args:
        code: The app's code, or the path of a file that holds it.
        mode: ``editor`` shows the code next to the app and ``app`` shows the app alone.
        header: Show Shinylive's header above the app in ``app`` mode.
        base_url: The address of another Shinylive site, up to the ``#``.
    """
    return _shinylive(read_script(code, "app.py", "app.py"), "py", mode, header, base_url)


def shinylive_r_link(
    code: str | os.PathLike[str],
    *,
    mode: Literal["editor", "app"] = "editor",
    header: bool = True,
    base_url: str | None = None,
) -> Link:
    """Make a link that opens a Shiny for R app in Shinylive. See `shinylive_py_link`."""
    return _shinylive(read_script(code, "app.R", "app.R"), "r", mode, header, base_url)


def shinylive_project(
    files: Files,
    *,
    engine: Literal["python", "r"],
    base_dir: str | os.PathLike[str] | None = None,
    mode: Literal["editor", "app"] = "editor",
    header: bool = True,
    base_url: str | None = None,
) -> Link:
    """Make a link that opens a Shiny app of several files in Shinylive.

    Args:
        files: As in `pyodide_repl_project`. One is ``app.py``, or ``app.R`` for R.
        engine: ``python`` or ``r``.
        base_dir: The folder paths are named from. Defaults to the deepest folder that holds
            them all.
        mode: As in `shinylive_py_link`.
        header: As in `shinylive_py_link`.
        base_url: As in `shinylive_py_link`.
    """
    if engine not in ("python", "r"):
        raise ValueError(f"engine must be 'python' or 'r', not {engine!r}")
    contents = read_files(files, base_dir)
    app = "app.py" if engine == "python" else "app.R"
    if app not in contents:
        raise ValueError(f"a Shiny app needs a file named {app}")
    return _shinylive(contents, "py" if engine == "python" else "r", mode, header, base_url)


def _pyodide(
    files: dict[str, Any],
    autorun: bool,
    packages: str | Iterable[str],
    panels: str | Iterable[str] | None,
    base_url: str,
) -> Link:
    shown = _checked_panels(panels, PYODIDE_PANELS)
    names = _checked_packages(packages)
    query = {}
    if shown is not None and set(shown) != set(PYODIDE_PANELS):
        query["panels"] = "-".join(panel for panel in PYODIDE_PANELS if panel in shown)
    if names:
        query["packages"] = ",".join(names)
    if autorun and _runnable(files, ".py"):
        query["run"] = "true"
    if query:
        base_url += ("&" if "?" in base_url else "?") + urlencode(query)
    items = [{"name": name, **_body(content)} for name, content in files.items()]
    return Link(f"{base_url}#code={_pack(items)}&mz", tuple(files), "pyodidarian")


def _webr(
    files: dict[str, Any],
    autorun: bool | Iterable[str],
    panels: str | Iterable[str] | None,
    version: str,
    base_url: str | None,
) -> Link:
    shown = _checked_panels(panels, WEBR_PANELS)
    if isinstance(autorun, bool):
        runs = _runnable(files, ".r") if autorun else []
    else:
        runs = [autorun] if isinstance(autorun, str) else list(autorun)
        unknown = [name for name in runs if name not in files]
        if unknown:
            raise ValueError(f"not a file in the link: {', '.join(unknown)}")
    folders = [name for name in files if "/" in name]
    if folders and base_url is None:
        raise ValueError(f"webR does not make folders, so it cannot open {', '.join(folders)}")
    items: list[dict[str, Any]] = []
    for name, content in files.items():
        item = {"name": name, "path": f"/home/web_user/{name}", **_body(content)}
        if name in runs:
            item["autorun"] = True
        items.append(item)
    url = base_url or WEBR_URL.format(version=version)
    if shown is not None:
        url += f"?mode='{'-'.join(shown)}'"
    # No "a" flag: with it, webR runs every R file and not only the ones marked above.
    return Link(f"{url}#code={_pack(items)}&mz", tuple(files), "webR")


def _shinylive(
    files: dict[str, Any], engine: str, mode: str, header: bool, base_url: str | None
) -> Link:
    if mode not in ("editor", "app"):
        raise ValueError(f"mode must be 'editor' or 'app', not {mode!r}")
    items = [
        {"name": name, "content": base64.b64encode(content).decode(), "type": "binary"}
        if isinstance(content, bytes)
        else {"name": name, "content": content, "type": "text"}
        for name, content in files.items()
    ]
    # The page counts in UTF-16 units and the lzstring package in code points. ASCII is the same
    # in both.
    text = json.dumps(items, separators=(",", ":"))
    code = lzstring.LZString().compressToEncodedURIComponent(text)
    url = base_url or SHINYLIVE_URL.format(engine=engine, mode=mode)
    hide = "h=0&" if mode == "app" and not header else ""
    return Link(f"{url}#{hide}code={code}", tuple(files), "Shinylive")


def _body(content: Content) -> dict[str, Content]:
    return {"data": content} if isinstance(content, bytes) else {"text": content}


def _pack(items: list[dict[str, Any]]) -> str:
    return quote(base64.b64encode(zlib.compress(msgpack.packb(items))), safe="")


def _runnable(files: dict[str, Any], extension: str) -> list[str]:
    scripts = [name for name in files if name.lower().endswith(extension)]
    if not scripts:
        warnings.warn(f"autorun was ignored: no script in {', '.join(files)}", stacklevel=4)
    return scripts


def _checked_panels(
    panels: str | Iterable[str] | None, known: tuple[str, ...]
) -> tuple[str, ...] | None:
    if panels is None:
        return None
    names = tuple(dict.fromkeys(panels.split("-") if isinstance(panels, str) else panels))
    unknown = [name for name in names if name not in known]
    if unknown or not names:
        problem = f"unknown panels: {', '.join(unknown)}" if unknown else "panels names no panel"
        raise ValueError(f"{problem}. Choose from {', '.join(known)}")
    return names


def _checked_packages(packages: str | Iterable[str]) -> list[str]:
    names = list(dict.fromkeys([packages] if isinstance(packages, str) else packages))
    bad = [name for name in names if not _PACKAGE_NAME.fullmatch(name)]
    if bad:
        raise ValueError(f"not a package name: {', '.join(bad)}. Give names alone, with no version")
    return names
