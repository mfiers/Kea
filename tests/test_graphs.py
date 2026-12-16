"""Several Kea graphs on one hub (Kea 1.57): each at /g/<name>/, access per ORCID iD (auditor reads, reviewer also
rates and leaves notes, PI also works in it by chat, director also decides who has access, on the graph's Access page
or with `kea hub users role … --graph`); the voice link works in the person's current graph and overview switches it;
views (#name, Kea3 0.8/0.9) filter a graph; @mentions of the reader are listed for them."""
import copy
import re
from urllib.parse import parse_qs, urlsplit

import yaml
from starlette.testclient import TestClient

import test_kea3link
from kea.feedback import accounts, hub, kea3web, mcp

from test_hub import demo, hub_with_orcid  # noqa: F401  (fixture)
from test_kea3link import GRAPH, TOKEN, FakeKea3, upstream  # noqa: F401  (fixture)
from test_mcp import call, rpc

ANN = "0000-0002-1825-0097"        # signed in by hub_with_orcid as Josiah Carberry
BEA = "0000-0001-5109-3700"

VIEW_GRAPH = copy.deepcopy(GRAPH)
VIEW_GRAPH["views"] = ["s100", "traj", "traj/pit"]
VIEW_GRAPH["reserved"] = {"kea": "Kea's development session", "claude": "the chat agent"}
VIEW_GRAPH["nodes"][0]["views"] = ["traj/pit"]
VIEW_GRAPH["nodes"][0]["comments"] = [{"id": 7, "person": "Bea Smith", "text": "@josiah is this the right cohort?",
                                       "mentions": ["josiah"], "tags": [], "handled": "", "anchor": "", "time": "x"}]
VIEW_GRAPH["nodes"] += [
    {"id": "Q2", "kind": "question", "title": "Is S100B up?", "status": "open", "entity": False, "tags": [],
     "views": ["s100"], "weight": 0, "flags": [], "standing": "", "label": "", "text": "## Q2", "open": False},
    {"id": "P1", "kind": "premise", "title": "The donor is the unit", "status": "settled", "entity": False, "tags": [],
     "views": [], "weight": 0, "flags": [], "standing": "", "label": "", "text": "## P1", "open": False}]
VIEW_GRAPH["edges"] += [{"source": "Q1", "target": "P1", "pred": "assumes"}]


def two_graphs(the_hub, url):
    token_file = the_hub.folder / "kea3-token"
    token_file.write_text(TOKEN)
    (the_hub.folder / "kea3.yaml").write_text(yaml.safe_dump({"graphs": {
        "lab": {"url": url, "token_file": str(token_file), "title": "Fiers lab"},
        "s100": {"url": url, "token_file": str(token_file), "title": "S100 group"}}}))


def sign_in(app, monkeypatch, orcid, name):
    monkeypatch.setattr(accounts, "exchange_code", lambda code, redirect, conf: {"orcid": orcid, "name": name})
    client = TestClient(app, base_url="https://keahub.example")
    start = client.get("/auth/login", follow_redirects=False)
    state = parse_qs(urlsplit(start.headers["location"]).query)["state"][0]
    client.get("/auth/orcid/callback", params={"code": "c", "state": state}, follow_redirects=False)
    return client


def role(the_hub, orcid, graph, name):
    return hub.main(["--dir", str(the_hub.folder), "users", "role", orcid, name, "--graph", graph])


def token_of(page: str) -> str:
    return re.search(r'"token": "([^"]+)"', page).group(1)


def test_each_graph_has_its_own_people(demo, monkeypatch, upstream):
    the_hub, app, ann = hub_with_orcid(demo, monkeypatch, ANN)
    two_graphs(the_hub, upstream)
    start = ann.get("/auth/login", follow_redirects=False)
    state = parse_qs(urlsplit(start.headers["location"]).query)["state"][0]
    ann.get("/auth/orcid/callback", params={"code": "c", "state": state}, follow_redirects=False)
    # no role on any graph: the front page, and a graph says so (and its director sees who asked)
    assert "id='kea3-data'" not in ann.get("/").text
    refused = ann.get("/g/lab/")
    assert refused.status_code == 403 and "no access to Fiers lab" in refused.text and ANN in refused.text
    assert role(the_hub, ANN, "s100", "auditor") == 0
    # an auditor reads s100 (/ leads there), cannot rate or note, and still has no access to lab
    assert ann.get("/", follow_redirects=False).headers["location"] == "https://s100.keahub.example/"
    page = ann.get("/g/s100/").text
    assert ">S100 group</h1>" in page and "class='k3 ro'" in page and '"canReact": false' in page
    assert "href='/access'" not in page and "id='k3-graph'" not in page
    answer = ann.post("/g/s100/react", json={"token": token_of(page), "node": "Q1", "kind": "support", "level": 4})
    assert answer.status_code == 403 and "can read this graph" in answer.json()["text"]
    assert ann.get("/g/lab/").status_code == 403
    assert ann.get("/g/nope/").status_code == 404 and ann.get("/g/s100", follow_redirects=False).status_code == 308
    # a reviewer rates; the form is bound to its graph
    assert role(the_hub, ANN, "s100", "reviewer") == 0
    page = ann.get("/g/s100/").text
    sent = ann.post("/g/s100/react", json={"token": token_of(page), "node": "Q1", "kind": "support", "level": 4}).json()
    assert sent["ok"] and FakeKea3.received[-1]["arguments"]["person"] == "Josiah Carberry"
    assert role(the_hub, ANN, "lab", "reviewer") == 0
    crossed = ann.post("/g/lab/react", json={"token": token_of(page), "node": "Q1", "kind": "support", "level": 4})
    assert crossed.status_code == 403
    # two graphs: a menu switches; / opens the last one opened
    lab = ann.get("/g/lab/").text
    assert "id='k3-graph'" in lab and "<option value='https://s100.keahub.example/'>S100 group</option>" in lab
    top = lab.split("<header class='topbar'>", 1)[1].split("</header>", 1)[0]
    assert "id='k3-graph'" in top and "<h1 hidden" in lab  # in the hub's top bar (1.62), not in the graph's own bar
    chats = ann.get("/g/lab/chats").text.split("</header>", 1)[0]
    assert "<option value='https://s100.keahub.example/chats'>S100 group</option>" in chats
    assert ann.get("/", follow_redirects=False).headers["location"] == "https://lab.keahub.example/"
    front = ann.get("/archive").text
    assert "href='https://lab.keahub.example/'>Fiers lab</a>" in front and "href='https://s100.keahub.example/'>S100 group</a>" in front
    # the old addresses lead to the first graph
    assert ann.get("/kea3/chats", follow_redirects=False).headers["location"] == "https://lab.keahub.example/chats"
    # taken away
    assert role(the_hub, ANN, "lab", "none") == 0 and ann.get("/g/lab/").status_code == 403


def test_a_director_decides_who_has_access(demo, monkeypatch, upstream):
    the_hub, app, ann = hub_with_orcid(demo, monkeypatch, ANN)
    two_graphs(the_hub, upstream)
    bea = sign_in(app, monkeypatch, BEA, "Bea Smith")
    assert bea.get("/g/lab/").status_code == 403                      # Bea asked
    assert role(the_hub, ANN, "lab", "director") == 0
    ann = sign_in(app, monkeypatch, ANN, "Josiah Carberry")
    page = ann.get("/g/lab/").text
    assert "href='/access'>Access</a>" in page
    access = ann.get("/g/lab/access")
    assert access.status_code == 200 and "Asked for access · 1" in access.text and "Bea Smith" in access.text
    token = re.search(r"name='token' value='([^']+)'", access.text).group(1)
    done = ann.post("/g/lab/access", data={"token": token, "orcid": f"https://orcid.org/{BEA}", "role": "reviewer"})
    assert "Bea Smith: Reviewer." in done.text and "Asked for access" not in done.text
    assert bea.get("/g/lab/").status_code == 200 and bea.get("/g/s100/").status_code == 403
    assert bea.get("/g/lab/access").status_code == 403                 # only the director
    own = ann.post("/g/lab/access", data={"token": token, "orcid": ANN, "role": "none"})
    assert "cannot change your own role" in own.text
    forged = ann.post("/g/lab/access", data={"token": "x", "orcid": BEA, "role": "director"})
    assert "nothing was changed" in forged.text
    bad = ann.post("/g/lab/access", data={"token": token, "orcid": "1234", "role": "pi"})
    assert "not an ORCID iD" in bad.text
    ann.post("/g/lab/access", data={"token": token, "orcid": BEA, "role": "none"})
    assert bea.get("/g/lab/").status_code == 403
    # someone who never signed in can be added by iD; a blocked one cannot
    newcomer = "0000-0003-1415-9269"
    ann.post("/g/lab/access", data={"token": token, "orcid": newcomer, "role": "auditor"})
    book = accounts.Accounts(the_hub.folder)
    assert book.graph_role(newcomer, "lab") == "auditor"
    book.block(BEA)
    assert "blocked" in ann.post("/g/lab/access", data={"token": token, "orcid": BEA, "role": "pi"}).text


def test_the_voice_link_works_in_the_current_graph(demo, monkeypatch, upstream):
    the_hub, app, ann = hub_with_orcid(demo, monkeypatch, ANN)
    two_graphs(the_hub, upstream)
    assert role(the_hub, ANN, "lab", "pi") == 0 and role(the_hub, ANN, "s100", "reviewer") == 0
    token, _ = mcp.Links(the_hub.folder).add("phone", True, 30, orcid=ANN)
    client = TestClient(app, base_url="https://keahub.example")
    tools = {tool["name"] for tool in rpc(client, token, "tools/list").json()["result"]["tools"]}
    assert {"kea3_add", "kea3_react", "kea3_brief"} <= tools                  # lab (first) as PI
    listed, _ = call(client, token, "list_projects")
    assert "Kea graph lab: Fiers lab (your role: PI; the current graph" in listed
    assert "Kea graph s100: S100 group (your role: Reviewer; to work in it, call overview with project s100)" in listed
    call(client, token, "kea3_brief")
    assert FakeKea3.received[-1]["arguments"] == {"person": ANN}   # the brief names what mentions them (no name yet: the iD)
    switched, failed = call(client, token, "overview", project="s100")
    assert not failed and "s100 (S100 group) is now the current graph" in switched
    assert accounts.Accounts(the_hub.folder).current_graph(ANN) == "s100"
    refused, failed = call(client, token, "kea3_add", kind="caveat", title="Batch")
    assert failed and "Reviewer" in refused and "not change the graph" in refused
    answer, failed = call(client, token, "kea3_react", node_id="Q1", kind="comment", text="@kea the page is slow")
    assert not failed
    tools = {tool["name"] for tool in rpc(client, token, "tools/list").json()["result"]["tools"]}
    assert "kea3_react" in tools and "kea3_add" not in tools                  # a new chat in s100: a reviewer's tools
    answer, failed = call(client, token, "kea3_upload_link", node="R1", name="f.png", size=3, sha256="a" * 64)
    assert failed
    assert call(client, token, "overview", project="nope")[1]


def test_a_view_filters_the_graph_and_mentions_are_listed(demo, monkeypatch, upstream):
    monkeypatch.setattr(test_kea3link, "GRAPH", VIEW_GRAPH)
    the_hub, app, _ = hub_with_orcid(demo, monkeypatch, ANN)
    two_graphs(the_hub, upstream)
    assert role(the_hub, ANN, "lab", "reviewer") == 0
    ann = sign_in(app, monkeypatch, ANN, "Josiah Carberry")
    page = ann.get("/g/lab/").text
    assert "<option value='traj/pit'> #traj/pit</option>" in page and "id='k3-view'" in page
    assert "@ For you · 1" in page and "Bea Smith: @josiah is this the right cohort?" in page
    assert '"handles": ["josiah", "josiah-carberry"]' in page
    seen = ann.get("/g/lab/?view=traj").text
    data = re.search(r"id='kea3-data'>(.*?)</script>", seen, re.S).group(1)
    assert '"Q1"' in data and '"P1"' in data and '"Q2"' not in data      # the view, and the premise it uses
    assert "<option value='traj' selected>" in seen
    assert "<option value='traj' selected>" in ann.get("/g/lab/").text     # remembered
    assert '"Q2"' in re.search(r"id='kea3-data'>(.*?)</script>", ann.get("/g/lab/?view=").text, re.S).group(1)
    assert "<option value='' selected>All work</option>" in ann.get("/g/lab/").text
    assert "<option value='' selected>" in ann.get("/g/lab/?view=gone").text   # a view nobody carries any more


def test_views_and_handles_helpers():
    assert kea3web.handles_of("Ana Lucía Pérez") == ["ana", "ana-lucia-perez"]
    filtered = kea3web.in_view(VIEW_GRAPH, "traj")
    assert {node["id"] for node in filtered["nodes"]} == {"Q1", "P1", "kea:F26_PFC_2.0.0"}
    assert [item["id"] for item in filtered["attention"]] == ["Q1"]
    assert kea3web.in_view(VIEW_GRAPH, "tra")["nodes"] == []
    assert kea3web.in_view(VIEW_GRAPH, "") is VIEW_GRAPH
    rows = kea3web.for_you(VIEW_GRAPH, "Josiah Carberry")
    assert [row["id"] for row in rows] == ["Q1"]
    assert kea3web.for_you(VIEW_GRAPH, "Bea Smith") == []


def test_a_graph_has_its_own_subdomain_and_takes_over_an_archived_name(demo, monkeypatch, upstream):
    """Kea 1.58: each graph at https://<name>.<domain>/, signed in there through the apex (a code, then the graph's
    own cookie); /g/<name>/ leads there. A graph named like a project takes its subdomain: the project's site moves to
    <url>/p/<name>/ and its old page addresses lead there."""
    the_hub, app, _ = hub_with_orcid(demo, monkeypatch, ANN)
    token_file = the_hub.folder / "kea3-token"
    token_file.write_text(TOKEN)
    (the_hub.folder / "kea3.yaml").write_text(yaml.safe_dump({"graphs": {
        "fierslab": {"url": upstream, "token_file": str(token_file), "title": "Fiers lab"},
        "demo": {"url": upstream, "token_file": str(token_file), "title": "Demo graph"}}}))
    the_hub.set_archived("demo", True)
    assert role(the_hub, ANN, "fierslab", "pi") == 0
    ann = sign_in(app, monkeypatch, ANN, "Josiah Carberry")
    lab = TestClient(app, base_url="https://fierslab.keahub.example")
    first = lab.get("/", follow_redirects=False)                       # no cookie here yet: through the apex
    assert first.status_code == 303 and first.headers["location"].startswith("https://keahub.example/auth/login?return=")
    hop = ann.get(first.headers["location"], follow_redirects=False)    # the apex session: a one-time code
    assert hop.headers["location"].startswith("https://fierslab.keahub.example/auth/finish?code=")
    finish = lab.get(hop.headers["location"], follow_redirects=False)
    assert finish.status_code == 303 and "kea_account=" in finish.headers["set-cookie"]
    assert lab.get(hop.headers["location"]).status_code == 400          # a code works once
    page = lab.get("/").text
    assert ">Fiers lab</h1>" in page and '"base": ""' in page and "href='/chats'" in page
    assert lab.get("/kea3/marked.min.js").status_code == 200
    assert lab.get("/archive", follow_redirects=False).headers["location"] == "https://keahub.example/archive"
    assert lab.get("/nothing-here").status_code == 404
    assert ann.get("/g/fierslab/", follow_redirects=False).headers["location"] == "https://fierslab.keahub.example/"
    # the graph demo took the archived project's subdomain
    assert the_hub.displaced("demo") and the_hub.site_url("demo") == "https://keahub.example/p/demo"
    old = TestClient(app, base_url="https://demo.keahub.example").get("/index.html?x=1", follow_redirects=False)
    assert old.status_code == 308 and old.headers["location"] == "https://keahub.example/p/demo/index.html?x=1"
    archived = ann.get("/p/demo/", follow_redirects=False)
    assert archived.status_code != 308                                   # served here now, not sent to the subdomain
    no_role = TestClient(app, base_url="https://demo.keahub.example")
    hop = ann.get(no_role.get("/", follow_redirects=False).headers["location"])
    assert hop.status_code == 403 and "No access yet" in hop.text and "Demo graph" in hop.text
    # signing out on the graph signs out of the hub
    out = lab.get("/auth/logout", follow_redirects=False)
    assert out.headers["location"].startswith("https://keahub.example/auth/logout?return=")


def test_kea3_s_write_tools_need_a_writing_role():
    from kea.feedback import kea3link

    for name in ("unlink", "resolve_theme", "edit", "link"):
        assert not kea3link.tool_allowed(name, "auditor", True) and not kea3link.tool_allowed(name, "reviewer", True)
        assert kea3link.tool_allowed(name, "pi", True) and not kea3link.tool_allowed(name, "pi", False)
    assert kea3link.tool_allowed("context", "auditor", False)                # reading the discussion around a node
    for name in ("request_run", "job_action", "worker"):                     # Kea3 0.13: jobs
        assert not kea3link.tool_allowed(name, "reviewer", True) and kea3link.tool_allowed(name, "pi", True)
    assert kea3link.tool_allowed("jobs_overview", "auditor", False)
    # a tool the hub does not know writes, unless Kea3 marks it read-only
    assert not kea3link.tool_allowed("new_tool", "auditor", False, {"name": "new_tool"})
    assert not kea3link.tool_allowed("new_tool", "pi", False, {"annotations": {"readOnlyHint": False}})
    assert kea3link.tool_allowed("new_tool", "pi", True, {"annotations": {"readOnlyHint": False}})
    assert kea3link.tool_allowed("new_tool", "auditor", False, {"annotations": {"readOnlyHint": True}})
