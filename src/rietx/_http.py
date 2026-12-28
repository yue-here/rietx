"""How rietx's three local servers take a connection and close it.

``rietx gui``, ``rietx watch`` and ``rietx compare`` each answer some requests
before reading the body: a path with no route, a page on another site, an upload
over the size cap.  Closing a socket that still holds unread bytes, or that
receives some later, makes TCP send a reset, and a reset can throw away the
answer the client has not read yet.  The client then reports a dropped
connection where the server had written the reason (``ConnectionAbortedError``,
WinError 10053, on Windows).

A client may also leave before its answer is written, as a closed tab does.
That is no fault of the server's, and it is passed over.

A page asks for many files at once, and :class:`LocalServer` lets them wait to be
taken up.  It also passes over the ports a browser refuses to open.
"""

from __future__ import annotations

import http.server
import socket
import sys
import time

#: Seconds without a byte before the wait ends, and seconds the wait may last
#: in all: nginx's defaults for ``lingering_timeout`` and ``lingering_time``.
LINGER_IDLE = 5.0
LINGER_TOTAL = 30.0

#: What a write raises once the client has gone: the first on POSIX, any of the
#: three on Windows.  ``ConnectionError`` itself would also take a refusal met
#: by a request the server makes.
CLIENT_LEFT = (BrokenPipeError, ConnectionAbortedError, ConnectionResetError)


#: The ports a browser opens no page on, from 1024 up: Chrome answers
#: ``ERR_UNSAFE_PORT``.  Chromium's ``kRestrictedPorts`` (``net/base/port_util.cc``,
#: read 2026-12-23), which is the Fetch standard's list of bad ports
#: (https://fetch.spec.whatwg.org/#port-blocking).
BROWSER_REFUSES = frozenset({
    1719, 1720, 1723, 2049, 3659, 4045, 5060, 5061, 6000, 6566,
    6665, 6666, 6667, 6668, 6669, 6697, 10080})


class PortUnavailable(OSError):
    """The port asked for cannot be listened on.  ``rietx`` prints it as one line."""


class LocalServer(http.server.ThreadingHTTPServer):
    """``ThreadingHTTPServer`` with room for a page's connections to wait.

    socketserver lets 5 wait.  A page of the GUI opens more, one for each file and
    request, and a busy process takes them up late.  Windows then refuses the
    rest, so the page came up without its stylesheet, or stayed blank without its
    script (WP-2378).  128 is Werkzeug's queue for the same job
    (``werkzeug.serving.LISTEN_QUEUE``).

    Asked for any free port (0), it takes one a browser opens.  Windows hands
    out ports from 49152 up, but a machine can be set to start at 1024, and then
    about one in 800 of them is a port Chrome refuses (WP-2385).  A port the
    caller names is the caller's.
    """

    request_queue_size = 128
    # http.server sets allow_reuse_address (SO_REUSEADDR), which on POSIX
    # means "rebind a TIME_WAIT port" — but on Windows it means "bind over a
    # port another process is actively LISTENING on".  With it set there, a
    # busy port binds without an OSError, so no caller is told,
    # and two servers silently share one port (found by the busy-port test on
    # the first Windows CI run, WP-1003; ``watch`` and
    # ``compare`` still did it on 1.14.0).  Windows has no TIME_WAIT rebind
    # problem here, so the flag buys nothing there either.
    allow_reuse_address = sys.platform != "win32"

    def server_bind(self) -> None:
        asked, refused = self.server_address, []
        try:
            super().server_bind()
            while asked[1] == 0 and self.server_port in BROWSER_REFUSES:
                # held until another is bound, or the system may give it again
                refused.append(self.socket)
                self.socket = socket.socket(self.address_family, self.socket_type)
                self.server_address = asked
                super().server_bind()
        except OSError as exc:
            raise PortUnavailable(
                f"cannot listen on port {asked[1]}: {exc.strerror or exc}; name "
                "another with --port, or 0 for any free one") from exc
        finally:
            for sock in refused:
                sock.close()


class LingeringClose:
    """A request handler that lets the client read the answer before closing.

    RFC 9112 § 9.6: close the write side, go on reading until the client
    closes, then close.  It acts on any request that declared a body, whether or
    not the route read it, so a new route or refusal cannot leave it out.  A
    client that has its answer closes at once, which ends the wait.  What is read
    is thrown away in small pieces, so a body the size cap refused still never
    becomes this process's memory.

    Mix in before the :mod:`http.server` handler class.
    """

    def handle(self) -> None:
        try:
            super().handle()
        except CLIENT_LEFT:
            pass  # else socketserver prints a traceback in the user's terminal

    def finish(self) -> None:
        super().finish()  # flushes the answer
        headers = getattr(self, "headers", None)  # none if the request line was bad
        if headers is None or not (headers.get("Transfer-Encoding")
                                   or headers.get("Content-Length", "0").strip() != "0"):
            return
        end = time.monotonic() + LINGER_TOTAL
        try:
            self.connection.shutdown(socket.SHUT_WR)
            while (left := end - time.monotonic()) > 0:
                self.connection.settimeout(min(left, LINGER_IDLE))
                if not self.connection.recv(1 << 16):
                    return
        except OSError:
            pass  # the client reset the connection, or went quiet
