#!/usr/bin/env python3
"""Bifrost edition: blackhole proxy for the network-isolated bundle smokes.

Every request — plain HTTP or CONNECT — gets a bare 403; nothing is ever
forwarded, so a client behind this proxy sees the network as unreachable
except for whatever bypasses the proxy via NO_PROXY (the smokes allow only
loopback, which the chat driver's mock provider listens on).

Usage: blackhole_proxy.py <port>   (binds 127.0.0.1, serves until killed)
"""
from __future__ import annotations

import http.server
import sys


class _Blackhole(http.server.BaseHTTPRequestHandler):
    def _deny(self) -> None:
        self.send_response(403)
        self.end_headers()

    do_CONNECT = do_GET = do_POST = do_PUT = do_DELETE = do_HEAD = do_OPTIONS = _deny

    def log_message(self, *args: object) -> None:
        pass


class _Proxy(http.server.ThreadingHTTPServer):
    # One idle TCP connect must never block the whole proxy for other clients.
    daemon_threads = True
    allow_reuse_address = True


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(f"usage: {argv[0]} <port>", file=sys.stderr)
        return 2
    _Proxy(("127.0.0.1", int(argv[1])), _Blackhole).serve_forever()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
