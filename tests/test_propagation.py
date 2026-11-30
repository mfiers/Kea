"""Sign-offs that count only with what they were built on (docsite/propagation.py): a substantive change of a
question makes the pages written against it wait for a sign-off each, and holds everything below them until those
are signed; a recorded reason; kea impact; retiring a branch keeps the reusable pages and the links."""
from __future__ import annotations

from kea.docsite import graph, nodes, propagation, signing

from test_graph import _doc, _page


def _sign(doc, *ids):
    """Sign pages as kea sign does: bound to their wording and to what they are built on now."""
    tree = nodes.load_tree(doc)
    for page_id in ids:
        node = tree.nodes[f"p:{page_id}"]
        signing.add_signature(node, {"by": "Mark", "date": "2026-11-20", "how": "chat", "content": signing.content(node),
                                     "upstream": propagation.upstream_hashes(tree, node)})


def _guided(tmp_path):
    (tmp_path / "kea.yaml").write_text("pace: guided\n")
    doc = _doc(tmp_path)
    _sign(doc, "home", "p-a", "q-a", "h-a", "s-a", "r-a", "c-a")
    return doc


def test_a_changed_question_waits_its_children_and_holds_what_lies_below(tmp_path):
    doc = _guided(tmp_path)
    tree = nodes.load_tree(doc)
    assert all(graph.approved(node) for node in tree.nodes.values()) and tree.problems == []
    assert propagation.downstream(tree, "p:q-a") == (["p:h-a", "p:s-a"], ["p:c-a", "p:r-a"])
    path = doc / "p/question/q-a.md"
    path.write_text(path.read_text().replace("title: Does it?", "title: Does it go down?"))
    tree = nodes.load_tree(doc)
    assert any("kea change q-a" in problem for problem in tree.problems)       # the reason must be recorded
    ledger = graph.read_ledger(doc)
    propagation.record_change(ledger, tree.nodes["p:q-a"], "the direction asked was reversed")
    graph.write_ledger(doc, ledger)
    tree = nodes.load_tree(doc)
    assert tree.problems == []
    question, hypothesis, step, result = (tree.nodes[f"p:{name}"] for name in ("q-a", "h-a", "s-a", "r-a"))
    assert question.waiting and not graph.approved(question)
    # the hypothesis and step wait first for the question; the result waits for the step
    assert hypothesis.held_by == ["p:q-a"] and not hypothesis.waiting and not graph.approved(hypothesis)
    assert result.held_by == ["p:s-a"] and not graph.approved(result)
    assert [node.id for node in signing.sign_order(tree)] == ["q-a"]
    # the question is signed again: the hypothesis and step ask for their own sign-off, with the change shown
    _sign(doc, "q-a")
    tree = nodes.load_tree(doc)
    hypothesis = tree.nodes["p:h-a"]
    assert [key for key, _ in hypothesis.upstream_changed] == ["p:q-a"] and hypothesis.waiting
    notice = propagation.notice_html(tree, hypothesis, "")
    assert "has changed since this page was signed" in notice and "the direction asked was reversed" in notice
    assert "What changed on Q1" in notice              # the word diff itself needs git history (none in a tmp dir)
    assert [node.id for node in signing.sign_order(tree)][:1] == ["h-a"]
    assert tree.nodes["p:r-a"].held_by == ["p:s-a"]                         # still held: its step is not signed again
    # both signed again (unchanged): the result and conclusion count again by themselves
    _sign(doc, "h-a")
    _sign(doc, "s-a")
    tree = nodes.load_tree(doc)
    assert all(graph.approved(node) for node in tree.nodes.values()) and signing.sign_order(tree) == []


def test_a_minor_edit_upstream_changes_nothing_below(tmp_path):
    doc = _guided(tmp_path)
    tree = nodes.load_tree(doc)
    question = tree.nodes["p:q-a"]
    path = doc / "p/question/q-a.md"
    path.write_text(path.read_text().replace("short: Asks.", "short: Asks it."))
    edited = nodes.load_tree(doc).nodes["p:q-a"]
    entries = signing.signatures(edited)
    entries[0]["minor"] = [{"content": signing.content(edited), "because": "clearer"}]
    signing.write_signatures(edited.source, entries)
    tree = nodes.load_tree(doc)
    assert graph.approved(tree.nodes["p:h-a"]) and tree.nodes["p:h-a"].upstream_changed == []
    assert question.key in tree.nodes


def test_retiring_a_question_keeps_decisions_and_marks_links(tmp_path):
    doc = _guided(tmp_path)
    _page(doc, "p/decision/d-a.md", "id: d-a\ntype: decision\ntitle: Per donor\nshort: Per donor.\nparent: q-a\n"
          "status: active")
    _page(doc, "p/question/q-b.md", "id: q-b\ntype: question\ntitle: Does it, per donor?\nshort: Asks again.\n"
          "parent: home\nstatus: open\nrelations:\n  supersedes: [q-a]\n---\nRedone from [[q-a]].")
    tree = nodes.load_tree(doc)
    gone, keep = propagation.retire_plan(tree, "p:q-a", "q-b")
    assert sorted(gone) == ["p:c-a", "p:h-a", "p:q-a", "p:r-a", "p:s-a"] and keep == [("p:d-a", "q-b")]
    propagation.retire(tree, "p:q-a", "asked the wrong unit", "q-b")
    tree = nodes.load_tree(doc)
    assert sorted(tree.retired) == sorted(gone) and "p:q-a" not in tree.nodes
    assert tree.nodes["p:d-a"].parent == "q-b"
    assert tree.problems == []                                  # supersedes and a text link to a retired page are fine
    assert tree.retired["p:q-a"].header["retired"]["because"] == "asked the wrong unit"


def test_a_held_page_names_the_page_that_needs_a_sign_off_again_and_the_path(tmp_path):
    doc = _guided(tmp_path)
    path = doc / "p/question/q-a.md"
    path.write_text(path.read_text().replace("title: Does it?", "title: Does it go down?"))
    tree = nodes.load_tree(doc)
    result = tree.nodes["p:r-a"]
    assert propagation.roots(tree, result) == [("p:q-a", ["p:r-a", "p:s-a", "p:q-a"])]
    notice = propagation.notice_html(tree, result, "")
    assert "Held: still signed" in notice and "no longer signed" not in notice
    assert "Q1" in notice and "needs your sign-off again" in notice and "data-roots='p:q-a'" in notice and "its wording changed since it was signed" in notice


def test_experiment_progress_lives_in_answer_and_moving_it_there_is_minor(tmp_path):
    old_body = ("The experiment describes the data. Nothing has been described yet (written 2026-11-18, v0.1.0).\n\n"
                "## Scope\n\n- The data.")
    new_body = "The experiment describes the data.\n\n## Scope\n\n- The data."
    moved = {"title": "E", "answer": "Nothing has been described yet (written 2026-11-18, v0.1.0)."}
    assert signing.minor_reasons({"title": "E"}, old_body, moved, new_body) == []
    # dropped rather than moved: not minor (numbers gone)
    assert signing.minor_reasons({"title": "E"}, old_body, {"title": "E"}, new_body)
    # answer: is outside the signed text: a progress update keeps every signature
    assert signing.content_of(moved, new_body) == signing.content_of({**moved, "answer": "Q1 is answered."}, new_body)
    doc = _guided(tmp_path)
    home = doc / "p/experiment/home.md" if (doc / "p/experiment/home.md").exists() else next(doc.glob("p/**/home.md"))
    home.write_text(home.read_text().rstrip() + "\n\nSo far, nothing is answered.\n")
    assert any("states progress" in note for note in nodes.load_tree(doc).notes)


def test_a_question_built_on_a_decision_under_it_waits_and_never_holds_itself(tmp_path):
    """A loop: the question relies on a decision that sits under it. The decision changes: the question waits for
    its sign-off again (offered for signing), and the decision, signed again, is held by the question. Before 1.39.1
    a cached answer made each hold the other: neither was offered, and Progress said 'waiting for you' forever."""
    (tmp_path / "kea.yaml").write_text("pace: guided\n")
    doc = _doc(tmp_path)
    _page(doc, "p/decision/d-a.md", "id: d-a\ntype: decision\ntitle: Per donor\nshort: Per donor.\nparent: q-a\n"
          "status: active")
    path = doc / "p/question/q-a.md"
    path.write_text(path.read_text().replace("status: open", "status: open\nrelations:\n  relies_on: [d-a]"))
    _sign(doc, "home", "p-a", "d-a", "q-a", "h-a", "s-a", "r-a", "c-a")
    assert all(graph.approved(node) for node in nodes.load_tree(doc).nodes.values())
    decision = doc / "p/decision/d-a.md"
    decision.write_text(decision.read_text().replace("title: Per donor", "title: Per donor and per cohort"))
    ledger = graph.read_ledger(doc)
    propagation.record_change(ledger, nodes.load_tree(doc).nodes["p:d-a"], "cohorts too")
    graph.write_ledger(doc, ledger)
    _sign(doc, "d-a")                                    # the decision is signed again as changed
    tree = nodes.load_tree(doc)
    question, decision_node = tree.nodes["p:q-a"], tree.nodes["p:d-a"]
    assert question.waiting and question.held_by == []
    assert [key for key, _ in question.upstream_changed] == ["p:d-a"]
    assert decision_node.held_by == ["p:q-a"]                # counts again once the question is signed again
    assert "p:q-a" in [node.key for node in signing.sign_order(tree)]
    assert all(propagation.roots(tree, node) for node in tree.nodes.values() if node.held_by)
    _sign(doc, "q-a")
    tree = nodes.load_tree(doc)
    assert tree.nodes["p:d-a"].held_by == [] and graph.approved(tree.nodes["p:d-a"])


def test_a_question_held_by_its_own_changed_decision_is_signed_in_the_same_go(tmp_path, monkeypatch):
    """Kea 1.42.1 (trajectories Q8, D1, S7): the question relies on a decision that sits under it; the decision
    changes. The question is held by the decision, yet will need its own click once the decision is signed: one
    "Sign the plan" signs all three, not two now and the question in a second round."""
    from kea.docsite.pages import SiteRenderer
    (tmp_path / "kea.yaml").write_text("pace: design\n")
    doc = _doc(tmp_path)
    for relative in ("p/result/r-a.md", "p/conclusion/c-a.md"):
        (doc / relative).unlink()
    _page(doc, "p/decision/d-a.md", "id: d-a\ntype: decision\ntitle: Batch by donor\nshort: Donor is the batch.\n"
          "parent: q-a\nstatus: decided")
    path = doc / "p/question/q-a.md"
    path.write_text(path.read_text().replace("status: open", "status: open\nrelations:\n  relies_on: [d-a]"))
    path = doc / "p/step/s-a.md"
    path.write_text(path.read_text().replace("status: done", "status: planned").replace("relies_on: [p-a]",
                                                                                        "relies_on: [p-a]\n  decided_in: [d-a]"))
    _sign(doc, "home", "p-a", "d-a", "q-a", "h-a", "s-a")
    _sign(doc, "q-a")                         # the question again, now that the decision it relies on is signed
    tree = nodes.load_tree(doc)
    assert all(graph.approved(tree.nodes[f"p:{name}"]) for name in ("q-a", "d-a", "s-a"))
    path = doc / "p/decision/d-a.md"
    path.write_text(path.read_text().replace("Donor is the batch.", "Donor and sequencing run are the batch."))
    tree = nodes.load_tree(doc)
    question, decision, step = (tree.nodes[f"p:{name}"] for name in ("q-a", "d-a", "s-a"))
    assert decision.waiting and question.held_by and question.upstream_changed and not question.waiting
    to_sign = {node.key for node in graph.question_design_parts(tree, question)[0]}
    assert to_sign == {"p:d-a", "p:q-a", "p:s-a"}                            # the question and the step come along
    monkeypatch.setattr("kea.docsite.pages.PROJECT_ROOT", tmp_path)
    SiteRenderer(tree, tmp_path / "site").signoff_page(question)
    html = (tmp_path / "site/p/signoffs/q-a.html").read_text()
    row = html[html.index("data-key='p:q-a' data-level='plan'"):][:400]
    assert "data-state='waiting'" in row
    assert "with D1: it is built on them, and they changed" in html
