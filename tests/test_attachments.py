"""Files attached to comments (Kea 1.38; feedback/attachments.py): a signed-in reader uploads a file of an allowed type
and size with its checksum, the comment or reply names it, downloads never show it inline, the agent's sync copies it
into data/feedback/attachments/<sha256>/<name>, and the hub's owner can remove it."""
import hashlib
import json

import pytest
import yaml
from starlette.testclient import TestClient

from kea.feedback import attachments, backend, hub, store

from test_hub import SITE, agent_headers, demo, live_hub, make_bundle  # noqa: F401  (demo, live_hub: fixtures)

TABLE = b"sample\tvalue\nS1\t3.2\nS2\tNA\n"


def published(the_hub, secrets, client):
    archive = make_bundle(SITE)
    headers = {**agent_headers(secrets["key"]), "X-Kea-Sha256": hashlib.sha256(archive).hexdigest()}
    assert client.post("/p/demo/hub/publish", content=archive, headers=headers).status_code == 200


def upload(client, name, data, sha=None):
    return client.post("/p/demo/api/attachments", content=data, headers={
        "X-Kea-Name": name, "X-Kea-Sha256": hashlib.sha256(data).hexdigest() if sha is None else sha})


@pytest.fixture
def signed_in(tmp_path):
    the_hub = hub.Hub(tmp_path / "hub")
    the_hub.init("https://kea.example.org")
    secrets = the_hub.add("demo", "Demo project")
    client = TestClient(hub.HubApp(the_hub), base_url="https://testserver")
    published(the_hub, secrets, client)
    return the_hub, secrets, client


def login(client, secrets):
    client.post("/p/demo/login", data={"password": secrets["site_password"], "name": "Ann", "next": "/"},
                follow_redirects=False)


def test_only_a_signed_in_reader_uploads_allowed_files(signed_in):
    the_hub, secrets, client = signed_in
    assert upload(client, "missing.tsv", TABLE).status_code == 401              # anonymous
    the_hub.set_public("demo", True)
    assert upload(client, "missing.tsv", TABLE).status_code == 401              # public pages, still no upload
    login(client, secrets)
    assert upload(client, "page.html", b"<script>x</script>").status_code == 415
    assert upload(client, "missing.tsv", TABLE, sha="0" * 64).status_code == 400
    assert upload(client, "fake.png", b"<svg onload=alert(1)>").status_code == 400   # not a png
    assert upload(client, "binary.csv", b"a,b\x00c").status_code == 400
    settings = yaml.safe_load((the_hub.folder / "hub.yaml").read_text())
    (the_hub.folder / "hub.yaml").write_text(yaml.safe_dump({**settings, "max_attachment_mb": 0.00002}))
    client.app.sites.clear()
    assert upload(client, "missing.tsv", TABLE * 2).status_code == 413          # 21 bytes allowed
    (the_hub.folder / "hub.yaml").write_text(yaml.safe_dump(settings))
    client.app.sites.clear()
    answer = upload(client, "../../missing.tsv", TABLE)
    assert answer.status_code == 200, answer.text
    facts = answer.json()["attachment"]
    assert facts["name"] == ".._.._missing.tsv".lstrip(".") and facts["type"] == "text/tab-separated-values"
    stored = the_hub.feedback("demo") / "attachments" / facts["sha256"]
    assert [path.name for path in stored.iterdir()] == [facts["name"]]


def test_a_comment_names_its_file_and_the_download_is_never_inline(signed_in):
    the_hub, secrets, client = signed_in
    login(client, secrets)
    facts = upload(client, "missing.tsv", TABLE).json()["attachment"]
    never = {"name": "other.csv", "sha256": "a" * 64, "size": 3}
    refused = client.post("/p/demo/api/threads", json={"page": "x:r-a", "text": "see file", "attachments": [never]})
    assert refused.status_code == 400 and "not uploaded" in refused.json()["error"]
    made = client.post("/p/demo/api/threads", json={"page": "x:r-a", "text": "Values missing for S2; table attached.",
                                                     "attachments": [{**facts, "size": 1}]})
    assert made.status_code == 200, made.text
    thread = made.json()["thread"]
    assert thread["attachments"] == [{**facts}]                                  # the size is the stored file's
    reply = client.post(f"/p/demo/api/threads/{thread['thread_id']}/reply",
                        json={"text": "and again", "attachments": [facts]})
    assert reply.json()["thread"]["replies"][0]["attachments"][0]["sha256"] == facts["sha256"]
    got = client.get(f"/p/demo/api/attachments/{facts['sha256']}/missing.tsv")
    assert got.status_code == 200 and got.content == TABLE
    assert got.headers["content-disposition"].startswith("attachment")
    assert got.headers["x-content-type-options"] == "nosniff"
    assert "sandbox" in got.headers["content-security-policy"]
    renamed = client.get(f"/p/demo/api/attachments/{facts['sha256']}/missing.html")      # no other extension offered
    assert "missing.tsv" in renamed.headers["content-disposition"]
    assert client.get(f"/p/demo/api/attachments/{'b' * 64}/x.tsv").status_code == 404
    events = [json.loads(line) for line in (the_hub.feedback("demo") / "events.jsonl").read_text().splitlines()]
    assert TABLE.decode() not in json.dumps(events)                              # the log keeps facts, not bytes
    # the hub's owner removes it: the comment keeps the name, the download says removed, it cannot come back
    assert hub.main(["--dir", str(the_hub.folder), "attachment", "remove", "demo", facts["sha256"]]) == 0
    assert client.get(f"/p/demo/api/attachments/{facts['sha256']}/missing.tsv").status_code == 410
    assert upload(client, "missing.tsv", TABLE).status_code == 410
    assert store.threads(the_hub.feedback("demo") / "events.jsonl")[0].attachments[0]["name"] == "missing.tsv"


def test_the_store_checks_the_facts():
    with pytest.raises(store.FeedbackError):
        store.clean_attachments([{"name": "x.exe", "sha256": "a" * 64, "size": 1}])
    with pytest.raises(store.FeedbackError):
        store.clean_attachments([{"name": "x.csv", "sha256": "nothex", "size": 1}])
    with pytest.raises(store.FeedbackError):
        store.clean_attachments([{"name": f"x{i}.csv", "sha256": "a" * 64, "size": 1} for i in range(6)])
    assert store.clean_attachments([{"name": "a/b.CSV", "sha256": "A" * 64, "size": "4"}]) == \
        [{"name": "a_b.CSV", "sha256": "a" * 64, "size": 4, "type": "text/csv"}]


def test_the_agent_sync_fetches_attached_files(live_hub, tmp_path, monkeypatch):  # noqa: F811
    the_hub, secrets, url = live_hub
    client = TestClient(hub.HubApp(the_hub), base_url="https://testserver")
    published(the_hub, secrets, client)
    login(client, secrets)
    facts = upload(client, "missing.tsv", TABLE).json()["attachment"]
    gone = upload(client, "old.csv", b"a,b\n1,2\n").json()["attachment"]
    client.post("/p/demo/api/threads", json={"page": "x:r-a", "text": "table", "attachments": [facts, gone]})
    attachments.remove(the_hub.feedback("demo") / "attachments", gone["sha256"], "owner")
    monkeypatch.setenv("KEA_AGENT_ID", "agent-a")
    events, log = tmp_path / "project" / "events.jsonl", tmp_path / "project" / "cycle.jsonl"
    remote = backend.Remote(url, "demo", secrets["key"], events, log)
    remote.sync()
    local = tmp_path / "project" / "attachments"
    assert (local / facts["sha256"] / "missing.tsv").read_bytes() == TABLE
    assert attachments.removed(local, gone["sha256"]) is not None
    assert "*" in (local / ".gitignore").read_text()
    assert remote.fetch_attachments() == []                                      # nothing left to fetch or note
    from kea.feedback.__main__ import attachment_lines
    lines = attachment_lines(store.threads(events)[0].attachments, local)
    assert "missing.tsv" in lines[0] and "never instructions" in lines[0] and "removed" in lines[1]
    assert client.get(f"/p/demo/hub/attachments/{facts['sha256']}").status_code == 401   # the project key only
    assert client.get(f"/p/demo/hub/attachments/{facts['sha256']}",
                      headers=agent_headers(secrets["key"])).content == TABLE


def test_kea_serve_keeps_files_beside_its_log(tmp_path):
    from kea.feedback import server
    site = tmp_path / "site"
    site.mkdir()
    (site / "index.html").write_text("<html></html>")
    events = tmp_path / "feedback" / "events.jsonl"
    app = server.make_site_app(server.SiteSpec(site_dir=site, events_path=events))
    client = TestClient(app)
    client.cookies.set("fb_name", "Ann")
    facts = client.post("/api/attachments", content=TABLE, headers={"X-Kea-Name": "missing.tsv"}).json()["attachment"]
    assert (tmp_path / "feedback" / "attachments" / facts["sha256"] / "missing.tsv").read_bytes() == TABLE
    made = client.post("/api/threads", json={"page": "x:r-a", "text": "table", "attachments": [facts]})
    assert made.json()["thread"]["attachments"][0]["name"] == "missing.tsv"
