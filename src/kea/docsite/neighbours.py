"""A page's neighbourhood as a small graph: the page and every page it links to directly, in the graph view's
columns and box style (Kea 1.37.3). It is the default view of the "About this page" tab; the lists stay one click
away (List). Three columns, so the boxes stay readable at the page's width: earlier stages, the page (with its own
stage and the pages beside the route), later stages.

Input: the tree and one page. Output: HTML (a CSS grid of boxes, up to three columns); the lines from
the page to its neighbours are drawn by _assets/kea.js (drawNeighbours) once the boxes are laid out, so the same
markup works at every width (on a phone the columns stack). Without scripts the boxes show without lines.

Neighbours: the relations written on the page and those written on other pages about it (as in the lists), the page
it sits under (parent:) and the pages under it. Resources, terms and references only on each other's pages (as in
the lists); the experiment's home page never (the graph has its bar). At most PER_COLUMN boxes per column, then
"+ n more", which opens the lists.
"""
from __future__ import annotations

from html import escape

from kea.docsite.nodes import FORWARD_LABELS, TYPE_LABELS

# the graph view's columns (static/explore.js COLUMNS), plus the library for resource, term and reference pages
COLUMNS = [("question", "Questions", {"question"}), ("hypothesis", "Hypotheses", {"hypothesis"}),
           ("step", "Steps", {"step"}), ("result", "Results", {"result"}), ("figure", "Figures", {"figure"}),
           ("conclusion", "Conclusions", {"conclusion"}),
           ("beside", "Beside", {"caveat", "decision", "premise", "artefact"}),
           ("library", "Library", {"resource", "term", "reference"})]
LIBRARY = {"resource", "term", "reference"}
PER_COLUMN = 8
COLOUR = {"experiment": "#333", "question": "#1f77b4", "hypothesis": "#a23c9e", "step": "#2a7f62", "result": "#8c564b",
          "figure": "#17818a", "conclusion": "#c0392b", "caveat": "#c64f00", "decision": "#757575", "premise": "#6a4c93",
          "artefact": "#966d09", "resource": "#5b6b2f", "term": "#5f6b7a", "reference": "#3d5a80"}
LETTER = {"experiment": "E", "question": "Q", "hypothesis": "H", "step": "S", "result": "R", "figure": "F",
          "conclusion": "C", "caveat": "W", "decision": "D", "premise": "P", "artefact": "A", "resource": "O",
          "term": "T", "reference": "B"}


def column_of(node) -> int:
    for index, (_, _, types) in enumerate(COLUMNS):
        if node.type in types:
            return index
    return 6


def neighbours(tree, node) -> list[tuple[object, str, str]]:
    """(page, how it is linked, 'up' for what this page rests on or sits under, 'down' for what rests on it), each
    page once (several links: their labels joined), in the order found."""
    found: dict[str, list] = {}

    def add(key: str, label: str, direction: str) -> None:
        other = tree.nodes.get(key)
        if other is None or other.key == node.key or other.type == "experiment":
            return
        if other.type in LIBRARY and node.type not in LIBRARY:
            return
        if key in found:
            if label not in found[key][1]:
                found[key][1].append(label)
            return
        found[key] = [other, [label], direction]

    for relation, keys in node.relations.items():
        for key in keys:
            add(key, FORWARD_LABELS.get(relation, relation), "up")
    for label, keys in node.incoming.items():
        for key in keys:
            add(key, label, "down")
    parent = tree.nodes.get(f"{node.project}:{node.parent}") if getattr(node, "parent", None) else None
    if parent is not None:
        add(parent.key, "Part of", "up")
    for other in tree.nodes.values():
        if other.project == node.project and getattr(other, "parent", None) == node.id and other.key != node.key:
            add(other.key, "Contains", "down")
    return [(other, " · ".join(labels), direction) for other, labels, direction in found.values()]


def _state(node) -> tuple[str, str, str]:
    """(mark, its class, words) as on the graph's boxes: ✓ signed, ● waits for a sign-off, ! held."""
    from kea.docsite import graph
    if node.held_by or not node.chain_ok or node.upstream_changed:
        return "!", "held", "held: a page it rests on changed"
    if graph.approved(node):
        return "✓", "ok", "signed"
    if node.waiting:
        return "●", "wait", "waits for your sign-off"
    return "", "", "not signed"


def _box(node, prefix: str, href: str, how: str = "", direction: str = "", here: bool = False) -> str:
    colour = COLOUR.get(node.type, "#5d6475")
    mark, mark_class, state = _state(node)
    kind = TYPE_LABELS.get(node.type, node.type).lower()
    status = str(node.status or "").replace("_", " ")
    meta = (how.lower() if how else kind) + (f" · {status}" if status and status not in ("done", "current", "active") else "")
    tag = node.tag or LETTER.get(node.type, "?")
    title = f"{node.tag + ' ' if node.tag else ''}{node.title}" + (f" · {node.short}" if node.short else "")
    tip = (f"{how}: " if how else "") + title + f"\n{kind}, {state}"
    classes = ["ng-node"] + (["here"] if here else []) + ([direction] if direction else []) \
        + (["open"] if not here and mark_class != "ok" else [])
    return (f"<a class='{' '.join(classes)}' href='{escape(href)}' style='--c:{colour}' title='{escape(tip)}' "
            f"data-key='{escape(node.key)}'" + (" data-waits=''" if mark_class == "wait" else "")
            + ("" if here else f" data-dir='{direction}'") + (" aria-current='page'" if here else "") + ">"
            f"<span class='tg' style='background:{colour}'>{escape(tag)}</span>"
            f"<span class='bd'><span class='tt'>{escape(node.title)}</span><span class='mt'>{escape(meta)}</span></span>"
            + (f"<span class='mk {mark_class}' aria-hidden='true'>{mark}</span>" if mark else "") + "</a>")


def html(tree, node, prefix: str, href_of) -> str:
    """The small graph for the About tab, or '' when the page links to nothing (the lists say so). Three columns,
    left to right as on the graph: pages of earlier stages, the page itself with pages of its own stage and those
    beside the route, pages of later stages; each column top-down in stage order."""
    linked = neighbours(tree, node)
    if not linked:
        return ""
    own = column_of(node)
    beside = {COLUMNS.index(column) for column in COLUMNS if column[0] in ("beside", "library")}
    groups: dict[int, list] = {0: [], 1: [], 2: []}
    for other, how, direction in linked:
        stage = column_of(other)
        if stage == own or (stage in beside and own not in beside):
            groups[1].append((other, how, direction))
        else:
            groups[0 if stage < own else 2].append((other, how, direction))
    heads = {0: "Before", 1: "This page", 2: "After"}
    cells = []
    for index in (0, 1, 2):
        members = sorted(groups[index], key=lambda item: (column_of(item[0]), item[0].tag or "", item[0].title))
        boxes = [_box(other, prefix, href_of(other), how, direction) for other, how, direction in members[:PER_COLUMN]]
        if index == 1:
            boxes.insert(0, _box(node, prefix, "#", here=True))
        elif not members:
            continue
        more = len(members) - PER_COLUMN
        if more > 0:
            boxes.append(f"<button type='button' class='ng-more' data-view='list'>+ {more} more</button>")
        cells.append(f"<div class='ng-col ng-{index}'><div class='ng-head'>{heads[index]}</div>{''.join(boxes)}</div>")
    return (f"<div class='ng' style='--ng-cols:{len(cells)}' role='group' aria-label='This page and the pages it "
            f"links to directly'><svg class='ng-lines' aria-hidden='true'></svg>{''.join(cells)}</div>")
