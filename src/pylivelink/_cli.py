"""The pylivelink command, also installed as pyll: each subcommand calls one function."""

import argparse
import sys
import webbrowser
from collections.abc import Sequence
from importlib.metadata import version
from pathlib import Path
from typing import Any

from ._decode import decode_link
from ._links import (
    PYODIDE_URL,
    Link,
    pyodide_repl_directory,
    pyodide_repl_exercise,
    pyodide_repl_link,
    pyodide_repl_project,
)


def _page_options(parser: argparse.ArgumentParser, run: bool = True) -> None:
    if run:
        parser.add_argument("--run", action="store_true", help="run the code when the link opens")
    parser.add_argument(
        "--package",
        action="append",
        default=[],
        metavar="NAME",
        help="a package to install from PyPI first; give it once for each package",
    )
    parser.add_argument(
        "--panels",
        metavar="LIST",
        help="the panels to show, such as editor-terminal, from editor, terminal, files, plot "
        "and environment",
    )
    parser.add_argument(
        "--base-url",
        default=PYODIDE_URL,
        metavar="URL",
        help="the address of a pyodidarian site to open the link in",
    )


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pylivelink",
        description="Make links that open Python code in the browser, in a pyodidarian page. "
        "The code is inside the link, so there is nothing to upload.",
    )
    parser.add_argument(
        "--version", action="version", version=f"pylivelink {version('pylivelink')}"
    )
    commands = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")

    link = commands.add_parser(
        "link", help="a link for one script", description="Print a link for one script."
    )
    link.add_argument("script", help="the script, or - to read the code piped in")
    link.add_argument("--filename", help="the script's name in the page")
    _page_options(link)
    link.add_argument("--open", action="store_true", help="open the link in your browser too")

    project = commands.add_parser(
        "project",
        help="one link for a folder or several files",
        description="Print one link for a whole folder, or for several files. Names that start "
        "with a dot, such as .env, stay out of a folder's link.",
    )
    project.add_argument(
        "files", nargs="+", metavar="PATH", help="a folder, or the files to put in"
    )
    project.add_argument("--base-dir", metavar="FOLDER", help="the folder the files are named from")
    _page_options(project)
    project.add_argument("--open", action="store_true", help="open the link in your browser too")

    folder = commands.add_parser(
        "folder",
        help="a link for each script in a folder",
        description="Print a link for each script in a folder, one per line: the script's path, "
        "a tab and its link.",
    )
    folder.add_argument("folder")
    folder.add_argument(
        "--pattern", default="*.py", help="the scripts to take, such as 'lab_*.py' (default: *.py)"
    )
    folder.add_argument("--recursive", action="store_true", help="read the folders inside it too")
    _page_options(folder)

    exercise = commands.add_parser(
        "exercise",
        help="an exercise and its solution",
        description="Print an exercise link, which opens without running, and a solution link, "
        "which opens and runs.",
    )
    exercise.add_argument("exercise", help="the exercise's script")
    exercise.add_argument("solution", help="the solution's script")
    exercise.add_argument(
        "--name", required=True, help="the files' name in the page, such as week-1"
    )
    _page_options(exercise, run=False)
    exercise.add_argument(
        "--open", action="store_true", help="open the exercise in your browser too"
    )

    read = commands.add_parser(
        "read",
        help="what a link holds",
        description="List the files in a pyodidarian, webR or Shinylive link. Nothing in it runs.",
    )
    read.add_argument("url")
    read.add_argument("--write", metavar="FOLDER", help="write the files into this folder")
    read.add_argument(
        "--overwrite", action="store_true", help="replace files already in the folder"
    )
    return parser


def _page(args: argparse.Namespace) -> dict[str, Any]:
    return {"packages": args.package, "panels": args.panels, "base_url": args.base_url}


def _show(link: Link, label: str | None = None) -> None:
    print(link.url if label is None else f"{label}\t{link.url}")


def _count(n: int, unit: str) -> str:
    return f"{n} {unit}" if n == 1 else f"{n} {unit}s"


def _run(args: argparse.Namespace) -> None:
    opened: Link | None = None
    if args.command == "link":
        code = sys.stdin.read() if args.script == "-" else Path(args.script)
        opened = pyodide_repl_link(code, filename=args.filename, autorun=args.run, **_page(args))
        _show(opened)
    elif args.command == "project":
        files = (
            Path(args.files[0])
            if len(args.files) == 1 and Path(args.files[0]).is_dir()
            else args.files
        )
        opened = pyodide_repl_project(
            files, base_dir=args.base_dir, autorun=args.run, **_page(args)
        )
        _show(opened)
    elif args.command == "folder":
        links = pyodide_repl_directory(
            args.folder,
            pattern=args.pattern,
            recursive=args.recursive,
            autorun=args.run,
            **_page(args),
        )
        for name, link in links.items():
            _show(link, name)
    elif args.command == "exercise":
        pair = pyodide_repl_exercise(
            Path(args.exercise), Path(args.solution), name=args.name, **_page(args)
        )
        _show(pair.exercise, "exercise")
        _show(pair.solution, "solution")
        opened = pair.exercise
    else:
        decoded = decode_link(args.url)
        for name, content in decoded.files.items():
            size = (
                _count(len(content), "byte")
                if isinstance(content, bytes)
                else _count(len(content.splitlines()), "line")
            )
            runs = ", runs when the link opens" if name in decoded.autorun else ""
            print(f"{name}, {size}{runs}")
        if decoded.packages:
            print(f"Packages: {', '.join(decoded.packages)}")
        if args.write:
            for path in decoded.write(args.write, overwrite=args.overwrite):
                print(f"Wrote {path}")
    if opened is not None and getattr(args, "open", False):
        webbrowser.open(opened.url)


def main(argv: Sequence[str] | None = None) -> int:
    """Run the command with `argv`, or with the command line's own arguments."""
    args = _parser().parse_args(argv)
    try:
        _run(args)
    except (OSError, TypeError, ValueError) as error:
        print(f"pylivelink: {error}", file=sys.stderr)
        return 1
    return 0
