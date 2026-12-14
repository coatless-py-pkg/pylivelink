# Writes tests/r_links.json: links made by the R package livelink (0.1.2 or later), which
# test_r_compat.py reads back. Run from this repository with livelink installed.
library(livelink)
bytes <- as.raw(c(0x89, 0x50, 0x00, 0x01))
files <- list("main.py" = "print('h\u00e9llo')", "data/x.csv" = "n\n1\n", "dot.png" = bytes)
links <- list(
  pyodide = pyodide_repl_project(files, packages = "tabulate", panels = c("editor", "plot"), autorun = TRUE),
  webr = webr_repl_project(list("a.R" = "x <- 1", "dot.png" = bytes), autorun_files = "a.R", panels = "plot"),
  shinylive = shinylive_project(list("app.py" = "from shiny import App", "dot.png" = bytes), engine = "python", mode = "app", header = FALSE)
)
jsonlite::write_json(lapply(links, as.character), "tests/r_links.json", auto_unbox = TRUE, pretty = TRUE)
