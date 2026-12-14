"""Reading links back."""

import base64
import json
import os
import re
import zlib
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any
from urllib.parse import parse_qs, unquote, urlsplit

import lzstring
import msgpack

from ._files import Content, as_content
from ._links import Link

# A short link can unpack to gigabytes, so stop well past any real one.
_MAX_BYTES = 256 * 1024 * 1024


@dataclass(frozen=True)
class DecodedLink:
    """What a link holds. Nothing in it has run.

    Attributes:
        files: The files' names and contents, as text or as bytes.
        packages: The packages the link asks the page to install.
        panels: The panels the link asks for. Empty when it asks for none by name.
        autorun: The names of the files that run when the link opens.
    """

    files: Mapping[str, Content]
    packages: tuple[str, ...] = ()
    panels: tuple[str, ...] = ()
    autorun: tuple[str, ...] = ()

    def write(self, folder: str | os.PathLike[str], *, overwrite: bool = False) -> list[Path]:
        """Write the files into a folder, and return their paths.

        Args:
            folder: The folder, made if it is not there.
            overwrite: Replace files that are already there.

        Raises:
            ValueError: A file's name would put it outside the folder. Nothing is written.
            FileExistsError: A file is already there. Nothing is written.
        """
        root = Path(folder)
        paths = {name: _path_under(root, name) for name in self.files}
        taken = [name for name, path in paths.items() if path.exists()]
        if taken and not overwrite:
            raise FileExistsError(f"already in {root}: {', '.join(taken)}")
        for name, content in self.files.items():
            paths[name].parent.mkdir(parents=True, exist_ok=True)
            data = content if isinstance(content, bytes) else content.encode("utf-8")
            paths[name].write_bytes(data)
        return list(paths.values())


def decode_link(link: str | Link) -> DecodedLink:
    """Read the files in a pyodidarian, webrarian, webR or Shinylive link.

    Nothing is fetched and nothing runs.

    Raises:
        ValueError: The link holds no code, or its code is cut short or damaged.
    """
    parts = urlsplit(str(link))
    fields = parts.fragment.split("&")
    code = next((field.removeprefix("code=") for field in fields if field.startswith("code=")), "")
    if not code:
        raise ValueError("this link has no code in it")
    flags = fields[-1] if re.fullmatch(r"[muzja]+", fields[-1]) else None
    shinylive = flags is None and re.search(r"/(py|r)/(editor|app|examples)/", parts.path)
    try:
        if shinylive:
            return DecodedLink(_shinylive_files(code))
        items = _unpack(code, flags or "mz")
        files = {item["name"]: _content(item) for item in items}
    except (ValueError, LookupError, TypeError, zlib.error) as error:
        raise ValueError("the code in this link is cut short or damaged") from error

    query = {key: values[0] for key, values in parse_qs(parts.query).items()}
    panels = query.get("panels") or query.get("mode", "").strip("'")
    if query.get("run") == "true":
        runs = tuple(name for name in files if name.lower().endswith(".py"))
    else:
        runs = tuple(item["name"] for item in items if item.get("autorun"))
    return DecodedLink(
        files,
        packages=tuple(name for name in query.get("packages", "").split(",") if name),
        panels=tuple(name for name in panels.split("-") if name),
        autorun=runs,
    )


def _unpack(code: str, flags: str) -> list[dict[str, Any]]:
    data = base64.b64decode(unquote(code), validate=True)
    if "u" not in flags:
        reader = zlib.decompressobj()
        data = reader.decompress(data, _MAX_BYTES)
        if not reader.eof:
            raise ValueError("incomplete")
    items = json.loads(data) if "j" in flags else msgpack.unpackb(data)
    return _checked_items(items)


def _checked_items(items: Any) -> list[dict[str, Any]]:
    if not isinstance(items, list) or not all(
        isinstance(item, dict) and isinstance(item.get("name"), str) for item in items
    ):
        raise ValueError("not a list of files")
    return items


def _content(item: dict[str, Any]) -> Content:
    content = item["text"] if item.get("text") is not None else item["data"]
    if isinstance(content, list):  # JSON has no bytes, so webR writes them as numbers
        content = bytes(content)
    if not isinstance(content, (str, bytes)):
        raise ValueError("not a file")
    return as_content(content) if isinstance(content, bytes) else content


def _shinylive_files(code: str) -> dict[str, Content]:
    try:
        text = lzstring.LZString().decompressFromEncodedURIComponent(code)
    except Exception as error:  # on damaged text it fails in ways of its own
        raise ValueError("damaged") from error
    if not text:
        raise ValueError("empty")
    # The page writes a character such as an emoji as two units. Join them.
    text = text.encode("utf-16", "surrogatepass").decode("utf-16")
    return {
        item["name"]: base64.b64decode(item["content"])
        if item.get("type") == "binary"
        else item["content"]
        for item in _checked_items(json.loads(text))
    }


def _path_under(root: Path, name: str) -> Path:
    for kind in (PurePosixPath, PureWindowsPath):
        path = kind(name)
        if not path.parts:
            raise ValueError("a file in this link has no name")
        if path.anchor or ".." in path.parts:
            raise ValueError(f"{name} would be written outside {root}")
    if not (root / name).resolve().is_relative_to(root.resolve()):
        raise ValueError(f"{name} would be written outside {root}")
    return root / name
