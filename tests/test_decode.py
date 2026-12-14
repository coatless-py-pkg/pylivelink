"""Reading links back, and writing what they hold to disk."""

import base64
import json
import zlib
from pathlib import Path
from urllib.parse import quote

import lzstring
import msgpack
import pytest

import pylivelink as ll

PNG = b"\x89PNG\x00\x01"
R_LINKS = json.loads(Path(__file__).with_name("r_links.json").read_text(encoding="utf-8"))


def link_to(items, flags="mz"):
    payload = msgpack.packb(items) if "m" in flags else json.dumps(items).encode()
    payload = zlib.compress(payload) if "z" in flags else payload
    return f"https://x.org/#code={quote(base64.b64encode(payload).decode(), safe='')}&{flags}"


@pytest.mark.parametrize(
    "link",
    [
        ll.pyodide_repl_project({"a.py": "é", "b/c.png": PNG}),
        ll.webr_repl_project({"a.py": "é", "b/c.png": PNG}, base_url="https://x.org/"),
        ll.shinylive_project({"app.py": "é", "a.py": "é", "b/c.png": PNG}, engine="python"),
    ],
)
def test_every_kind_of_link_reads_back(link):
    files = ll.decode_link(link).files
    assert files["a.py"] == "é"
    assert files["b/c.png"] == PNG
    assert ll.decode_link(link.url).files == files


def test_links_made_in_r_read_back():
    pyodide = ll.decode_link(R_LINKS["pyodide"])
    assert pyodide.files == {
        "main.py": "print('héllo')",
        "data/x.csv": "n\n1\n",
        "dot.png": b"\x89P\x00\x01",
    }
    assert pyodide.packages == ("tabulate",)
    assert pyodide.panels == ("editor", "plot")
    assert pyodide.autorun == ("main.py",)

    webr = ll.decode_link(R_LINKS["webr"])
    assert webr.files == {"a.R": "x <- 1", "dot.png": b"\x89P\x00\x01"}
    assert (webr.panels, webr.autorun) == (("plot",), ("a.R",))

    shinylive = ll.decode_link(R_LINKS["shinylive"])
    assert shinylive.files == {"app.py": "from shiny import App", "dot.png": b"\x89P\x00\x01"}


def test_emoji_survive_in_a_shinylive_link():
    assert ll.decode_link(ll.shinylive_py_link("'🐍'")).files == {"app.py": "'🐍'"}
    # The page itself writes an emoji as two units.
    text = '[{"name":"app.py","content":"\ud83d\udc0d","type":"text"}]'
    code = lzstring.LZString().compressToEncodedURIComponent(text)
    assert ll.decode_link(f"https://shinylive.io/py/editor/#code={code}").files["app.py"] == "🐍"


@pytest.mark.parametrize("flags", ["mz", "jz", "ju", "mu"])
def test_older_encodings_read_back(flags):
    assert ll.decode_link(link_to([{"name": "a.R", "text": "1"}], flags)).files == {"a.R": "1"}


def test_text_stored_as_bytes_reads_back_as_text():
    assert ll.decode_link(link_to([{"name": "a.R", "data": b"x <- 1\n"}])).files == {
        "a.R": "x <- 1\n"
    }


@pytest.mark.parametrize(
    "url",
    [
        "https://x.org/",
        "https://x.org/#code=",
        "https://x.org/#code=AAAA&mz",
        "https://shinylive.io/py/editor/#code=AAAA",
        "https://shinylive.io/py/editor/#code=zobwRAdghgtgpmAXGKAHVA6VBPMAaMAYwHsIAXOcpMVAJwEtyAK"
        "ARgEoAdCOxs1z7g2bsuPYQLF8Rg3v1FCpEhXJniuxMGWyo&yCgA8yYAL4BdIA",
        link_to({"name": "a"}),
        link_to([{"text": "no name"}]),
    ],
)
def test_a_broken_link_says_so(url):
    with pytest.raises(ValueError, match="link"):
        ll.decode_link(url)


def test_the_files_can_be_written_out(tmp_path: Path):
    link = ll.pyodide_repl_project({"a.py": "1\r\n", "b/c.png": PNG})
    written = ll.decode_link(link).write(tmp_path / "out")
    assert written == [tmp_path / "out/a.py", tmp_path / "out/b/c.png"]
    assert written[0].read_bytes() == b"1\r\n"
    assert written[1].read_bytes() == PNG
    with pytest.raises(FileExistsError, match="a.py"):
        ll.decode_link(link).write(tmp_path / "out")
    ll.decode_link(link).write(tmp_path / "out", overwrite=True)


@pytest.mark.parametrize(
    "name", ["../evil.py", "/etc/evil", "a/../../evil", "C:\\evil", "..\\evil", "", "."]
)
def test_a_link_cannot_write_outside_the_folder(tmp_path: Path, name):
    decoded = ll.decode_link(link_to([{"name": "ok.py", "text": "1"}, {"name": name, "text": "1"}]))
    with pytest.raises(ValueError, match="outside|name"):
        decoded.write(tmp_path / "out")
    assert not (tmp_path / "out").exists()


def test_a_link_cannot_write_through_a_symlink(tmp_path: Path):
    (tmp_path / "out").mkdir()
    (tmp_path / "elsewhere").mkdir()
    (tmp_path / "out/sub").symlink_to(tmp_path / "elsewhere")
    with pytest.raises(ValueError, match="outside"):
        ll.decode_link(link_to([{"name": "sub/a.py", "text": "1"}])).write(tmp_path / "out")
    assert not list((tmp_path / "elsewhere").iterdir())
