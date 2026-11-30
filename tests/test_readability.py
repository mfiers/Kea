"""Pages written for a biologist (nodes._readability_notes, Kea 1.41.7): the build notes text written for the
review rather than the reader."""
from __future__ import annotations

from kea.docsite import nodes

from test_graph import _doc


def test_build_notes_text_written_for_the_review_not_the_reader(tmp_path):
    """Kea 1.41.7: review words, a method said only by a link, and code names in the prose are noted."""
    doc = _doc(tmp_path)
    path = doc / "p/result/r-a.md"
    path.write_text(path.read_text().replace("Text.", "Exact neighbours in `X_scVI`, `obs` and `k`, by option (a) of "
                                             "[[s-a]] as signed. Measure of [[s-a]]."))
    notes = "\n".join(nodes.load_tree(doc).notes)
    assert "review words in the text ('as signed', 'option (a)')" in notes
    assert "says what a method is only by a link" in notes and "3 code names in the text" in notes
