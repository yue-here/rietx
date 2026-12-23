"""Every route of a window's server asks for its key (WP-2403).

The walk reads the route table itself, so a route added later is asked about
here without anyone listing it.
"""

from __future__ import annotations

import os
import subprocess
from http.client import HTTPConnection
from urllib.parse import quote

import pytest

from rietx.gui import RESERVED_ROUTES, ROUTES, UPLOAD_ROUTES, GuiSession, attach, serve
from rietx.gui.attached import SERVERS_DIR_NAME


@pytest.fixture
def window(tmp_path):
    """A window on the fluorapatite example, and its server and state dir."""
    state = tmp_path / "state"
    session = GuiSession(state_dir=state)
    session.example_open({"name": "fap"})
    server = serve(session, port=0, open_browser=False, block=False)
    yield session, server, state
    server.shutdown()
    session.close()


def _ask(server, path="/", method="GET", **headers):
    port = server.server_address[1]
    conn = HTTPConnection("127.0.0.1", port, timeout=30)
    try:
        conn.request(method, path, body=b"{}" if method in ("POST", "PUT", "PATCH") else None,
                     headers={"Host": f"127.0.0.1:{port}", **headers})
        answer = conn.getresponse()
        return answer.status, answer.headers, answer.read().decode("utf-8", "replace")
    finally:
        conn.close()


def test_every_route_refuses_a_request_without_the_key(window):
    session, server, _ = window
    before = session.project.history.head
    walk = [*ROUTES, *UPLOAD_ROUTES, *RESERVED_ROUTES,
            ("GET", "/api/events"), ("GET", "/api/events?poll=1"), ("POST", "/api/shutdown"),
            ("GET", "/api/no-such-route"), ("GET", "/assets/app.js"), ("GET", "/favicon.svg"),
            ("HEAD", "/"), ("HEAD", "/api/project")]
    for method, path in walk:
        status, _, body = _ask(server, path, method)
        assert status == 403, (method, path, status)
        assert method == "HEAD" or '"KEY_REQUIRED"' in body, (method, path, body[:200])
    assert session.project.history.head == before
    # /api/shutdown was among them, and the server still answers
    assert _ask(server, "/api/version", Authorization=f"Bearer {server.key.value}")[0] == 200


def test_the_key_is_a_scripts_header_or_a_browsers_cookie(window):
    _, server, _ = window
    key, port = server.key.value, server.server_address[1]
    for headers, status in (
            ({"Authorization": f"Bearer {key}"}, 200),
            ({"Cookie": f"rietx-key-{port}={key}"}, 200),
            # another local program's cookie that `http.cookies` cannot read
            ({"Cookie": f'a[b]="x; y={{1}}; rietx-key-{port}={key}'}, 200),
            ({"Cookie": f"rietx-key-{port + 1}={key}"}, 403),
            ({"Cookie": f"rietx-key-{port}={key[:-1]}"}, 403),
            ({"Authorization": f"Bearer {key}x"}, 403),
            ({"Authorization": f"Basic {key}"}, 403),
            ({"Authorization": "Bearer \u00e9"}, 403),
            ({"Authorization": "Bearer "}, 403),
            # a page another local server serves brings the cookie along
            ({"Cookie": f"rietx-key-{port}={key}", "Origin": "http://127.0.0.1:9"}, 403),
            ({"Cookie": f"rietx-key-{port}={key}", "Origin": f"http://127.0.0.1:{port}"}, 200),
            # ... and a plain GET of its names no origin
            ({"Cookie": f"rietx-key-{port}={key}", "Sec-Fetch-Site": "same-site"}, 403),
            ({"Cookie": f"rietx-key-{port}={key}", "Sec-Fetch-Site": "same-origin"}, 200)):
        assert _ask(server, "/api/version", **headers)[0] == status, headers
    # an address is written down in places a header is not, so it opens the page alone
    assert _ask(server, f"/api/version?key={key}")[0] == 403


def test_the_link_leaves_a_cookie_and_the_clean_address(window):
    _, server, _ = window
    key, port = server.key.value, server.server_address[1]
    assert server.link == f"http://127.0.0.1:{port}/?key={key}"
    status, headers, body = _ask(server, f"/?key={key}")
    assert status == 200 and key not in body and 'location.replace("/")' in body
    assert headers["Referrer-Policy"] == "no-referrer"
    cookie, *flags = headers["Set-Cookie"].split("; ")
    assert cookie == f"rietx-key-{port}={key}"
    assert {"HttpOnly", "SameSite=Strict", "Path=/"} <= set(flags)
    assert int(dict(f.partition("=")[::2] for f in flags)["Max-Age"]) > 0
    status, headers, _ = _ask(server, Cookie=cookie)
    assert status == 200 and headers["Set-Cookie"].startswith(cookie)  # the month begins again
    # a whole link pasted into the page's field, and an old link in a browser that holds the key
    assert _ask(server, f"/?key={quote(server.link, safe='')}")[0] == 200
    assert _ask(server, "/?key=old", Cookie=cookie)[0] == 200


def test_without_the_key_the_address_says_how_to_open_the_window(window):
    _, server, _ = window
    status, headers, body = _ask(server)
    assert status == 403 and headers["Content-Type"].startswith("text/html")
    assert "rietx gui</code> printed" in body and 'role="alert"' not in body
    assert "Set-Cookie" not in headers and server.key.value not in body
    # nothing on it is a file of its own, which would need the key
    assert 'src="' not in body and "<link" not in body and 'url("/' not in body
    status, _, body = _ask(server, "/?key=%3Cb%3Ewrong")
    assert status == 403 and 'role="alert"' in body and "<b>wrong" not in body


def test_a_browser_this_process_opens_gets_an_address_that_works_once(window):
    _, server, _ = window
    link = server.key.link_once(server.url)
    assert server.key.value not in link
    path = "/" + link.partition("/?")[2].join(("?", ""))
    assert _ask(server, path)[0] == 200
    assert _ask(server, path)[0] == 403


def test_two_starts_have_two_keys(tmp_path):
    keys = set()
    for _ in range(2):
        session = GuiSession(state_dir=tmp_path)
        server = serve(session, port=0, open_browser=False, block=False)
        keys.add(server.key.value)
        server.shutdown()
        session.close()
    assert len(keys) == 2 and min(map(len, keys)) >= 22  # 128 bits in base 64


def test_the_key_is_written_in_the_private_record_and_nowhere_else(window, tmp_path, capsys,
                                                                   monkeypatch):
    """The project's folder is read by other people, and so are a run's files."""
    monkeypatch.setenv("RIETX_TELEMETRY", "1")
    session, server, state = window
    live = attach(state_dir=state)
    copy = live.copy_project()
    path = next(r.path for r in copy.parameters() if r.refinable and not r.vary)
    copy.refinement.set_vary([path], True)
    live.propose(copy, "why", title="A try")
    _ask(server, "/api/run", "POST", Authorization=f"Bearer {server.key.value}")
    if session._worker is not None:
        session._worker.join(120)
    session.project_save()
    key = server.key.value
    holders = [p.relative_to(state) for folder in (tmp_path, session.project.path, copy.path)
               for p in folder.rglob("*") if p.is_file() and key.encode() in p.read_bytes()]
    assert set(map(str, holders)) == {os.path.join(SERVERS_DIR_NAME, f"{os.getpid()}.json")}
    assert key not in repr(live) + str(live) + repr(server.key) + repr(session.project)
    out, err = capsys.readouterr()
    assert key not in err and out.count(key) <= 1  # the printed link


@pytest.mark.skipif(os.name != "nt", reason="Windows reads an access list, not a mode")
def test_the_records_folder_is_the_owners_on_windows(window):
    _, _, state = window
    listed = subprocess.run(["icacls", str(state / SERVERS_DIR_NAME)], capture_output=True,
                            text=True, check=True).stdout
    assert not [name for name in ("Everyone", "BUILTIN\\Users", "Authenticated Users")
                if name in listed], listed
