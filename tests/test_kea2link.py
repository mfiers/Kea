"""Kea2 projects on the hub (feedback/kea2link.py): the sync sends a snapshot and pulls the person's actions; the
MCP link reads the snapshot and queues actions only after a read-back with the current hash and a yes."""
from starlette.testclient import TestClient

from kea.feedback import hub, mcp

from test_hub import agent_headers
from test_mcp import call, rpc

STATE = {
    "title": "Trajectories, fresh", "people": ["mark"], "people_map": {"Mark Fiers": "mark"},
    "overview": {"mark": "Needs you: 1\n  T1: read back, waiting for Go", "": "Needs you: 1"},
    "claims": "H1 Donors with higher Braak stage have higher PIT\n  T1 donor order index: no result yet",
    "nodes": {"T1": {"id": "T1", "type": "test", "title": "Donor order index", "text": "T1 (test) Donor order index"},
              "H1": {"id": "H1", "type": "hypothesis", "title": "Higher stage, higher PIT", "text": "H1 …"}},
    "readbacks": {"T1": {"text": "Read-back for T1: …\nIf it comes out 0.72. Agreed?", "hash": "abc123"}},
}


def setup(tmp_path):
    the_hub = hub.Hub(tmp_path / "hub")
    the_hub.init("https://kea.example.org")
    secrets = the_hub.add("demo", "Demo project")
    client = TestClient(hub.HubApp(the_hub), base_url="https://testserver")
    headers = agent_headers(secrets["key"])
    assert client.post("/p/demo/hub/kea2/state", headers=headers,
                       json={"name": "traj2", "state": STATE}).status_code == 200
    return the_hub, client, headers


def test_sync_sends_a_snapshot_with_the_project_key_only(tmp_path):
    the_hub, client, headers = setup(tmp_path)
    assert client.post("/p/demo/hub/kea2/state", headers=agent_headers("wrong"),
                       json={"name": "traj2", "state": STATE}).status_code == 401
    assert client.post("/p/demo/hub/kea2/state", headers=headers,
                       json={"name": "../x", "state": STATE}).status_code == 400
    assert client.get("/p/demo/hub/kea2/actions?name=traj2&from=0", headers=headers).json() == {"actions": [],
                                                                                                "next": 0}


def test_voice_reads_back_gives_go_after_a_yes_and_hears_the_outcome(tmp_path):
    the_hub, client, headers = setup(tmp_path)
    token, _ = mcp.Links(the_hub.folder).add("phone", True, 30, name="Mark Fiers", projects=["demo"])
    tools = [t["name"] for t in rpc(client, token, "tools/list").json()["result"]["tools"]]
    assert {"kea2_overview", "kea2_readback", "kea2_go"} <= set(tools)
    text, failed = call(client, token, "kea2_projects")
    assert not failed and "traj2 (demo)" in text
    text, _ = call(client, token, "kea2_overview", project="traj2")
    assert "T1: read back, waiting for Go" in text
    text, _ = call(client, token, "kea2_readback", project="traj2", test="T1")
    assert "Agreed?" in text and "abc123" in text
    assert call(client, token, "kea2_go", project="traj2", test="T1", readback_hash="old", words="go")[1] is True
    text, failed = call(client, token, "kea2_go", project="traj2", test="T1", readback_hash="abc123", words="go")
    assert not failed and "Say yes" in text
    text, failed = call(client, token, "kea2_go", project="traj2", test="T1", readback_hash="abc123",
                        words="yes, go", confirmed=True)
    assert not failed and "queued as a2" in text
    pulled = client.get("/p/demo/hub/kea2/actions?name=traj2&from=0", headers=headers).json()
    kinds = [(a["type"], a.get("node"), a.get("hash"), a.get("words")) for a in pulled["actions"]]
    assert kinds == [("readback_heard", "T1", "abc123", None), ("go", "T1", "abc123", "yes, go")]
    assert pulled["actions"][1]["author"] == "Mark Fiers"
    assert client.post("/p/demo/hub/kea2/answer", headers=headers,
                       json={"name": "traj2", "id": "a2", "ok": True, "text": "review rv1 runs"}).status_code == 200
    text, _ = call(client, token, "kea2_overview", project="traj2")
    assert "a2 go T1 by Mark Fiers: done: review rv1 runs" in text


def test_a_read_only_link_and_a_stranger_cannot_act(tmp_path):
    the_hub, client, _ = setup(tmp_path)
    reader, _ = mcp.Links(the_hub.folder).add("ro", False, 30, name="Mark Fiers", projects=["demo"])
    tools = [t["name"] for t in rpc(client, reader, "tools/list").json()["result"]["tools"]]
    assert "kea2_overview" in tools and "kea2_go" not in tools
    stranger, _ = mcp.Links(the_hub.folder).add("x", True, 30, name="Anna Other", projects=["demo"])
    text, failed = call(client, stranger, "kea2_comment", project="traj2", node="T1", text="hi")
    assert failed and "not one of the people" in text


def test_kea2_folders_and_files_are_private_to_the_hub_user(tmp_path):
    import stat
    the_hub, client, headers = setup(tmp_path)
    token, _ = mcp.Links(the_hub.folder).add("phone", True, 30, name="Mark Fiers", projects=["demo"])
    call(client, token, "kea2_comment", project="traj2", node="T1", text="hi")
    base = tmp_path / "hub" / "projects" / "demo" / "feedback" / "kea2"
    for path in (base, base / "traj2"):
        assert stat.S_IMODE(path.stat().st_mode) == 0o700, path
    for path in (base / "traj2" / "state.json", base / "traj2" / "actions.jsonl"):
        assert stat.S_IMODE(path.stat().st_mode) == 0o600, path


def test_a_chat_with_the_older_tools_reads_and_acts_on_a_kea2_project(tmp_path):
    the_hub, client, headers = setup(tmp_path)
    token, _ = mcp.Links(the_hub.folder).add("phone", True, 30, name="Mark Fiers", projects=["demo"])
    text, failed = call(client, token, "list_projects")
    assert not failed and "traj2: Kea2 project" in text
    text, failed = call(client, token, "overview", project="traj2")
    assert not failed and "T1: read back, waiting for Go" in text
    text, failed = call(client, token, "get_page", project="traj2", page="T1")
    assert not failed and "Agreed?" in text and "abc123" in text
    text, failed = call(client, token, "search", project="traj2", query="order")
    assert not failed and text.startswith("T1")
    assert call(client, token, "sign_page", project="traj2", page="T1", version="old")[1] is True
    text, failed = call(client, token, "sign_page", project="traj2", page="T1", version="abc123")
    assert not failed and "Say yes" in text
    text, failed = call(client, token, "sign_page", project="traj2", page="T1", version="abc123", confirmed=True)
    assert not failed and "queued" in text
    text, failed = call(client, token, "comment", project="traj2", page="H1", text="what about age?")
    assert not failed and "queued" in text
    kinds = [a["type"] for a in client.get("/p/demo/hub/kea2/actions?name=traj2&from=0", headers=headers).json()["actions"]]
    assert kinds == ["readback_heard", "go", "comment"]
    text, failed = call(client, token, "overview", project="demo")     # the hub's own projects are unchanged
    assert "has no published pages" in text
