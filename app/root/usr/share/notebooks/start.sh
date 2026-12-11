#!/bin/sh
#
# start.sh: the notebooks in the radio server's container: their folder in
# the board's store, the caches made with the card, then marimo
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
# Started by the card's start script before the radio server, as its user,
# in app.json's environment, again when it ends. The card is read-only: the
# notebooks are kept in the container's folder of the board's flash store,
# /persistent/apps/zesdr-server, where the examples are copied when they are
# missing, so that a user's changes to them stay; the caches app/warm.py
# made when the card was made are linked from /media/temp, where matplotlib
# and jedi keep theirs: a link each, so that they take none of its RAM, and
# a cache they write anew is a file of its own beside them. marimo listens
# on the board's loopback alone, below /notebooks: the radio server passes
# it what arrives there, after the board's web password, so marimo asks for
# no token of its own.

NOTEBOOKS=/persistent/apps/zesdr-server/notebooks
EXAMPLES=/usr/share/notebooks/examples
CACHE=/var/cache/notebooks

# The notebooks' folder, each example in it unless it is there already.
mkdir -p "$NOTEBOOKS"
for example in "$EXAMPLES"/*.py; do
	[ -e "$NOTEBOOKS/${example##*/}" ] || cp "$example" "$NOTEBOOKS/"
done

# The caches made with the card, linked where matplotlib and jedi look.
mkdir -p "$XDG_CACHE_HOME"
[ -d "$CACHE" ] && cp -Rs "$CACHE/." "$XDG_CACHE_HOME/"

# marimo in the scratch space, where a notebook's files written by name go:
# the container's root is read-only. launch.py titles its list of notebooks.
cd /media/temp
exec python3 /usr/share/notebooks/launch.py -q edit --headless --host 127.0.0.1 --port 2718 --no-token --skip-update-check \
	--base-url /notebooks --allow-origins "https://$(hostname | tr A-Z a-z).local" "$NOTEBOOKS"
