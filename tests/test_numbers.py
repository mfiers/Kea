"""One series of numbers per type for the whole site, and a page keeps its number (nodes._number, Kea 1.41.5): R7 is
one page whichever experiment it is in, a page added in between does not move the others, a deleted page's number is
not given again, and writing number: changes neither the page's version nor its signature."""
from __future__ import annotations

from kea.docsite import identity, nodes, signing

from test_graph import _doc, _page


def two_experiments(tmp_path):
    doc = _doc(tmp_path)                                      # experiment p: Q1, R1 …
    _page(doc, "z/experiment/home.md", "id: home\ntype: experiment\ntitle: Z\nshort: Another.\nstatus: open")
    _page(doc, "z/question/q-z.md", "id: q-z\ntype: question\ntitle: And this?\nshort: Asks.\nparent: home\nstatus: open")
    _page(doc, "z/result/r-z.md", "id: r-z\ntype: result\ntitle: Found too\nshort: Also.\nparent: q-z\nstatus: done\n"
          "sources: [y.tsv]\nrelations:\n  answers: [q-z]")
    return doc


def test_numbers_run_on_across_experiments_and_stay(tmp_path):
    doc = two_experiments(tmp_path)
    tree = nodes.load_tree(doc)
    numbers = {node.key: node.number for node in tree.nodes.values() if node.number}
    assert numbers["p:q-a"] == "Q1" and numbers["z:q-z"] == "Q2" and numbers["p:r-a"] == "R1" and numbers["z:r-z"] == "R2"
    assert len(set(numbers.values())) == len(numbers)                       # no number twice on the site
    before = {key: identity.version_of(node) for key, node in tree.nodes.items()}
    content = signing.content(tree.nodes["p:q-a"])
    written = nodes.fix_numbers(tree, doc)
    assert "Q1 p:q-a" in written and "number: Q1" in (doc / "p/question/q-a.md").read_text()
    assert (doc / "_numbers.yaml").read_text().count("Q: 2") == 1
    again = nodes.load_tree(doc)
    assert {key: identity.version_of(node) for key, node in again.nodes.items()} == before    # number: is not content
    assert signing.content(again.nodes["p:q-a"]) == content and again.unnumbered == []
    # a question added before Q1 in the reading order gets the next number; nobody else moves
    _page(doc, "p/question/q-0.md", "id: q-0\ntype: question\ntitle: First?\nshort: Asks.\nparent: home\nstatus: open\n"
          "order: 1")
    tree = nodes.load_tree(doc)
    assert tree.nodes["p:q-0"].number == "Q3" and tree.nodes["p:q-a"].number == "Q1" and tree.nodes["z:q-z"].number == "Q2"
    nodes.fix_numbers(tree, doc)
    # a deleted page's number is not given again; a copied number: is noted and replaced
    (doc / "p/question/q-0.md").unlink()
    _page(doc, "p/question/q-b.md", "id: q-b\ntype: question\nnumber: Q1\ntitle: Copy\nshort: Asks.\nparent: home\n"
          "status: open")
    tree = nodes.load_tree(doc)
    assert tree.nodes["p:q-a"].number == "Q1" and tree.nodes["p:q-b"].number == "Q4"
    assert any("Q1 is p:q-a's already" in note for note in tree.notes)
    _page(doc, "p/question/q-c.md", "id: q-c\ntype: question\nnumber: R9\ntitle: Wrong\nshort: Asks.\nparent: home\n"
          "status: open")
    assert any("R9 is not a question number" in problem for problem in nodes.load_tree(doc).problems)

