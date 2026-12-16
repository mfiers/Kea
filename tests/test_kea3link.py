"""Kea3 through the hub's MCP link (feedback/kea3link.py): the hub offers Kea3's tools as kea3_*, forwards each
call to Kea3 with its token, fills in who is speaking from the link, and keeps read-only links reading."""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
import yaml
from starlette.testclient import TestClient

from kea.feedback import hub, kea3link, mcp

from test_hub import demo  # noqa: F401  (fixture)
from test_mcp import call, rpc

TOKEN = "s3cret-token"
UPSTREAM_TOOLS = [
    {"name": "brief", "description": "Start here.", "inputSchema": {"type": "object", "properties": {
        "person": {"type": "string"}}}},
    {"name": "show", "description": "A node.", "inputSchema": {"type": "object", "properties": {
        "node_id": {"type": "string"}}, "required": ["node_id"]}},
    {"name": "add", "description": "Add a node.", "inputSchema": {"type": "object", "properties": {
        "kind": {"type": "string"}, "title": {"type": "string"}, "person": {"type": "string"},
        "quote": {"type": "string"}, "via": {"type": "string"}}, "required": ["kind", "title"]}},
    {"name": "react", "description": "A reaction.", "inputSchema": {"type": "object", "properties": {
        "node_id": {"type": "string"}, "kind": {"type": "string"}, "person": {"type": "string"},
        "text": {"type": "string"}, "via": {"type": "string"}}, "required": ["node_id", "kind", "person"]}},
    {"name": "save_conversation", "description": "Save the conversation.", "inputSchema": {"type": "object", "properties": {
        "title": {"type": "string"}, "text": {"type": "string"}, "person": {"type": "string"}, "part": {"type": "integer"},
        "parts": {"type": "integer"}, "chat_id": {"type": "string"}, "via": {"type": "string"}},
        "required": ["title", "text", "person"]}},
    {"name": "upload_link", "description": "An upload link.", "inputSchema": {"type": "object", "properties": {
        "node": {"type": "string"}, "name": {"type": "string"}, "size": {"type": "integer"},
        "sha256": {"type": "string"}}, "required": ["node", "name", "size", "sha256"]}},
    {"name": "query_promise", "description": "Rows.", "inputSchema": {"type": "object", "properties": {
        "promise_id": {"type": "string"}, "write_to_graph": {"type": "boolean"}}, "required": ["promise_id"]}},
]


SKILL_MD = b"---\nname: kea\ndescription: Work in Kea.\nmetadata:\n  version: \"1.0.0\"\n---\n# Kea\n"
SKILL_ZIP = b"PK\x03\x04 not really a zip"
SKILL_FILES = {"/skill/kea.zip": (SKILL_ZIP, "application/zip"), "/skill/kea/SKILL.md": (SKILL_MD, "text/markdown")}
SKILLS = [{"name": "kea", "version": "1.0.0", "description": "Work in Kea <b>.", "bytes": len(SKILL_MD),
           "sha256": __import__("hashlib").sha256(SKILL_MD).hexdigest(), "zip_bytes": len(SKILL_ZIP),
           "zip_sha256": __import__("hashlib").sha256(SKILL_ZIP).hexdigest()},
          {"name": "../etc", "version": "9", "description": "a name the hub refuses"}]
UPLOAD_TICKET = "t" * 32
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100
FILES = {"/file/A1": (PNG, "image/png", "f.png"), "/file/A2": (b"<html><script>x</script>", "text/html", "x.html")}


class FakeKea3(BaseHTTPRequestHandler):
    received: list = []
    uploads: list = []
    actions: list = []

    def do_POST(self):
        if self.headers.get("Authorization") != f"Bearer {TOKEN}":
            self.send_response(401)
            self.end_headers()
            return
        message = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path == "/job-action":                      # Kea3 0.14: the job panel's actions
            FakeKea3.actions.append(message)
            good = message.get("action") in ("release", "answer", "stop")
            answer = {"ok": good, "text": f"{message.get('job_id')} for P2: done" if good else "not for this job"}
            body = json.dumps(answer).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if message["method"] == "tools/list":
            result = {"tools": UPSTREAM_TOOLS}
        else:
            params = message["params"]
            FakeKea3.received.append(params)
            if params["name"] == "upload_link":
                result = {"content": [{"type": "text", "text": "curl -sS --fail -T 'f.png' "
                                       f"'KEA3_UPLOAD_BASE/upload/{UPLOAD_TICKET}'"}], "isError": False}
            elif params["name"] == "show" and params["arguments"].get("node_id") == "Z9":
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

    def do_PUT(self):
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        good = self.headers.get("Authorization") == f"Bearer {TOKEN}" and self.path == f"/upload/{UPLOAD_TICKET}"
        FakeKea3.uploads.append(body)
        answer = (b"attached: A1 f.png" if good and body == PNG else b"the file differs") if good else b"unknown"
        self.send_response(200 if good and body == PNG else 400)
        self.send_header("Content-Length", str(len(answer)))
        self.end_headers()
        self.wfile.write(answer)

    def do_GET(self):
        if self.headers.get("Authorization") != f"Bearer {TOKEN}":
            self.send_response(401)
            self.end_headers()
            return
        if self.path in FILES:
            data, media_type, name = FILES[self.path]
            self.send_response(200)
            self.send_header("Content-Type", media_type)
            self.send_header("X-Kea3-Name", name)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        if self.path in SKILL_FILES:                       # Kea3 0.17: the skills the hub publishes
            data, media_type = SKILL_FILES[self.path]
            self.send_response(200)
            self.send_header("Content-Type", media_type)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        known = {"/graph.json": GRAPH, "/conversation/chat-1.json": CHAT, "/jobs.json": JOBS,
                 "/skills.json": {"skills": SKILLS}}
        body = json.dumps(known.get(self.path, {"error": "no such conversation"})).encode()
        self.send_response(200 if self.path in known else 404)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


GRAPH = {"name": "Trajectories 3", "audience": "biologist",
         "nodes": [{"id": "Q1", "kind": "question", "title": "Does Braak stage go with PIT? </script><b>", "status": "open",
                    "entity": False, "tags": [], "weight": 2, "flags": ["open objections: X1"], "standing": "",
                    "label": "", "text": "## Q1 · Does Braak stage go with PIT?", "open": False,
                    "people": {"supporters": 1, "mean_level": 4, "rejects": 0, "stances": [{"person": "Josiah Carberry", "kind": "support", "level": 4}]}},
                   {"id": "kea:F26_PFC_2.0.0", "kind": "dataset", "title": "F26/PFC 2.0.0", "status": "open",
                    "entity": True, "tags": [], "weight": 0, "flags": [], "standing": "", "label": "",
                    "text": "kea:F26_PFC_2.0.0 (dataset)", "open": False}],
         "edges": [{"source": "Q1", "target": "kea:F26_PFC_2.0.0", "pred": "uses"}],
         "attention": [{"id": "Q1", "title": "Does Braak stage go with PIT?", "reasons": ["open objections: X1"]}],
         "promises": [],
         "conversations": [{"id": "chat-1", "title": "Plaques and microglia", "person": "Josiah Carberry",
                            "started": "2026-12-11T10:00:00Z", "characters": 5200, "complete": True,
                            "capture_status": "done", "counts": {"captured": 3, "partly": 1, "missing": 2, "distorted": 0},
                            "taken_up": False}]}
CHAT = {"id": "chat-1", "title": "Plaques and microglia", "person": "Josiah Carberry", "saved_by": "claude",
        "via": "hub", "started": "2026-12-11T10:00:00Z", "updated": "2026-12-11T10:20:00Z", "parts": 1,
        "expected_parts": 1, "complete": True, "nodes": ["Q1"],
        "text": "**Josiah Carberry:** is the donor the unit? <script>alert(1)</script>\n\n**Claude:** [add → P1]",
        "capture_status": "done", "capture_handled": None, "capture_note": "",
        "capture": {"summary": "Two points are missing.", "model": "claude-opus-5-5", "ended": "2026-12-11T10:25:00Z",
                    "points": [{"said": "the donor is the unit", "who": "Josiah Carberry", "kind": "premise",
                                "verdict": "missing", "nodes": [], "note": "no premise <b>"},
                               {"said": "Braak goes with PIT", "who": "Claude", "kind": "question", "verdict": "captured",
                                "nodes": ["Q1"], "note": ""}]},
        "report": ""}


JOBS = {"jobs": [{"id": "job-2", "node": "P2", "node_title": "Quality and PIT <b>", "state": "waiting_person",
                  "state_words": "waits for an answer from a person", "reason": "Which layer? <script>x</script>",
                  "worker": "worker-1", "attempt": 1, "requested_by": "Mark Fiers", "created": "2026-12-15T08:00:00Z",
                  "updated": "2026-12-15T08:10:00Z", "rerun_of": "", "datasets": ["F26/AAA"], "note": "astrocytes only",
                  "result": "", "estimate_hours": None, "answers": [], "actions": ["answer", "stop"]},
                 {"id": "job-1", "node": "P1", "node_title": "E13", "state": "done", "state_words": "done",
                  "reason": "", "worker": "worker-1", "attempt": 1, "requested_by": "Mark Fiers",
                  "created": "2026-12-14T22:00:00Z", "updated": "2026-12-14T22:08:00Z", "rerun_of": "",
                  "datasets": ["F26/AAA"], "note": "", "result": "R24", "estimate_hours": 0.1, "answers": [],
                  "actions": []}],
        "workers": [{"id": "worker-1", "kind": "analysis/single-cell", "status": "active", "repository": "code",
                     "limits": {"cores": 8}, "started_by": "Mark Fiers", "created": "2026-12-14T21:00:00Z"}],
        "datasets": [{"id": "F26/AAA", "title": "Astrocytes", "access": "personal"}]}


@pytest.fixture()
def upstream():
    server = HTTPServer(("127.0.0.1", 0), FakeKea3)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    FakeKea3.received = []
    FakeKea3.actions = []
    kea3link._caches.clear()
    kea3link._skills.update({"time": 0.0, "data": None, "graph": "", "files": {}})
    yield f"http://127.0.0.1:{server.server_address[1]}/mcp"
    server.shutdown()
    kea3link._caches.clear()
    kea3link._skills.update({"time": 0.0, "data": None, "graph": "", "files": {}})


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
    assert "Kea graph lab: Lab graph (your role: Director; the current graph" in text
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
    assert failed and "no access to a Kea graph" in text


def test_kea3_down_or_a_wrong_token_is_said_plainly(tmp_path, upstream):
    the_hub, client = setup(tmp_path, upstream, token="wrong")
    token, _ = mcp.Links(the_hub.folder).add("phone", True, 30, name="Mark Fiers", projects=["demo"])
    assert set(name for name in names(client, token) if name.startswith("kea3_")) == {"kea3_status"}
    text, _ = call(client, token, "kea3_status")
    assert "token" in text
    the_hub, client = setup(tmp_path / "down", "http://127.0.0.1:9/mcp")
    token, _ = mcp.Links(the_hub.folder).add("phone", True, 30, name="Mark Fiers", projects=["demo"])
    kea3link._caches["lab"] = {"tools": UPSTREAM_TOOLS, "time": 0.0, "error": ""}   # a list from before it went down
    assert "kea3_show" in names(client, token)
    text, failed = call(client, token, "kea3_show", node_id="Q1")
    assert failed and "cannot be reached" in text


def kea3_web(demo, monkeypatch, upstream, role="pi"):
    """The demo hub with ORCID sign-in, Kea3 configured for demo (role pi), and a signed-in reader with the role given."""
    from urllib.parse import parse_qs, urlsplit

    from test_hub import hub_with_orcid

    orcid = "0000-0002-1825-0097"
    the_hub, app, apex = hub_with_orcid(demo, monkeypatch, orcid)
    token_file = the_hub.folder / "kea3-token"
    token_file.write_text(TOKEN)
    (the_hub.folder / "kea3.yaml").write_text(yaml.safe_dump(
        {"url": upstream, "token_file": str(token_file), "project": "demo", "role": "pi", "title": "Lab graph"}))
    start = apex.get("/auth/login", follow_redirects=False)
    state = parse_qs(urlsplit(start.headers["location"]).query)["state"][0]
    apex.get("/auth/orcid/callback", params={"code": "c1", "state": state}, follow_redirects=False)
    if role:
        assert hub.main(["--dir", str(the_hub.folder), "users", "approve", orcid, role, "--project", "demo"]) == 0
    return the_hub, apex


def test_the_graph_page_shows_kea3_to_those_with_the_role(demo, monkeypatch, upstream):
    """/kea3: signed in with the role kea3.yaml names gets the graph, fetched live, laid out in lanes; the front page
    links to it; below the role, nothing; not signed in, the sign-in (Kea 1.47)."""
    the_hub, apex = kea3_web(demo, monkeypatch, upstream, role="reviewer")
    front = apex.get("/")                                       # below the role: the front page, no graph
    assert "Your projects" in front.text and "Lab graph" not in front.text and "id='kea3-data'" not in front.text
    assert apex.get("/kea3", follow_redirects=False).headers["location"] == "/"   # Kea 1.56: the graph is the front page
    assert hub.main(["--dir", str(the_hub.folder), "users", "approve", "0000-0002-1825-0097", "pi", "--project",
                     "demo"]) == 0
    assert "href='https://lab.keahub.example/'>Lab graph</a>" in apex.get("/archive").text
    page = apex.get("/")
    assert page.status_code == 200 and page.headers["cache-control"] == "no-store"
    text = page.text
    assert ">Lab graph</h1>" in text and "1 nodes and 1 links" in text
    assert "</script><b>" not in text.split("id='kea3-data'>", 1)[1].split("</script>", 1)[0]   # data cannot end the script
    assert "<td class='why'>open objections: X1</td>" in text and "cytoscape" not in text
    assert "Needs a look · </span><span class='short'>⚑ </span>1" in text and "Conversations · 1" in text
    assert "id='k3-read' hidden" in text
    apex.cookies.clear()
    assert "id='kea3-data'" not in apex.get("/").text and "/auth/login" in apex.get("/").text   # signed out: the front page


def test_a_rating_or_comment_from_the_graph_page_is_the_signed_in_persons(demo, monkeypatch, upstream):
    """Support with a level, reject with a reason and comments go to Kea3 as the account's name, via web; they need
    the page's token; a missing level or reason comes back as a sentence (Kea 1.48)."""
    _, apex = kea3_web(demo, monkeypatch, upstream)
    page = apex.get("/kea3").text
    conf = json.loads(page.split("id='kea3-conf'>", 1)[1].split("</script>", 1)[0])
    token = conf["token"]
    assert conf["me"] == "Josiah Carberry" and conf["levels"]["1"] == "maybe"
    reply = apex.post("/kea3/react", json={"token": token, "node": "Q1", "kind": "support", "level": 4})
    assert reply.json() == {"ok": True, "text": "You support Q1: 4 of 5 (quite sure).", "id": None}
    assert FakeKea3.received[-1]["name"] == "react"
    assert FakeKea3.received[-1]["arguments"] == {"node_id": "Q1", "kind": "support", "person": "Josiah Carberry",
                                                  "text": "", "via": "web", "level": 4}
    reject = apex.post("/kea3/react", json={"token": token, "node": "Q1", "kind": "reject", "text": "Circular"}).json()
    assert reject["ok"] and FakeKea3.received[-1]["arguments"]["text"] == "Circular"
    assert apex.post("/kea3/react", json={"token": token, "node": "Q1", "kind": "comment", "text": "Why?"}).json()["ok"]
    for bad, says in (({"kind": "support"}, "level from 1"), ({"kind": "support", "level": 9}, "level from 1"),
                      ({"kind": "reject", "text": " "}, "say why"), ({"kind": "like"}, "unknown reaction")):
        answer = apex.post("/kea3/react", json={"token": token, "node": "Q1", **bad}).json()
        assert not answer["ok"] and says in answer["text"]
    forged = apex.post("/kea3/react", json={"token": "x", "node": "Q1", "kind": "support", "level": 3})
    assert forged.status_code == 403 and len(FakeKea3.received) == 3
    assert "anchor" not in FakeKea3.received[-1]["arguments"]


def test_a_note_on_one_passage_carries_its_words(demo, monkeypatch, upstream):
    """A note left on a passage of a node sends the passage's words as the anchor (Kea 1.49); a support never does."""
    _, apex = kea3_web(demo, monkeypatch, upstream)
    page = apex.get("/kea3").text
    token = json.loads(page.split("id='kea3-conf'>", 1)[1].split("</script>", 1)[0])["token"]
    words = "Braak stage  goes\nwith PIT " + "x" * 500
    answer = apex.post("/kea3/react", json={"token": token, "node": "Q1", "kind": "comment", "text": "Too strong",
                                            "anchor": words}).json()
    assert answer["ok"] and "changes that passage" in answer["text"]
    sent = FakeKea3.received[-1]["arguments"]
    assert sent["anchor"].startswith("Braak stage goes with PIT xx") and len(sent["anchor"]) == 400
    apex.post("/kea3/react", json={"token": token, "node": "Q1", "kind": "support", "level": 2, "anchor": "Braak"})
    assert "anchor" not in FakeKea3.received[-1]["arguments"]


def test_saved_conversations_and_their_check_are_on_the_hub(demo, monkeypatch, upstream):
    """/kea3/chats lists the conversations Claude saved, /kea3/chat/<id> shows one with its capture check; the log
    cannot inject HTML; an unknown one is a 404 (Kea 1.49)."""
    _, apex = kea3_web(demo, monkeypatch, upstream)
    listing = apex.get("/kea3/chats")
    assert listing.status_code == 200 and "href='/chat/chat-1'>Plaques and microglia</a>" in listing.text
    assert "<span class='v-missing'>2 missing</span>" in listing.text and "5 k characters" in listing.text
    page = apex.get("/kea3/chat/chat-1")
    assert page.status_code == 200 and "Two points are missing." in page.text
    assert "Missing from the graph · 1" in page.text and "no premise &lt;b&gt;" in page.text
    assert "<a href='/#Q1'>Q1</a>" in page.text and "<script>alert" not in page.text
    assert apex.get("/kea3/chat/chat-2").status_code == 404
    assert apex.get("/kea3/chat/../graph.json").status_code == 404
    apex.cookies.clear()
    assert apex.get("/g/lab/chat/chat-1", follow_redirects=False).headers["location"] == "https://lab.keahub.example/chat/chat-1"


def test_saving_a_conversation_through_the_link_is_the_link_persons(tmp_path, upstream):
    """kea3_save_conversation is a write tool; the hub fills in the person, whatever the caller says (Kea 1.49)."""
    the_hub, client = setup(tmp_path, upstream)
    token, _ = mcp.Links(the_hub.folder).add("phone", True, 30, name="Mark Fiers", projects=["demo"])
    tools = names(client, token)
    assert "person" not in tools["kea3_save_conversation"]["inputSchema"]["properties"]
    call(client, token, "kea3_save_conversation", title="Talk", text="**J:** hi", person="someone else")
    assert FakeKea3.received[-1]["arguments"]["person"] == "Mark Fiers"
    assert FakeKea3.received[-1]["arguments"]["via"] == "hub"
    reader, _ = mcp.Links(the_hub.folder).add("reader", False, 30, name="Mark Fiers", projects=["demo"])
    assert "kea3_save_conversation" not in names(client, reader)


def test_a_note_can_answer_a_note(demo, monkeypatch, upstream):
    """Kea 1.53: a reply names the comment or reject it answers (Kea3 0.6.2); only a note can answer, and the page says
    the reply went with the note."""
    _, apex = kea3_web(demo, monkeypatch, upstream)
    page = apex.get("/kea3").text
    token = json.loads(page.split("id='kea3-conf'>", 1)[1].split("</script>", 1)[0])["token"]
    answer = apex.post("/kea3/react", json={"token": token, "node": "Q1", "kind": "comment", "text": "Agreed",
                                            "reply_to": 7}).json()
    assert answer["ok"] and "Reply sent" in answer["text"]
    assert FakeKea3.received[-1]["arguments"]["reply_to"] == 7
    apex.post("/kea3/react", json={"token": token, "node": "Q1", "kind": "comment", "text": "New", "reply_to": None})
    assert "reply_to" not in FakeKea3.received[-1]["arguments"]
    for bad in ({"kind": "support", "level": 3, "reply_to": 7}, {"kind": "comment", "text": "x", "reply_to": "seven"},
                {"kind": "comment", "text": "x", "reply_to": -2}):
        refused = apex.post("/kea3/react", json={"token": token, "node": "Q1", **bad}).json()
        assert not refused["ok"] and refused["text"].startswith("Not sent:"), bad


def test_the_graph_page_works_from_the_keyboard_and_has_help(demo, monkeypatch, upstream):
    """Keys like Kea 1's graph (arrows, Space, /, ?, f) plus 1-5, r and c for ratings; the help overlay and the help
    page list them; node texts are rendered from Markdown with the hub's own copy of marked (Kea 1.48)."""
    _, apex = kea3_web(demo, monkeypatch, upstream)
    page = apex.get("/kea3").text
    for fragment in ("case 'ArrowRight': case 'd':", "case '1': case '2'", "case 'r':", "case '?':", "case '/':",
                     "case 'j':", "case 'c':", "id='k3-keys'", "<kbd>Enter</kbd>", "/kea3/marked.min.js",
                     "renderMarkdown(n.text)", "id='k3-notes'", "id='k3-selnote'"):
        assert fragment in page, fragment
    assert apex.get("/kea3/marked.min.js").headers["content-type"].startswith("text/javascript")
    apex.cookies.clear()
    help_page = apex.get("/kea3/help")
    assert help_page.status_code == 200 and "Rating a node" in help_page.text and "<kbd>r</kbd>" in help_page.text
    assert "<h2>Notes</h2>" in help_page.text and "<h2>Conversations</h2>" in help_page.text
    assert "A <b>probe</b> is a careful but exploratory analysis" in help_page.text      # Kea 1.51: probe and test


def test_the_page_opens_on_the_story_with_what_most_rests_on_first(demo, monkeypatch, upstream):
    """Kea 1.52: the story (a list: most relied on, questions and hypotheses with their tests, probes and results) is
    the first view, the graph a tab away (v); a line over it counts the kinds and the results' labels; it reads the
    reliance and plan fields Kea3 0.6.1 adds, and still works without them."""
    _, apex = kea3_web(demo, monkeypatch, upstream)
    page = apex.get("/kea3").text
    for fragment in ("id='k3-tree' role='tree'", "data-view='story' aria-selected='false'",
                     "id='k3-story' role='region' aria-label='The story' hidden", "<p class='lede'>1 question.</p>", "function storyKey(ev)", "case 'x':",
                     "case 'v':", "case 'u':", "n.relied_on_by || 0", "n.criteria", "without it, ",
                     "Most relied on", "role=\"treeitem\"", "aria-expanded"):
        assert fragment in page, fragment
    help_page = apex.get("/kea3/help").text
    assert "<h2>The story</h2>" in help_page and "<b>Most relied on</b>" in help_page and "<kbd>u</kbd>" in help_page


def test_the_reading_view_says_what_a_node_is_and_puts_its_links_beside_the_text(demo, monkeypatch, upstream):
    """Kea 1.53: W1 is a term (the letters come with the page and from Kea3 0.6.2); connections and objections leave
    the text for a column beside it; replies sit with the note they answer; C replies, i goes to the links."""
    _, apex = kea3_web(demo, monkeypatch, upstream)
    page = apex.get("/kea3").text
    conf = json.loads(page.split("id='kea3-conf'>", 1)[1].split("</script>", 1)[0])
    assert conf["kinds"]["term"]["letter"] == "W" and conf["kinds"]["probe"]["letter"] == "E"
    for fragment in ("id='k3-facts'", "function takeSections()", "function objectionsHtml(n)", "kindName(n)",
                     "data-reply=", "reply_to: replyTo || null", "case 'C':", "case 'i':"):
        assert fragment in page, fragment
    for fragment in ("id='k3-toc'", "id='k3-toc-button'", "function buildToc()", "case 't':", ".k3 .k-hypothesis{--k:#a23c9e}",
                     ".k3 .k-test{--k:", "sid ${kc(n)}"):
        assert fragment in page, fragment
    help_page = apex.get("/kea3/help").text
    assert "<b>Contents</b> lists the sections" in help_page
    assert "<h2 id='letters'>What the letters mean</h2>" in help_page
    assert "<tr><td><b>W</b></td><td>term</td>" in help_page and "<b>Reply</b> under a" in help_page


def test_the_story_line_counts_kinds_and_labels():
    from kea.feedback import kea3web

    nodes = [{"kind": "hypothesis"}, {"kind": "hypothesis"}, {"kind": "probe"}, {"kind": "test"},
             {"kind": "result", "label": "exploratory"}, {"kind": "result", "label": "a priori"},
             {"kind": "result", "label": ""}, {"kind": "objection", "open": True}, {"kind": "objection", "open": False},
             {"kind": "dataset", "entity": True}]
    assert kea3web._story_counts(nodes) == ("2 hypotheses · 1 test · 1 probe · 3 results (1 a priori, 2 exploratory) · "
                                            "1 open objection.")
    assert kea3web._story_counts([]) == ""


def test_the_page_script_parses():
    """The page's script is one long string in Python; a syntax error there would only show in a browser."""
    import shutil
    import subprocess

    from kea.feedback import kea3web

    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    for script in (kea3web.SCRIPT, kea3web.CHAT_SCRIPT):
        result = subprocess.run([node, "--check", "-"], input=script, capture_output=True, text=True, timeout=60)
        assert result.returncode == 0, result.stderr


def test_probes_and_tests_have_a_lane_and_a_colour():
    from kea.feedback import kea3web

    lanes = {kind: number for number, (_, kinds) in enumerate(kea3web.LANES) for kind in kinds}
    assert lanes["probe"] == lanes["test"] == lanes["survey"] and lanes["question"] < lanes["hypothesis"] < lanes["test"]
    assert kea3web.COLOURS["probe"] != kea3web.COLOURS["test"]
    assert "probes (exploratory analyses), tests (formal, planned ones)" in kea3link.INSTRUCTIONS


def test_the_graph_page_says_when_kea3_cannot_be_reached(demo, monkeypatch, upstream):
    the_hub, apex = kea3_web(demo, monkeypatch, "http://127.0.0.1:9/mcp")
    page = apex.get("/kea3")
    assert page.status_code == 503 and "cannot be reached" in page.text
    assert kea3link.graph_url({"url": "http://10.42.0.3:8733/mcp"}) == "http://10.42.0.3:8733/graph.json"


def test_the_instructions_leave_when_to_save_to_kea3():
    """When the chat agent saves the conversation is Kea3's setting (conversations.save), so the hub does not fix it."""
    assert "as the working rules in kea3_brief say" in kea3link.INSTRUCTIONS
    assert "when a working conversation ends" not in kea3link.INSTRUCTIONS



def test_a_file_goes_up_by_the_upload_link_and_is_shown_to_those_with_the_role(demo, monkeypatch, upstream):
    """kea3_upload_link answers with the hub's own address; PUT there goes to Kea3 without a session; /kea3/file/A<n>
    needs the role and serves figures inline, anything else as a download that cannot run (Kea 1.50)."""
    the_hub, apex = kea3_web(demo, monkeypatch, upstream)
    token, _ = mcp.Links(the_hub.folder).add("phone", True, 30, name="Mark Fiers", projects=["demo"])
    client = TestClient(hub.HubApp(the_hub), base_url="https://testserver")
    answer = call(client, token, "kea3_upload_link", node="R1", name="f.png", size=len(PNG), sha256="a" * 64)
    url = f"https://lab.keahub.example/upload/{UPLOAD_TICKET}"
    assert url in answer[0] and not answer[1]
    anonymous = TestClient(hub.HubApp(the_hub), base_url="https://testserver")
    assert anonymous.put(f"/kea3/upload/{UPLOAD_TICKET}", content=PNG).text == "attached: A1 f.png"   # an old link
    assert anonymous.put(f"/g/lab/upload/{UPLOAD_TICKET}", content=PNG).text == "attached: A1 f.png"
    assert anonymous.put(f"/kea3/upload/{UPLOAD_TICKET}", content=b"x").status_code == 400
    assert anonymous.put("/kea3/upload/short", content=PNG).status_code == 404
    assert anonymous.put(f"/kea3/upload/{UPLOAD_TICKET}", content=b"x" * 2_000_001).status_code == 413
    assert anonymous.get("/g/lab/file/A1", follow_redirects=False).headers["location"] == "https://lab.keahub.example/file/A1"
    signed_out = TestClient(hub.HubApp(the_hub), base_url="https://lab.keahub.example").get("/file/A1", follow_redirects=False)
    assert signed_out.status_code == 303 and signed_out.headers["location"].startswith("https://keahub.example/auth/login?return=")
    figure = apex.get("/kea3/file/A1")
    assert figure.content == PNG and figure.headers["content-type"] == "image/png"
    assert figure.headers["content-disposition"].startswith("inline") and "sandbox" in figure.headers["content-security-policy"]
    other = apex.get("/kea3/file/A2")
    assert other.headers["content-type"] == "application/octet-stream" and other.headers["content-disposition"].startswith("attachment")
    assert apex.get("/kea3/file/A9").status_code == 404


def test_the_page_opens_on_the_claims_and_each_claim_opens_on_its_evidence(demo, monkeypatch, upstream):
    """Kea 1.55: no graph; the page opens on the claims (hypotheses, rivals together, a mark per test, probe or
    survey and its verdict, open objections by theme) and a claim opens on its evidence trail (#evidence/H1)."""
    _, apex = kea3_web(demo, monkeypatch, upstream)
    page = apex.get("/kea3").text
    for fragment in ("data-view='claims' aria-selected='true'", "id='k3-board' role='list'", "id='k3-themes'",
                     "id='k3-evidence' role='region'", "id='k3-trail'", "function renderBoard(", "function openEvidence(",
                     "function boardKey(ev)", "function evidenceKey(ev)", "'#evidence/'", "n.theme", "n.class",
                     "for Claude to fix", "rival of "):
        assert fragment in page, fragment
    for gone in ("cytoscape", "k3-stage", "data-view='graph'"):
        assert gone not in page, gone
    assert apex.get("/kea3/cytoscape.min.js").status_code == 404
    help_page = apex.get("/kea3/help").text
    assert "<h2>Claims</h2>" in help_page and "<h2>The graph</h2>" not in help_page


def test_the_job_panel_reads_for_everyone_and_acts_for_a_pi(demo, monkeypatch, upstream):
    """/jobs lists Kea3's jobs, what waits for a person, the workers and the datasets; a PI answers, releases and
    stops with the page's token, recorded as the account's name; a reviewer reads only (Kea 1.61)."""
    the_hub, apex = kea3_web(demo, monkeypatch, upstream, role="reviewer")
    settings = yaml.safe_load((the_hub.folder / "kea3.yaml").read_text())
    (the_hub.folder / "kea3.yaml").write_text(yaml.safe_dump({**settings, "role": "reviewer"}))  # reviewers may open it
    kea3link._caches.clear()
    graph = "https://lab.keahub.example"
    page = apex.get(f"{graph}/jobs")
    assert page.status_code == 200 and page.headers["cache-control"] == "no-store"
    assert "Waiting for a person · 1" in page.text and "Which layer? &lt;script&gt;" in page.text
    assert "<script>x</script>" not in page.text and "Quality and PIT &lt;b&gt;" in page.text
    assert "result <a href='/#R24'>R24</a>" in page.text and "analysis/single-cell" in page.text
    assert "data-job-action" not in page.text and "A PI or the director of this graph releases" in page.text
    token = json.loads(page.text.split("id='kea3-jobs'>", 1)[1].split("</script>", 1)[0])["token"]
    refused = apex.post(f"{graph}/job", json={"token": token, "job": "job-2", "action": "stop"})
    assert refused.status_code == 403 and not FakeKea3.actions
    assert hub.main(["--dir", str(the_hub.folder), "users", "approve", "0000-0002-1825-0097", "pi", "--project",
                     "demo"]) == 0
    page = apex.get(f"{graph}/jobs").text
    assert "data-job='job-2' data-job-action='answer'" in page and "data-job='job-1'" not in page
    assert "href='/jobs'>Jobs</a>" in apex.get(f"{graph}/").text
    token = json.loads(page.split("id='kea3-jobs'>", 1)[1].split("</script>", 1)[0])["token"]
    done = apex.post(f"{graph}/job", json={"token": token, "job": "job-2", "action": "answer", "text": "layer 2/3"})
    assert done.json() == {"ok": True, "text": "job-2 for P2: done"}
    assert FakeKea3.actions[-1] == {"job_id": "job-2", "action": "answer", "text": "layer 2/3", "person": "Josiah Carberry"}
    for bad, says in (({"action": "answer", "text": " "}, "write the answer"), ({"action": "delete"}, "unknown action"),
                      ({"action": "stop", "job": "../graph.json"}, "no such job")):
        answer = apex.post(f"{graph}/job", json={"token": token, "job": "job-2", **bad}).json()
        assert not answer["ok"] and says in answer["text"]
    assert len(FakeKea3.actions) == 1
    forged = apex.post(f"{graph}/job", json={"token": "x", "job": "job-2", "action": "stop"})
    assert forged.status_code == 403 and len(FakeKea3.actions) == 1
    assert apex.get(f"{graph}/job", follow_redirects=False).status_code == 303


def test_the_hub_publishes_the_skills_and_their_versions(tmp_path, upstream):
    """Mark, 16 December 2026: the hub keeps a copy of the skills and publishes their version numbers, so a skill can
    tell whether it is the latest (Kea 1.62). Readable without signing in; files are checked against their hash."""
    the_hub, client = setup(tmp_path, upstream)
    listed = client.get("/skills.json")
    assert listed.status_code == 200 and listed.headers["cache-control"] == "public, max-age=300"
    [kea] = listed.json()["skills"]                                     # the badly named one is left out
    assert kea["version"] == "1.0.0" and kea["zip"] == "https://kea.example.org/skills/kea.zip"
    assert kea["sha256"] == SKILLS[0]["sha256"] and listed.json()["checked"].endswith("Z")
    packed = client.get("/skills/kea.zip")
    assert packed.content == SKILL_ZIP and packed.headers["content-type"] == "application/zip"
    assert 'filename="kea-skill.zip"' in packed.headers["content-disposition"]
    assert client.get("/skills/kea/SKILL.md").content == SKILL_MD
    assert client.get("/skills/nope.zip").status_code == 404 and client.get("/skills/kea.tar").status_code == 404
    page = client.get("/skills")
    assert page.status_code == 200 and "<b>kea</b>" in page.text and "Work in Kea &lt;b&gt;." in page.text
    assert "href='/skills/kea.zip'" in page.text and "curl -fsSL https://kea.example.org/skills/kea.zip" in page.text
    # Kea down: the last copy is kept; with none at all, the page says why
    FakeKea3.received = []
    kea3link._skills["time"] = 0.0
    (the_hub.folder / "kea3.yaml").write_text(yaml.safe_dump({"url": "http://127.0.0.1:9/mcp", "token_file":
                                                              str(tmp_path / "kea3-token"), "title": "Lab graph"}))
    assert client.get("/skills.json").json()["skills"][0]["version"] == "1.0.0"
    kea3link._skills.update({"time": 0.0, "data": None, "graph": "", "files": {}})
    down = client.get("/skills")
    assert down.status_code == 503 and "No skill can be shown now" in down.text


def test_the_instructions_point_to_the_skill():
    assert "/skills" in kea3link.INSTRUCTIONS and "kea3_guide" in kea3link.INSTRUCTIONS
