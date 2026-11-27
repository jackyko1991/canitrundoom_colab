"""The notebook is generated; these tests keep it honest."""
import json
import os
import re
import shutil
import subprocess
import sys

import nbformat
import pytest

import doom_core as dc

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NB = os.path.join(ROOT, "doom_colab.ipynb")


@pytest.fixture(scope="module")
def nb():
    subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "build_notebook.py")],
                   check=True, capture_output=True)
    return nbformat.read(NB, as_version=4)


def sources(nb, kind="code"):
    return [c.source for c in nb.cells if c.cell_type == kind]


def player_js(nb):
    return next(s for s in sources(nb) if "invokeFunction" in s)


def test_notebook_is_valid(nb):
    nbformat.validate(nb)


def test_committed_notebook_is_up_to_date(nb):
    # build is deterministic: running it again must not change the file
    before = open(NB).read()
    subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "build_notebook.py")],
                   check=True, capture_output=True)
    assert open(NB).read() == before


def test_core_cell_matches_doom_core_py(nb):
    core = next(s for s in sources(nb) if s.startswith("%%writefile doom_core.py"))
    assert core.split("\n", 1)[1].strip() == open(os.path.join(ROOT, "doom_core.py")).read().strip()


def test_has_open_in_colab_badge(nb):
    first = sources(nb, "markdown")[0]
    assert re.search(r"colab\.research\.google\.com/github/[^/]+/[^/]+/blob/main/doom_colab\.ipynb", first)


def test_callback_name_matches_between_js_and_python(nb):
    js_names = set(re.findall(r"invokeFunction\('([\w.]+)'", player_js(nb)))
    py_names = set(re.findall(r"register_callback\('([\w.]+)'", "\n".join(sources(nb))))
    assert js_names and js_names == py_names


def test_js_only_sends_keys_python_understands(nb):
    js_keys = set(re.findall(r"'((?:Key|Digit|Arrow|Control|Shift)\w*|Space|Enter|Comma|Period)'",
                             re.search(r"GAME_KEYS = new Set\(\[(.*?)\]\)", player_js(nb), re.S).group(1)))
    assert js_keys
    assert js_keys - {"KeyR"} <= set(dc.KEYMAP)  # KeyR is the record toggle


def test_every_python_key_is_forwarded_by_js(nb):
    js = player_js(nb)
    for key in dc.KEYMAP:
        assert f"'{key}'" in js, key


def test_colab_only_cells_are_tagged(nb):
    for c in nb.cells:
        if c.cell_type == "code" and "google.colab" in c.source and "try:" not in c.source:
            assert "colab-only" in c.metadata.get("tags", []), c.source[:60]


@pytest.mark.slow
def test_notebook_runs_outside_colab(nb, tmp_path):
    """Execute every cell except the pip install; Colab-only cells must degrade gracefully."""
    from nbclient import NotebookClient

    run = nbformat.from_dict(json.loads(json.dumps(nb)))
    run.cells = [c for c in run.cells if "%pip install" not in c.source]
    NotebookClient(run, timeout=120, kernel_name="python3",
                   resources={"metadata": {"path": str(tmp_path)}}).execute()
    outputs = "\n".join(
        o.get("text", "") for c in run.cells if c.cell_type == "code" for o in c.get("outputs", []))
    assert "It runs Doom." in outputs
    assert "Not in Colab" in outputs
    # the proof cell displayed an image
    assert any("image/png" in o.get("data", {}) for c in run.cells
               if c.cell_type == "code" for o in c.get("outputs", []))
