#
# launch.py: marimo, its list of notebooks titled "ZeSDR Notebooks"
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
# Run as "python3 launch.py ARGS", in place of "python3 -m marimo ARGS".
# marimo titles its list of notebooks (its home page) "marimo", with no
# setting to change it: the page's title is its template's default one,
# which a notebook's own page replaces by the notebook's name or app_title.
# This gives that default, for the home page alone, before marimo's server
# is imported, and leaves marimo's files as they were installed. The home
# page gains a script, too, that puts ZeSDR's logo beside marimo's in the
# page's header, a link to the board's own page: marimo's page draws its
# header itself, so the script waits for it, and puts the logo back when
# marimo draws it anew. marimo starts each notebook's kernel by "spawn",
# which imports this file again, as __mp_main__: there it does nothing.

import base64
from pathlib import Path

TITLE = "ZeSDR Notebooks"
LOGO = Path(__file__).with_name("zesdr-logo.svg")


def logo_script():
    """The script that puts ZeSDR's logo after marimo's, the SVG inline."""
    svg = base64.b64encode(LOGO.read_bytes()).decode()
    return f"""<script>
new MutationObserver(() => {{
  const marimo = document.querySelector('header img[alt="marimo"]');
  if (!marimo || document.getElementById("zesdr-logo")) return;
  const link = document.createElement("a");
  link.id = "zesdr-logo";
  link.href = "/";
  link.title = "The board's page";
  link.style.marginRight = "auto";             // Beside marimo's, not centred.
  const logo = link.appendChild(document.createElement("img"));
  logo.src = "data:image/svg+xml;base64,{svg}";
  logo.alt = "ZeSDR";
  logo.style.height = "2.35rem";               // marimo's logo's height.
  marimo.after(link);
}}).observe(document, {{childList: true, subtree: true}});
</script>"""


def render_page_config(html, **options):
    """marimo's own; the home page with TITLE and ZeSDR's logo."""
    if options.get("mode") != "home":
        return render(html, **options)
    options.setdefault("default_title", TITLE)
    return render(html, **options).replace("</body>", logo_script() + "\n  </body>", 1)


if __name__ == "__main__":
    import marimo._templates as templates

    render = templates._render_page_config
    templates._render_page_config = render_page_config

    from marimo._cli.cli import main

    main(prog_name="marimo")
