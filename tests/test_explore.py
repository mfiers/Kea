"""The graph view (docsite/explore.py): one tree parent per page along the route, pages beside the route as chips of
the page they qualify, the scientific state on each box, and the page shell's embed mode and Graph link."""
from __future__ import annotations

from kea.docsite import explore, nodes, render

from test_graph import _doc, _page


def _graph(tmp_path):
    doc = _doc(tmp_path)
    _page(doc, "p/figure/f-a.md", "id: f-a\ntype: figure\ntitle: Plot\nshort: A plot.\nparent: q-a\nstatus: done")
    result = doc / "p/result/r-a.md"
    result.write_text(result.read_text().replace("made_by: [s-a]", "made_by: [s-a]\n  shown_in: [f-a]"))
    _page(doc, "p/caveat/w-a.md", "id: w-a\ntype: caveat\ntitle: Small n\nshort: Few.\nparent: home\nstatus: open\n"
          "kind: statistical\nrelations:\n  limits: [r-a]")
    _page(doc, "p/resource/o-a.md", "id: o-a\ntype: resource\ntitle: Data\nshort: The data.\nparent: home\n"
          "status: current\nkind: dataset")
    tree = nodes.load_tree(doc)
    data = explore.graph(tree, {key: key.split(":")[1] + ".html" for key in tree.nodes})
    return tree, data, {node["key"]: node for node in data["nodes"]}


def test_each_page_hangs_from_the_page_it_grows_from(tmp_path):
    _, data, by_key = _graph(tmp_path)
    assert data["projects"] == ["p:home"]
    assert by_key["p:q-a"]["parent"] == "p:home"
    assert by_key["p:h-a"]["parent"] == "p:q-a"                 # a hypothesis: its question
    assert by_key["p:s-a"]["parent"] == "p:h-a"                 # a step: the hypothesis it tests
    assert by_key["p:r-a"]["parent"] == "p:s-a"                 # a result: the step that made it
    assert by_key["p:f-a"]["parent"] == "p:r-a"                 # a figure: the result shown in it
    assert by_key["p:c-a"]["parent"] == "p:q-a"                 # a conclusion: its question (its evidence as edges)
    assert ["supported_by", "p:r-a"] in by_key["p:c-a"]["edges"]
    assert (by_key["p:w-a"]["parent"], by_key["p:w-a"]["beside"]) == ("p:r-a", True)    # a caveat: what it limits
    assert (by_key["p:p-a"]["parent"], by_key["p:p-a"]["beside"]) == ("p:s-a", True)    # a premise: what relies on it
    assert (by_key["p:o-a"]["parent"], by_key["p:o-a"]["beside"]) == ("p:home", True)   # the library: the experiment
    assert by_key["p:r-a"]["question"] == "p:q-a" and by_key["p:home"]["parent"] is None


def test_boxes_carry_the_scientific_state(tmp_path):
    _, _, by_key = _graph(tmp_path)
    assert by_key["p:h-a"]["fixed"] is True                     # fixed before results
    assert by_key["p:c-a"]["certainty"] == "low"
    assert "p:s-a" in by_key["p:r-a"]["up"]                     # a result rests on the step that made it
    assert "p:r-a" in by_key["p:c-a"]["up"]                     # a conclusion on its evidence
    assert by_key["p:r-a"]["held"] is False and by_key["p:r-a"]["signed"] is False


def test_the_tree_parent_is_always_to_the_left(tmp_path):
    doc = _doc(tmp_path)
    # a result that "tests" nothing and is made by a conclusion-ranked page cannot hang from it
    _page(doc, "p/result/r-b.md", "id: r-b\ntype: result\ntitle: Other\nshort: Other.\nparent: q-a\nstatus: done\n"
          "sources: [y.tsv]\nrelations:\n  answers: [q-a]")
    tree = nodes.load_tree(doc)
    data = explore.graph(tree, {key: key.split(":")[1] + ".html" for key in tree.nodes})
    by_key = {node["key"]: node for node in data["nodes"]}
    for node in data["nodes"]:
        parent = by_key.get(node["parent"]) if node["parent"] else None
        if parent and not node["beside"] and node["type"] in explore.RANK and parent["type"] in explore.RANK:
            assert explore.RANK[parent["type"]] < explore.RANK[node["type"]], node["key"]
    assert by_key["p:r-b"]["parent"] == "p:q-a"


def test_page_shell_marks_embedded_pages_and_links_the_graph(tmp_path):
    tree = nodes.load_tree(_doc(tmp_path))
    node = tree.nodes["p:r-a"]
    html = render.page("R1", "<p>x</p>", "../", "p", tree, node)
    assert "parent.keaExplore" in html and "kea-embed" in html          # inside the graph's zoom: no menu bar
    assert "explore.html#p:r-a" in html and "class='graph-link'" in html  # the menu bar's Graph opens at this page
    assert ".kea-embed .topbar" in render.CSS


def test_a_question_that_names_itself_as_parent_still_hangs_from_the_experiment(tmp_path):
    doc = _doc(tmp_path)
    question = doc / "p/question/q-a.md"
    question.write_text(question.read_text().replace("parent: home", "parent: q-a"))
    hypothesis = doc / "p/hypothesis/h-a.md"
    hypothesis.write_text(hypothesis.read_text().replace("fixed_before_results: true", "fixed_before_results: 'yes'"))
    tree = nodes.load_tree(doc)
    by_key = {node["key"]: node for node in explore.graph(tree, {key: "x.html" for key in tree.nodes})["nodes"]}
    assert by_key["p:q-a"]["parent"] == "p:home"
    assert by_key["p:h-a"]["fixed"] is None                     # not a yes/no: shown as neither


def test_an_experiments_label_names_it_on_the_graph_and_is_not_signed(tmp_path):
    """label: on the experiment page replaces the folder name on the graph's left bar; it is not part of what is
    signed, so adding it holds nothing (Kea 1.37.2)."""
    from kea.docsite import signing
    tree, _, by_key = _graph(tmp_path)
    assert by_key["p:home"]["label"] == ""
    before = signing.signed_part(tree.nodes["p:home"].header, tree.nodes["p:home"].body)
    home = tree.nodes["p:home"].source
    home.write_text(home.read_text().replace("type: experiment", "type: experiment\nlabel: Grade", 1))
    tree = nodes.load_tree(tmp_path / "doc")
    by_key = {node["key"]: node for node in explore.graph(tree, {key: key + ".html" for key in tree.nodes})["nodes"]}
    assert by_key["p:home"]["label"] == "Grade" and by_key["p:q-a"]["label"] == ""
    assert signing.signed_part(tree.nodes["p:home"].header, tree.nodes["p:home"].body) == before


def test_graph_columns_follow_the_window():
    """The column width is computed from the window (fitColumns), not fixed at 232 px."""
    from pathlib import Path
    script = (Path(explore.__file__).parent / "static/explore.js").read_text()
    assert "function fitColumns()" in script and "fitColumns();\n    colX = [];" in script
    assert "node.label || node.project" in script
    assert "const SHUTTABLE = [4, 6]" in script                # Figures and Beside start shut


def test_about_shows_a_small_graph_of_the_direct_links_first(tmp_path):
    """The About tab opens on a small graph (neighbours.py): the page and every page linked to it directly, earlier
    stages left, later right, with a Graph | List switch; resources stay off an analysis page's graph (Kea 1.38.1)."""
    from kea.docsite import neighbours
    tree, _, _ = _graph(tmp_path)
    result = tree.nodes["p:r-a"]
    linked = {other.key: (how, direction) for other, how, direction in neighbours.neighbours(tree, result)}
    assert linked["p:s-a"] == ("Made by", "up") and linked["p:f-a"][0].startswith("Shown in")
    assert linked["p:c-a"][1] == "down" and linked["p:w-a"] == ("Limited by", "down")
    assert "p:o-a" not in linked and "p:home" not in linked
    html = neighbours.html(tree, result, "../", lambda other: other.key + ".html")
    before, here, after = html.split("class='ng-col ng-")[1:]
    assert "p:s-a.html" in before and "aria-current='page'" in here and "p:w-a.html" in here
    assert "p:c-a.html" in after and "p:f-a.html" in after


def test_the_design_banner_says_each_page_can_be_signed_alone(tmp_path):
    from kea.docsite.pages import SiteRenderer
    from test_design_sign import _design
    doc = _design(tmp_path)
    tree = nodes.load_tree(doc)
    banner = SiteRenderer(tree, tmp_path / "site").design_banner(tree.nodes["p:q-a"])
    assert "Review and sign it" in banner and "sign each page on its own" in banner and "press Approve" in banner


def test_v_opens_a_page_on_its_own_from_the_graph_and_its_zoom():
    from pathlib import Path
    static = Path(explore.__file__).parent / "static"
    graph, page = (static / "explore.js").read_text(), (static / "kea.js").read_text()
    assert 'case "v": openAsPage(selected)' in graph and 'event.key === "v"' in graph and "Open as page ↗ · v" in graph
    assert "parent.location.href = location.href" in page            # inside the zoom: the page itself, on top


def test_the_graph_never_opens_inside_its_own_zoom():
    """Loaded in the zoom's frame (g g, a link to index.html), the graph closes the zoom and the outer graph goes to
    the page asked for (Kea 1.38.2)."""
    from pathlib import Path
    script = (Path(explore.__file__).parent / "static/explore.js").read_text()
    assert "function insideTheGraph()" in script and "if (insideTheGraph()) return;" in script
    assert "parent.keaExplore.close();" in script


def test_g_n_jumps_to_a_page_by_number_id_or_title():
    from pathlib import Path
    script = (Path(explore.__file__).parent / "static/kea.js").read_text()
    assert '["n", "Jump to a page' in script and "async function jumpBox()" in script
    assert 'fetch(new URL("_graph.json", root))' in script          # every page, not only the reading order
    assert "parent.keaExplore.open(node.key)" in script and "window.keaExplore.select(node.key)" in script
