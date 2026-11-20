"""The Bifrost web client talks to both MCP gateways: Bifrost answers JSON, LiteLLM answers SSE."""
from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from plugins.web.bifrost.provider import BifrostMCPClient


def _serve(as_sse: bool):
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if "id" not in req:
                self.send_response(202)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            if req["method"] == "tools/list":
                result = {"tools": [{"name": "neuraldeep_search-web_search"}]}
            elif req["method"] == "tools/call":
                result = {"content": [{"type": "text", "text": req["params"]["name"]}]}
            else:
                result = {}
            body = json.dumps({"jsonrpc": "2.0", "id": req["id"], "result": result})
            if as_sse:
                payload, ctype = f"event: message\ndata: {body}\n\n", "text/event-stream"
            else:
                payload, ctype = body, "application/json"
            data = payload.encode()
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


@pytest.mark.parametrize("as_sse", [False, True], ids=["json", "sse"])
def test_tool_call_resolves_prefixed_name_on_either_transport(as_sse):
    server = _serve(as_sse)
    try:
        client = BifrostMCPClient(f"http://127.0.0.1:{server.server_port}", "sk-test")
        reply = client.call_tool("web_search", {"query": "x"})
    finally:
        server.shutdown()
    assert reply["result"]["content"][0]["text"] == "neuraldeep_search-web_search"
