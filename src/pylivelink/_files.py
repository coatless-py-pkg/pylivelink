"""Turning what a caller passes into file names and contents."""

import os
import re
import warnings
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

Content = str | bytes
Files = Mapping[str, Content] | Iterable[str | os.PathLike[str]]

_SCRIPT_NAME = re.compile(r"[^\n()=]+\.(py|r)", re.IGNORECASE)
_BINARY_WARNING = 32 * 1024


def as_content(data: bytes) -> Content:
    """Text when the bytes are UTF-8 text, else the bytes."""
    if b"\0" in data:
        return data
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data


def _file_content(path: Path) -> Content:
    """A file's contents. Scripts get plain line endings, so every computer makes the same link."""
    content = as_content(path.read_bytes())
    if isinstance(content, str) and path.suffix.lower() in (".py", ".r"):
        return content.replace("\r\n", "\n")
    return content


def read_script(code: str | os.PathLike[str], filename: str | None, default: str) -> dict[str, str]:
    """One script, given as code or as the path of a file that holds it."""
    if isinstance(code, str):
        path = _existing_file(code)
        if path is None:
            return {_checked_name(default if filename is None else filename): code}
    else:
        path = Path(code)
    content = _file_content(path)
    if isinstance(content, bytes):
        raise ValueError(f"{path} is not UTF-8 text; put it in a project next to the code")
    return {_checked_name(path.name if filename is None else filename): content}


def read_files(files: Files, base_dir: str | os.PathLike[str] | None) -> dict[str, Content]:
    """Several files, given as names and contents or as paths."""
    if isinstance(files, (str, bytes, os.PathLike)):
        raise TypeError("files must be a mapping of names to contents or a list of paths")
    contents = _from_mapping(files) if isinstance(files, Mapping) else _from_paths(files, base_dir)
    if not contents:
        raise ValueError("there are no files to put in the link")
    for name, content in contents.items():
        if isinstance(content, bytes) and len(content) > _BINARY_WARNING:
            warnings.warn(
                f"{name} is {len(content) // 1024} KB of binary data, which does not compress. "
                "Some apps cut links that long.",
                stacklevel=3,
            )
    return contents


def _existing_file(code: str) -> Path | None:
    if os.path.isfile(code):  # unlike Path.is_file(), False for text no file could be named
        return Path(code)
    if _SCRIPT_NAME.fullmatch(code):
        raise FileNotFoundError(f"no file named {code}")
    return None


def _checked_name(name: str) -> str:
    if not name:
        raise ValueError("a file in a link needs a name")
    return name


def _from_mapping(files: Mapping[Any, Any]) -> dict[str, Content]:
    for name, content in files.items():
        if not isinstance(content, (str, bytes)):
            raise TypeError(f"the contents of {name} must be text or bytes")
    return {_checked_name(str(name)): content for name, content in files.items()}


def _from_paths(
    files: Iterable[str | os.PathLike[str]], base_dir: str | os.PathLike[str] | None
) -> dict[str, Content]:
    paths = [Path(path).resolve() for path in files]
    if not paths:
        return {}
    if base_dir is None:
        base = Path(os.path.commonpath([path.parent for path in paths]))
    else:
        base = Path(base_dir).resolve()
    outside = [str(path) for path in paths if not path.is_relative_to(base)]
    if outside:
        raise ValueError(f"not under {base}: {', '.join(outside)}")
    return {path.relative_to(base).as_posix(): _file_content(path) for path in paths}
