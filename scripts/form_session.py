"""jednorazovy mistni pristup ke schvalene uloze."""

import secrets
import sqlite3
import time
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any

from job_form import decode, form, page, result
from public_index import Document


def serve(selection: str, execute: Callable[[Document], Document]) -> None:
    schema = execute({"$bod": "form.v1"})
    content = form(selection, schema)
    path = "/" + secrets.token_urlsafe(32)
    deadline = time.monotonic() + 300
    finished = False
    succeeded = False

    class Handler(BaseHTTPRequestHandler):
        timeout = 4

        def log_message(self, format: str, *args: Any) -> None:
            pass

        def reply(self, code: int, body: bytes = b"") -> None:
            self.send_response(code)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "same-origin")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; "
                "frame-ancestors 'none'; form-action 'self'",
            )
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def allowed(self) -> bool:
            return (
                self.path == path
                and self.headers.get_all("Host") == [host]
                and time.monotonic() < deadline
            )

        def do_GET(self) -> None:
            if self.allowed():
                self.reply(200, content)
            else:
                self.reply(404)

        def do_POST(self) -> None:
            nonlocal finished, succeeded
            if (
                not self.allowed()
                or self.headers.get_all("Origin") != ["http://" + host]
                or self.headers.get_all("Content-Type")
                != ["application/x-www-form-urlencoded"]
                or "Transfer-Encoding" in self.headers
            ):
                self.reply(403)
                return
            try:
                (length,) = self.headers.get_all("Content-Length", [])
                size = int(length)
                if not 0 < size <= 65536:
                    raise ValueError
                body = self.rfile.read(size)
                if len(body) != size:
                    raise ValueError
                request = decode(schema, body)
            except ValueError:
                self.reply(
                    400,
                    page(
                        selection,
                        "<h1>Zkontrolujte zadání</h1>"
                        "<p>Vraťte se zpět a zadejte jen názvy bez hodnot.</p>",
                    ),
                )
                return
            finished = True
            try:
                response = result(selection, schema, execute(request))
            except (OSError, ValueError, TypeError, KeyError, sqlite3.Error):
                self.reply(
                    422,
                    page(
                        selection,
                        "<h1>Výsledek není k dispozici</h1>"
                        "<p>Zkontrolujte schválení modulu a jeho odpověď.</p>",
                    ),
                )
                return
            self.reply(200, response)
            succeeded = True

    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        server.timeout = 1
        host = f"127.0.0.1:{server.server_port}"
        print("Otevřete do pěti minut. Adresu nesdílejte.", flush=True)
        print(f"http://{host}{path}", flush=True)
        while not finished and time.monotonic() < deadline:
            server.handle_request()
    if not succeeded:
        raise ValueError("Úloha nebyla dokončena.")
