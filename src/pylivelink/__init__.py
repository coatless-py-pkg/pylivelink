"""Links that open Python, R and Shiny code in the browser.

The code is inside the link, after the ``#``, so there is nothing to upload.
"""

from ._decode import DecodedLink, decode_link
from ._links import (
    Exercise,
    Link,
    Links,
    pyodide_repl_directory,
    pyodide_repl_exercise,
    pyodide_repl_link,
    pyodide_repl_project,
    shinylive_project,
    shinylive_py_link,
    shinylive_r_link,
    webr_repl_link,
    webr_repl_project,
)

__all__ = [
    "DecodedLink",
    "Exercise",
    "Link",
    "Links",
    "decode_link",
    "pyodide_repl_directory",
    "pyodide_repl_exercise",
    "pyodide_repl_link",
    "pyodide_repl_project",
    "shinylive_project",
    "shinylive_py_link",
    "shinylive_r_link",
    "webr_repl_link",
    "webr_repl_project",
]
