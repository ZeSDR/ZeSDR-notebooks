#
# test_app.py: the notebooks' application: app.json, its start script, the
# notebooks
#
# Copyright (c) 2026 Milosch Meriac <meriac@bitqan.ae>
#    developed at Bitqan Systems Design (bitqan.ae)
#         From Idea to Manufacturable Product
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
#
# SPDX-License-Identifier: Apache-2.0
#
# app.json: the start script, marimo's prefix and port as the proxy's, a
# terminal's /dev/pts and /dev/shm, the caches in /media/temp. start.sh run
# here with its paths in a temporary directory and a stand-in python3: the
# notebooks' folder made, the examples copied in where missing and a
# changed one kept, the caches linked, marimo started below /notebooks on
# the loopback alone for the board's own origin. launch.py, with a stand-in
# marimo: the home page titled "ZeSDR Notebooks" with ZeSDR's logo, a
# notebook's page as marimo makes it, nothing run when a kernel's spawn
# imports it. The notebooks: each a
# marimo app, each reaching the radio by zesdr_client alone; the loopback
# notebook never above -50 dB on TX1.

import ast
import json
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "app"
SHARE = APP / "root" / "usr" / "share" / "notebooks"


class App(unittest.TestCase):
    def test_app_json(self):
        app = json.loads((APP / "app.json").read_text())
        self.assertEqual(app["name"], "notebooks")
        self.assertEqual(app["start"], ["/bin/sh", "/usr/share/notebooks/start.sh"])
        self.assertEqual(app["proxy"], {"prefix": "/notebooks", "port": 2718})
        self.assertEqual([m["destination"] for m in app["mounts"]], ["/dev/pts", "/dev/shm"])
        environment = dict(e.split("=", 1) for e in app["environment"])
        self.assertEqual(environment["XDG_CACHE_HOME"], "/media/temp/cache")
        self.assertEqual(environment["MPLCONFIGDIR"], "/media/temp/cache/matplotlib")

    def test_start(self):
        with tempfile.TemporaryDirectory() as d:
            # Its paths in the temporary directory, python3 a stand-in that
            # writes its arguments.
            d = Path(d)
            script = (SHARE / "start.sh").read_text()
            self.assertIn("\ncd /media/temp\n", script)                 # Files written by name: scratch.
            for path in ("/persistent/apps/zesdr-server/notebooks", "/usr/share/notebooks/examples",
                         "/var/cache/notebooks", "/media/temp"):
                script = script.replace(path, str(d / path.lstrip("/")))
            (d / "usr/share/notebooks/examples").mkdir(parents=True)
            for name in ("a.py", "b.py"):
                (d / "usr/share/notebooks/examples" / name).write_text(f"example {name}")
            (d / "persistent/apps/zesdr-server/notebooks").mkdir(parents=True)
            (d / "persistent/apps/zesdr-server/notebooks/b.py").write_text("changed")
            (d / "var/cache/notebooks/jedi").mkdir(parents=True)
            (d / "var/cache/notebooks/jedi/x").write_text("cached")
            (d / "media/temp").mkdir(parents=True)
            (d / "bin").mkdir()
            (d / "bin/python3").write_text(f'#!/bin/sh\nprintf "%s\\n" "$@" > {d}/args\n')
            (d / "bin/python3").chmod(0o755)
            (d / "start.sh").write_text(script)
            subprocess.run(["sh", str(d / "start.sh")], check=True, timeout=30,
                           env={"PATH": f"{d}/bin:/usr/bin:/bin", "XDG_CACHE_HOME": str(d / "temp/cache")})

            # The folder, the examples, the caches, marimo's command line.
            notebooks = d / "persistent/apps/zesdr-server/notebooks"
            self.assertEqual((notebooks / "a.py").read_text(), "example a.py")
            self.assertEqual((notebooks / "b.py").read_text(), "changed")
            self.assertEqual((d / "temp/cache/jedi/x").read_text(), "cached")
            self.assertTrue((d / "temp/cache/jedi/x").is_symlink())              # No RAM of /media/temp.
            args = (d / "args").read_text().splitlines()
        self.assertEqual(args[:3], ["/usr/share/notebooks/launch.py", "-q", "edit"])
        options = dict(zip(args, args[1:]))
        self.assertEqual((options["--host"], options["--port"], options["--base-url"]),
                         ("127.0.0.1", "2718", "/notebooks"))
        self.assertTrue(re.fullmatch(r"https://[a-z0-9-]+\.local", options["--allow-origins"]), options)
        self.assertIn("--no-token", args)
        self.assertEqual(args[-1], str(notebooks))

    def test_launch(self):
        with tempfile.TemporaryDirectory() as d:
            # A stand-in marimo: its template's default title, a home page
            # and a notebook's page rendered by its command line.
            d = Path(d)
            (d / "marimo/_cli").mkdir(parents=True)
            (d / "marimo/__init__.py").write_text("")
            (d / "marimo/_cli/__init__.py").write_text("")
            (d / "marimo/_templates.py").write_text(
                'def _render_page_config(html, *, mode, default_title="marimo"):\n'
                '    return html.replace("{{ title }}", default_title)\n'
                'def home_page_template(html):\n'
                '    return _render_page_config(html, mode="home")\n'
                'def notebook_page_template(html):\n'
                '    return _render_page_config(html, mode="edit", default_title="loopback")\n')
            (d / "marimo/_cli/cli.py").write_text(
                "import sys\n"
                "from marimo._templates import home_page_template, notebook_page_template\n"
                "def main(prog_name):\n"
                "    print(prog_name, sys.argv[1:], home_page_template(PAGE),\n"
                "          notebook_page_template(PAGE), sep='\\n')\n"
                "PAGE = '<title>{{ title }}</title><body></body>'\n")
            out = subprocess.run(["python3", str(SHARE / "launch.py"), "-q", "edit"], check=True,
                                 capture_output=True, text=True, timeout=30,
                                 env={"PYTHONPATH": str(d), "PYTHONDONTWRITEBYTECODE": "1"}).stdout

            # A kernel started by "spawn" imports it as __mp_main__: no marimo.
            spawned = subprocess.run(["python3", "-c", "import runpy, sys; "
                                  f"runpy.run_path({str(SHARE / 'launch.py')!r}, run_name='__mp_main__')"],
                                 check=True, capture_output=True, text=True, timeout=30,
                                 env={"PYTHONPATH": str(d), "PYTHONDONTWRITEBYTECODE": "1"})
        lines = out.splitlines()
        name, argv, home, notebook = lines[0], lines[1], "\n".join(lines[2:-1]), lines[-1]
        self.assertEqual((name, argv), ("marimo", "['-q', 'edit']"))
        self.assertTrue(home.startswith("<title>ZeSDR Notebooks</title><body><script>"), home)
        self.assertIn('header img[alt="marimo"]', home)                 # Beside marimo's logo,
        self.assertIn("data:image/svg+xml;base64,", home)                # the SVG inline,
        self.assertIn('link.href = "/"', home)                          # to the board's page.
        self.assertEqual(notebook, "<title>loopback</title><body></body>")
        self.assertEqual((spawned.stdout, spawned.stderr), ("", ""))

    def test_notebooks(self):
        notebooks = sorted((SHARE / "examples").glob("*.py"))
        self.assertTrue(notebooks)
        for path in notebooks:
            with self.subTest(notebook=path.name):
                text = path.read_text()
                tree = ast.parse(text)
                self.assertIn("app = marimo.App(", text)
                self.assertTrue(any(isinstance(n, ast.FunctionDef) and any(
                    getattr(d, "attr", None) == "cell" for d in n.decorator_list) for n in tree.body))
                imported = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
                self.assertNotIn("zesdr", imported)                     # The retired library.
                self.assertIn("zesdr_client", imported)

    def test_loopback_power(self):
        text = (SHARE / "examples" / "loopback.py").read_text()
        gains = [float(g) for g in re.findall(r"^\s*TX_GAIN = (-?[0-9.]+)", text, re.M)]
        self.assertEqual(len(gains), 1)
        self.assertLessEqual(gains[0], -50)
        self.assertIn("assert TX_GAIN <= -50", text)


if __name__ == "__main__":
    unittest.main()
