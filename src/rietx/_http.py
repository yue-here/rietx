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
taken up.
"""

from __future__ import annotations

import http.server
import socket
import time

#: Seconds without a byte before the wait ends, and seconds the wait may last
#: in all: nginx's defaults for ``lingering_timeout`` and ``lingering_time``.
LINGER_IDLE = 5.0
LINGER_TOTAL = 30.0

#: What a write raises once the client has gone: the first on POSIX, any of the
#: three on Windows.  ``ConnectionError`` itself would also take a refusal met
#: by a request the server makes.
CLIENT_LEFT = (BrokenPipeError, ConnectionAbortedError, ConnectionResetError)


class LocalServer(http.server.ThreadingHTTPServer):
    """``ThreadingHTTPServer`` with room for a page's connections to wait.

    socketserver lets 5 wait.  A page of the GUI opens more, one for each file and
    request, and a busy process takes them up late.  Windows then refuses the
    rest, so the page came up without its stylesheet, or stayed blank without its
    script (WP-2378).  128 is Werkzeug's queue for the same job
    (``werkzeug.serving.LISTEN_QUEUE``).
    """

    request_queue_size = 128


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
