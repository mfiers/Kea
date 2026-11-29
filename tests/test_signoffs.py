"""A question's sign-off page (Kea 1.39.0): sign-offs in two levels kept apart, the plan (what we will do) and the
interpretation (what the data shows); which pages each level holds (graph.question_signoffs), the page that shows
them (pages.signoff_page: signed folded, waiting open, Approve per page, one button per level), kea sign accepting a
question's interpretation in one go and nothing else in it (signing.apply_thread), the question page's card, the
index on Progress, and the same levels by voice (mcp sign_question_design level=interpretation)."""
from __future__ import annotations

import types
from pathlib import Path

from kea.docsite import graph, identity, nodes, signing
from kea.docsite.pages import SiteRenderer
from kea.feedback import mcp, store

from test_design_pace import _sign
from test_graph import _doc, _page
from test_mcp import call, published


def _guided(tmp_path):
    doc = _doc(tmp_path)
    (tmp_path / "kea.yaml").write_text("title: T\npace: guided\n")
    return doc


def _ids(pages):
    return [node.id for node in pages]


def _thread(text: str, page: str, version: str = "") -> types.SimpleNamespace:
    return types.SimpleNamespace(text=text, page=page, page_version=version, author="Mark", author_id="",
                                 created_at="2026-11-29T10:00:00Z", thread_id="t1")


def test_the_plan_and_the_interpretation_hold_different_pages(tmp_path):
    doc = _guided(tmp_path)
    _page(doc, "p/question/q-b.md", "id: q-b\ntype: question\ntitle: Then?\nshort: Next.\nparent: home\nstatus: open")
    _page(doc, "p/result/r-b.md", "id: r-b\ntype: result\ntitle: Other\nshort: Other.\nparent: q-b\nstatus: done\n"
          "sources: [y.tsv]\nrelations:\n  answers: [q-b]")
    tree = nodes.load_tree(doc)
    found = graph.question_signoffs(tree, tree.nodes["p:q-a"])
    assert _ids(found["plan"]) == ["home", "p-a", "q-a", "h-a", "s-a"]       # shared pages first, then top down
    assert _ids(found["interpretation"]) == ["r-a", "c-a"]                     # never Q2's result
    assert {graph.level_of(node) for node in found["plan"]} == {"plan"}
    assert graph.level_of(tree.nodes["p:c-a"]) == "interpretation" and graph.level_of(tree.nodes["p:p-a"]) == "plan"
    (tmp_path / "kea.yaml").write_text("title: T\npace: free\n")
    tree = nodes.load_tree(doc)
    assert graph.question_signoffs(tree, tree.nodes["p:q-a"]) == {}            # nothing waits under pace: free


def test_kea_sign_takes_a_questions_interpretation_in_one_go_and_nothing_else(tmp_path, capsys):
    doc = _guided(tmp_path)
    _page(doc, "p/question/q-b.md", "id: q-b\ntype: question\ntitle: Then?\nshort: Next.\nparent: home\nstatus: open")
    _page(doc, "p/result/r-b.md", "id: r-b\ntype: result\ntitle: Other\nshort: Other.\nparent: q-b\nstatus: done\n"
          "sources: [y.tsv]\nrelations:\n  answers: [q-b]")
    tree = nodes.load_tree(doc)
    resolve = lambda label: tree.resolve(label, "p")                           # noqa: E731
    names = ("r-a", "c-a", "h-a", "r-b")
    text = ("Sign the interpretation of Q1 (4 pages)\nLevel: interpretation\nSigns: "
            + ", ".join(f"p:{name}@{identity.version_of(tree.nodes['p:' + name])}" for name in names))
    assert signing.batch_level(text) == "interpretation" and signing.batch_level("Signs: p:q-a@x") == "plan"
    assert signing.apply_thread(tree, _thread(text, "p:q-a"), resolve) == 2
    out = capsys.readouterr().out
    assert "R1: signed by Mark (in one go with the interpretation of Q1)" in out
    assert "H1: a hypothesis is part of the plan, never of an interpretation" in out
    assert "not a page of the interpretation of Q1" in out
    tree = nodes.load_tree(doc)
    for name in ("r-a", "c-a"):
        entry = signing.signatures(tree.nodes["p:" + name])[0]
        assert entry["batch"] == "p:q-a" and entry["level"] == "interpretation"
        assert "signed in one go with the interpretation of Q1" in signing.describe(entry, tree.nodes["p:" + name], tree)
    for name in ("h-a", "r-b"):
        assert signing.signatures(tree.nodes["p:" + name]) == [], name
    # a plan batch (no Level line) still refuses results and conclusions
    text = "Sign the plan of Q1\nSigns: " + f"p:r-a@{identity.version_of(tree.nodes['p:r-a'])}"
    assert signing.apply_thread(tree, _thread(text, "p:q-a"), resolve) == 1
    assert "never with a plan" in capsys.readouterr().out


def test_the_sign_off_page_folds_what_is_signed_and_opens_what_waits(tmp_path):
    doc = _guided(tmp_path)
    _sign(doc, "experiment/home.md", "premise/p-a.md", "question/q-a.md")
    tree = nodes.load_tree(doc)
    renderer = SiteRenderer(tree, tmp_path / "site")
    question = tree.nodes["p:q-a"]
    renderer.signoff_page(question)
    html = (tmp_path / "site/p/signoffs/q-a.html").read_text()
    assert "<h1>" in html and "Does it?" in html and "Sign-offs" in html
    assert html.index("<section class='so-level so-level-plan'") < html.index("<section class='so-level so-level-interpretation'")
    def row(key):
        start = html.index(f"data-key='{key}'")
        return html[html.rindex("<details", 0, start):html.index(">", start)]
    assert "data-state='signed'" in row("p:q-a") and " open" not in row("p:q-a")      # signed: folded
    assert "data-state='waiting'" in row("p:h-a") and row("p:h-a").endswith(" open")  # waits: open
    assert "data-level='interpretation'" in row("p:r-a") and "data-state='waiting'" in row("p:c-a")
    assert "up in both" in html                                                    # every signed field is shown
    assert "class='so-big-slot' data-level='plan'" in html and "class='so-act'" in html
    assert "3 of 5 signed" in html and "0 of 2 signed" in html
    card = renderer.signoff_card(question, "../")
    assert "signoffs/q-a.html" in card and "<b>Plan</b> <span>1 to sign</span>" in card
    assert "<b>Interpretation</b> <span>2 to sign</span>" in card
    banner = renderer.design_banner(question)
    assert "plan: 1 page and interpretation: 2 pages" in banner and "Open the sign-off page" in banner


def test_the_page_script_signs_per_page_and_per_level_never_both():
    script = (Path(graph.__file__).parent.parent / "feedback/static/feedback.js").read_text()
    assert "function renderBoard()" in script and '"Level: interpretation\\n"' in script
    assert "Sign the plan first: the interpretation rests on it" in script
    assert 'page: key, page_title: row.dataset.title, page_version: row.dataset.version, text: "", tags: ["approve"]' in script
    assert "page: question, page_title: board.dataset.qtitle" in script          # a level: one thread on the question


def test_a_level_signed_by_voice_reads_the_sign_off_page(tmp_path):
    board = ("<html><div class='so-board'>"
             "<details class='so-item so-waiting' data-key='x:q-a' data-level='plan' data-state='waiting' "
             "data-version='v1q' data-sign='x:q-a@v1q' data-title='Does it work?' open></details>"
             "<details class='so-item so-waiting' data-key='x:p-a' data-level='interpretation' data-state='waiting' "
             "data-version='v1p' data-sign='x:p-a@v1p' data-title='Data are fine' open></details></div></html>")
    the_hub, client = published(tmp_path, {"site/x/signoffs/q-a.html": board})
    token, _ = mcp.Links(the_hub.folder).add("phone", True, 30, name="Mark", projects=["demo"])
    events = the_hub.feedback("demo") / "events.jsonl"
    text, failed = call(client, token, "sign_question_design", project="demo", page="Q1", level="interpretation")
    assert not failed and "sign the plan first" in text and store.threads(events) == []
    text, _ = call(client, token, "sign_question_design", project="demo", page="Q1")
    assert "About to sign the plan of Q1" in text and "1 pages" in text
    check = text.split("design_check=")[1].rstrip(".")
    call(client, token, "sign_question_design", project="demo", page="Q1", confirmed=True, design_check=check)
    text, _ = call(client, token, "sign_question_design", project="demo", page="Q1", level="interpretation")
    assert "About to sign the interpretation of Q1" in text and "P1 (premise)" in text
    check = text.split("design_check=")[1].rstrip(".")
    text, failed = call(client, token, "sign_question_design", project="demo", page="Q1", level="interpretation",
                        confirmed=True, design_check=check)
    assert not failed and "Approved the interpretation of Q1" in text
    thread = store.threads(events)[-1]
    assert thread.page == "x:q-a" and "\nLevel: interpretation\n" in thread.text
    assert signing.parse_signs(thread.text) == [("x:p-a", "v1p")]
    text, _ = call(client, token, "get_page", project="demo", page="P1")
    assert "approved with the interpretation of Q1 (batch)" in text


def test_every_page_that_waits_leads_to_its_questions_sign_off_page(tmp_path):
    """Kea 1.39.1: a page that waits names the sign-off page of its question atop it and links there (its row); the
    comment dock's main button and the dock's 'To sign' go there too (sign_order carries the sign-off page)."""
    doc = _guided(tmp_path)
    _sign(doc, "experiment/home.md", "premise/p-a.md", "question/q-a.md")
    tree = nodes.load_tree(doc)
    renderer = SiteRenderer(tree, tmp_path / "site")
    hypothesis, question = tree.nodes["p:h-a"], tree.nodes["p:q-a"]
    assert graph.signoff_home(tree, hypothesis) == (question, "plan")
    assert graph.signoff_home(tree, tree.nodes["p:c-a"]) == (question, "interpretation")
    route = renderer.signoff_route(hypothesis, "../")
    assert "Waits for your sign-off, as part of the plan of Q1" in route
    assert "href='../p/signoffs/q-a.html#so-p-h-a'" in route and "Sign on Q1's sign-off page" in route
    assert renderer.signoff_route(question, "../") == ""                  # the question has its own banner
    assert renderer.signoff_route(tree.nodes["p:p-a"], "../") == ""       # signed: nothing to do
    data = renderer.signoff_data(hypothesis, "../")
    assert "data-signoff='p/signoffs/q-a.html'" in data and "data-signoff-q='Q1'" in data
    assert "data-signoff-anchor='so-p-h-a'" in data
    renderer.signoff_page(question)
    assert "id='so-p-h-a'" in (tmp_path / "site/p/signoffs/q-a.html").read_text()
    script = (Path(__file__).parent.parent / "src/kea/feedback/static/feedback.js").read_text()
    assert "fb-d-soroute" in script and "Back to ${soQ}'s sign-off page" in script


def test_a_progress_cell_names_what_needs_the_sign_off_not_the_held_pages(tmp_path):
    """A held page needs no click: Progress's 'waiting for you' cell names the page at the top of the hold, carries
    its key (data-keys, turned ✓ live by cycle.js once approved) and links to the question's sign-off page."""
    import test_propagation
    doc = test_propagation._guided(tmp_path)                 # every page signed, bound to what it is built on
    path = doc / "p/question/q-a.md"
    path.write_text(path.read_text().replace("title: Does it?", "title: Does it go down?"))
    ledger = graph.read_ledger(doc)
    from kea.docsite import propagation
    propagation.record_change(ledger, nodes.load_tree(doc).nodes["p:q-a"], "the direction asked was reversed")
    graph.write_ledger(doc, ledger)
    test_propagation._sign(doc, "q-a")                       # signed again: H1 waits; S1 waits after it; R1, C1 held
    tree = nodes.load_tree(doc)
    assert tree.nodes["p:r-a"].held_by == ["p:s-a"] and [key for key, _ in propagation.roots(tree, tree.nodes["p:r-a"])] == ["p:h-a"]
    renderer = SiteRenderer(tree, tmp_path / "site")
    renderer.progress_page()
    html = (tmp_path / "site/progress.html").read_text()
    results = html[html.index("<td class='rs-cell rs-you rs-live' data-keys='p:h-a' title='review the results"):]
    assert "held pages wait for the sign-off of H1" in results[:300]          # R1 is held: H1 is what waits
    assert "<a class='rs rs-you' href='p/signoffs/q-a.html'" in results[:400]
    cycle = (Path(__file__).parent.parent / "src/kea/feedback/static/cycle.js").read_text()
    assert ".rs-live[data-keys]" in cycle
