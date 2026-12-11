#
# test_board.py: the notebooks' card on a board: marimo through the radio
# server, behind the board's web password, and the radio from the container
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
# On a board running ZeSDR with this card in its slot (ZESDR_BOARD names
# it, such as zesdr-XXXX.local, ZESDR_WEB_PASSWORD its web password;
# skipped without; waits up to 120 s for marimo). The board's certificate is
# its own, and is not checked here. Checked: /notebooks/ refused without
# the password (401), marimo's page with it, the board's own page still at
# /; marimo's WebSocket upgraded from the board's own origin and refused
# from another (403); and, over SSH as zesdr (the board's key for this
# computer), zesdr_client and zesdr inside the server's container (crun
# exec): the radio server's status, the FPGA's readings in it. Nothing is
# transmitted.

import base64
import json
import os
import socket
import ssl
import subprocess
import time
import unittest
import urllib.error
import urllib.request

BOARD = os.environ.get("ZESDR_BOARD", "")
PASSWORD = os.environ.get("ZESDR_WEB_PASSWORD", "")
CONTEXT = ssl.create_default_context()
CONTEXT.check_hostname, CONTEXT.verify_mode = False, ssl.CERT_NONE        # The board's own certificate.


def get(path, password=PASSWORD):
    """GET https://BOARD`path`, with the web password unless it is empty:
    its status and body."""
    request = urllib.request.Request(f"https://{BOARD}{path}")
    if password:
        request.add_header("Authorization", "Basic " + base64.b64encode(f"zesdr:{password}".encode()).decode())
    with urllib.request.urlopen(request, timeout=10, context=CONTEXT) as r:
        return r.status, r.read()


def in_container(argv):
    """`argv` run in the radio server's container on the board, over SSH:
    its standard output."""
    command = "sudo crun --cgroup-manager=disabled exec zesdr-server " + " ".join(
        "'" + a.replace("'", "'\\''") + "'" for a in argv)
    return subprocess.run(["ssh", "-o", "BatchMode=yes", f"zesdr@{BOARD}", command], capture_output=True,
                          text=True, check=True, timeout=120).stdout


@unittest.skipUnless(BOARD and PASSWORD, "no board: set ZESDR_BOARD=zesdr-XXXX.local and ZESDR_WEB_PASSWORD")
class Board(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        """Waits up to 120 s for marimo: the container starts it before the
        server, and Python, marimo and its packages load."""
        for _ in range(240):
            try:
                get("/notebooks/")
                return
            except (OSError, urllib.error.HTTPError):
                time.sleep(0.5)

    def test_password_then_marimo(self):
        with self.assertRaises(urllib.error.HTTPError) as refused:
            get("/notebooks/", password="")
        self.assertEqual(refused.exception.code, 401)
        status, body = get("/notebooks/")
        self.assertEqual(status, 200)
        self.assertIn(b"marimo", body)
        self.assertNotIn(b"marimo", get("/")[1])                          # The board's own page.

    def handshake(self, origin):
        """marimo's WebSocket handshake from `origin`: the response's head."""
        s = CONTEXT.wrap_socket(socket.create_connection((BOARD, 443), timeout=10), server_hostname=BOARD)
        with s:
            key = base64.b64encode(os.urandom(16)).decode()
            auth = base64.b64encode(f"zesdr:{PASSWORD}".encode()).decode()
            s.sendall(f"GET /notebooks/ws?session_id=s_test HTTP/1.1\r\nHost: {BOARD}\r\nOrigin: {origin}\r\n"
                      f"Authorization: Basic {auth}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                      f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n".encode())
            buf = b""
            while b"\r\n\r\n" not in buf:
                buf += s.recv(4096)
        return buf.split(b"\r\n\r\n", 1)[0]

    def test_websocket_origin(self):
        self.assertTrue(self.handshake(f"https://{BOARD}").startswith(b"HTTP/1.1 101"))
        self.assertTrue(self.handshake("https://example.com").startswith(b"HTTP/1.1 403"))

    def test_radio_from_the_container(self):
        code = ("import json; from zesdr_client import Board\n"
                "with Board.connect() as b:\n"
                "    r = b.request('status')\n"
                "    print(json.dumps({'vccint_mv': r.fpga.vccint_mv, 'initialized': r.initialized}))")
        state = json.loads(in_container(["/usr/bin/python3", "-c", code]))
        self.assertGreater(state["vccint_mv"], 0)
        self.assertIn('"cmd":"status"', in_container(["/usr/local/bin/zesdr", "--json", "status"]).replace(" ", ""))


if __name__ == "__main__":
    unittest.main()
