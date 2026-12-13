"""Archived projects (Kea 1.56): kept to read on the hub. The last published site, its comments and page versions
stay; every page says it is archived; nothing can be commented, signed, harvested or published, by the site, the
agent API, the MCP link or the Kea2 page; the lease still works. The front page lists them under Archive."""
import hashlib
import re

from starlette.testclient import TestClient

from kea.feedback import hub, mcp

from test_hub import SITE, agent_headers, demo, kea2_hub, make_bundle  # noqa: F401  (fixture)
from test_mcp import call, published


def publish_demo(the_hub, secrets) -> TestClient:
    client = TestClient(hub.HubApp(the_hub), base_url="https://testserver")
    archive = make_bundle(SITE)
    answer = client.post("/p/demo/hub/publish", content=archive,
                         headers={**agent_headers(secrets["key"]), "X-Kea-Sha256": hashlib.sha256(archive).hexdigest()})
    assert answer.status_code == 200, answer.text
    return client


def test_an_archived_site_reads_but_takes_nothing(demo, capsys):
    the_hub, secrets = demo
    client = publish_demo(the_hub, secrets)
    client.post("/p/demo/login", data={"password": secrets["site_password"], "name": "Ann", "next": "/"})
    assert client.post("/p/demo/api/threads", json={"page": "x:r-a", "text": "before"}).status_code == 200
    assert "kea-archived" not in client.get("/p/demo/").text
    assert hub.main(["--dir", str(the_hub.folder), "archive", "demo"]) == 0
    assert "archived on 20" in capsys.readouterr().out
    page = client.get("/p/demo/", headers={"If-None-Match": "anything"})
    assert page.status_code == 200 and "home" in page.text and "kea-archived" in page.text
    assert page.text.index("<body>") < page.text.index("Archived 20") < page.text.index("home")
    threads = client.get("/p/demo/api/threads?page=x:r-a").json()
    assert [thread["text"] for thread in threads["threads"]] == ["before"] and threads["can_write"] is False
    status = client.get("/p/demo/api/status").json()
    assert status["archived"] == the_hub.archived_on("demo") and status["can_steer"] is False
    refused = client.post("/p/demo/api/threads", json={"page": "x:r-a", "text": "after"})
    assert refused.status_code == 403 and refused.json()["read_only"] is True and "archived" in refused.json()["error"]
    assert client.post("/p/demo/api/cycle/harvest").status_code == 403
    assert client.get("/p/demo/files/data/small.tsv").text.startswith("a\tb")         # data files stay
    # the agent: the lease still works (one agent per project), nothing else that writes
    key = secrets["key"]
    assert client.post("/p/demo/hub/lease", headers=agent_headers(key), json={"host": "h"}).status_code == 200
    archive = make_bundle(SITE)
    again = client.post("/p/demo/hub/publish", content=archive,
                        headers={**agent_headers(key), "X-Kea-Sha256": hashlib.sha256(archive).hexdigest()})
    assert again.status_code == 403 and "archived" in again.json()["error"]
    assert client.post("/p/demo/hub/events", headers=agent_headers(key),
                       json={"log": "events", "event": {"type": "reply", "text": "x"}}).status_code == 403
    assert client.get("/p/demo/hub/log", headers=agent_headers(key)).status_code == 200
    # opened again: as before
    assert hub.main(["--dir", str(the_hub.folder), "archive", "demo", "--undo"]) == 0
    assert "kea-archived" not in client.get("/p/demo/").text
    assert client.post("/p/demo/api/threads", json={"page": "x:r-a", "text": "after"}).status_code == 200


def test_the_voice_link_reads_an_archived_project_and_says_so(tmp_path):
    the_hub, client = published(tmp_path)
    token, _ = mcp.Links(the_hub.folder).add("phone", True, 30, name="Mark", projects=["demo"])
    the_hub.set_archived("demo", True)
    listed, _ = call(client, token, "list_projects")
    assert "archived on " in listed and "read only" in listed
    overview, failed = call(client, token, "overview", project="demo")
    assert not failed and "Archived on " in overview and "Review cycle" not in overview
    answer, failed = call(client, token, "comment", project="demo", page="Q1", text="still?")
    assert failed and "archived" in answer
    answer, failed = call(client, token, "start_harvest", project="demo")
    assert failed and "archived" in answer


def test_an_archived_kea2_project_queues_nothing_and_sits_under_archive(demo, monkeypatch):
    the_hub, apex, secrets = kea2_hub(demo, monkeypatch, role="pi")
    the_hub.set_archived("demo", True)
    front = apex.get("/").text
    assert "<h2>Archive</h2>" in front and "Your projects" not in front and "href='/kea2/demo/traj2'" in front
    assert "archived on " in front
    text = apex.get("/kea2/demo/traj2").text
    token = re.search(r"name='token' value='([^']+)'", text).group(1)
    reply = apex.post("/kea2/demo/traj2/act", data={"token": token, "kind": "agreed", "node": "I1"},
                      follow_redirects=False)
    assert "archived" in apex.get(reply.headers["location"]).text
    pulled = apex.get("/p/demo/hub/kea2/actions?name=traj2&from=0", headers=agent_headers(secrets["key"])).json()
    assert pulled["actions"] == []
    assert apex.post("/p/demo/hub/kea2/state", headers=agent_headers(secrets["key"]),
                     json={"name": "traj2", "state": {"title": "x"}}).status_code == 403
