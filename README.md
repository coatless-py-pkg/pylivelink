# pylivelink <a href="https://py-pkg.thecoatlessprofessor.com/pylivelink/"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/coatless-py-pkg/pylivelink/main/docs/images/pylivelink-logo-dark-animated.svg"><img src="https://raw.githubusercontent.com/coatless-py-pkg/pylivelink/main/docs/images/pylivelink-logo-light-animated.svg" align="right" height="139" alt="pylivelink website"></picture></a>

Turn Python, R or Shiny code into a link that opens and runs it in the browser. The
person you send it to has nothing to install.

The code is inside the link, after the `#`, which browsers do not send to a server. This
is the Python companion of the R package
[livelink](https://r-pkg.thecoatlessprofessor.com/livelink/). Each reads the links the
other makes.

The [documentation](https://py-pkg.thecoatlessprofessor.com/pylivelink/) has a guide for
each use and every function's reference.

You can learn a bit more about the package in the following video:

[![Watch Send Python Code as a Link That Runs in the Browser on YouTube](https://img.youtube.com/vi/e5gpFuXs2pM/maxresdefault.jpg)](https://www.youtube.com/watch?v=e5gpFuXs2pM)

## Installation

```sh
pip install pylivelink
```

## Python code

```python
import pylivelink as ll

link = ll.pyodide_repl_link("print('Hello from Python')", autorun=True)
print(link)
```

The link opens an empty [pyodidarian](https://coatless-wasm.github.io/pyodidarian/) page
with your code in the editor. Pass the path of a script in place of the code to share a
file:

```python
ll.pyodide_repl_link("analysis.py")
```

Packages that come with Pyodide, such as numpy and pandas, install when the code imports
them. Name any other package from PyPI:

```python
ll.pyodide_repl_link("import cowsay\ncowsay.cow('Moo')", packages="cowsay")
```

A project puts several files in one link:

```python
ll.pyodide_repl_project(["main.py", "helpers.py", "data/cars.csv"])
ll.pyodide_repl_project({"main.py": "import helpers", "helpers.py": "x = 1"})
```

## Exercises and a week of labs

`pyodide_repl_exercise()` makes an exercise and its solution as two links. The exercise opens
without running, so a student starts from your code. The solution opens and runs:

```python
pair = ll.pyodide_repl_exercise(
    "prices = [3, 5, 8]\nmean = ...  # fill this in",
    "prices = [3, 5, 8]\nmean = sum(prices) / len(prices)\nprint(mean)",
    name="mean-price",
)
pair.exercise, pair.solution
```

A folder of scripts becomes a link for each script or one link for the whole folder:

```python
ll.pyodide_repl_directory("week-1")  # {"lab_1.py": Link, "lab_2.py": Link}
ll.pyodide_repl_project("week-1")  # every file in the folder, in one link
```

Names that start with a dot, such as `.env`, stay out of a folder's links.

## Command line

The same links from a terminal. `pyll` is a short name for `pylivelink`:

```sh
pyll link analysis.py --run   # a link for one script
pyll project week-1           # one link for a whole folder
pyll folder week-1            # a link for each script in it
pyll exercise task.py answer.py --name mean-price
pyll read URL                 # what a link holds
```

`--open` also opens the link in your browser. `pyll link -` makes a link for code piped in.

## Your own site

`base_url` opens the link in a pyodidarian site of your own, next to the files and
packages that site already has.

## R code and Shiny apps

```python
ll.webr_repl_link("plot(1:10)", autorun=True)
ll.shinylive_py_link("app.py", mode="app")
ll.shinylive_r_link("app.R")
ll.shinylive_project(["app.py", "helpers.py"], engine="python")
```

## Links in a notebook

A link shows as clickable text when it is the last value of a Jupyter or Quarto cell.

## Reading a link

`decode_link()` reads any of these links and the ones the Share buttons make. It
fetches nothing and runs nothing.

```python
decoded = ll.decode_link(url)
decoded.files  # {"main.py": "import helpers", ...}
decoded.packages  # ("cowsay",)
decoded.write("from-link")
```

`write()` refuses a file name that would land outside the folder.

## Link length

Everything is in the address, so a longer script makes a longer link. Some chat and mail
apps cut long links. Host a large data file and read it from your code instead.

## License

AGPL-3.0-or-later
