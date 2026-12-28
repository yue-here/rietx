"""The local servers take every connection, and let a client read an answer sent before
its body arrived.

``rietx gui``, ``rietx watch`` and ``rietx compare`` share ``rietx._http``.  The
client here sends its header, waits for the server to have answered, then sends
the body in two pieces.  A server that closed at once has reset the connection
by the second piece, so the send fails even where a reset leaves the answer
readable.  Windows discards the answer too, as WinError 10053.
"""
from __future__ import annotations

import functools
import http.server
import re
import socket
import struct
import sys
import threading
import time
from pathlib import Path

import pytest

import rietx
from rietx import _http, compare_app, watch
from rietx.gui.imports import MAX_UPLOAD_BYTES
from rietx.gui.server import build_server
from rietx.gui.session import GuiSession

GAP = 0.1  # the server answers a refusal in a few ms


@pytest.fixture(scope="module")
def ports(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("http-close")
    serving = {
        "gui": build_server(GuiSession(state_dir=tmp / "state"), port=0),
        "watch": http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(
            watch._Handler, directory=str(tmp), scan_root=tmp, index=watch._RunIndex(tmp))),
        "compare": http.server.ThreadingHTTPServer(
            ("127.0.0.1", 0), compare_app._handler(compare_app._State(tmp))),
    }
    for httpd in serving.values():
        threading.Thread(target=httpd.serve_forever, kwargs={"poll_interval": 0.02},
                         daemon=True).start()
    yield ({name: httpd.server_address[1] for name, httpd in serving.items()},
           serving["gui"].key.value)
    for httpd in serving.values():
        httpd.shutdown()
        httpd.server_close()


def late_body(port: int, method: str, path: str, *, declared: int = 4000, early: int = 0,
              origin: str | None = None, key: str = "") -> int:
    """The status a client reads that sends its last 4000 bytes after the answer."""
    head = [f"{method} {path} HTTP/1.1", f"Host: 127.0.0.1:{port}",
            f"Content-Length: {declared}", f"Authorization: Bearer {key}"]
    if origin:
        head.append(f"Origin: {origin}")
    with socket.create_connection(("127.0.0.1", port), timeout=30) as sock:
        sock.sendall("\r\n".join([*head, "", ""]).encode() + b"x" * early)
        for _ in range(2):
            time.sleep(GAP)
            sock.sendall(b"x" * 2000)
        time.sleep(GAP)
        return int(sock.makefile("rb").readline().split()[1])


@pytest.mark.parametrize("server, method, path, kw, status", [
    ("gui", "POST", "/api/nope", {}, 404),
    ("gui", "POST", "/api/fit", {"origin": "http://elsewhere.example"}, 403),
    ("gui", "POST", "/api/agent/answer", {}, 403),
    ("gui", "POST", "/api/upload/cif?filename=a.cif", {"declared": MAX_UPLOAD_BYTES + 1}, 413),
    ("gui", "DELETE", "/api/project", {}, 501),
    # the viewer reads 64 KiB of a body before it answers, and no more
    ("watch", "POST", "/nope", {"declared": (1 << 16) + 4000, "early": 1 << 16}, 404),
    ("watch", "DELETE", "/nope", {}, 501),
    ("compare", "POST", "/nope", {}, 404),
])
def test_an_answer_sent_before_the_body_reaches_the_client(ports, server, method, path, kw,
                                                           status):
    numbers, key = ports
    assert late_body(numbers[server], method, path, key=key, **kw) == status


def test_every_request_handler_in_the_package_closes_this_way():
    """A fourth server, or one of these three losing its base class."""
    found = []
    for path in sorted(Path(rietx.__file__).parent.rglob("*.py")):
        found += re.findall(r"class \w+\((.*HTTPRequestHandler)\):",
                            path.read_text(encoding="utf-8"))
    assert len(found) == 3
    assert all(bases.startswith("LingeringClose, ") for bases in found), found


def test_a_page_s_connections_wait_for_a_busy_server():
    """Nobody takes these up, as while a fit holds the interpreter.  With 5 allowed to
    wait, Windows refused the rest and the page lost its stylesheet (WP-2378)."""
    waiting, server = [], _http.LocalServer(("127.0.0.1", 0), http.server.BaseHTTPRequestHandler)
    try:
        for _ in range(30):
            waiting.append(socket.create_connection(server.server_address, timeout=5))
    finally:
        for sock in waiting:
            sock.close()
        server.server_close()
    assert len(waiting) == 30


def test_a_port_in_use_is_refused_by_every_server():
    """On Windows ``watch`` and ``compare`` bound over a port another server was
    listening on, and a page then reached either one."""
    first = _http.LocalServer(("127.0.0.1", 0), http.server.BaseHTTPRequestHandler)
    try:
        with pytest.raises(_http.PortUnavailable, match="cannot listen on port"):
            _http.LocalServer(first.server_address, http.server.BaseHTTPRequestHandler)
    finally:
        first.server_close()


def test_a_free_port_is_one_a_browser_opens(monkeypatch):
    """Chrome refuses a page on 2049 or 6566, and Windows gave both (WP-2385)."""
    class Refuses(list):
        def __contains__(self, port):  # the first two the system gives
            return len(self) < 2 and self.append(port) is None

    given = Refuses()
    monkeypatch.setattr(_http, "BROWSER_REFUSES", given)
    server = _http.LocalServer(("127.0.0.1", 0), http.server.BaseHTTPRequestHandler)
    port = server.server_port
    server.server_close()
    assert len({port, *given}) == 3, (port, given)
    # one the caller names is the caller's
    monkeypatch.setattr(_http, "BROWSER_REFUSES", {port})
    server = _http.LocalServer(("127.0.0.1", port), http.server.BaseHTTPRequestHandler)
    server.server_close()
    assert server.server_port == port


def test_every_browser_test_is_served_by_the_local_server():
    """Its free port is one chromium opens; the stdlib's may not be."""
    own = [p.name for p in sorted(Path(__file__).parent.glob("*_browser.py"))
           if re.search(r"\bHTTPServer\(|ThreadingHTTPServer\(", p.read_text(encoding="utf-8"))]
    assert own == []


def test_every_server_in_the_package_is_the_local_one():
    made = {}
    for path in sorted(Path(rietx.__file__).parent.rglob("*.py")):
        for found in re.findall(r"\w*HTTPServer\b(?=\(|\):)", path.read_text(encoding="utf-8")):
            made.setdefault(path.name, []).append(found)
    assert made == {"_http.py": ["ThreadingHTTPServer"]}


def _one_request(monkeypatch, do_get=None):
    """A server of one handler, its errors, and an event set when a request is over."""
    ended, errors = threading.Event(), []

    class Handler(_http.LingeringClose, http.server.BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802 - stdlib API
            if do_get is not None:
                do_get(self)

    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    monkeypatch.setattr(httpd, "handle_error", lambda *a: errors.append(a))
    close = httpd.shutdown_request

    def closed(request):  # socketserver's last act, after any handle_error
        close(request)
        ended.set()

    monkeypatch.setattr(httpd, "shutdown_request", closed)
    threading.Thread(target=httpd.serve_forever, kwargs={"poll_interval": 0.02},
                     daemon=True).start()
    return httpd, ended, errors


def test_a_client_that_left_prints_no_traceback(monkeypatch):
    asked, gone, wrote = threading.Event(), threading.Event(), []

    def answer(handler):
        asked.set()
        assert gone.wait(30)
        try:
            for _ in range(200):
                handler.wfile.write(b"y" * 100_000)
        except OSError as exc:
            wrote.append(exc)
            raise

    httpd, ended, errors = _one_request(monkeypatch, answer)
    try:
        sock = socket.create_connection(httpd.server_address)
        sock.sendall(b"GET / HTTP/1.0\r\n\r\n")
        assert asked.wait(30)  # a reset that came first would discard the request
        # closing with a zero linger sends a reset; the struct is two shorts on Windows
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER,
                        struct.pack("hh" if sys.platform == "win32" else "ii", 1, 0))
        sock.close()
        gone.set()
        assert ended.wait(30)
        assert wrote and isinstance(wrote[0], _http.CLIENT_LEFT)
        assert not errors
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_a_client_that_goes_quiet_does_not_hold_its_thread(monkeypatch):
    monkeypatch.setattr(_http, "LINGER_IDLE", 0.2)
    httpd, ended, errors = _one_request(monkeypatch)
    try:
        with socket.create_connection(httpd.server_address) as sock:
            sock.sendall(b"GET / HTTP/1.0\r\nContent-Length: 10\r\n\r\n")
            assert ended.wait(4)  # under LINGER_IDLE's own 5 s, with the client still there
            assert not errors
    finally:
        httpd.shutdown()
        httpd.server_close()
