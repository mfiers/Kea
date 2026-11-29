"""The per-page diff in 'Changes to this page' (comments.text_diff_html): changed lines only, as word diffs."""
from kea.docsite.comments import text_diff_html


def test_word_diff_marks_only_the_changed_words():
    old = "---\ntitle: It goes up\ncriterion: q below 0.05\n---\nSame paragraph.\n"
    new = "---\ntitle: It goes up\ncriterion: q below 0.01\n---\nSame paragraph.\n\nA new paragraph.\n"
    shown = text_diff_html(old, new)
    assert "<del>0.05</del><ins>0.01</ins>" in shown
    assert "title: It goes up" not in shown and "Same paragraph" not in shown    # unchanged lines are left out
    assert "<ins>A new paragraph.</ins>" in shown


def test_no_change_gives_nothing_and_text_is_escaped():
    assert text_diff_html("a\nb\n", "a\nb\n") == ""
    assert "&lt;b&gt;" in text_diff_html("x\n", "<b>\n")


def test_an_inserted_item_is_one_new_line_and_the_items_below_stay_paired():
    """A list item put in above others: the new item shows whole, the item below with only its own edit, and items
    that were only renumbered are left out (they used to be paired by position, every line against the wrong one)."""
    old = ("1. **Measures:** five.\n2. **Direction:** coding recorded in a table before the tests run.\n"
           "3. **Tests:** Benjamini–Hochberg over the question.\n")
    new = ("1. **Measures:** five.\n2. **`ant_disease`** is derived from Braak stage and CERAD.\n"
           "3. **Direction:** coding recorded in the decision table before the tests run.\n"
           "4. **Tests:** Benjamini–Hochberg over the question.\n")
    shown = text_diff_html(old, new)
    assert "pd-added'><ins>2. **`ant_disease`** is derived from Braak stage and CERAD.</ins>" in shown
    assert "recorded in <del>a</del><ins>the decision</ins> table" in shown
    assert "Benjamini" not in shown                      # only renumbered


def test_a_reworded_phrase_reads_as_one_phrase_out_and_one_in():
    shown = text_diff_html("We test whether the effect is large in old donors.\n",
                           "We ask whether the effect holds in all donors.\n")
    assert "<del>is large in old</del><ins>holds in all</ins>" in shown


def test_every_what_changed_box_can_hide_the_removed_text():
    from pathlib import Path
    from kea.docsite import render
    script = (Path(render.__file__).parent / "static" / "kea.js").read_text()
    assert "function diffSwitches" in script and "kea-diff-hide-removed" in script and "Hide removed text" in script
    css = render.CSS if hasattr(render, "CSS") else Path(render.__file__).read_text()
    assert ".kea-diff-new .page-diff .pd-removed{display:none}" in css
