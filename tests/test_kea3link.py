"""Kea3 through the hub's MCP link (feedback/kea3link.py): the hub offers Kea3's tools as kea3_*, forwards each
call to Kea3 with its token, fills in who is speaking from the link, and keeps read-only links reading."""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
import yaml
from starlette.testclient import TestClient

from kea.feedback import hub, kea3link, mcp

from test_mcp import call, rpc

TOKEN = "s3cret-token"
UPSTREAM_TOOLS = [
    {"name": "brief", "description": "Start here.", "inputSchema": {"type": "object", "properties": {}}},
    {"name": "show", "description": "A node.", "inputSchema": {"type": "object", "properties": {
        "node_id": {"type": "string"}}, "required": ["node_id"]}},
    {"name": "add", "description": "Add a node.", "inputSchema": {"type": "object", "properties": {
        "kind": {"type": "string"}, "title": {"type": "string"}, "person": {"type": "string"},
        "quote": {"type": "string"}, "via": {"type": "string"}}, "required": ["kind", "title"]}},
    {"name": "react", "description": "A reaction.", "inputSchema": {"type": "object", "properties": {
        "node_id": {"type": "string"}, "kind": {"type": "string"}, "person": {"type": "string"},
        "text": {"type": "string"}, "via": {"type": "string"}}, "required": ["node_id", "kind", "person"]}},
    {"name": "query_promise", "description": "Rows.", "inputSchema": {"type": "object", "properties": {
        "promise_id": {"type": "string"}, "write_to_graph": {"type": "boolean"}}, "required": ["promise_id"]}},
]


class FakeKea3(BaseHTTPRequestHandler):
    received: list = []

    def do_POST(self):
        if self.headers.get("Authorization") != f"Bearer {TOKEN}":
            self.send_response(401)
            self.end_headers()
            return
        message = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if message["method"] == "tools/list":
            result = {"tools": UPSTREAM_TOOLS}
        else:
            params = message["params"]
            FakeKea3.received.append(params)
            if params["name"] == "show" and params["arguments"].get("node_id") == "Z9":
                result = {"content": [{"type": "text", "text": "Error executing tool show: no node Z9"}], "isError": True}
            else:
                result = {"content": [{"type": "text", "text": "ok " + json.dumps(params["arguments"], sort_keys=True)}],
                          "isError": False}
        body = json.dumps({"jsonrpc": "2.0", "id": message["id"], "result": result}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


@pytest.fixture()
def upstream():
    server = HTTPServer(("127.0.0.1", 0), FakeKea3)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    FakeKea3.received = []
    kea3link._cache.update(tools=None, time=0.0, error="")
    yield f"http://127.0.0.1:{server.server_address[1]}/mcp"
    server.shutdown()
    kea3link._cache.update(tools=None, time=0.0, error="")


def setup(tmp_path, url, token=TOKEN, role="pi"):
    the_hub = hub.Hub(tmp_path / "hub")
    the_hub.init("https://kea.example.org")
    the_hub.add("demo", "Demo project")
    token_file = tmp_path / "kea3-token"
    token_file.write_text(token)
    (the_hub.folder / "kea3.yaml").write_text(yaml.safe_dump(
        {"url": url, "token_file": str(token_file), "project": "demo", "role": role, "title": "Lab graph"}))
    return the_hub, TestClient(hub.HubApp(the_hub), base_url="https://testserver")


def names(client, token):
    return {tool["name"]: tool for tool in rpc(client, token, "tools/list").json()["result"]["tools"]}


def test_no_kea3_tools_without_the_settings_file(tmp_path):
    the_hub = hub.Hub(tmp_path / "hub")
    the_hub.init("https://kea.example.org")
    the_hub.add("demo", "Demo project")
    client = TestClient(hub.HubApp(the_hub), base_url="https://testserver")
    token, _ = mcp.Links(the_hub.folder).add("phone", True, 30, name="Mark Fiers", projects=["demo"])
    assert not [name for name in names(client, token) if name.startswith("kea3_")]
    text, failed = call(client, token, "kea3_brief")
    assert failed and "not configured" in text


def test_a_signing_link_gets_every_tool_and_speaks_as_its_person(tmp_path, upstream):
    the_hub, client = setup(tmp_path, upstream)
    token, _ = mcp.Links(the_hub.folder).add("phone", True, 30, name="Mark Fiers", projects=["demo"])
    tools = names(client, token)
    assert {"kea3_brief", "kea3_show", "kea3_add", "kea3_react", "kea3_query_promise"} <= set(tools)
    assert "person" not in tools["kea3_add"]["inputSchema"]["properties"]
    assert "person" not in tools["kea3_react"]["inputSchema"]["required"]
    assert "fills in who is speaking" in tools["kea3_add"]["description"]
    text, failed = call(client, token, "list_projects")
    assert "Kea3: Lab graph" in text
    call(client, token, "kea3_add", kind="premise", title="Donor is the unit", quote="count donors")
    call(client, token, "kea3_add", kind="hypothesis", title="DAM rises", person="Somebody Else")
    call(client, token, "kea3_add", kind="caveat", title="Batch")
    call(client, token, "kea3_react", node_id="H1", kind="like", person="Somebody Else")
    sent = [params["arguments"] for params in FakeKea3.received]
    assert sent[0]["person"] == "Mark Fiers" and sent[0]["quote"] == "count donors" and sent[0]["via"] == "voice"
    assert sent[1]["person"] == "Mark Fiers"          # never the name the caller gave
    assert "person" not in sent[2]                    # no quote, no person: recorded as Claude's
    assert sent[3]["person"] == "Mark Fiers"
    text, failed = call(client, token, "kea3_show", node_id="Z9")
    assert failed and text == "no node Z9"


def test_a_read_only_link_reads_and_cannot_write(tmp_path, upstream):
    the_hub, client = setup(tmp_path, upstream)
    reader, _ = mcp.Links(the_hub.folder).add("ro", False, 30, name="Mark Fiers", projects=["demo"])
    tools = names(client, reader)
    assert "kea3_show" in tools and "kea3_add" not in tools and "kea3_react" not in tools
    assert "write_to_graph" not in tools["kea3_query_promise"]["inputSchema"]["properties"]
    text, failed = call(client, reader, "kea3_add", kind="caveat", title="x")
    assert failed and "reads only" in text
    call(client, reader, "kea3_query_promise", promise_id="A1", write_to_graph=True)
    assert FakeKea3.received[-1]["arguments"]["write_to_graph"] is False


def test_a_person_below_the_role_gets_no_kea3(tmp_path, upstream):
    the_hub, client = setup(tmp_path, upstream, role="director")
    the_hub.add("other", "Other project")
    token, _ = mcp.Links(the_hub.folder).add("x", True, 30, name="Anna Other", projects=["other"])
    assert not [name for name in names(client, token) if name.startswith("kea3_")]
    text, failed = call(client, token, "kea3_brief")
    assert failed and "may not use Kea3" in text


def test_kea3_down_or_a_wrong_token_is_said_plainly(tmp_path, upstream):
    the_hub, client = setup(tmp_path, upstream, token="wrong")
    token, _ = mcp.Links(the_hub.folder).add("phone", True, 30, name="Mark Fiers", projects=["demo"])
    assert set(name for name in names(client, token) if name.startswith("kea3_")) == {"kea3_status"}
    text, _ = call(client, token, "kea3_status")
    assert "token" in text
    the_hub, client = setup(tmp_path / "down", "http://127.0.0.1:9/mcp")
    token, _ = mcp.Links(the_hub.folder).add("phone", True, 30, name="Mark Fiers", projects=["demo"])
    kea3link._cache.update(tools=UPSTREAM_TOOLS, time=0.0, error="")   # a list from before it went down
    assert "kea3_show" in names(client, token)
    text, failed = call(client, token, "kea3_show", node_id="Q1")
    assert failed and "cannot be reached" in text
