"""The personal MCP link on a hub (feedback/mcp.py): only a known link opens it, the link's role limits it, pages and
their links are read from the published release, and a sign-off is one approve thread bound to the version read,
sent only with confirmed=true; a read-only link has no sign or comment tool."""
import hashlib
import json

from starlette.testclient import TestClient

from kea.feedback import hub, mcp, store

from test_hub import agent_headers, make_bundle

GRAPH = {"projects": ["x:home"], "nodes": [
    {"key": "x:home", "type": "experiment", "tag": "", "title": "The experiment", "short": "All of it.",
     "href": "x/home.html", "parent": None, "signed": True, "waiting": False, "held": False, "status": "open",
     "edges": []},
    {"key": "x:q-a", "type": "question", "tag": "Q1", "title": "Does it work?", "short": "One thing.",
     "href": "x/q-a.html", "parent": "x:home", "signed": False, "waiting": True, "held": False, "status": "open",
     "edges": [["relies_on", "x:p-a"]]},
    {"key": "x:p-a", "type": "premise", "tag": "P1", "title": "Data are fine", "short": "Assumed.",
     "href": "x/p-a.html", "parent": "x:home", "signed": True, "waiting": False, "held": False, "status": "open",
     "edges": []}]}
IDS = {"uid1": {"key": "x:q-a", "version": "v1q", "source": "doc/x/question/q-a.md"},
       "uid2": {"key": "x:p-a", "version": "v1p", "source": "doc/x/premise/p-a.md"},
       "uid0": {"key": "x:home", "version": "v1h", "source": "doc/x/experiment/home.md"}}


def published(tmp_path, extra: dict | None = None):
    the_hub = hub.Hub(tmp_path / "hub")
    the_hub.init("https://kea.example.org")
    secrets = the_hub.add("demo", "Demo project")
    the_hub.add("other", "Other")
    client = TestClient(hub.HubApp(the_hub), base_url="https://testserver")
    archive = make_bundle({"site/index.html": "<html></html>", "site/_graph.json": json.dumps(GRAPH),
                           "site/_ids.json": json.dumps(IDS), "meta.json": "{}",
                           "doc/x/question/q-a.md": "---\nid: q-a\n---\nWe ask whether it works.\n",
                           "site/x/q-a.html": "<html><section id='design-sign' class='kea-design' data-question='x:q-a' "
                                              "data-signs='x:p-a@v1p, x:q-a@v1q' data-count='2' "
                                              "data-label='Sign this design (2 pages)' data-after=''></section></html>",
                           "site/x/p-a.html": "<html>nothing to sign</html>",
                           "doc/x/premise/p-a.md": "---\nid: p-a\nprediction: counted once\n---\nText.\n", **(extra or {})})
    headers = {**agent_headers(secrets["key"]), "X-Kea-Sha256": hashlib.sha256(archive).hexdigest()}
    assert client.post("/p/demo/hub/lease", headers=agent_headers(secrets["key"]), json={"host": "h"}).status_code == 200
    assert client.post("/p/demo/hub/publish", content=archive, headers=headers).status_code == 200
    return the_hub, client


def rpc(client, token, method, params=None, ident=1):
    return client.post(f"/mcp/{token}", json={"jsonrpc": "2.0", "id": ident, "method": method, "params": params or {}})


def call(client, token, tool, **arguments):
    answer = rpc(client, token, "tools/call", {"name": tool, "arguments": arguments}).json()["result"]
    return answer["content"][0]["text"], answer["isError"]


def test_a_signing_link_reads_follows_and_signs_one_page_after_a_yes(tmp_path):
    the_hub, client = published(tmp_path)
    token, _ = mcp.Links(the_hub.folder).add("phone", True, 30, name="Mark", projects=["demo"])
    assert rpc(client, "wrong", "tools/list").status_code == 404
    started = rpc(client, token, "initialize", {"protocolVersion": "2025-06-18"}).json()["result"]
    assert started["protocolVersion"] == "2025-06-18" and "voice" in started["instructions"]
    assert client.post(f"/mcp/{token}", json={"jsonrpc": "2.0", "method": "notifications/initialized"}).status_code == 202
    names = [tool["name"] for tool in rpc(client, token, "tools/list").json()["result"]["tools"]]
    assert "sign_page" in names and "comment" in names
    text, _ = call(client, token, "list_projects")
    assert "demo" in text and "other" not in text
    assert call(client, token, "overview", project="other")[1] is True
    text, _ = call(client, token, "overview", project="demo")
    assert "Q1 (question): Does it work?" in text and "Waiting for a sign-off (1)" in text
    text, _ = call(client, token, "get_page", project="demo", page="q1")
    assert "Version: v1q" in text and "We ask whether it works." in text and "relies on P1" in text
    text, _ = call(client, token, "connections", project="demo", page="P1", direction="down")
    assert "Q1" in text
    text, _ = call(client, token, "path_between", project="demo", from_page="Q1", to_page="P1")
    assert "relies on" in text
    assert call(client, token, "sign_page", project="demo", page="Q1", version="old")[1] is True
    text, failed = call(client, token, "sign_page", project="demo", page="Q1", version="v1q")
    assert not failed and "About to sign" in text and store.threads(the_hub.feedback("demo") / "events.jsonl") == []
    text, failed = call(client, token, "sign_page", project="demo", page="Q1", version="v1q", confirmed=True)
    assert not failed and "Approved" in text
    threads = store.threads(the_hub.feedback("demo") / "events.jsonl")
    assert len(threads) == 1 and threads[0].tags == ["approve"] and threads[0].page_version == "v1q"
    assert threads[0].author == "Mark" and threads[0].page == "x:q-a"
    text, _ = call(client, token, "sign_page", project="demo", page="Q1", version="v1q", confirmed=True)
    assert "already in" in text and len(store.threads(the_hub.feedback("demo") / "events.jsonl")) == 1


def test_a_read_link_cannot_sign_and_the_token_is_not_kept(tmp_path):
    the_hub, client = published(tmp_path)
    token, entry = mcp.Links(the_hub.folder).add("", False, 30, name="Ann", projects=["demo"])
    assert token not in (the_hub.folder / "mcp_links.json").read_text()
    names = [tool["name"] for tool in rpc(client, token, "tools/list").json()["result"]["tools"]]
    assert "sign_page" not in names
    text, failed = call(client, token, "sign_page", project="demo", page="Q1", version="v1q", confirmed=True)
    assert failed and "reads only" in text
    assert mcp.Links(the_hub.folder).revoke(entry["id"])
    assert rpc(client, token, "tools/list").status_code == 404


def test_propose_discuss_the_plan_harvest_and_implement(tmp_path):
    from kea.feedback import cycle
    the_hub, client = published(tmp_path)
    token, _ = mcp.Links(the_hub.folder).add("phone", True, 30, name="Mark", projects=["demo"])
    events = the_hub.feedback("demo") / "events.jsonl"
    cycle_path = the_hub.feedback("demo") / "cycle.jsonl"
    text, failed = call(client, token, "propose", project="demo", page="P1", kind="hypothesis", text="It works.")
    assert failed and "question" in text and "Q1" in text            # a hypothesis goes on a question
    text, failed = call(client, token, "propose", project="demo", page="Q1", kind="hypothesis", text="It works.")
    assert not failed
    text, failed = call(client, token, "propose", project="demo", page="home", kind="question", text="Why?")
    assert not failed
    assert sorted(tag for thread in store.threads(events) for tag in thread.tags) == ["propose-hypothesis",
                                                                                     "propose-question"]
    text, _ = call(client, token, "get_plan", project="demo")
    assert "collecting comments" in text and "Open comments" in text
    assert call(client, token, "start_implementation", project="demo", confirmed=True)[1] is True   # not harvested
    text, _ = call(client, token, "start_harvest", project="demo")
    assert "About to" in text and cycle.state(cycle_path).state == "collecting"
    call(client, token, "start_harvest", project="demo", confirmed=True)
    assert cycle.state(cycle_path).state == "harvest-requested"
    cycle.append("plan-updated", "claude", cycle_path)
    text, failed = call(client, token, "comment", project="demo", page="plan", text="Do item 2 first.")
    assert not failed and any(thread.page.startswith("plan/cycle-") for thread in store.threads(events))
    call(client, token, "start_implementation", project="demo", confirmed=True)
    assert cycle.state(cycle_path).state == "implement-requested"
    assert call(client, token, "comment", project="demo", page="Q1", text="late")[1] is True       # paused


def test_a_reviewer_may_propose_but_not_press_harvest(tmp_path):
    from kea.feedback import accounts
    the_hub, client = published(tmp_path)
    accounts.Accounts(the_hub.folder).approve("0000-0002-1825-0097", "reviewer", "demo")
    token, _ = mcp.Links(the_hub.folder).add("", True, 30, orcid="0000-0002-1825-0097")
    assert call(client, token, "propose", project="demo", page="Q1", kind="step", text="Run it.")[1] is False
    text, failed = call(client, token, "start_harvest", project="demo", confirmed=True)
    assert failed and "PI" in text
    assert call(client, token, "sign_page", project="demo", page="Q1", version="v1q", confirmed=True)[1] is True


def test_one_questions_design_in_one_go_as_the_site_button(tmp_path):
    from kea.docsite import signing
    the_hub, client = published(tmp_path)
    token, _ = mcp.Links(the_hub.folder).add("phone", True, 30, name="Mark", projects=["demo"])
    events = the_hub.feedback("demo") / "events.jsonl"
    assert call(client, token, "sign_question_design", project="demo", page="P1")[1] is True       # not a question
    text, failed = call(client, token, "sign_question_design", project="demo", page="Q1")
    assert not failed and "2 pages" in text and "P1 (premise)" in text and store.threads(events) == []
    assert "- Q1 (question): Does it work? One thing. Relies on P1." in text            # summary and links
    assert "Assumed. Prediction: counted once" in text                         # from the source
    check = text.split("design_check=")[1].rstrip(".")
    assert call(client, token, "sign_question_design", project="demo", page="Q1", confirmed=True,
                design_check="00000000")[1] is True
    assert store.threads(events) == []
    text, failed = call(client, token, "sign_question_design", project="demo", page="Q1", confirmed=True,
                        design_check=check)
    assert not failed and "Approved the plan" in text
    thread = store.threads(events)[0]
    assert thread.page == "x:q-a" and thread.tags == ["approve"]
    assert signing.parse_signs(thread.text) == [("x:p-a", "v1p"), ("x:q-a", "v1q")]


def test_a_design_signed_in_one_go_shows_on_every_page_it_signs(tmp_path):
    """The batch thread sits on the question; each page in its Signs: line reads as approved (batch) in overview and
    get_page, and neither sign_page nor a second sign_question_design posts it again (bug report, 2026-11-29)."""
    the_hub, client = published(tmp_path)
    token, _ = mcp.Links(the_hub.folder).add("phone", True, 30, name="Mark", projects=["demo"])
    events = the_hub.feedback("demo") / "events.jsonl"
    text, _ = call(client, token, "sign_question_design", project="demo", page="Q1")
    check = text.split("design_check=")[1].rstrip(".")
    call(client, token, "sign_question_design", project="demo", page="Q1", confirmed=True, design_check=check)
    text, _ = call(client, token, "get_page", project="demo", page="P1")
    assert "approved with the design of Q1 (batch), waits for the harvest" in text
    text, _ = call(client, token, "get_page", project="demo", page="Q1")
    assert "approved with the design of Q1 (batch)" in text and "waits for a sign-off" not in text
    text, _ = call(client, token, "overview", project="demo")
    assert "Q1 (question): Does it work? — approved with the design of Q1 (batch)" in text
    text, _ = call(client, token, "sign_page", project="demo", page="Q1", version="v1q", confirmed=True)
    assert "already in" in text
    text, _ = call(client, token, "sign_question_design", project="demo", page="Q1", confirmed=True, design_check=check)
    assert "already approved" in text and len(store.threads(events)) == 1


def test_an_approval_answered_at_a_harvest_no_longer_counts_when_the_page_waits_again(tmp_path):
    """Bug report from trajectories, 2026-11-30: a batch approval of Q3's design was applied at an earlier harvest
    (Claude answered it: "Signed off in …"); the pages then changed and waited again, but the old thread still counted
    as pending, so sign_question_design said "already approved" and posted nothing, and the harvest signed nothing."""
    the_hub, client = published(tmp_path)
    token, _ = mcp.Links(the_hub.folder).add("phone", True, 30, name="Mark", projects=["demo"])
    events = the_hub.feedback("demo") / "events.jsonl"
    text, _ = call(client, token, "sign_question_design", project="demo", page="Q1")
    check = text.split("design_check=")[1].rstrip(".")
    call(client, token, "sign_question_design", project="demo", page="Q1", confirmed=True, design_check=check)
    [first] = store.threads(events)
    store.append_event({"type": "reply", "thread_id": first.thread_id, "author": "claude", "text": "Signed off in abc"},
                       events)
    store.append_event({"type": "status", "thread_id": first.thread_id, "author": "claude", "status": "answered"},
                       events)
    text, _ = call(client, token, "get_page", project="demo", page="Q1")
    assert "waits for a sign-off" in text and "approved with" not in text
    text, failed = call(client, token, "sign_question_design", project="demo", page="Q1", confirmed=True,
                        design_check=check)
    assert not failed and "Approved the plan" in text and len(store.threads(events)) == 2
    # an open approval of an earlier version does not count for the version read now
    pending = {"x:q-a": [{"author": "Mark", "batch": "", "level": "", "version": "v0q"}]}
    project = mcp.Project(the_hub, "demo")
    assert not project.approved_by("Mark", "x:q-a", "v1q", pending)
    assert project.approved_by("Mark", "x:q-a", "v0q", pending)


def test_every_site_action_and_mark_has_a_voice_counterpart_or_a_reason():
    """The MCP link keeps up with the workflows (Kea 1.41.3): a cycle action or tag added to the site without a tool
    (or a 'site only: why') fails here."""
    from kea.feedback import server, tags
    tools = {tool["name"] for tool in mcp.TOOLS}
    wanted = {f"cycle:{name}" for name in server.CYCLE_ACTIONS} | {f"tag:{tag['name']}" for tag in tags.DEFAULT_TAGS}
    assert wanted - set(mcp.SITE_ACTIONS) == set(), "add these to mcp.SITE_ACTIONS (a tool, or 'site only: why')"
    for action, answer in mcp.SITE_ACTIONS.items():
        if answer.startswith("site only:"):
            assert len(answer) > len("site only: ") + 10, action
            continue
        named = [name.strip() for name in answer.split(",")]
        assert set(named) <= tools, (action, named)
        tag = action.removeprefix("tag:")
        if "comment" in named:
            assert tag in mcp.COMMENT_KINDS.values(), action
        if "propose" in named:
            assert tag in mcp.PROPOSE.values(), action
    assert set(mcp.WRITE_TOOLS) <= tools


def test_presentations_by_voice_and_comments_with_a_mark(tmp_path):
    from kea.feedback import cycle
    listing = [{"deck": "talk", "title": "Lab talk", "status": "draft", "href": "presentations/talk/index.html",
                "slides": 2, "short": "", "date": "2026-12-04", "audience": "Lab",
                "list": [{"id": "title", "title": "Lab talk", "from": []},
                         {"id": "q-a", "title": "Does it work?", "from": ["x:q-a"]}]}]
    the_hub, client = published(tmp_path, {"site/_presentations.json": json.dumps(listing)})
    token, _ = mcp.Links(the_hub.folder).add("phone", True, 30, name="Mark", projects=["demo"])
    events = the_hub.feedback("demo") / "events.jsonl"
    cycle_path = the_hub.feedback("demo") / "cycle.jsonl"
    text, _ = call(client, token, "overview", project="demo")
    assert "Presentations: Lab talk (draft, 2 slides)" in text
    text, _ = call(client, token, "presentations", project="demo")
    assert "Lab talk (talk; draft, 2026-12-04, Lab; 2 slides)" in text and "2. Does it work? (from Q1)" in text
    assert not call(client, token, "add_to_presentation", project="demo", presentation="lab talk", page="P1",
                    note="Only the headline.")[1]
    text, failed = call(client, token, "change_slide", project="demo", presentation="talk", slide="2",
                        text="Shorter title.")
    assert not failed
    assert call(client, token, "change_slide", project="demo", presentation="talk", slide="9", text="x")[1] is True
    asked = {thread.page: thread for thread in store.threads(events)}
    assert asked["presentations/talk"].tags == ["slide"]
    assert asked["presentations/talk"].text.startswith("Slide from [[x:p-a]] · Data are fine\n\nOnly the headline.")
    assert asked["presentations/talk/q-a"].tags == ["slide-change"]
    text, _ = call(client, token, "presentations", project="demo", presentation="talk")
    assert "Asked, not built yet" in text and "Shorter title." in text
    # Build slides and a new presentation: read back first, then at once
    assert "About to" in call(client, token, "build_slides", project="demo", presentation="talk")[0]
    call(client, token, "build_slides", project="demo", presentation="talk", confirmed=True)
    assert "talk" in cycle.state(cycle_path).slides_requested
    assert call(client, token, "build_slides", project="demo", presentation="nope", confirmed=True)[1] is True
    call(client, token, "new_presentation", project="demo", text="Retreat, 10 min", confirmed=True)
    assert "new" in cycle.state(cycle_path).slides_requested
    assert [thread.tags for thread in store.threads(events) if thread.page == "presentations"] == [["new-deck"]]
    # the sorter's order on the hub is the order read out
    cycle.append("deck-order", "Mark", cycle_path, deck="talk", order="q-a,title")
    text, _ = call(client, token, "presentations", project="demo", presentation="talk")
    assert "1. Does it work?" in text
    # a comment with one of the site's marks; Cancel
    assert not call(client, token, "comment", project="demo", page="Q1", text="Why this?", kind="challenge")[1]
    assert [thread.tags for thread in store.threads(events) if thread.page == "x:q-a"] == [["challenge"]]
    assert call(client, token, "comment", project="demo", page="Q1", text="x", kind="nonsense")[1] is True
    assert call(client, token, "cancel_request", project="demo", confirmed=True)[1] is True     # nothing pressed
    call(client, token, "start_harvest", project="demo", confirmed=True)
    call(client, token, "cancel_request", project="demo", confirmed=True)
    assert cycle.state(cycle_path).state == "collecting"


def test_a_step_page_says_how_it_runs(tmp_path):
    graph = json.loads(json.dumps(GRAPH))
    graph["nodes"].append({"key": "x:s-a", "type": "step", "tag": "S1", "title": "Run it", "short": "Runs.",
                           "href": "x/s-a.html", "parent": "x:q-a", "signed": True, "waiting": False, "held": False,
                           "status": "done", "edges": []})
    page = ("<html><div class='run-line not-annotatable'><b>Runs:</b> <code>make out</code> · <b>Last run:</b> "
            "<a href='r.html'>2026-11-29 10:00</a> ✓ finished</div></html>")
    the_hub, client = published(tmp_path, {"site/_graph.json": json.dumps(graph), "site/x/s-a.html": page})
    token, _ = mcp.Links(the_hub.folder).add("phone", True, 30, name="Mark", projects=["demo"])
    text, _ = call(client, token, "get_page", project="demo", page="S1")
    assert "Runs: make out · Last run: 2026-11-29 10:00 ✓ finished" in text


def test_a_page_without_a_permanent_id_has_its_version_from_the_graph(tmp_path):
    """Bug report from trajectories, 2026-11-30: new pages without uid: had no entry in _ids.json, so get_page said
    "Version: ?" and sign_page refused every version. Since 1.41.9 the graph carries each page's version."""
    graph = json.loads(json.dumps(GRAPH))
    graph["nodes"].append({"key": "x:r-new", "type": "result", "tag": "R13", "title": "New", "short": "New.",
                           "href": "x/r-new.html", "parent": "x:q-a", "signed": False, "waiting": True, "held": False,
                           "status": "done", "edges": [], "version": "vnewresult"})
    the_hub, client = published(tmp_path, {"site/_graph.json": json.dumps(graph)})
    token, _ = mcp.Links(the_hub.folder).add("phone", True, 30, name="Mark", projects=["demo"])
    text, _ = call(client, token, "get_page", project="demo", page="R13")
    assert "Version: vnewresult" in text
    text, failed = call(client, token, "sign_page", project="demo", page="R13", version="vnewresult", confirmed=True)
    assert not failed and "Approved" in text
