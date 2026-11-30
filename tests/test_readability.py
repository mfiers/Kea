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


def test_lists_indented_by_two_spaces_nest_and_items_stay_apart():
    """Kea 1.41.8: a sub-list and a paragraph inside a list item, indented by 2 spaces, nest; before, the sub-items
    came out flat and the items after them ran into one paragraph ("… - Stage 0 … - Post hoc …")."""
    import markdown
    from kea.docsite.render import widen_list_indents
    text = ("- **Per cohort,** below 1 for:\n  - Lee2026 at stages 3 and 4;\n  - Mathys2023 at stage 0.\n  \n"
            "  The pooled enrichment may come from the cohorts.\n- **Stage 0:** 1.706.\n- **Post hoc:** fits.\n\n"
            "After the list.\n\n```\n  - not a list\n```")
    html = markdown.markdown(widen_list_indents(text), extensions=["fenced_code", "sane_lists"])
    assert html.count("<ul>") == 2 and "<p>The pooled enrichment" in html
    assert "- **Stage 0" not in html and "<strong>Post hoc:</strong>" in html
    assert "<p>After the list.</p>" in html and "  - not a list" in html            # code fences untouched
    assert widen_list_indents("- a\n    - b") == "- a\n    - b"                       # 4 spaces already: unchanged
