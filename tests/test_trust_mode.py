"""Trust mode (Kea 1.42; signing.py, review.py): the owner signs a question's plan once and directs it with comments. An
edit made because the signer asked for it keeps the signature, marked "changed as asked" and shown on the page; the
pages built on it are not held; results, conclusions, a tested hypothesis and other people's comments never carry a
signature; and a step runs on such an edit only after an independent review has read it, with every problem fixed,
kept as a caveat or shown to be wrong."""
from __future__ import annotations

import subprocess
from pathlib import Path

from kea.docsite import graph, nodes, propagation, review, runs, signing
from kea.feedback import store

from test_graph import _page
from test_propagation import _sign
from test_runs import project_with_a_step

ASK = "S1 should also permute the donor labels, as a null"


def git(project: Path, *args: str) -> None:
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=project, check=True,
                   capture_output=True)


def trusted(tmp_path: Path, monkeypatch, trust_mode: str = "trust_mode: true\n") -> tuple[Path, Path]:
    """A project with a step to run, its whole plan signed by Mark, under pace: guided (and trust mode)."""
    doc = project_with_a_step(tmp_path, pace="guided")
    (tmp_path / "kea.yaml").write_text(f"title: T\npace: guided\n{trust_mode}")
    _sign(doc, "home", "p-a", "q-a", "h-a", "s-a")
    monkeypatch.setattr(nodes, "DOC", doc)
    monkeypatch.setattr(nodes, "PROJECT_ROOT", tmp_path)
    events = tmp_path / "data/feedback/events.jsonl"
    events.parent.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(store, "default_path", lambda: events)
    (tmp_path / ".gitignore").write_text(".env\ndata/feedback/\n")
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-qm", "signed")
    return doc, events


def comment(events: Path, author: str, text: str = ASK, page: str = "p:q-a", tags: list | None = None) -> str:
    store.append_event({"type": "create", "page": page, "author": author, "text": text, "tags": tags or []}, events)
    return store.threads(events)[-1].thread_id


def edit_step(tmp_path: Path, doc: Path) -> None:
    path = doc / "p/step/s-a.md"
    path.write_text(path.read_text().replace("short: Runs.", "short: Runs, with the donor labels permuted as a null."))
    git(tmp_path, "commit", "-qam", "S1 as asked")


def test_an_edit_the_signer_asked_for_keeps_the_signature_and_holds_nothing_below(tmp_path, monkeypatch, capsys):
    doc, events = trusted(tmp_path, monkeypatch)
    thread = comment(events, "Mark")
    edit_step(tmp_path, doc)
    tree = nodes.load_tree(doc)
    assert not graph.approved(tree.nodes["p:s-a"]) and tree.nodes["p:r-a"].held_by == []   # r-a was never signed
    assert signing.main(["s-a", "--asked", thread, "--because", "added the label permutation"]) == 0
    tree = nodes.load_tree(doc)
    step = tree.nodes["p:s-a"]
    [signature] = signing.signatures(step)
    assert graph.approved(step) and not step.waiting and signing.state(signature, step) == "asked"
    assert signature["asked"][0]["thread"] == thread and "permutation" in signing.describe(signature, step, tree)
    assert not any("kea change" in problem for problem in tree.problems)           # no change record needed
    notice = signing.asked_notice_html(tree, step, "")
    assert "Changed as asked" in notice and "Mark asked" in notice and "permuted" in notice   # the diff from git
    # a step built on it, signed: not held (it would be after kea change)
    _page(doc, "p/step/s-b.md", "id: s-b\ntype: step\ntitle: Plot\nshort: Plots.\nparent: q-a\nstatus: planned\n"
          "relations:\n  relies_on: [s-a]")
    _sign(doc, "s-b")
    path = doc / "p/step/s-a.md"
    path.write_text(path.read_text().replace("as a null.", "as a null, 1,000 times."))
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-qm", "S1 again")
    assert signing.main(["s-a", "--asked", thread, "--because", "1,000 permutations"]) == 0
    tree = nodes.load_tree(doc)
    below = tree.nodes["p:s-b"]
    assert graph.approved(below) and below.held_by == [] and below.upstream_changed == []
    assert len(signing.signatures(tree.nodes["p:s-a"])[0]["asked"]) == 2
    # a fresh Approve replaces the kept signature: read, no longer marked
    signing.add_signature(tree.nodes["p:s-a"], {"by": "Mark", "date": "2026-12-01", "how": "chat",
                                                "content": signing.content(tree.nodes["p:s-a"])})
    tree = nodes.load_tree(doc)
    assert signing.state(signing.signatures(tree.nodes["p:s-a"])[0], tree.nodes["p:s-a"]) == "current"
    assert signing.asked_notice_html(tree, tree.nodes["p:s-a"], "") == ""


def test_what_never_keeps_a_signature(tmp_path, monkeypatch, capsys):
    doc, events = trusted(tmp_path, monkeypatch)
    edit_step(tmp_path, doc)
    tree = nodes.load_tree(doc)
    step = tree.nodes["p:s-a"]
    threads = {thread.thread_id: thread for thread in store.threads(events)}

    def refused(author: str, text: str = ASK, page: str = "p:q-a", tags=None, node=step) -> str:
        thread_id = comment(events, author, text, page, tags)
        thread = {item.thread_id: item for item in store.threads(events)}[thread_id]
        signature = next((item for item in signing.signatures(node) if item.get("by") == author), None)
        return " ".join(signing.asked_refusals(nodes.load_tree(doc), node, thread, signature))

    assert threads == {}
    assert "only the signer's own comment" in refused("Bob")                       # someone else's comment
    assert "not a request for a change" in refused("Mark", tags=["approve"])
    assert "does not name S1" in refused("Mark", "Make the figure bigger", page="p:r-a")
    assert refused("Mark", "S1: permute") == ""                                    # named anywhere: fine
    _sign(doc, "r-a")
    result = nodes.load_tree(doc).nodes["p:r-a"]
    assert "signed again after a change" in refused("Mark", "R1 wording", page="p:r-a", node=result)
    # a tested hypothesis: a new, post hoc hypothesis, never an edit
    hypothesis = nodes.load_tree(doc).nodes["p:h-a"]
    path = doc / "p/step/s-a.md"
    path.write_text(path.read_text().replace("status: planned", "status: done"))
    assert "post hoc" in refused("Mark", "H1 should say down", node=nodes.load_tree(doc).nodes["p:h-a"])
    assert hypothesis is not None
    # trust mode off for this question (trust_mode: false on the question beats kea.yaml)
    question = doc / "p/question/q-a.md"
    question.write_text(question.read_text().replace("status: open", "status: open\ntrust_mode: false"))
    assert "Trust mode is off" in refused("Mark")
    tree = nodes.load_tree(doc)
    assert graph.approved(tree.nodes["p:q-a"])                                      # trust_mode: is not signed wording


def test_without_trust_mode_the_edit_waits_as_before(tmp_path, monkeypatch, capsys):
    doc, events = trusted(tmp_path, monkeypatch, trust_mode="")
    thread = comment(events, "Mark")
    edit_step(tmp_path, doc)
    assert signing.main(["s-a", "--asked", thread, "--because", "as asked"]) == 1
    assert "Trust mode is off" in capsys.readouterr().out
    assert nodes.load_tree(doc).nodes["p:s-a"].waiting


def test_a_step_runs_on_an_edit_asked_for_only_after_an_independent_review(tmp_path, monkeypatch, capsys):
    doc, events = trusted(tmp_path, monkeypatch)
    thread = comment(events, "Mark")
    edit_step(tmp_path, doc)
    assert signing.main(["s-a", "--asked", thread, "--because", "added the label permutation"]) == 0
    _page(doc, "p/caveat/w-a.md", "id: w-a\ntype: caveat\ntitle: Few donors\nshort: Three donors only.\nparent: q-a\n"
          "status: open\nrelations:\n  limits: [s-a]")
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-qm", "kept as asked; a caveat")
    tree = nodes.load_tree(doc)
    code = runs.run_step(tree, tree.nodes["p:s-a"], tmp_path, doc, out=lambda line: None)
    reasons = " ".join(runs.refusals(tree, tree.nodes["p:s-a"], tmp_path, "", ""))
    assert code == 3 and "no independent review has read it yet: S1" in reasons and "kea review Q1" in reasons
    assert [node.id for node in review.unreviewed(tree, doc, graph.design_of(tree, tree.nodes["p:s-a"]))] == ["s-a"]
    # the brief: the edit, the comment that asked for it, the wording signed, and the task
    assert review.main(["Q1"]) == 0
    brief = capsys.readouterr().out
    assert "biggest problems" in brief and ASK in brief and "As signed:" in brief and "short: Runs." not in brief
    assert "Runs." in brief and "doc/_reviews/q-a-" in brief
    # the reviewer's file: outcomes are required, a caveat outcome names a caveat page
    found = tmp_path / "found.md"
    found.write_text("## 1. Three donors cannot carry a permutation null\nOnly 3 donors: 6 permutations.\n\n"
                     "## 2. The null is not stratified by cohort\nCohort confounds it.\n")
    assert review.main(["Q1", "--record", str(found)]) == 1
    assert "no 'Outcome:" in capsys.readouterr().out
    found.write_text("## 1. Three donors cannot carry a permutation null\nOnly 3 donors.\nOutcome: caveat [[w-a]] — "
                     "kept: no more donors exist\n\n## 2. The null is not stratified by cohort\nCohort confounds it.\n"
                     "Outcome: wrong — there is one cohort only (P1)\n")
    assert review.main(["Q1", "--record", str(found)]) == 0
    [saved] = list((doc / "_reviews").glob("*.md"))
    assert "covers:" in saved.read_text() and "p:s-a" in saved.read_text()
    found.unlink()
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-qm", "review")
    tree = nodes.load_tree(doc)
    assert review.unreviewed(tree, doc, graph.design_of(tree, tree.nodes["p:s-a"])) == []
    html = review.html(tree, doc, tree.nodes["p:q-a"], "../../")
    assert "kept as a caveat" in html and "not a problem" in html and "1 kept as caveats" in html
    code = runs.run_step(tree, tree.nodes["p:s-a"], tmp_path, doc, out=lambda line: None)
    assert code == 0
    # a later edit as asked needs a new review
    thread = comment(events, "Mark", "S1: 500 permutations are enough")
    path = doc / "p/step/s-a.md"
    path.write_text(path.read_text().replace("as a null.", "as a null, 500 times."))
    git(tmp_path, "commit", "-qam", "again")
    assert signing.main(["s-a", "--asked", thread, "--because", "500 permutations"]) == 0
    tree = nodes.load_tree(doc)
    assert [node.id for node in review.unreviewed(tree, doc, [tree.nodes["p:s-a"]])] == ["s-a"]


def test_context_and_the_graph_tell_the_agent_and_the_voice_link(tmp_path, monkeypatch):
    from kea.docsite import context, explore
    from kea.feedback.mcp import Project
    doc, events = trusted(tmp_path, monkeypatch)
    tree = nodes.load_tree(doc)
    note = "\n".join(context.pace_lines(tree, "p"))
    assert "Trust mode is on for the whole project" in note and "kea sign <id> --asked" in note and "kea review" in note
    thread = comment(events, "Mark")
    edit_step(tmp_path, doc)
    assert signing.main(["s-a", "--asked", thread, "--because", "added the label permutation"]) == 0
    tree = nodes.load_tree(doc)
    data = {node["key"]: node for node in explore.graph(tree, {key: "x.html" for key in tree.nodes})["nodes"]}
    assert data["p:q-a"]["trust_mode"] is True and data["p:s-a"]["asked"][0]["by"] == "Mark"
    words = Project.state(Project.__new__(Project), data["p:s-a"])
    assert words.startswith("signed, changed as Mark asked since (added the label permutation)")
    assert propagation is not None


def test_a_pi_switches_trust_mode_on_the_site_and_it_counts_at_once(tmp_path, monkeypatch, capsys):
    """POST /api/cycle/trust (the switch on a sign-off page or Progress): a cycle event, in force for kea sign --asked
    and the next build without a word in kea.yaml; the question's switch beats its page, the project's switch
    beats kea.yaml."""
    from starlette.testclient import TestClient
    from kea.feedback import cycle, server
    doc, events = trusted(tmp_path, monkeypatch, trust_mode="")
    log = tmp_path / "data/feedback/cycle.jsonl"
    site = tmp_path / "site"
    site.mkdir()
    (site / "_build.json").write_text('{"build_id": "b1"}')
    client = TestClient(server.make_app(site, events, "pw-for-tests", log, tmp_path / "heartbeat.json"))
    client.post("/login", data={"password": "pw-for-tests", "name": "Mark", "next": "/"}, follow_redirects=False)
    assert client.post("/api/cycle/trust", json={"question": "p:q-a", "on": "yes"}).status_code == 409
    assert client.post("/api/cycle/trust", json={"question": "not a key", "on": True}).status_code == 409
    assert client.post("/api/cycle/trust", json={"question": "p:q-a", "on": True}).status_code == 200
    modes = client.get("/api/status").json()["cycle"]["trust_modes"]
    assert modes["p:q-a"]["on"] is True and modes["p:q-a"]["by"] == "Mark"
    assert cycle.state(log).state == "collecting"                                  # wakes nobody
    tree = nodes.load_tree(doc)
    assert tree.trust_switches == {"p:q-a": True} and signing.trust_mode_on(tree, tree.nodes["p:s-a"])
    thread = comment(events, "Mark")
    edit_step(tmp_path, doc)
    assert signing.main(["S1", "--asked", thread, "--because", "added the label permutation"]) == 0
    # precedence: the question's switch > trust_mode: on the question > the project's switch > kea.yaml
    question = doc / "p/question/q-a.md"
    question.write_text(question.read_text().replace("status: open", "status: open\ntrust_mode: false"))
    assert signing.trust_mode_on(nodes.load_tree(doc), nodes.load_tree(doc).nodes["p:q-a"])
    client.post("/api/cycle/trust", json={"question": "p:q-a", "on": False})
    client.post("/api/cycle/trust", json={"question": "", "on": True})
    tree = nodes.load_tree(doc)
    assert not signing.trust_mode_on(tree, tree.nodes["p:q-a"]) and signing.trust_mode_on(tree, tree.nodes["p:home"])
    html = signing.trust_switch_html(tree, tree.nodes["p:q-a"])
    assert "Trust mode is off" in html and "data-file-question='0'" in html and "data-question='p:q-a'" in html
    assert "Trust mode is on</b> for the whole project" in signing.trust_switch_html(tree)


def test_trust_mode_by_voice(tmp_path):
    import json
    from kea.feedback import cycle, mcp
    from test_mcp import GRAPH, call, published
    graph = json.loads(json.dumps(GRAPH))
    graph["nodes"][1].update({"trust_mode": False, "trust_file": None, "trust_project_file": False})
    the_hub, client = published(tmp_path, {"site/_graph.json": json.dumps(graph)})
    token, _ = mcp.Links(the_hub.folder).add("phone", True, 30, name="Mark", projects=["demo"])
    cycle_path = the_hub.feedback("demo") / "cycle.jsonl"
    assert "trust mode" not in call(client, token, "overview", project="demo")[0].split("Questions:")[1].split("\n")[1]
    text, failed = call(client, token, "set_trust_mode", project="demo", question="Q1", on=True)
    assert not failed and "About to switch trust mode on for Q1" in text and not cycle.state(cycle_path).trust_modes
    assert call(client, token, "set_trust_mode", project="demo", question="P1", on=True, confirmed=True)[1] is True
    text, failed = call(client, token, "set_trust_mode", project="demo", question="Q1", on=True, confirmed=True)
    assert not failed and cycle.state(cycle_path).trust_modes["x:q-a"]["on"] is True
    assert "Q1 (question): Does it work? [open, trust mode]" in call(client, token, "overview", project="demo")[0]
    call(client, token, "set_trust_mode", project="demo", on=False, confirmed=True)       # the whole project
    assert cycle.state(cycle_path).trust_modes[""]["on"] is False
