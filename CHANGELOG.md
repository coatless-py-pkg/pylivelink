# pylivelink 0.1.0

* `pyodide_repl_link()` and `pyodide_repl_project()` make links that open Python code in a
  pyodidarian page.
* `webr_repl_link()` and `webr_repl_project()` make links that open R code in webR.
* `shinylive_py_link()`, `shinylive_r_link()` and `shinylive_project()` make links that open
  Shiny apps in Shinylive.
* `pyodide_repl_exercise()` makes an exercise and its solution as two links. Only the
  solution runs when it opens.
* `pyodide_repl_directory()` makes a link for each script in a folder.
* `pyodide_repl_project()`, `webr_repl_project()` and `shinylive_project()` also take a
  folder, and leave out its hidden files and `__pycache__`.
* `decode_link()` reads a link back, and `write()` saves its files.
* The `pylivelink` command, also installed as `pyll`, makes the same links from a terminal:
  `link`, `project`, `folder`, `exercise` and `read`.
