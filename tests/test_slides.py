"""Presentations (docsite/slides.py, Kea 1.41): decks and slides in doc/_presentations/, a first slide drafted from a
page (its figure, numbers and caveats), the evidence chips (asterisk when not signed off, marked when the page changed
since), the pages on the site, Build slides and the sorter's order beside the review cycle, never in a plan."""
from __future__ import annotations

import argparse
import time

from starlette.testclient import TestClient

from kea.docsite import nodes, slides
from kea.docsite.pages import SiteRenderer
from kea.feedback import __main__ as cli
from kea.feedback import cycle, server, store

from test_graph import _doc, _page
from test_propagation import _sign


def args(**fields) -> argparse.Namespace:
    defaults = {"short": "", "audience": "", "date": "", "minutes": None, "brief": "", "after": "", "id": "", "layout": ""}
    return argparse.Namespace(**{**defaults, **fields})


def deck_with_slides(tmp_path):
    doc = _doc(tmp_path)
    _page(doc, "p/caveat/w-a.md", "id: w-a\ntype: caveat\ntitle: Few donors\nshort: Only three donors.\nparent: q-a\n"
          "status: open\nrelations:\n  limits: [r-a]")
    _page(doc, "p/figure/f-a.md", "id: f-a\ntype: figure\ntitle: The rise\nshort: It goes up.\nparent: r-a\nstatus: done\n"
          "image: report/rise.png")
    (tmp_path / "report").mkdir()
    (tmp_path / "report/rise.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    assert slides.cmd_new(args(deck="talk", title="The talk", audience="Lab", date="2026-12-04", minutes=20), doc) == 0
    tree = nodes.load_tree(doc)
    assert slides.cmd_add(args(deck="talk", page="p:q-a"), doc, tree) == 0
    assert slides.cmd_add(args(deck="talk", page="R1"), doc, tree) == 0            # by its label
    assert slides.cmd_add(args(deck="talk", page="c-a", after="title"), doc, tree) == 0
    return doc


def test_a_slide_is_drafted_from_a_page_with_its_figure_and_caveats(tmp_path):
    doc = deck_with_slides(tmp_path)
    [deck] = slides.load(doc)
    assert deck.title == "The talk" and deck.status == "draft"
    assert deck.order == ["title", "c-a", "q-a", "r-a"]                             # --after title
    result = next(slide for slide in deck.slides if slide.id == "r-a")
    assert result.layout == "figure" and result.header["figure"] == "p:f-a" and result.sources == ["p:r-a"]
    assert set(result.pinned) == {"p:r-a", "p:f-a"} and "Found it." in result.text
    assert "Few donors" in result.notes and "[[p:w-a]]" in result.notes             # the caveats go into the notes
    assert next(slide for slide in deck.slides if slide.id == "q-a").layout == "section"
    assert slides.check(nodes.load_tree(doc), [deck]) == []
    # a slide naming a page that does not exist, a file the order leaves out, a slide too full
    (doc / "_presentations/talk/extra.md").write_text("---\nid: extra\ntitle: X\nfrom: [p:nothing]\n---\n"
                                                      + "- word " * 80 + "\n")
    notes = slides.check(nodes.load_tree(doc), slides.load(doc))
    assert any("'p:nothing' is not a page" in note for note in notes) and any("not in slides:" in note for note in notes)
    assert any("words on a bullets slide" in note for note in notes)


def test_the_site_shows_the_slides_with_their_evidence_starred_and_changes_marked(tmp_path, monkeypatch):
    (tmp_path / "kea.yaml").write_text("pace: guided\n")
    doc = deck_with_slides(tmp_path)
    _sign(doc, "home", "p-a", "q-a", "h-a", "s-a", "r-a")                           # the conclusion is not signed
    monkeypatch.setattr("kea.docsite.pages.PROJECT_ROOT", tmp_path)
    tree = nodes.load_tree(doc)
    renderer = SiteRenderer(tree, tmp_path / "site")
    [deck] = slides.load(doc)
    view = slides.Renderer(renderer, [deck], public=False)
    conclusion = next(slide for slide in deck.slides if slide.id == "c-a")
    chips = view.chips(conclusion, "../../")
    assert "C1*" in chips and "not yet signed off" in chips
    result = next(slide for slide in deck.slides if slide.id == "r-a")
    assert "R1*" not in view.chips(result, "../../")
    view.render()
    site = tmp_path / "site/presentations"
    assert {path.name for path in (site / "talk").iterdir()} == {"index.html", "show.html", "title.html", "c-a.html",
                                                                  "q-a.html", "r-a.html"}
    sorter = (site / "talk/index.html").read_text()
    assert "ks-sorter" in sorter and sorter.index("data-id='c-a'") < sorter.index("data-id='q-a'")
    assert "slide(s) show a page not yet signed off" in sorter
    page = (site / "talk/r-a.html").read_text()
    assert "Speaker notes" in page and "Few donors" in page and "../../figures/rise.png" in page and "Made from" in page
    assert "presentations/talk/r-a" in renderer.pages["presentations/talk/r-a.html"][0]   # commentable, own key
    assert "ks-notes-src" in (site / "talk/show.html").read_text()
    # the result changes after the slide was made: its chip says so
    path = doc / "p/result/r-a.md"
    path.write_text(path.read_text().replace("short: Found it.", "short: Found it twice."))
    view = slides.Renderer(SiteRenderer(nodes.load_tree(doc), tmp_path / "site2"), slides.load(doc), public=False)
    assert "changed since this slide was made" in view.chips(next(item for item in slides.load(doc)[0].slides
                                                                 if item.id == "r-a"), "../../")
    # a public site shows finished presentations only
    public = slides.Renderer(renderer, slides.load(doc), public=True)
    assert public.decks == []
    assert slides.cmd_status(args(deck="talk", status="finished"), doc) == 0
    assert [item.name for item in slides.Renderer(renderer, slides.load(doc), public=True).decks] == ["talk"]


def test_build_slides_and_the_sorter_live_beside_the_cycle(tmp_path):
    site = tmp_path / "site"
    site.mkdir()
    (site / "_build.json").write_text('{"build_id": "b1"}')
    events, log = tmp_path / "events.jsonl", tmp_path / "cycle.jsonl"
    client = TestClient(server.make_app(site, events, "pw-for-tests", log, tmp_path / "heartbeat.json"))
    client.post("/login", data={"password": "pw-for-tests", "name": "Mark", "next": "/"}, follow_redirects=False)
    asked = client.post("/api/threads", json={"page": "presentations/talk", "text": "Slide from [[p:r-a]]",
                                              "tags": ["slide"]})
    assert asked.status_code == 200
    assert client.get("/api/status").json()["unplanned"] == 0                    # never in a plan
    assert client.post("/api/cycle/order", json={"deck": "talk", "order": ["title", "r-a"]}).status_code == 200
    assert client.post("/api/cycle/order", json={"deck": "talk", "order": "nope"}).status_code == 409
    assert client.post("/api/cycle/slides", json={"deck": "Bad Name"}).status_code == 409
    # Build for a new presentation needs the request first (1.41.1: an empty Build woke the agent at every start)
    refused = client.post("/api/cycle/slides", json={"deck": "new"})
    assert refused.status_code == 409 and "say first" in refused.json()["error"]
    (site / "_presentations.json").write_text('[{"deck": "talk"}]')
    assert client.post("/api/cycle/slides", json={"deck": "other"}).status_code == 409
    client.post("/api/threads", json={"page": "presentations", "text": "Lab meeting, 20 min", "tags": ["new-deck"]})
    assert client.post("/api/cycle/slides", json={"deck": "new"}).status_code == 200
    cycle.append("slides-done", "claude", log, deck="new")
    assert client.post("/api/cycle/slides", json={"deck": "talk"}).status_code == 200
    state = client.get("/api/status").json()["cycle"]
    assert state["state"] == "collecting" and state["deck_orders"] == {"talk": ["title", "r-a"]}
    assert state["slides_requested"]["talk"]["by"] == "Mark"
    # kea watch wakes for it (exit 40)
    common = ["--events", str(events), "watch", "--interval", "0.05", "--no-heartbeat", "--cycle-log", str(log)]
    assert cli.main(common + ["--deadline", str(time.time() + 5)]) == 40
    cycle.append("slides-done", "claude", log, deck="talk")
    assert cycle.state(log).slides_requested == {}
    # while the plan is implemented, comments on presentations are still taken
    time.sleep(1.1)
    client.post("/api/threads", json={"page": "p:a", "text": "a comment"})
    client.post("/api/cycle/harvest")
    cycle.append("plan-updated", "claude", log)
    client.post("/api/cycle/implement")
    assert client.post("/api/threads", json={"page": "p:a", "text": "x"}).status_code == 423
    assert client.post("/api/threads", json={"page": "presentations/talk/r-a", "text": "shorter",
                                             "tags": ["slide-change"]}).status_code == 200
    planned = [thread.page for thread in cycle.needs_planning(store.threads(events), cycle.state(log))]
    assert not any(page.startswith("presentations") for page in planned)


def test_sync_writes_the_sorters_order_into_the_deck(tmp_path, monkeypatch):
    doc = deck_with_slides(tmp_path)
    log = tmp_path / "data/feedback/cycle.jsonl"
    log.parent.mkdir(parents=True)
    cycle.append("deck-order", "Mark", log, deck="talk", order="r-a,title,gone")
    monkeypatch.setattr(cycle, "default_path", lambda: log)
    monkeypatch.setattr("kea.feedback.backend.remote_settings", lambda: {})
    assert slides.cmd_sync(args(deck="talk"), doc) == 0
    assert slides.load(doc)[0].order == ["r-a", "title", "c-a", "q-a"]           # unknown ids dropped, the rest kept
    assert slides.cmd_drop(args(deck="talk", slide="q-a"), doc) == 0
    assert slides.load(doc)[0].order == ["r-a", "title", "c-a"] and not (doc / "_presentations/talk/q-a.md").exists()
