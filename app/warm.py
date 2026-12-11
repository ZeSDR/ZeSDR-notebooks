#
# warm.py: the caches the notebooks would otherwise make on the board at
# every start: matplotlib's font list and jedi's parsed modules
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
# Run by installer.py with the board's Python under qemu, in the container's
# root, XDG_CACHE_HOME and MPLCONFIGDIR set below /var/cache/notebooks, which
# stays in the root; the notebooks' start.sh copies it into /media/temp,
# where matplotlib and jedi look for their caches. Measured on the board without them: a new
# kernel's first matplotlib import builds the font list (5 s), and marimo's
# first completion on scipy.signal parses scipy for 66 s (12 s once jedi's
# cache has it).

import jedi
import matplotlib.font_manager  # noqa: F401  (builds the font list)

# What a notebook here completes on: each module jedi parses for it is kept.
COMPLETIONS = (
    "import numpy as np\nnp.",
    "import numpy as np\nnp.fft.",
    "import numpy as np\nnp.linalg.",
    "import numpy as np\nnp.random.",
    "import scipy\nscipy.",
    "import scipy.signal\nscipy.signal.",
    "import scipy.fft\nscipy.fft.",
    "import scipy.optimize\nscipy.optimize.",
    "import scipy.stats\nscipy.stats.",
    "import matplotlib.pyplot as plt\nplt.",
    "import matplotlib.pyplot as plt\nfig, ax = plt.subplots()\nax.",
    "import marimo as mo\nmo.",
    "import marimo as mo\nmo.ui.",
    "from zesdr_client.radio import Radio\nRadio(None).",
    "from zesdr_client.iq import IQ\nIQ(None).",
    "from zesdr_client import Board\nBoard.connect().",
)

for code in COMPLETIONS:
    names = jedi.Script(code).complete()
    print(f"{code.splitlines()[-1]:42s} {len(names)} names")
