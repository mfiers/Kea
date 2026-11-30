"""Render the site: every HTML page from the validated tree (docsite.nodes), git history (docsite.changes),
comments (feedback.store) and plans (doc/_cycles/). Rendering only: no loading, validation, serving or comment
injection (those are docsite.nodes, docsite.build and docsite.comments).

Kept separate (cycle 2, item 4) so the look of the site can be changed or replaced without touching the model or
the review machinery. HTML building blocks (page shell, CSS, links, Markdown) are in docsite.render.
"""
from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

from kea.config import SETTINGS
from kea.docsite import artefacts, changes, codepages, comments, graph, history, mode, propagation, questions, review, runs, signing, versions
from kea.docsite.nodes import PROJECT_ROOT, TYPE_LABELS, TYPE_PLURALS, Node, Tree
from kea.docsite.nodes import natural  # noqa: E402
from kea.docsite import whereami
from kea.docsite.render import (ABOUT_ORDER, hover_text, tag_inner, TYPE_COLOURS, LinkContext, linked_kinds, crumbs, esc, full_kind, fullname_inner, fullname_link, node_link, page,
                            prefix_for, render_markdown, detail_pills, node_href, status_pill, status_row_class, tagline, type_badge)
from kea.docsite import icons, render

CHILD_ORDER = ["experiment", "premise", "question", "hypothesis", "decision", "step", "result", "conclusion", "figure",
               "artefact", "resource", "caveat", "term", "reference", "page"]
RESOURCE_LABELS = (("kind", "Kind"), ("rrid", "RRID"), ("url", "Where"), ("dataset_id", "Dataset id"), ("accession", "Accession"),
                   ("version", "Version"),
                   ("deposit", "Deposit"), ("retrieved", "Retrieved"), ("sha256", "SHA-256"), ("size", "Size"),
                   ("local", "Local copy"), ("access", "Access"), ("licence", "Licence"))


def plain_words(text: str) -> str:
    """Text without Markdown marks, links and spacing differences: for comparing a summary with the page text."""
    text = re.sub(r"\[\[[^\]|]*\|([^\]]*)\]\]|\[\[([^\]]*)\]\]", lambda m: m.group(1) or m.group(2), text)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    return " ".join(re.sub(r"[*_`>#]", "", text).split()).lower().rstrip(".")


def repeats_body(node: Node) -> bool:
    """True when the page text opens with its own summary (a term's definition, say): the summary box would only
    repeat it."""
    short = plain_words(node.short or "")
    body = re.sub(r"<!--.*?-->", "", node.body, flags=re.S).strip()
    first = next((block for block in re.split(r"\n\s*\n", body) if block.strip()), "")
    return bool(short) and plain_words(first).startswith(short)


def resource_panel(node: Node) -> str:
    """The facts that make a resource reproducible, as a small table (missing ones marked)."""
    from kea.docsite.nodes import RESOURCE_FIELDS
    rows = []
    for key, label in RESOURCE_LABELS:
        value = node.header.get(key)
        if value is None or value == "":
            if key in RESOURCE_FIELDS or (key == "sha256" and node.header.get("kind") in ("file", "dataset")):
                rows.append(f"<tr><th>{label}</th><td class='missing'>not recorded</td></tr>")
            continue
        shown = esc(value)
        if key == "url" and str(value).startswith(("http://", "https://")):
            shown = f"<a href='{esc(value)}'>{esc(value)}</a>"
        elif key in ("sha256", "local"):
            shown = f"<code>{esc(value)}</code>"
        elif key == "rrid":
            shown = ("none registered" if str(value).lower() == "none" else
                     f"<a href='https://scicrunch.org/resolver/{esc(value)}'>{esc(value)}</a>")
        rows.append(f"<tr><th>{label}</th><td>{shown}</td></tr>")
    return f"<table class='resource-facts not-annotatable'>{''.join(rows)}</table>"


CAPTION_PARTS = ("*Shows:*", "*Method:*", "*Statistics:*")      # caption standard, doc/site_design.md
REVIEW_STATUSES = ("open", "planned")                           # threads that put an experiment "under review"
ASSETS = Path(__file__).resolve().parent / "static"
RELATIONS_JS = """
(function () {
  const container = document.getElementById("graph");
  const tip = document.getElementById("graph-tip");
  const cy = cytoscape({
    container, elements: GRAPH, layout: { name: "preset" }, wheelSensitivity: 0.25, minZoom: 0.15, maxZoom: 2.5,
    style: [
      { selector: "node", style: { "shape": "round-rectangle", "background-color": "data(colour)", "label": "data(label)",
          "color": "#fff", "font-size": 10, "text-wrap": "wrap", "text-max-width": 170, "text-valign": "center",
          "width": 190, "height": 46, "padding": 4 } },
      { selector: "edge", style: { "width": 1.6, "line-color": "data(colour)", "target-arrow-color": "data(colour)",
          "target-arrow-shape": "triangle", "curve-style": "bezier", "label": "data(label)", "font-size": 8,
          "color": "#555", "text-background-color": "#fff", "text-background-opacity": 0.85,
          "text-background-padding": 1, "text-rotation": "autorotate" } },
      { selector: "node[stability = 'flux']", style: { "border-width": 4, "border-color": "#f0a020" } },
      { selector: "node[stability = 'settled']", style: { "border-width": 4, "border-color": "#2e9e5b" } },
      { selector: "edge[relation = 'parent']", style: { "line-style": "dashed", "width": 1, "target-arrow-shape": "none" } },
      { selector: ".faded", style: { "opacity": 0.15 } },
      { selector: ".off", style: { "display": "none" } }
    ]
  });
  function refresh() {
    const types = new Set(Array.from(document.querySelectorAll("input[data-type]")).filter(box => box.checked).map(box => box.dataset.type));
    const relations = new Set(Array.from(document.querySelectorAll("input[data-relation]")).filter(box => box.checked).map(box => box.dataset.relation));
    cy.batch(() => {
      cy.nodes().forEach(node => node.toggleClass("off", !types.has(node.data("type"))));
      cy.edges().forEach(edge => edge.toggleClass("off", !relations.has(edge.data("relation"))
        || edge.source().hasClass("off") || edge.target().hasClass("off")));
    });
  }
  document.querySelectorAll("input[data-type], input[data-relation]").forEach(box => box.addEventListener("change", refresh));
  document.getElementById("graph-fit").addEventListener("click", () => cy.fit(cy.elements(":visible"), 30));
  cy.on("tap", "node", event => { window.location.href = event.target.data("url"); });
  cy.on("mouseover", "node", event => {
    const node = event.target;
    const near = node.closedNeighborhood();
    cy.elements().not(near).addClass("faded");
    tip.textContent = "";
    const title = document.createElement("b"); title.textContent = node.data("title");
    const text = document.createElement("div"); text.textContent = node.data("short");
    const settled = document.createElement("div"); settled.style.opacity = 0.75; settled.textContent = node.data("stability_text");
    tip.append(title, text, settled); tip.hidden = false;
  });
  cy.on("mousemove", event => {
    if (!tip.hidden && event.originalEvent) { tip.style.left = (event.originalEvent.clientX + 14) + "px"; tip.style.top = (event.originalEvent.clientY + 14) + "px"; }
  });
  cy.on("mouseout", "node", () => { cy.elements().removeClass("faded"); tip.hidden = true; });
  refresh();
  cy.fit(cy.elements(":visible"), 30);
})();
"""



PROVENANCE_KINDS = {"step", "resource", "artefact", "decision"}   # folded under Provenance on a page
CHIP_KINDS = {"conclusion", "caveat", "premise", "reference", "term"}   # one line each, not a table
# Not listed under "About this page" (the lists grew far too long): Map → Resources, Terms, References has them.
# A resource that made the page still shows in the folded Provenance.
ABOUT_SKIP = {"resource", "term", "reference"}
INDEX_KINDS = ["hypothesis", "step", "result", "conclusion"]      # the experiment page's own list of its pages
PAGE_ROWS = 12                                                     # rows per page of a long table (kea.js)


SHORT_TABS = {"About this page": "About", "Answers so far": "Answers"}     # their labels on a phone


def tab_label(label: str) -> str:
    short = SHORT_TABS.get(label)
    if not short:
        return esc(label)
    return f"<span class='tab-long'>{esc(label)}</span><span class='tab-short' aria-hidden='true'>{esc(short)}</span>"


def tab_strip(colour: str, tabs: list[tuple[str, str, str, str]], pid: str = "") -> str:
    """The sections after a page's text as tabs hanging under one separator (the fat line in the type's colour):
    (key, label, count, html) each. The first tab is open; without scripts, and in print, every panel shows.
    comments.inject adds the Changes and Comments tabs at the two markers."""
    buttons = "".join(
        f"<button type='button' class='sep-tab{' on' if index == 0 else ''}' role='tab' data-tab='{key}' "
        f"aria-selected='{'true' if index == 0 else 'false'}'>{tab_label(label)}"
        + (f"<span class='tab-count'>{esc(count)}</span>" if count else "") + "</button>"
        for index, (key, label, count, _) in enumerate(tabs))
    panels = "".join(f"<div class='tab-panel{' on' if index == 0 else ''}' role='tabpanel' data-tab='{key}' "
                     f"data-label='{esc(label)}'>{html}</div>" for index, (key, label, _, html) in enumerate(tabs))
    return (f"<div class='node-data-sep tab-sep not-annotatable' style='--kc:{colour}'>{pid}<span class='sep-tabs' "
            f"role='tablist'>{buttons}<!--kea:tab-buttons--></span></div><div class='tab-panels'>{panels}"
            "<!--kea:tab-panels--></div>")

ROUND_STEPS = (
    "<ol class='round-steps not-annotatable' id='round-steps'>"
    "<li data-step='review' title='Step 1. Read the pages, comment, and sign off on the pages that wait, per question on its sign-off page. Nothing you click starts Claude.' data-help='Step 1. Read the pages, comment, and sign off on the pages that wait, per question on its sign-off page. Nothing you click starts Claude.'><b>1 · Review</b><span>You read, comment and sign off. Claude does nothing.</span></li>"
    "<li data-step='harvest' title='Step 2. A PI presses Harvest in the menu bar. Claude records the sign-offs on the pages and writes the plan from every comment; it changes nothing else. Comments made after the harvest are not in that plan.' data-help='Step 2. A PI presses Harvest in the menu bar. Claude records the sign-offs on the pages and writes the plan from every comment; it changes nothing else. Comments made after the harvest are not in that plan.'><b>2 · Harvest</b><span>A PI presses Harvest. Claude records the sign-offs and writes "
    "the plan: every comment, and the next step of each signed stage. Nothing else changes.</span></li>"
    "<li data-step='implement' title='Step 3. A PI reads the plan and presses Implement. Claude does what the plan lists and nothing more; comments pause meanwhile.' data-help='Step 3. A PI reads the plan and presses Implement. Claude does what the plan lists and nothing more; comments pause meanwhile.'><b>3 · Implement</b><span>A PI reads the plan and presses Implement. Claude does "
    "what the plan lists, and nothing more. Comments pause.</span></li>"
    "<li data-step='release' title='Step 4. Claude releases a new version; the pages reload and the next round of review starts.' data-help='Step 4. Claude releases a new version; the pages reload and the next round of review starts.'><b>4 · Release</b><span>A new version. The pages reload, and the next round of review "
    "starts.</span></li></ol>")


def signoff_anchor(node: Node) -> str:
    """The id of a page's row on a sign-off page (so-<experiment>-<id>), so a link opens that row."""
    return "so-" + node.key.replace(":", "-")


class SiteRenderer:
    """Turns the validated tree (plus git, comments and plans) into HTML pages; knows nothing about serving."""

    def __init__(self, tree: Tree, site: Path):
        self.tree, self.site = tree, site
        self.under_review: dict[str, int] = {}
        self.pdf: dict | None = None             # the PDF of all pages (docsite.pdf.site_pdf), if built
        self.data_files: set[str] = set()
        self.code = codepages.CodeIndex()
        self.pages: dict[str, tuple[str, Path | None]] = {}     # page path -> (thread key, source)
        self.downloads: set[str] = set()
        self.code_used_on: dict[str, list[tuple[str, str]]] = {}
        self.broken: list[str] = []
        self.featured: dict[str, set[str]] = {}    # page key -> figures shown in full on it (not listed again below)
        self.artefact_by_path = {str(node.header.get("path")).rstrip("/"): node
                                 for node in tree.nodes.values() if node.type == "artefact"}

    # ------------------------------------------------------------------ helpers
    def write(self, relative: str, html_text: str, key: str | None = None, source: Path | None = None) -> None:
        target = self.site / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(html_text, encoding="utf-8")
        self.pages[relative] = (key or relative, source)

    def code_href(self, target: str, prefix: str) -> str | None:
        return self.code.href(target, prefix)

    def data_href(self, target: str, prefix: str) -> tuple[str | None, str]:
        node = self.artefact_by_path.get(target.rstrip("/"))
        return (f"{prefix}{node.url}", f"{node.number} {target}") if node else (None, target)

    def context(self, project: str, prefix: str, current: str | None = None) -> LinkContext:
        return LinkContext(self.tree, project, prefix, self.code_href, self.data_href, current)

    def review_counts(self) -> dict[str, int]:
        """Experiment -> number of its threads that are open or planned (shown as "under review")."""
        from kea.feedback import store
        counts = {project: 0 for project in self.tree.projects}
        for thread in store.threads():
            experiment = comments.experiment_of(thread.page, self.tree.projects)
            if experiment and thread.status in REVIEW_STATUSES:
                counts[experiment] += 1
        return counts

    def review_pill(self, project: str, prefix: str) -> str:
        waiting = self.under_review.get(project, 0)
        if not waiting:
            return ""
        return (f" <a class='pill s-under_review' href='{prefix}feedback.html' title='{waiting} comment(s) open or "
                f"planned; the status written in the pages is shown next to it'>under review ({waiting})</a>")

    def trail(self, node: Node, prefix: str) -> list[tuple[str, str | None]]:
        chain = []
        current = node
        while current.parent:
            parent = self.tree.nodes.get(f"{node.project}:{current.parent}")
            if parent is None or parent.key in [item.key for item in chain]:
                break
            chain.append(parent)
            current = parent
        trail = [(f"{(item.number + ' ') if item.number else ''}{item.title if item.id != 'home' else item.project}",
                  f"{prefix}{item.url}") for item in reversed(chain)
                 if not (render.SOLE_PROJECT and item.id == "home")]     # one experiment: Start is its page
        if node.id == "home":
            return [] if render.SOLE_PROJECT else [(node.project, None)]
        if node.type != "question" and not any(item.type == "question" for item in chain):
            question = whereami.home_question(self.tree, node)      # its question from the graph (whereami.py)
            if question is not None:
                trail.append((f"{question.number} {question.title}", f"{prefix}{question.url}"))
        # this page by its tag only: its title is the heading right below
        return trail + [(node.tag or node.title, None)]

    # ------------------------------------------------------------------ node pages
    def figure_image(self, node: Node) -> str | None:
        """Copy the figure's image into the site; its file name there, or None when the image is missing."""
        image = node.header.get("image")
        if not image or not (PROJECT_ROOT / image).exists():
            return None
        copy = self.site / "figures" / Path(image).name
        copy.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(PROJECT_ROOT / image, copy)
        return copy.name

    def caption_parts(self, node: Node) -> tuple[str, str]:
        """(take-home, the rest) of the figure's caption file, as Markdown: the take-home is the caption's opening
        bold line (the figure script writes it), else the page's summary; the rest is Shows / Method / Statistics."""
        caption_file = node.header.get("caption_file")
        if not (caption_file and (PROJECT_ROOT / caption_file).exists()):
            return node.short, ""
        caption_text = (PROJECT_ROOT / caption_file).read_text()
        caption_text = "\n".join(line for line in caption_text.splitlines()
                                 if not line.startswith(("# ", "- source table:", "- script:", "- commit:"))).strip()
        missing = [part for part in CAPTION_PARTS if part not in caption_text]
        if missing:
            self.tree.notes.append(f"{node.key}: caption lacks {', '.join(missing)} (caption standard)")
        match = re.match(r"^\*\*(.+?)\*\*\s*(?:\n|$)", caption_text, flags=re.S)
        if match:
            return match.group(1).strip(), caption_text[match.end():].strip()
        return node.short, caption_text

    def featured_figure(self, node: Node, prefix: str, context: LinkContext) -> str:
        """A figure shown in full on the page of what it shows (or where ![[f-…]] puts it): the image, the
        figure's tag and take-home once, and the rest of the caption folded."""
        name = self.figure_image(node)
        if name is None:
            return f"<p class='ref-broken'>figure image missing: {esc(node.header.get('image'))}</p>"
        take_home, rest = self.caption_parts(node)
        return (f"<figure class='featured not-annotatable'><a href='{prefix}{node.url}'>"
                f"<img src='{prefix}figures/{esc(name)}' alt='{esc(node.title)}'></a>"
                f"<figcaption><span class='fig-head'>{node_link(node, prefix)} "
                f"{render_markdown(take_home, context).removeprefix('<p>').removesuffix('</p>')}</span>"
                + (f"<details><summary>Shows, method and statistics</summary>{render_markdown(rest, context)}</details>"
                   if rest else "") + "</figcaption></figure>")

    def media_html(self, node: Node, prefix: str, context: LinkContext, embedded: list[str], colour: str) -> str:
        """'Figures and files' after the page's text (and a question's answer): its figures in full, the first
        figure of each result behind a question or conclusion as a strip, and its data files with preview and
        download. More than one item: tabs on the separator line, one panel shown at a time."""
        if node.type in ("figure", "artefact", "resource"):
            return ""
        items: list[tuple[str, str, str]] = []          # (tab label, title for the tab's hover, panel)
        for figure in self.figures_of(node):
            self.featured[node.key].add(figure.key)
            if figure.id not in embedded:
                items.append((f"{figure.tag} {figure.tag_title}", figure.short,
                              self.featured_figure(figure, prefix, context)))
        if node.type in ("question", "conclusion"):
            if node.type == "question":
                behind = questions.evidence(self.tree, node)[1]
            else:
                behind = [self.tree.nodes[key] for key in node.relations.get("supported_by", []) + node.relations.get("opposed_by", [])
                          if key in self.tree.nodes and self.tree.nodes[key].type == "result"]
            firsts = [figures[0] for figures in (self.figures_of(result) for result in behind) if figures]
            firsts = [figure for figure in {figure.key: figure for figure in firsts}.values()
                      if figure.id not in embedded and figure.key not in self.featured[node.key]]
            if firsts:
                items.append(("From the results", "The first figure of each result behind this page",
                              self.figure_strip(firsts, prefix)))
        keys = list(node.relations.get("from_artefact", []))
        keys += [child.key for child in self.tree.children(node) if child.type == "artefact"]
        keys += [self.artefact_by_path[path].key for path in self.source_paths(node) if path in self.artefact_by_path]
        for key in dict.fromkeys(keys):
            item = self.tree.nodes.get(key)
            if item is None or item.type != "artefact" or not item.header.get("path"):
                continue
            panel, download = artefacts.artefact_panel(str(item.header["path"]), prefix, item.header.get("access"),
                                                       self.downloads)
            if download:
                self.downloads.add(download)
            self.featured[node.key].add(item.key)
            items.append((f"{item.tag} {item.tag_title}", item.short,
                          f"<p class='media-head'>{node_link(item, prefix)} {esc(item.title)}</p>{panel}"))
        if not items:
            return ""
        label = "Figures and files" if any(key in self.featured[node.key] and self.tree.nodes[key].type == "artefact"
                                           for key in self.featured[node.key]) else "Figures"
        if len(items) == 1:
            return (f"<div class='node-data-sep not-annotatable' style='--kc:{colour}'><span class='sep-label'>"
                    f"{label}</span></div><div class='media-panels'>{items[0][2]}</div>")
        short = lambda words: words if len(words) <= 30 else words[:28].rstrip() + "…"
        tabs = "".join(f"<button type='button' class='media-tab{' on' if index == 0 else ''}' data-tab='{index}' "
                       f"title='{esc(hover)}'>{esc(short(words))}</button>" for index, (words, hover, _) in enumerate(items))
        panels = "".join(f"<div class='media-panel' data-tab='{index}'{'' if index == 0 else ' hidden'}>{panel}</div>"
                         for index, (_, _, panel) in enumerate(items))
        return (f"<div class='node-data-sep media-sep not-annotatable' style='--kc:{colour}'><span class='media-tabs'>"
                f"{tabs}</span><span class='sep-label'>{label}</span></div><div class='media-panels'>{panels}</div>")

    @staticmethod
    def source_paths(node: Node) -> list[str]:
        paths = []
        for entry in node.header.get("sources") or []:
            for kind, value in (entry.items() if isinstance(entry, dict) else [("data", entry)]):
                if kind == "data":
                    paths.append(str(value).split("#")[0].strip().rstrip("/"))
        return paths

    def figure_strip(self, figures: list[Node], prefix: str) -> str:
        """Small images of figures, each a link to its page with its tag: on question and conclusion pages."""
        items = []
        for figure in figures:
            name = self.figure_image(figure)
            if name:
                items.append(f"<a class='strip-item' href='{prefix}{figure.url}' title='{esc(figure.short)}'>"
                             f"<img src='{prefix}figures/{esc(name)}' alt='{esc(figure.title)}'>"
                             f"<span><span class='tag t-figure'>{render.tag_inner(figure)}</span> {esc(figure.tag_title)}</span></a>")
        return f"<div class='figure-strip not-annotatable'>{''.join(items)}</div>" if items else ""

    def figures_of(self, node: Node) -> list[Node]:
        """The figures that show this page: shown_in, figures that name it with shows:, and figures under it."""
        keys = list(node.relations.get("shown_in", [])) + list(node.incoming.get("Shown in", []))
        keys += [child.key for child in self.tree.children(node) if child.type == "figure"]
        found = [self.tree.nodes[key] for key in dict.fromkeys(keys) if key in self.tree.nodes]
        return [figure for figure in found if figure.type == "figure"]

    def figure_html(self, node: Node, prefix: str, context: LinkContext, full: bool) -> str:
        name = self.figure_image(node)
        if name is None:
            return f"<p class='ref-broken'>figure image missing: {esc(node.header.get('image'))}</p>"
        image = node.header.get("image")
        copy = self.site / "figures" / name
        take_home, rest = self.caption_parts(node)
        # the figure's page: the summary box above already gives the take-home, so the caption starts after it
        caption = render_markdown(rest if full and not repeats_body(node) else
                                  (f"**{take_home}**\n\n{rest}" if rest else take_home), context)
        if not full:
            return (f"<div class='thumb'><a href='{prefix}{node.url}'><img src='{prefix}figures/{esc(copy.name)}' "
                    f"alt='{esc(node.title)}'></a><div><b>{tagline(node, prefix)}</b>"
                    f"<figcaption>{caption or esc(node.short)}</figcaption></div></div>")
        made = []
        if node.header.get("script"):
            href = self.code_href(node.header["script"], prefix)
            made.append(f"<b>Script:</b> <a href='{esc(href)}'><code>{esc(node.header['script'])}</code></a>"
                        if href else f"<b>Script:</b> <code>{esc(node.header['script'])}</code>")
        if node.header.get("table"):
            href, label = self.data_href(node.header["table"], prefix)
            link, entry = artefacts.download_html(str(node.header["table"]), prefix)
            if entry:
                self.downloads.add(entry)
            made.append((f"<b>Table:</b> <a href='{esc(href)}'><code>{esc(label)}</code></a>" if href else
                         f"<b>Table:</b> <code>{esc(node.header['table'])}</code>") + link)
        made.append(f"<b>Image:</b> <code>{esc(image)}</code> "
                    f"(<a href='{prefix}figures/{esc(copy.name)}'>full size</a>)")
        return (f"<figure><img src='{prefix}figures/{esc(copy.name)}' alt='{esc(node.title)}'>"
                f"<figcaption>{caption}</figcaption></figure>"
                f"<div class='box not-annotatable'>{' · '.join(made)}</div>")

    def sources_html(self, node: Node, prefix: str) -> str:
        items = []
        for entry in node.header.get("sources") or []:
            for kind, value in (entry.items() if isinstance(entry, dict) else [("data", entry)]):
                value = str(value).split("#")[0] if kind == "data" else str(value)
                if kind == "code":
                    href = self.code_href(value, prefix)
                    self.code_used_on.setdefault(value.split("#")[0], []).append(
                        (f"{node.number or node.title}", node.url))
                    items.append(f"<li>code: <a href='{esc(href)}'><code>{esc(value.replace('#', ' → '))}</code></a></li>"
                                 if href else f"<li>code: <span class='ref-broken'>{esc(value)}</span></li>")
                    if href is None:
                        self.broken.append(f"{node.key}: code source {value}")
                else:
                    href, label = self.data_href(value.strip(), prefix)
                    exists = (PROJECT_ROOT / value.strip()).exists()
                    text = f"<code>{esc(label)}</code>" + ("" if exists else " <span class='ref-broken'>missing</span>")
                    link, entry = artefacts.download_html(value.strip(), prefix)
                    if entry:
                        self.downloads.add(entry)
                    self.data_files.add(value.strip())
                    made = runs.run_of_file(self.tree, value)          # the run that wrote it, and whether it still is
                    if made:
                        state = runs.now_state(made[1]) if made[1].get("sha256") and "files" not in made[1] else "unchecked"
                        cls, word = runs.NOW_WORDS[state]
                        link += (f" · from <a href='{esc(prefix + made[0].url())}'>the run of {esc(made[0].when())}</a>"
                                 + (f" <span class='{cls}'>{word}</span>" if state in ("changed", "missing") else ""))
                    items.append((f"<li>data: <a href='{esc(href)}'>{text}</a>" if href else f"<li>data: {text}")
                                 + link + "</li>")
        return (f"<ul class='sources'>{''.join(items)}</ul>" if items else "")

    def about_html(self, node: Node, prefix: str, context: LinkContext) -> str:
        from kea.docsite.nodes import FORWARD_LABELS
        sections: list[str] = []
        shown: set[str] = {node.key} | getattr(self, "featured", {}).get(node.key, set())
        section = lambda title, html: sections.append(f"<section class='about not-annotatable'><h2>{esc(title)}</h2>{html}</section>")
        own = TYPE_LABELS.get(node.type, node.type).lower()
        kinds = linked_kinds
        if node.id == "home" and node.type == "experiment":   # listed under their own separators (node_page)
            shown.update(question.key for question in questions.questions(self.tree, node.project))
        if node.type == "question":
            hypotheses, results, conclusions = questions.evidence(self.tree, node)
            if conclusions:
                section(f"Answered by {kinds(conclusions)}", self.node_table(conclusions, prefix))
            if results:
                section(f"{'Result' if len(results) == 1 else 'Results'} for this question", self.node_table(results, prefix))
            if hypotheses:
                section(f"{'Hypothesis' if len(hypotheses) == 1 else 'Hypotheses'} for this question", self.hypothesis_table(hypotheses, prefix, heading=False))
            shown.update(member.key for member in hypotheses + results + conclusions)
        provenance: list[str] = []      # how the page was made: steps, resources, artefacts, sources, folded
        links: dict[str, list[str]] = {}
        for relation, keys in node.relations.items():
            links.setdefault(FORWARD_LABELS.get(relation, relation), []).extend(keys)
        for label, keys in node.incoming.items():
            links.setdefault(label, []).extend(keys)
        for label in sorted(links, key=lambda name: ABOUT_ORDER.index(name) if name in ABOUT_ORDER else 99):
            members = [key for key in dict.fromkeys(links[label]) if key not in shown]
            if not members:
                continue
            targets = [self.tree.nodes.get(key) for key in members]
            # resources, terms, references: not listed on the analysis pages (Map has them), on each other's pages they are
            if node.type not in ABOUT_SKIP and not all(target is not None and target.type in PROVENANCE_KINDS for target in targets):
                kept = [(key, target) for key, target in zip(members, targets)
                        if target is None or target.type not in ABOUT_SKIP]
                if not kept:
                    continue
                members, targets = [key for key, _ in kept], [target for _, target in kept]
            figures = [target for target in targets if target is not None and target.type == "figure"
                       and label in ("Shown in", "Shows")]
            missing = [key for key, target in zip(members, targets) if target is None]
            rest = [target for target in targets if target is not None and target not in figures]
            named = [target for target in targets if target is not None]
            reason = lambda member: self.tree.reason(node.key, member.key)
            title = f"{label} {kinds(named)}" if named else label
            figure_html = "".join(self.figure_html(figure, prefix, context, False) for figure in figures)
            if rest and not missing and not figures and all(member.type in PROVENANCE_KINDS for member in rest):
                provenance.append(f"<h3>{esc(title)}</h3>" + self.chip_list(rest, prefix, reason))
            elif rest and not missing and not figures and all(member.type in CHIP_KINDS for member in rest):
                section(title, self.chip_list(rest, prefix, reason))
            else:
                section(title, figure_html + self.node_table(rest, prefix, missing, note=reason))
            shown.update(members)
        groups: dict[str, list[Node]] = {}
        experiment_home = node.id == "home" and node.type == "experiment"   # its pages: one list, below
        for child in self.tree.children(node):
            if child.key not in shown and child.type not in ABOUT_SKIP and not experiment_home:
                groups.setdefault(child.type, []).append(child)
        for node_type in sorted(groups, key=lambda kind: CHILD_ORDER.index(kind) if kind in CHILD_ORDER else 99):
            members = groups[node_type]
            html = ("".join(self.figure_html(child, prefix, context, False) for child in members) if node_type == "figure"
                    else self.node_table(members, prefix))
            section(f"{TYPE_PLURALS.get(node_type, node_type)} under this {own}", html)
        if node.type in ("term", "resource"):      # where the term (or the resource's alias) is used in the text
            users = [user for user in self.mentions().get(node.key, []) if user.key not in shown]
            if users:
                section(f"Used on {kinds(users)}", self.node_table(users, prefix))
                shown.update(user.key for user in users)
        sources = self.sources_html(node, prefix)
        if sources:
            provenance.append("<h3>Sources</h3>" + sources)
        if provenance:
            sections.append("<section class='about not-annotatable'><details class='provenance'><summary><h2>"
                            "Provenance</h2><span class='help'>how this was made: steps, data, sources</span></summary>"
                            + "".join(provenance) + "</details></section>")
        if node.id == "home":
            sections.append(self.index_html(node.project, prefix))
            if render.SOLE_PROJECT == node.project:
                sections.append(getattr(self, "sole_extras", ""))
        return "".join(sections)

    def mentions(self) -> dict[str, list[Node]]:
        """Term (and aliased resource) key -> the pages whose text uses it, as the auto-links find it."""
        if getattr(self, "_mentions", None) is None:
            from kea.docsite.render import term_patterns
            found: dict[str, list[Node]] = {}
            for project in self.tree.projects:
                patterns = term_patterns(self.tree, project)
                for page in self.tree.nodes.values():
                    if page.project != project:
                        continue
                    text = "\n".join([page.short or "", page.body or ""])
                    for pattern, term in patterns:
                        if term.key != page.key and pattern.search(text) and page not in found.get(term.key, []):
                            found.setdefault(term.key, []).append(page)
            self._mentions = {key: sorted(pages, key=lambda page: (CHILD_ORDER.index(page.type)
                                                                   if page.type in CHILD_ORDER else 99,
                                                                   natural(page.number), page.title))
                              for key, pages in found.items()}
        return self._mentions

    def answer_list(self, label: str, members: list[Node], prefix: str, project: str) -> str:
        if not members:
            return ""
        return ((f"<h3>{esc(label)}</h3>" if label else "") + "<ul class='answer-list'>"
                + "".join(f"<li>{tagline(member, prefix, member.short if member.type == 'conclusion' else member.title, project, full=True)} "
                          f"{status_pill(member)}</li>" for member in members) + "</ul>")

    def node_table(self, members: list[Node], prefix: str, missing: list[str] | None = None, extra=None,
                   note=None) -> str:
        """The standard table of pages under "About this page" and in the index: page, its summary, its status.
        Full text width with fixed column widths, so the status pills of every table line up. `note(member)`: a
        line under the summary (why a link holds: because: on either page)."""
        if not members and not missing:
            return ""
        def because(member: Node) -> str:
            text = note(member) if note else ""
            return f"<div class='cell-note'>because {esc(text)}</div>" if text else ""
        # the status also inline after the title (m-status): phones show the rows as cards, with the pills
        # flowing at the end of the title line instead of a column of their own
        pills = {member.key: status_pill(member) + (extra(member) if extra else "") for member in members}
        if not any(pill.strip() for pill in pills.values()):        # references, terms: no status to show
            rows = [f"<tr data-kind='{esc(member.type)}'><td>{tagline(member, prefix)}</td><td>{esc(member.short)}{because(member)}</td></tr>"
                    for member in members]
            rows += [f"<tr><td><span class='ref-missing' title='project has no pages yet'>{esc(key)}</span></td>"
                     f"<td></td></tr>" for key in missing or []]
            return ("<table class='nodes no-status'><colgroup><col class='c-page'><col></colgroup>"
                    "<tr><th>Page</th><th>In short</th></tr>" + "".join(rows) + "</table>")
        rows = [f"<tr class='{status_row_class(member)}' data-kind='{esc(member.type)}'><td>{tagline(member, prefix)}"
                f"<span class='m-status'>{pills[member.key]}</span></td>"
                f"<td>{esc(member.short)}{because(member)}</td>"
                f"<td>{pills[member.key]}</td></tr>" for member in members]
        rows += [f"<tr><td><span class='ref-missing' title='project has no pages yet'>{esc(key)}</span></td><td></td>"
                 f"<td></td></tr>" for key in missing or []]
        return ("<table class='nodes'><colgroup><col class='c-page'><col><col class='c-status'></colgroup>"
                "<tr><th>Page</th><th>In short</th><th>Status</th></tr>" + "".join(rows) + "</table>")

    def chip_list(self, members: list[Node], prefix: str, note=None) -> str:
        """Pages as one line each: tag and title (the summary on hover), status, and why the link holds."""
        items = []
        for member in members:
            reason = note(member) if note else ""
            items.append(f"<li>{tagline(member, prefix)} {status_pill(member)}"
                         + (f"<span class='cell-note'>because {esc(reason)}</span>" if reason else "") + "</li>")
        return f"<ul class='chips'>{''.join(items)}</ul>"

    def hypothesis_table(self, hypotheses: list[Node], prefix: str, heading: bool = True) -> str:
        """Hypotheses of a question with when they were written and their outcome; rows tinted by outcome."""
        if not hypotheses:
            return ""
        rows = []
        for item in hypotheses:
            written = ("before its test" if item.header.get("fixed_before_results") is True else
                       "after results" if item.header.get("fixed_before_results") is False else "")
            tested = ", ".join(node_link(self.tree.nodes[key], prefix) for key in item.incoming.get("Tested by", [])
                               if key in self.tree.nodes)
            rows.append(f"<tr class='{status_row_class(item)}'><td>{tagline(item, prefix)}"
                        f"<span class='m-status'>{status_pill(item)}</span></td>"
                        f"<td>{esc(item.short)}<div class='cell-note'>written {esc(written) or '?'}"
                        f"{(' · tested by ' + tested) if tested else ''}</div></td>"
                        f"<td>{status_pill(item)}</td></tr>")
        # the same columns as node_table (page, in short, status), with when it was written and its test as a note
        return (("<h3>Hypotheses</h3>" if heading else "") + "<table class='nodes'><colgroup><col class='c-page'><col>"
                "<col class='c-status'></colgroup><tr><th>Hypothesis</th><th>Expected (in short)</th><th>Outcome</th></tr>"
                + "".join(rows) + "</table>")

    def experiment_tabs(self, node: Node, prefix: str, context: LinkContext) -> list[tuple[str, str, str, str]]:
        """On an experiment page, the first tabs after its text: "Questions" (one line each: tag, title, status) and
        "Answers so far" (each question with its answer and links to its conclusions). An experiment has no figures
        or files of its own (a graph rule), so there is no "Figures and files"."""
        listed = questions.questions(self.tree, node.project)
        if not listed:
            return []
        tabs = [("questions", "Questions", str(len(listed)),
                 "<ul class='chips experiment-questions not-annotatable'>" + "".join(
                     f"<li>{tagline(question, prefix)} {status_pill(question)}</li>" for question in listed) + "</ul>")]
        answered = [question for question in listed
                    if questions.answer(question) or questions.evidence(self.tree, question)[2]]
        if answered:
            tabs.append(("answers", "Answers so far", f"{len(answered)}/{len(listed)}",
                         self.questions_html(node.project, prefix, context, heading=False)))
        return tabs

    def start_box(self, node: Node) -> str:
        """On an experiment page without questions: "Start here", the brief and the route it starts ('' once the
        experiment has a question). With the comment layer (feedback.js renderStart) the reader writes the brief in
        the box itself (tag ``brief``, tags.py) or sees the one already sent; without it, the box says to tell Claude
        in chat. The words follow the pace (kea.yaml)."""
        if questions.questions(self.tree, node.project):
            return ""
        given = bool(re.search(r"^#{2,3}\s+Brief\b", node.body, flags=re.M | re.I))
        if self.tree.pace == "design":
            steps = [("Brief", "you say in plain words what this experiment should find out and which questions it "
                               "asks"),
                     ("Design", "Claude writes the questions, premises, hypotheses and planned steps, without looking "
                                "at any outcome"),
                     ("Sign", "you sign the design, page by page"),
                     ("Execute", "Claude runs every step whose design is signed"),
                     ("Review", "you review the results and conclusions")]
        elif graph.signs(self.tree):
            steps = [("Brief", "you say in plain words what this experiment should find out"),
                     ("Questions", "Claude proposes the questions and premises; you sign them"),
                     ("Plan", "per question, the hypotheses and planned steps; you sign them"),
                     ("Results", "Claude runs the signed steps; you review the results"),
                     ("Conclusions", "Claude draws conclusions; you review them")]
        else:
            steps = [("Brief", "you say in plain words what this experiment should find out"),
                     ("Questions", "Claude writes the questions, hypotheses and steps and works through them"),
                     ("Review", "you read and comment along the way")]
        route = "".join(f"<li><b>{esc(name)}</b> {esc(text)}</li>" for name, text in steps)
        if given:
            heading = "The brief is given: the design comes next"
            lead = ("The brief is on this page. Claude writes the design from it in the next round: press Harvest in "
                    "the menu bar, then Implement once the plan is written. To add to the brief, write below.")
            action = "Add to the brief"
        else:
            heading = "Start here: write the brief"
            lead = ("This experiment has no questions yet. Say in a few sentences, in plain words, what it should find "
                    "out and which questions it asks; name the data if you know it. Claude keeps your words as they "
                    "are on this page and builds the rest from them.")
            action = "Write the brief"
        return (f"<section class='kea-start not-annotatable' data-propose='brief' data-label='{esc(action)}'>"
                f"<h2>{esc(heading)}</h2><p>{esc(lead)}</p><ol class='kea-start-route'>{route}</ol>"
                "<div class='kea-start-act'><p class='help'>On the site with comments (signed in), you write the brief "
                "right here. Or tell Claude in chat.</p></div></section>")

    def design_banner(self, node: Node) -> str:
        """Atop a question's page while pages of it wait for a sign-off: how many, per level (plan, interpretation),
        and the way to its sign-off page ('' otherwise; Kea 1.39.0)."""
        found = graph.question_signoffs(self.tree, node) if node.type == "question" and mode.MODE != "public" else {}
        waiting = {level: [item for item in items if graph.signoff_state(item) == "waiting"]
                   for level, items in found.items()}
        if not any(waiting.values()):
            return ""
        keys = " ".join(item.key for items in waiting.values() for item in items)
        words = " and ".join(f"{label} {len(waiting[level])} page{'s' if len(waiting[level]) != 1 else ''}"
                             for level, label in (("plan", "plan:"), ("interpretation", "interpretation:"))
                             if waiting[level])
        count = sum(len(items) for items in waiting.values())
        return (f"<div class='kea-design-banner not-annotatable' data-keys='{esc(keys)}' data-count='{count}'>"
                f"<span class='design-ask'><b>Waits for your signature: {esc(words)}.</b> "
                f"<a href='{esc(self.signoff_href(node, prefix_for(node.url)))}'>Open the sign-off page →</a></span>"
                "<small class='design-alt' title='On the sign-off page each level has one button that signs its open "
                "pages in one go, each bound to the version shown; each page also has its own Approve there and on the "
                "page itself.'><span class='info' aria-hidden='true'>ⓘ</span> Or sign each page on its own: open it "
                "and press Approve.</small></div>")

    def signed_view(self, item: Node, prefix: str, context: LinkContext) -> str:
        """Every field a signature on the page covers (signing.signed_part), so nothing is signed that is not shown:
        the summary, the other signed fields and links, the text (the title is the caller's heading)."""
        def page_ref(project: str, key) -> str:
            other = self.tree.nodes.get(str(key)) or self.tree.nodes.get(f"{project}:{key}")
            return node_link(other, prefix) if other is not None else esc(str(key))

        def extra(value: dict) -> str:        # what a link says besides its target (because: …): signed, so shown
            rest = {key: entry for key, entry in value.items() if key != "id"}
            return (" — " + "; ".join(f"{esc(key.replace('_', ' '))}: {esc(entry if isinstance(entry, str) else json.dumps(entry, ensure_ascii=False))}"
                                      for key, entry in rest.items())) if rest else ""
        header, _ = signing.signed_part(item.header, item.body)
        fields = []
        for name, value in header.items():
            if name in ("id", "type", "title", "short") or value in (None, "", [], {}):
                continue
            if name == "parent":
                shown = f"<p>{page_ref(item.project, value)}</p>"
            elif name == "relations" and isinstance(value, dict):
                for relation, targets in value.items():
                    entries = [page_ref(item.project, target.get("id")) + extra(target) if isinstance(target, dict)
                               else page_ref(item.project, target)
                               for target in (targets if isinstance(targets, list) else [targets])]
                    if entries:
                        fields.append(f"<dt>{esc(relation.replace('_', ' '))}</dt><dd><p>{'<br>'.join(entries)}</p></dd>")
                continue
            elif isinstance(value, str) and len(value) > 40:
                shown = render_markdown(value, context)
            else:
                shown = f"<p>{esc(value if isinstance(value, str) else json.dumps(value, ensure_ascii=False))}</p>"
            fields.append(f"<dt>{esc(name.replace('_', ' '))}</dt><dd>{shown}</dd>")
        return (f"<p class='ds-short'>{esc(item.short)}</p>"
                + (f"<dl class='ds-fields'>{''.join(fields)}</dl>" if fields else "")
                + (f"<div class='ds-body'>{render_markdown(item.body, context)}</div>" if item.body.strip() else ""))

    def signoff_data(self, node: Node, prefix: str) -> str:
        """data-signoff (the sign-off page of the page's question, from the site root) and data-signoff-q (its
        number; data-signoff-href: the same from this page), for the comment dock: it sends the reader there to sign (feedback.js; Kea 1.39.1)."""
        home = graph.signoff_home(self.tree, node) if mode.MODE != "public" else None
        if not home:
            return ""
        question = home[0]
        return (f" data-signoff='{esc(self.signoff_href(question, ''))}' data-signoff-href='{esc(self.signoff_href(question, prefix))}' "
                f"data-signoff-q='{esc(question.number or question.label)}' data-signoff-anchor='{esc(signoff_anchor(node))}'")

    def signoff_route(self, node: Node, prefix: str) -> str:
        """Atop a page that waits for a sign-off (a question's own page has its banner instead): where it is signed,
        the sign-off page of its question, named large, with the way there; '' otherwise (Kea 1.39.1)."""
        home = graph.signoff_home(self.tree, node) if mode.MODE != "public" and node.type != "question" else None
        if not home or graph.signoff_state(node) != "waiting":
            return ""
        question, level = home
        number = question.number or question.label
        href = self.signoff_href(question, prefix)
        others = [other for other, _ in graph.signoff_questions(self.tree).get(node.key, []) if other is not question]
        also = (" It is shared by every question; it is also on the sign-off pages of "
                + ", ".join(f"<a href='{esc(self.signoff_href(other, prefix))}#{esc(signoff_anchor(node))}'>"
                            f"{esc(other.number or other.label)}</a>" for other in others) + ".") if others else ""
        level_words = "the plan" if level == "plan" else "the interpretation"
        return (f"<div class='so-route so-route-{level} not-annotatable' data-key='{esc(node.key)}'>"
                f"<div class='so-route-text'><b class='so-route-head'>● Waits for your sign-off, as part of "
                f"{level_words} of {esc(number)}</b><span class='so-route-q'>{esc(number)}: {esc(question.title)}</span>"
                f"<small class='so-route-help'>Sign it on {esc(number)}'s sign-off page, with the rest of "
                f"{level_words}: page by page, or all of it in one go.{also}</small></div>"
                f"<a class='so-route-go' href='{esc(href)}#{esc(signoff_anchor(node))}'>Sign on {esc(number)}'s "
                f"sign-off page →</a></div>")

    def signoff_href(self, question: Node, prefix: str) -> str:
        return f"{prefix}{question.project}/signoffs/{question.id}.html"

    def signoff_counts(self, question: Node) -> dict[str, tuple[int, int]]:
        """{level: (pages that wait for a sign-off, pages in all)} of a question's sign-off page."""
        found = graph.question_signoffs(self.tree, question)
        return {level: (sum(graph.signoff_state(item) == "waiting" for item in items), len(items))
                for level, items in found.items()}

    def signoff_card(self, node: Node, prefix: str) -> str:
        """On a question's page: where its sign-offs stand, per level, and the way to its sign-off page (Kea 1.39.0;
        it replaces the design signed on the question's page itself, 1.33.2-1.38)."""
        counts = self.signoff_counts(node) if mode.MODE != "public" else {}
        if not counts:
            return ""
        keys = {level: " ".join(item.key for item in items if graph.signoff_state(item) == "waiting")
                for level, items in graph.question_signoffs(self.tree, node).items()}
        parts = []
        for level, words in (("plan", "Plan"), ("interpretation", "Interpretation")):
            waiting, total = counts[level]
            if not total:
                continue
            text = f"{waiting} to sign" if waiting else "all signed"
            parts.append(f"<span class='so-chip so-{level}{' so-open' if waiting else ''}' data-level='{level}' "
                         f"data-keys='{esc(keys[level])}' data-total='{total}'><b>{words}</b> <span>{text}</span></span>")
        open_ = any(waiting for waiting, _ in counts.values())
        return (f"<div class='so-card not-annotatable{' so-card-open' if open_ else ''}'>"
                f"<a class='so-card-go' href='{esc(self.signoff_href(node, prefix))}'>Sign-offs for "
                f"{esc(node.number or node.label)} →</a> {' '.join(parts)}</div>")

    def signoff_page(self, question: Node) -> None:
        """<experiment>/signoffs/<question id>.html (Kea 1.39.0): everything of one question that is signed, in two
        levels kept apart: the plan (what we will do: the question, its hypotheses, steps, premises, decisions) and
        the interpretation (what the data shows: its results and conclusions). Signed pages are folded to one line;
        pages that wait are open, showing every field the signature covers (and what changed, for a page signed
        before); each has its own Approve in a column on the right, and each level one button atop the page that
        signs exactly its open pages (feedback.js renderBoard: an Approve thread per page, or one on the question with
        a Signs: line; the interpretation's with Level: interpretation). Nothing starts on a click."""
        found = graph.question_signoffs(self.tree, question)
        if not found:
            return
        from kea.docsite import identity
        relative = f"{question.project}/signoffs/{question.id}.html"
        prefix = prefix_for(relative)
        context = self.context(question.project, prefix, question.key)
        home = self.tree.projects.get(question.project)
        STATE = {"signed": ("✓", "signed"), "waiting": ("●", "waits for your sign-off"),
                 "held": ("!", "held: a page above it needs your sign-off again"), "open": ("·", "not signed, nothing asked")}

        def changed(item: Node) -> str:
            """What changed since the page was signed: its own wording, or a page it is built on (or why it is held)."""
            notice = propagation.notice_html(self.tree, item, prefix) if (item.upstream_changed or item.held_by) else ""
            notice += signing.asked_notice_html(self.tree, item, prefix)
            if signing.stale(item) and not notice:
                old = signing.find_wording(item, [entry.get("content") for entry in signing.signatures(item)
                                                  if entry.get("content")])
                if old is None:
                    diff = "<p class='help'>The wording that was signed is not in git, so the change cannot be shown.</p>"
                else:
                    diff = comments.text_diff_html(f"{old[0].get('title', '')}\n{old[0].get('short', '')}\n{old[1].strip()}",
                                                   f"{item.title}\n{item.short}\n{item.body.strip()}") \
                        or "<p class='help'>Only fields changed (see the page's History).</p>"
                notice = ("<div class='upstream-notice not-annotatable'><b>Changed since it was signed.</b>"
                          f"<details class='page-diff' open><summary>What changed</summary>{diff}</details></div>")
            return notice

        def signed_by(item: Node) -> str:
            holding = [entry for entry in signing.signatures(item) if signing.holds(entry, item)]
            if not holding:
                return ""
            last = holding[-1]
            batch = signing.batch_label(last, self.tree) if last.get("batch") else ""
            return (f"by {', '.join(dict.fromkeys(str(entry.get('by') or '?') for entry in holding))}"
                    + (f", {esc(str(last.get('date')))}" if last.get("date") else "")
                    + (" · in one go" if batch else "")
                    + (" · changed as asked since" if any(signing.state(entry, item) == "asked" for entry in holding)
                       else ""))

        def row(item: Node, level: str) -> str:
            state = graph.signoff_state(item)
            mark, words = STATE[state]
            if state == "held" and graph.signed_with(self.tree, item, together[level]):   # in the same go (1.42.1)
                state, mark = "waiting", "●"
                words = ("waits for your sign-off, with " + ", ".join(
                    self.tree.nodes[key].number or self.tree.nodes[key].label
                    for key, _ in propagation.roots(self.tree, item)) + ": it is built on them, and they changed")
            shared = graph.owner_question(self.tree, item) is None
            detail = signed_by(item) if state == "signed" else ""
            return (f"<details class='so-item so-{state}' id='{esc(signoff_anchor(item))}' data-key='{esc(item.key)}' data-level='{level}' "
                    f"data-state='{state}' data-version='{esc(self.page_version(item))}' "
                    f"data-sign='{esc(item.key)}@{esc(str(identity.version_of(item)))}' data-title='{esc(item.title)}'"
                    f" style='--kc:{TYPE_COLOURS.get(item.type, '#556')}'{' open' if state == 'waiting' else ''}>"
                    f"<summary><span class='so-mark' aria-hidden='true'>{mark}</span>"
                    + (f"<span class='tag t-{esc(item.type)}'>{tag_inner(item)}</span>" if item.tag
                       else f"<span class='kind-pill'>{esc(TYPE_LABELS.get(item.type, item.type))}</span>")
                    + f"<span class='so-title'>{esc(item.title)}</span>"
                    + (" <span class='pill' title='A page of the whole experiment: every question rests on it; signed "
                       "once, it counts for all'>shared</span>" if shared else "")
                    + f"<span class='so-state' title='{esc(words)}'>{esc(words)}{(' · ' + detail) if detail else ''}</span>"
                    "</summary><div class='so-row'><div class='so-body'>" + changed(item) + self.signed_view(item, prefix, context)
                    + f"<p class='so-open-page'><a href='{esc(node_href(item, prefix))}'>Open {esc(item.number or item.label)} as a page ↗</a></p>"
                    f"</div><div class='so-act' data-key='{esc(item.key)}'>"
                    + ("<p class='help'>Sign on the site with comments (signed in), or say in chat what you sign.</p>"
                       if state == "waiting" else "") + "</div></div></details>")

        LEVELS = (("plan", "Plan", "what we will do",
                   "A signature here says: do this. The question, its hypotheses, the steps that test them and the "
                   "premises and decisions they rest on; signed before anything runs."),
                  ("interpretation", "Interpretation", "what the data shows",
                   "A signature here says: this is what the data shows. The results and the conclusions drawn from "
                   "them; signed after the run, once the plan they rest on is signed."))
        together = {level: {item.key for item in items if graph.signoff_state(item) == "waiting"}
                    for level, items in found.items()}
        sections = []
        for level, title, subtitle, hint in LEVELS:
            items = found[level]
            signed = sum(graph.signoff_state(item) == "signed" for item in items)   # (a page signed in the same go waits)
            sections.append(
                f"<section class='so-level so-level-{level}' data-level='{level}'>"
                f"<h2><span class='so-level-name'>{title}</span> <small>{subtitle}</small> "
                + (f"<span class='so-count' data-signed='{signed}' data-total='{len(items)}'>{signed} of {len(items)} signed</span>"
                   if items else "") + "</h2>"
                f"<p class='help'>{esc(hint)}</p>"
                + ("".join(row(item, level) for item in items) if items else
                   f"<p class='help so-none'>{'No results or conclusions yet.' if level == 'interpretation' else 'Nothing to sign.'}</p>")
                + "</section>")
        body = (crumbs([(question.project, f"{prefix}{home.url}" if home else None),
                        (question.number or question.label, node_href(question, prefix)), ("Sign-offs", None)], prefix)
                + f"<div class='so-board not-annotatable' data-question='{esc(question.key)}' "
                  f"data-qlabel='{esc(question.number or question.label)}' data-qtitle='{esc(question.title)}'>"
                + "<header class='so-head'><p class='so-kicker'>Sign-offs</p>"
                + f"<h1><a class='tag t-question' href='{esc(node_href(question, prefix))}'>{tag_inner(question)}</a> "
                  f"{esc(question.title)}</h1>"
                + (f"<p class='so-ask'>{esc(question.short)}</p>" if question.short else "")
                + "<p class='help'>Everything of this question that is signed, in two levels kept apart. Signed pages "
                  "are folded (▸ opens one); pages that wait are open, showing exactly the wording you sign. Approve one "
                  "page at a time with its own Approve, or a whole level with its button here. Nothing starts when "
                  "you click: Claude writes the signatures onto the pages at the next Harvest.</p>"
                + signing.trust_switch_html(self.tree, question)
                + "<div class='so-big'><div class='so-big-slot' data-level='plan'></div>"
                  "<div class='so-big-slot' data-level='interpretation'></div></div></header>"
                + "".join(sections)
                + (review.html(self.tree, self.tree.doc_root, question, prefix) if self.tree.doc_root else "")
                + "</div>")
        self.write(relative, page(f"Sign-offs · {question.number or question.label}", body, prefix, question.project,
                                  self.tree, here="Progress"))

    def questions_html(self, project: str, prefix: str, context: LinkContext, heading: bool = True) -> str:
        """On an experiment page: each question as a heading, its answer, and links to its conclusions (their text
        is on their own pages: the answer already says it)."""
        blocks = []
        for question in questions.questions(self.tree, project):
            conclusions = questions.evidence(self.tree, question)[2]
            summary = questions.answer(question)
            blocks.append(f"<div class='qblock'><h3 class='qhead'>{fullname_link(question, prefix)} "
                          f"<a href='{prefix}{question.url}'>{esc(question.title)}</a>"
                          f"<span class='pills'>{status_pill(question)}</span></h3>"
                          + (f"<div class='answer'>{render_markdown(summary, context)}</div>" if summary else
                             "<p class='help'>No answer yet.</p>")
                          + (f"<p class='answer-basis'>{'Conclusion' if len(conclusions) == 1 else 'Conclusions'}: "
                             + " ".join(f"{node_link(member, prefix)} {status_pill(member)}" for member in conclusions)
                             + "</p>" if conclusions else "") + "</div>")
        return (f"<section class='questions not-annotatable'>{'<h2>Questions</h2>' if heading else ''}"
                f"{''.join(blocks)}</section>" if blocks else "")

    def index_html(self, project: str, prefix: str) -> str:
        """The experiment's analysis pages (hypotheses, steps, results, conclusions) as one table, with a filter per
        kind and pages of PAGE_ROWS rows (kea.js). Every other kind is under Map → Objects."""
        members = sorted((node for node in self.tree.nodes.values() if node.project == project and node.type in INDEX_KINDS),
                         key=lambda item: (INDEX_KINDS.index(item.type), natural(item.number), natural(item.title)))
        objects = f"<a href='{prefix}{project}/objects.html'>Map → Objects</a>"
        if not members:
            return (f"<section class='about not-annotatable'><h2>Pages of this experiment</h2><p class='help'>No "
                    f"hypotheses, steps, results or conclusions yet. Every page, by type: {objects}.</p></section>")
        counts = {kind: sum(member.type == kind for member in members) for kind in INDEX_KINDS}
        chips = (f"<button type='button' class='obj-chip on' data-kind=''>all <span class='obj-count'>{len(members)}"
                 "</span></button>" + "".join(
                     f"<button type='button' class='obj-chip' data-kind='{kind}'>{TYPE_PLURALS.get(kind, kind).lower()} "
                     f"<span class='obj-count'>{count}</span></button>" for kind, count in counts.items() if count))
        return (f"<section class='about not-annotatable'><h2>Pages of this experiment</h2><p class='help'>The "
                f"hypotheses, steps, results and conclusions. Every page by type, resources, terms and references "
                f"included: {objects}.</p><div class='kind-filter obj-chips'>{chips}</div>"
                f"<div class='paged' data-rows='{PAGE_ROWS}'>{self.node_table(members, prefix)}</div></section>")

    def node_page(self, node: Node) -> None:
        prefix = prefix_for(node.url)
        context = self.context(node.project, prefix, node.key)
        pills = (status_pill(node) + detail_pills(node)
                 + (self.review_pill(node.project, prefix) if node.id == "home" else "")
                 + self.stability_pill(node)
                 + (f" <span class='pill'>experiment {esc(self.experiment_version(node.project))}</span>"
                    if node.id == "home" and self.experiment_version(node.project) else "")
                 + (f" <span class='pill' title='The claim, test and expectation were fixed before this test was run (possibly after other results had been seen)'>written before its test{self.version_note(node)}</span>"
                    if node.header.get("fixed_before_results") is True
                    else " <span class='pill s-exploratory'>written after results</span>"
                    if node.header.get("fixed_before_results") is False else ""))
        confirmed = node.header.get("confirmed")
        if confirmed:            # written by the agent after a reader pressed Confirm (feedback/tags.py)
            by = confirmed.get("by", "") if isinstance(confirmed, dict) else str(confirmed)
            when = str(confirmed.get("date", "")) if isinstance(confirmed, dict) else ""
            pills += (f" <span class='pill fb-pp-ok' title='Confirmed by {esc(by)}{(' on ' + esc(when)) if when else ''}"
                      f"{(', version ' + esc(str(confirmed.get('version', '')))) if isinstance(confirmed, dict) and confirmed.get('version') else ''}'>"
                      f"✓ confirmed{(' by ' + esc(by)) if by else ''}</span>")
        signed = graph.signatures(node)
        if signed:              # sign-offs (Approve on the site, or the owner in chat), bound to the wording (signing.py)
            holding = [item for item in signed if signing.holds(item, node)]
            detail = "; ".join(signing.describe(item, node, self.tree) for item in signed)
            if holding and not node.chain_ok:      # its own wording holds, but a page it was built on changed
                names = ", ".join(dict.fromkeys(str(item.get("by") or "?") for item in holding))
                if node.upstream_changed and not node.held_by:
                    above_text = esc(", ".join(self.tree.nodes[key].label for key, _ in node.upstream_changed))
                    pills += (f" <span class='pill s-recheck' title='Signed off by {esc(names)}, but {above_text} "
                              f"changed since: the sign-off does not count until it is given again. {esc(detail)}'>"
                              f"signed by {esc(names)} · {above_text} changed since</span>")
                else:
                    held_roots = propagation.roots(self.tree, node)
                    above_text = esc(", ".join(
                        (f"{self.tree.nodes[key].project} " if self.tree.nodes[key].project != node.project else "")
                        + self.tree.nodes[key].label for key, _ in held_roots) or "a page above")
                    pills += (f" <span class='pill s-recheck s-held' data-roots='{esc(' '.join(key for key, _ in held_roots))}' "
                              f"data-names='{esc(names)}' title='Still signed by {esc(names)}, but held: "
                              f"{above_text} needs a sign-off again first; then this sign-off counts again. {esc(detail)}'>"
                              f"signed by {esc(names)} · held by {above_text}</span>")
            elif holding:
                names = ", ".join(dict.fromkeys(str(item.get("by") or "?") for item in holding))
                minor = sum(len(item.get("minor") or []) for item in holding if signing.state(item, node) == "minor")
                asked = any(signing.state(item, node) == "asked" for item in holding)
                batches = list(dict.fromkeys(signing.batch_label(item, self.tree) for item in holding if item.get("batch")))
                pills += (f" <span class='pill fb-pp-ok' title='Signed off: {esc(detail)}'>✓ approved by {esc(names)}"
                          + (f" · batch: with {esc(', '.join(batches))}'s design" if batches else "")
                          + (" · changed as asked since" if asked else "")
                          + (f" · {minor} minor edit{'s' if minor > 1 else ''} since" if minor and not asked else "")
                          + "</span>")
            else:
                names = ", ".join(dict.fromkeys(str(item.get("by") or "?") for item in signed))
                pills += (f" <span class='pill s-recheck' title='{esc(detail)}. Compare the versions under History; "
                          f"Approve signs the new wording.'>changed since {esc(names)} signed</span>")
        kind_html = (f"{icons.svg(node.type)}Experiment" if node.type == "experiment" else fullname_inner(node))
        # the page's own content (title, summary, text, its figure) in a frame in the type's colour; what Kea knows
        # about the page (sources, pages below, connections, versions, comments) follows under "Metadata"
        parts = [crumbs(self.trail(node, prefix), prefix), whereami.strip_html(self.tree, node, prefix),
                 # an experiment without questions: "Start here", the brief, above everything else (start_box)
                 self.start_box(node) if node.type == "experiment" and node.id == "home" else "",
                 self.design_banner(node), self.signoff_route(node, prefix),
                 f"<div class='node-content' data-type='{esc(node.type)}'{self.signoff_data(node, prefix)}"
                 f"{' data-waiting=1' if node.waiting else ''} data-drop='{esc(self.drop_labels(node))}'"
                 f" data-go='{esc(graph.go_action(self.tree, node))}' data-version='{esc(self.page_version(node))}'"
                 f" style='--kc:{TYPE_COLOURS.get(node.type, '#556')}'"
                 f"{' data-confirmed=1' if confirmed else ''}>",
                 f"<div class='kindrow not-annotatable'><span class='kind k-{esc(node.type)}'>{kind_html}</span>"
                 f"<span class='pills'>{pills}</span></div>"
                 + propagation.notice_html(self.tree, node, prefix) + signing.asked_notice_html(self.tree, node, prefix) +
                 # the page as written (title, summary, text): set apart in Kea's typewriter face, indented
                 f"<div class='given'><h1><span class='node-title'>{esc(node.tag_title)}</span></h1>"
                 + ("" if repeats_body(node) else f"<div class='short'>{esc(node.short)}</div>")]
        if node.type == "figure":
            parts.append(self.figure_html(node, prefix, context, True))
        # figures: ![[f-…]] in the text places a figure there; the others, and the page's data files, go under their
        # own separator after the text (media_html)
        embedded = re.findall(r"^!\[\[([\w-]+)\]\]\s*$", node.body, flags=re.M)
        self.featured.setdefault(node.key, set())
        if node.type == "artefact":
            panel, download = artefacts.artefact_panel(str(node.header["path"]), prefix, node.header.get("access"),
                                                       self.downloads)
            if download:
                self.downloads.add(download)
            parts.append(panel)
        if node.type == "resource":
            parts.append(resource_panel(node))
        body_text = node.body
        if node.type == "figure":   # an Obsidian-style embed of the figure's own image: already shown above
            embeds = re.findall(r"!\[[^\]]*\]\(([^)]+)\)", body_text)
            stale = [embed for embed in embeds if Path(embed).name != Path(str(node.header.get("image", ""))).name]
            if stale:
                self.tree.notes.append(f"{node.key}: image embed {stale[0]} differs from image: (update the embed)")
            body_text = "\n".join(line for line in body_text.split("\n")
                                   if not (line.strip().startswith("![") and Path(str(node.header.get("image", ""))).name
                                           in line))
        if node.type == "hypothesis" and (node.header.get("prediction") or node.header.get("criterion")):
            # what was expected and what counts as support: part of the claim, fixed with it before the test
            parts.append("<dl class='prediction'>" + "".join(
                f"<dt class='not-annotatable'>{label}</dt><dd>{render_markdown(str(node.header[name]), context)}</dd>"
                for name, label in (("prediction", "Prediction"), ("criterion", "Counts as support if"))
                if node.header.get(name)) + "</dl>")
        if node.type == "question" and not questions.answer(node) and questions.evidence(self.tree, node)[2]:
            self.tree.notes.append(f"{node.key}: no answer: summary (two or three sentences: the answer, how "
                                   "sure, the main limit; shown on the question and experiment pages and in the PDF)")
        if node.id == "home" and render.SOLE_PROJECT == node.project:
            # the start of a one-experiment site: the project's own summary when it says something else
            project_summary = questions.project_summary(self.tree)
            intro, _ = questions.split_intro(node.body)
            if project_summary and " ".join(project_summary.split()) != " ".join(intro.split()):
                parts.append(f"<div class='project-summary'><span class='answer-label not-annotatable'>The project"
                             f"</span>{render_markdown(project_summary, context)}</div>")
            parts.append("<p class='help not-annotatable'>New here? <a href='../help.html'>How to read this site</a>.</p>")
        figures_here = {}
        def embed(match: re.Match) -> str:
            target = self.tree.nodes.get(f"{node.project}:{match.group(1)}")
            if target is None or target.type != "figure":
                self.broken.append(f"{node.key}: figure embed ![[{match.group(1)}]]")
                return match.group(0)
            figures_here[target.id] = self.featured_figure(target, prefix, context)
            self.featured[node.key].add(target.key)
            return f"\n<div data-kea-figure=\"{target.id}\"></div>\n"
        body_text = re.sub(r"^!\[\[([\w-]+)\]\]\s*$", embed, body_text, flags=re.M)
        article = render_markdown(body_text, context)
        for figure_id, html_figure in figures_here.items():
            article = re.sub(rf"(?:<p>)?<div data-kea-figure=\"{figure_id}\"></div>(?:</p>)?", lambda _: html_figure, article)
        parts.append(f"<article>{article}</article></div>")
        colour = TYPE_COLOURS.get(node.type, '#556')
        parts.append("</div>")
        if node.type in ("question", "experiment") and questions.answer(node):
            # the answer: field is a summary of the evidence, not part of the question: under its own rule, so the
            # question's text above stands alone; on an experiment page it is the progress so far (Kea 1.32.2), kept
            # out of the signed text so that a progress update does not hold the questions below it
            _, results, conclusions = (questions.evidence(self.tree, node) if node.type == "question" else ([], [], []))
            basis = " ".join(node_link(item, prefix) for item in list(conclusions) + list(results))
            label = "Answer so far" if node.type == "question" else "So far"
            drafts = [item for item in conclusions if item.waiting and not item.header.get("approved")]
            if drafts:                    # the answer rests on conclusions nobody has reviewed yet: a draft too
                label = "Draft answer"
                basis += (f" <span class='pill s-waiting s-draft' title='Rests on conclusion(s) not yet reviewed by the "
                          f"owner'>draft · {len(drafts)} conclusion(s) not reviewed</span>")
            parts.append(f"<div class='node-data-sep not-annotatable' style='--kc:{colour}'><span class='sep-label'>{label}</span></div>"
                         f"<div class='answer answer-summary'>{render_markdown(questions.answer(node), context)}"
                         + (f"<p class='answer-basis not-annotatable'>From {basis}</p>" if basis else "") + "</div>")
        if node.type == "question":
            parts.append(self.signoff_card(node, prefix))
        tabs = []
        if node.type == "experiment" and node.id == "home":
            tabs = self.experiment_tabs(node, prefix, context)
        else:
            parts.append(self.media_html(node, prefix, context, embedded, colour))
        # what ran (kea run, 1.40): a step's command and last run; for its results, figures, artefacts the run
        # that wrote their files; visible here, not folded under About
        if node.type == "step":
            parts.append(runs.summary_line(self.tree, node, prefix))
            run_tab = runs.runs_tab(self.tree, node, prefix)
            if run_tab:
                tabs.append(run_tab)
        elif node.type in ("result", "figure", "artefact"):
            parts.append(runs.made_by_line(self.tree, node, prefix))
        uid = str(node.header.get("uid") or "")
        pid = ""
        if uid:      # the permanent identifiers, atop the About tab; a click copies the link (TOPBAR_JS)
            from kea.docsite import identity
            version = identity.version_of(node)
            pid = (f"<span class='pid'>Permanent identifier <a class='pid-copy' href='{prefix}id/{esc(uid)}' "
                   f"title='The page, as it is now: stays the same when it is edited, renamed or moved. Click to copy "
                   f"the link'>kea:{esc(uid)}</a> · this version <a class='pid-copy' "
                   f"href='{prefix}id/{esc(uid)}@{esc(version)}' title='Exactly this text: cite this to point at what "
                   f"you read. Click to copy the link'>@{esc(version)}</a></span>")
        # what follows the text: tabs under one separator (About this page; Changes and Comments from comments.inject)
        # the permanent identifiers open the About tab (on the separator line they pushed the tabs onto two rows)
        about = self.about_html(node, prefix, context)
        if not (node.type == "experiment" and node.id == "home"):     # the small graph first; the lists one click away
            from kea.docsite import neighbours
            small = neighbours.html(self.tree, node, prefix, lambda other: node_href(other, prefix))
            if small:
                about = ("<div class='about-views not-annotatable' data-view='graph'><div class='about-switch' role='group' "
                         "aria-label='Show the links as'><button type='button' data-view='graph' aria-pressed='true'>Graph"
                         "</button><button type='button' data-view='list' aria-pressed='false'>List</button></div>"
                         f"<div class='about-graph'>{small}</div><div class='about-list'>{about}</div></div>")
        tabs.append(("about", "About this page", "", (f"<div class='pid-line not-annotatable'>{pid}</div>" if pid else "")
                     + about))
        parts.append(tab_strip(colour, tabs))
        self.broken += [f"{node.key}: [[{target}]]" for target in context.broken]
        title = f"{node.number} {node.title}" if node.number else node.title
        self.write(node.url, page(title, "".join(parts), prefix, node.project, self.tree, node=node), node.key,
                   node.source)

    def objects_page(self, project: str) -> None:
        """<experiment>/objects.html: every page of the experiment in one table that scales to thousands of pages:
        search, subsets by type and status, sorting and pages of 50 rows (static/objects.js; the rows are JSON in the
        page). Data and Code (site-wide) are linked from it and sit under Objects in the menu."""
        relative = f"{project}/objects.html"
        prefix = prefix_for(relative)
        members = [node for node in self.tree.nodes.values() if node.project == project and node.id != "home"]
        present = sorted({node.type for node in members}, key=lambda kind: CHILD_ORDER.index(kind) if kind in CHILD_ORDER else 99)
        data = {"prefix": prefix,
                "types": [{"key": kind, "label": TYPE_PLURALS.get(kind, kind)} for kind in present],
                "icons": {kind: icons.svg(kind) for kind in present},
                "rows": [{"id": node.id, "k": node.type, "n": node.tag, "t": node.tag_title, "s": node.short,
                          "st": str(node.status or ""), "h": node.url, "r": status_row_class(node)} for node in members]}
        payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
        contents = " · ".join(f"<a href='#type={esc(kind)}'>{esc(TYPE_PLURALS.get(kind, kind))} "
                              f"({sum(node.type == kind for node in members)})</a>" for kind in present)
        body = (crumbs([(project, f"{prefix}{project}/home.html"), ("Objects", None)], prefix)
                + f"<h1>Objects</h1><p class='help not-annotatable'>All {len(members)} pages of this experiment: "
                f"{contents}. Also: <a href='{prefix}data.html'>data files</a> and <a href='{prefix}code/index.html'>code</a>.</p>"
                + "<div id='objects' class='not-annotatable'><noscript>This list needs JavaScript; the "
                f"<a href='{prefix}{project}/map.html'>map</a> shows the same pages as a tree.</noscript></div>"
                + f"<script type='application/json' id='objects-data'>{payload}</script>"
                + f"<script src='{prefix}_assets/objects.js'></script>")
        self.write(relative, page(f"Objects · {project}", body, prefix, project, self.tree, here="Objects"))

    def tree_size(self, node: Node) -> int:
        """How many pages lie under `node` in the tree (all depths)."""
        return sum(1 + self.tree_size(child) for child in self.tree.children(node))

    def retired_page(self, node: Node) -> None:
        """A page retired with kea drop --apply (propagation.py): kept at its address, marked retired, with why and
        what replaced it; it is in no list, map, route or count."""
        relative = node.url
        prefix = prefix_for(relative)
        stamp = node.header.get("retired") if isinstance(node.header.get("retired"), dict) else {}
        replaced = self.tree.resolve(str(stamp.get("replaced_by") or ""), node.project) if stamp.get("replaced_by") else None
        context = LinkContext(self.tree, node.project, prefix, self.code_href, self.data_href, node.key)
        body = (crumbs([(node.project, f"{prefix}{node.project}/home.html"), ("Map", f"{prefix}{node.project}/map.html"),
                        (f"{node.title} (retired)", None)], prefix)
                + f"<div class='retired-notice not-annotatable'><b>Retired {esc(str(stamp.get('date', '')))}.</b> "
                  f"{esc(str(stamp.get('because', '')))}"
                + (f" Replaced by {node_link(replaced, prefix)}." if replaced else "")
                + " This page is kept as a record; it is no longer part of the analysis.</div>"
                + f"<p class='help'>{esc(full_kind(node))}</p><h1>{esc(node.title)}</h1><div class='short'>{esc(node.short)}</div>"
                + f"<article>{render_markdown(node.body, context)}</article>")
        self.write(relative, page(f"{node.title} (retired)", body, prefix, node.project, self.tree), node.key, node.source)

    def map_page(self, project: str) -> None:
        relative = f"{project}/map.html"
        prefix = prefix_for(relative)
        home = self.tree.projects[project]

        def branch(node: Node, open_: bool = True) -> str:
            children = self.tree.children(node)
            info = self.stability.of(node.source)
            line = (f"{tagline(node, prefix) if node.tag else type_badge(node) + node_link(node, prefix)} "
                    f"{status_pill(node)} <span class='dot stab-{info.state}' title='{esc(info.text)}'></span>")
            if not children:
                return f"<li>{line}</li>"
            count = f" <span class='help' title='Pages under it'>({self.tree_size(node)})</span>"
            return (f"<li><details class='tree'{' open' if open_ else ''}><summary>{line}{count}</summary><ul class='tree'>"
                    + "".join(branch(child) for child in children) + "</ul></details></li>")

        def group(title: str, nodes: list[Node], hint: str) -> str:
            """A heading of its own that folds a kind of page away (shut when the map opens)."""
            if not nodes:
                return ""
            return (f"<details class='tree map-group'><summary><h2 title='{esc(hint)}'>{esc(title)} "
                    f"<span class='count'>{len(nodes)}</span></h2></summary><ul class='tree not-annotatable'>"
                    + "".join(branch(node, False) for node in nodes) + "</ul></details>")
        # the experiment first; then its questions, each folded to one line (the route of a question opens on a
        # click); then the other pages under it; the reference material last, under headings, folded
        children = self.tree.children(home)
        aside = {"resource": ("Resources", "Data, software, protocols and services the work uses"),
                 "term": ("Terms", "The glossary"), "reference": ("References", "The literature cited")}
        questions = [node for node in children if node.type == "question"]
        rest = [node for node in children if node.type != "question" and node.type not in aside]
        kinds = list(dict.fromkeys(TYPE_PLURALS.get(node.type, node.type) for node in rest))
        rest_title = (" and ".join([", ".join(kinds[:-1]), kinds[-1]]) if len(kinds) > 1 else kinds[0]) if kinds else ""
        rest_title = rest_title[:1] + rest_title[1:].lower()
        info = self.stability.of(home.source)
        top = (f"{type_badge(home)}{node_link(home, prefix)} {status_pill(home)} "
               f"<span class='dot stab-{info.state}' title='{esc(info.text)}'></span>")
        body = (crumbs([(project, f"{prefix}{home.url}"), ("Map", None)], prefix)
                + f"<h1>Map of {esc(project)}</h1><p class='help'>Every page in its place in the tree, the questions "
                  "first, each folded to one line (▸ opens it); hover a title for its one-line summary; the dot shows "
                  "how settled a page is (amber: changed in the latest release or now, grey: unchanged since, green: "
                  "unchanged for 3 or more releases). <a href='#' onclick=\"document.querySelectorAll('details.tree')"
                  ".forEach(d=>d.open=true);return false\">expand all</a> · <a href='#' onclick=\"document"
                  ".querySelectorAll('details.tree').forEach(d=>d.open=false);return false\">collapse all</a></p>"
                + f"<p class='not-annotatable map-top'>{top}</p>"
                + (f"<h2>Questions <span class='count'>{len(questions)}</span></h2><ul class='tree not-annotatable'>"
                   + "".join(branch(node, False) for node in questions) + "</ul>" if questions else "")
                + (f"<h2>{esc(rest_title)} <span class='count'>{len(rest)}</span></h2><ul class='tree not-annotatable'>"
                   + "".join(branch(node, False) for node in rest) + "</ul>" if rest else "")
                + "".join(group(title, [node for node in children if node.type == kind], hint)
                          for kind, (title, hint) in aside.items()))
        retired = sorted((node for node in self.tree.retired.values() if node.project == project),
                         key=lambda node: (str((node.header.get("retired") or {}).get("date", "")), node.id), reverse=True)
        if retired:      # kea drop --apply: out of the analysis, kept as a record
            body += (f"<details class='tree map-group'><summary><h2 title='Pages retired with their branch; kept as a record'>"
                     f"Retired <span class='count'>{len(retired)}</span></h2></summary><ul class='tree not-annotatable'>"
                     + "".join(f"<li><a href='{prefix}{node.url}'>{esc(full_kind(node))}: {esc(node.title)}</a> "
                               f"<span class='help'>{esc(str((node.header.get('retired') or {}).get('date', '')))} · "
                               f"{esc(str((node.header.get('retired') or {}).get('because', '')))}</span></li>"
                               for node in retired) + "</ul></details>")
        self.write(relative, page(f"Map · {project}", body, prefix, project, self.tree, here="Map"))


    # columns of the relations graph, left to right (question → hypothesis → result → conclusion)
    GRAPH_COLUMNS = {"experiment": 0, "premise": 1, "question": 1, "hypothesis": 2, "decision": 2, "step": 3,
                     "artefact": 4, "resource": 4, "result": 5, "figure": 6, "caveat": 6, "conclusion": 7, "term": 8,
                     "reference": 8}
    GRAPH_HIDDEN = ("artefact", "resource", "figure", "term", "reference")        # unticked when the page opens
    TYPE_COLOURS = {"experiment": "#333333", "premise": "#6a4c93", "question": "#1f77b4", "hypothesis": "#a23c9e",
                    "step": "#2a7f62", "result": "#8c564b", "conclusion": "#c0392b", "decision": "#757575",
                    "figure": "#17818a", "artefact": "#966d09", "caveat": "#c64f00", "term": "#556677",
                    "reference": "#556677", "resource": "#5b6b2f"}
    RELATION_COLOURS = {"supports": "#1b7f4b", "supported_by": "#1b7f4b", "opposes": "#c0392b",
                        "opposed_by": "#c0392b", "limits": "#c64f00", "answers": "#1f77b4", "tests": "#a23c9e",
                        "relies_on": "#6a4c93"}

    def relations_page(self, project: str) -> None:
        """An interactive graph of the typed relations of one experiment (Cytoscape.js, copied into the site)."""
        from kea.docsite.nodes import FORWARD_LABELS
        relative = f"{project}/relations.html"
        prefix = prefix_for(relative)
        members = [node for node in self.tree.nodes.values() if node.project == project]
        columns: dict[int, list[Node]] = {}
        for node in members:
            columns.setdefault(self.GRAPH_COLUMNS.get(node.type, 8), []).append(node)
        elements, positions = [], {}
        for column, nodes in columns.items():
            nodes.sort(key=lambda item: (CHILD_ORDER.index(item.type) if item.type in CHILD_ORDER else 99,
                                         len(item.number), item.number, item.id))
            for row, node in enumerate(nodes):
                positions[node.key] = {"x": column * 230, "y": row * 64}
        for node in members:
            label = f"{node.number} {node.title}" if node.number else node.title
            elements.append({"group": "nodes", "data": {
                "id": node.key, "label": label if len(label) <= 60 else label[:57] + "…", "type": node.type,
                "colour": self.TYPE_COLOURS.get(node.type, "#556677"), "url": f"{prefix}{node.url}",
                "title": label, "short": node.short, "status": str(node.status or ""),
                "stability": self.stability.of(node.source).state,
                "stability_text": self.stability.of(node.source).text},
                "position": positions[node.key]})
        relation_names: set[str] = set()
        for node in members:
            if node.parent and f"{project}:{node.parent}" in self.tree.nodes:
                elements.append({"group": "edges", "data": {
                    "id": f"parent|{node.key}", "source": f"{project}:{node.parent}", "target": node.key,
                    "relation": "parent", "label": "", "colour": "#d0d4dc"}})
            for relation, targets in node.relations.items():
                for target in targets:
                    if target in self.tree.nodes and self.tree.nodes[target].project == project:
                        relation_names.add(relation)
                        elements.append({"group": "edges", "data": {
                            "id": f"{relation}|{node.key}|{target}", "source": node.key, "target": target,
                            "relation": relation, "label": FORWARD_LABELS.get(relation, relation).lower(),
                            "colour": self.RELATION_COLOURS.get(relation, "#8a94a6")}})
        types_present = sorted({node.type for node in members},
                               key=lambda kind: CHILD_ORDER.index(kind) if kind in CHILD_ORDER else 99)
        type_boxes = "".join(
            f"<label><input type='checkbox' data-type='{esc(kind)}'"
            f"{'' if kind in self.GRAPH_HIDDEN else ' checked'}> <span class='badge t-{esc(kind)}'>"
            f"{esc(TYPE_PLURALS.get(kind, kind))}</span></label> " for kind in types_present)
        relation_boxes = "".join(
            f"<label><input type='checkbox' data-relation='{esc(name)}' checked> "
            f"<span style='border-bottom:3px solid {self.RELATION_COLOURS.get(name, '#8a94a6')}'>"
            f"{esc(FORWARD_LABELS.get(name, name).lower())}</span></label> " for name in sorted(relation_names))
        relation_boxes += ("<label><input type='checkbox' data-relation='parent'> "
                           "<span style='border-bottom:3px solid #d0d4dc'>tree (parent)</span></label>")
        home = self.tree.projects[project]
        body = (crumbs([(project, f"{prefix}{home.url}"), ("Relations", None)], prefix)
                + f"<h1>Relations in {esc(project)}</h1>"
                "<div class='short'>Every page as a box, coloured by type, and every typed relation as an arrow "
                "(supports, opposes, answers, tests, limits, …). Left to right: questions, hypotheses, steps, "
                "results, conclusions. Hover a box for its summary, click it to open the page, drag to rearrange, "
                "scroll to zoom. Border: amber = changed in the latest release or now, green = unchanged for 3 or more releases. "
                "The tree view is the <a href='map.html'>map</a>.</div>"
                f"<div class='box not-annotatable'><b>Show page types:</b> {type_boxes}<br><b>Show relations:</b> "
                f"{relation_boxes} <button id='graph-fit'>fit</button></div>"
                "<div id='graph' class='not-annotatable' style='height:72vh;border:1px solid var(--line);"
                "border-radius:8px;background:#fff'></div><div id='graph-tip' class='graph-tip' hidden></div>"
                "<style>.graph-tip{position:fixed;max-width:380px;background:#1d2330;color:#fff;font-size:13px;"
                "padding:7px 10px;border-radius:6px;pointer-events:none;z-index:50}</style>"
                f"<script src='{prefix}_assets/cytoscape.min.js'></script>"
                f"<script>const GRAPH = {json.dumps(elements)};</script>"
                "<script>" + RELATIONS_JS + "</script>")
        self.write(relative, page(f"Relations · {project}", body, prefix, project, self.tree, here="Relations"))

    # ------------------------------------------------------------------ other pages
    def code_pages(self) -> None:
        for path, code_file in self.code.files.items():
            relative = self.code.page_of(path)
            prefix = prefix_for(relative)
            used = [(text, f"{prefix}{url}") for text, url in self.code_used_on.get(path, [])]
            body = crumbs([("Code", f"{prefix}code/index.html"), (path, None)], prefix) + \
                codepages.code_body(code_file, prefix, used)
            self.write(relative, page(path, body, prefix, None, self.tree).replace(
                "</style>", codepages.pygments_css() + "</style>", 1), f"code/{path}", PROJECT_ROOT / path)
        prefix = prefix_for("code/index.html")
        self.write("code/index.html", page("Code", crumbs([("Code", None)], prefix) +
                                           codepages.index_body(self.code, prefix), prefix, None, self.tree))

    def run_pages(self) -> None:
        """<experiment>/runs/<step id>/<run id>.html: one page per record in doc/_runs (kea run, 1.40)."""
        for step_runs in self.tree.runs.values():
            for run in step_runs:
                relative = run.url()
                prefix = prefix_for(relative)
                body = runs.run_page_body(self.tree, run, prefix, self.code_href)
                title = f"Run of {run.data.get('step_label') or run.step} · {run.when()}"
                self.write(relative, page(title, body, prefix, run.step.partition(":")[0], self.tree, wide=True).replace(
                    "</style>", codepages.pygments_css() + "</style>", 1))

    def change_pages(self) -> list[changes.Run]:
        from kea.feedback import store
        threads = store.threads()
        commits = changes.all_commits()
        for commit in commits:
            relative = f"commits/{commit.short}.html"
            prefix = prefix_for(relative)
            body = crumbs([("History", f"{prefix}changes/index.html"), (f"commit {commit.short}", None)], prefix) \
                + changes.commit_body(commit, self.tree, threads, self.code_href, prefix)
            self.write(relative, page(f"Commit {commit.short}", body, prefix, None, self.tree, wide=True))
        runs = changes.load_runs(commits)
        for run in runs:
            relative = f"changes/{run.id}.html"
            prefix = prefix_for(relative)
            context = self.context(next(iter(self.tree.projects), ""), prefix)
            body = (crumbs([("History", f"{prefix}changes/index.html"), (run.id, None)], prefix)
                    + f"<h1>{esc(run.title)}</h1><p class='help'>Run <code>{esc(run.id)}</code> · {esc(run.date)}</p>"
                    + f"<article>{render_markdown(run.body, context)}</article>"
                    + changes.run_generated(run, self.tree, threads, self.code_href, prefix))
            self.broken += [f"run {run.id}: [[{target}]]" for target in context.broken]
            self.write(relative, page(run.title, body, prefix, None, self.tree), f"changes/{run.id}", run.source)
        prefix = prefix_for("changes/index.html")
        run_items = "".join(f"<li><a href='{run.id}.html'>{esc(run.title)}</a> <span class='help'>{esc(run.date)} · "
                            f"{len(run.commits)} commit(s)</span></li>" for run in runs)
        commit_items = "".join(f"<li><a href='../commits/{esc(commit.short)}.html'><code>{esc(commit.short)}</code></a> "
                               f"{esc(commit.date)} · {esc(commit.subject)}"
                               f"{' · run ' + esc(commit.run) if commit.run else ''}</li>" for commit in commits)
        release_rows = "".join(
            f"<tr><td><b>{esc(release.label)}</b></td><td>{esc(release.date.replace('T', ' ')[:16])}</td>"
            f"<td>{esc(release.kind)}</td><td>"
            + changes.run_link(release.run, prefix)
            + f"</td><td>{cycle_cell(release.cycle)}</td>"
            f"<td><a href='../commits/{esc(release.short)}.html'><code>{esc(release.short)}</code></a></td>"
            f"<td>{esc(release.reason)}</td></tr>"
            for release in reversed(self.site_releases))
        versions_html = ("<h2>Versions</h2><p class='help'>Semantic versions chosen at each release (MAJOR: a "
                         "conclusion changes direction or is withdrawn; MINOR: new results or pages; PATCH: wording "
                         "only; before 1.0 a major change counts as minor). Each is a git tag: <code>git checkout "
                         f"{esc(versions.tag_name('0.2.0'))} &amp;&amp; make site</code> rebuilds it."
                         + ("" if mode.MODE == "public" else " See also the <a href='../history.html'>history of review "
                            "cycles</a>.") + "</p><table class='not-annotatable'><tr><th>version</th>"
                         "<th>released</th><th>kind</th><th>run</th><th>plan</th><th>commit</th><th>why</th></tr>"
                         f"{release_rows}</table>") if self.site_releases else ""
        body = (crumbs([("History", None)], prefix) + "<h1>History: what changed</h1>"
                "<div class='short'>Each agent run writes one entry (what was asked, what changed, what was found, what "
                "was not done); the site adds its commits, the pages it changed and the comments it answered.</div>"
                + versions_html +
                f"<h2>Runs</h2><ul>{run_items or '<li class=help>none</li>'}</ul>"
                f"<h2>All commits</h2><ul class='not-annotatable'>{commit_items}</ul>")
        self.write("changes/index.html", page("History", body, prefix, None, self.tree))
        return runs

    def start_extras(self, runs: list[changes.Run]) -> str:
        """With one experiment, what the project page would show, on the experiment page: the latest run and the
        site's own pages."""
        html = ""
        if runs:
            run = runs[0]
            html += (f"<section class='about not-annotatable'><h2>Latest run</h2><table class='nodes'><colgroup><col "
                     f"class='c-page'><col><col class='c-status'></colgroup><tr><td><a href='../changes/{run.id}.html'>"
                     f"{esc(run.title)}</a></td><td>{esc(run.date)}</td><td>{len(run.commits)} commit(s)</td></tr></table>"
                     "</section>")
        listing = getattr(self, "site_listing", None)
        if listing:
            html += ("<section class='about not-annotatable'><h2>About this site</h2><ul>" + "".join(
                f"<li><a href='../{esc(href)}'>{esc(title)}</a> <span class='help'>{esc(short)}</span></li>"
                for href, title, short in listing) + "</ul></section>")
        return html

    def home_page(self, runs: list[changes.Run]) -> None:
        # The site opens on the graph: index.html sends readers to explore.html (with the #page they asked for).
        # Written outside self.pages: it is no page of its own, so it holds no comments and no key.
        target = "explore.html"
        (self.site / "index.html").write_text(
            "<!doctype html><html lang='en'><head><meta charset='utf-8'>"
            f"<meta http-equiv='refresh' content='0; url={target}'><link rel='canonical' href='{target}'>"
            f"<title>{esc(SETTINGS['title'])}</title><script>location.replace('{target}' + location.hash)"
            f"</script></head><body><p><a href='{target}'>{esc(SETTINGS['title'])}</a></p></body></html>",
            encoding="utf-8")
        if render.SOLE_PROJECT:
            # one experiment: its page is the start page (comments and permanent ids belong to it, so the project
            # front page is not drawn twice)
            return
        experiments = self.node_table(list(self.tree.projects.values()), "",
                                      extra=lambda home: self.review_pill(home.project, ""))
        latest = ""
        if runs:
            run = runs[0]
            latest = (f"<h2>Latest run</h2><table class='nodes'><colgroup><col class='c-page'><col><col class='c-status'>"
                      f"</colgroup><tr><td><a href='changes/{run.id}.html'>{esc(run.title)}</a></td>"
                      f"<td>{esc(run.date)}</td><td>{len(run.commits)} commit(s)</td></tr></table>")
        summary = questions.project_summary(self.tree)
        if not summary:
            self.tree.notes.append("site: no executive summary for the project (doc/_summary.md; with one "
                                   "experiment, the text of its home page before the first ## heading)")
        context = self.context(next(iter(self.tree.projects), ""), "")
        body = (crumbs([], "") + f"<h1>{esc(SETTINGS['heading'])}</h1>"
                + (f"<h2>Summary</h2><article>{render_markdown(summary, context)}</article>" if summary else
                   "<div class='short'>Working documentation of the project: each experiment is a tree of small "
                   "pages (questions, premises, hypotheses, steps, results, conclusions, caveats).</div>")
                + "<p class='help not-annotatable'>New here? <a href='help.html'>How to read this site</a>.</p>"
                + f"<h2>Experiments</h2><div class='not-annotatable' data-page-type='project'>{experiments}"
                + "<p class='help'>To add an experiment: <b>Propose ▸ an experiment</b> in the page buttons; the "
                  "agent writes it in the next run.</p></div>" + latest
                + ("<h2>About this site</h2><ul class='not-annotatable'>" + "".join(
                    f"<li><a href='{esc(href)}'>{esc(title)}</a> <span class='help'>{esc(short)}</span></li>"
                    for href, title, short in getattr(self, "site_listing", [])) + "</ul>"
                   if getattr(self, "site_listing", None) else ""))
        self.broken += [f"doc/_summary.md: [[{target}]]" for target in context.broken]
        # the summary's own file makes the front page editable (Edit, section and selection edits)
        summary_file = PROJECT_ROOT / "doc" / "_summary.md"
        summary_source = summary_file if summary_file.exists() else \
            next(iter(self.tree.projects.values())).source if len(self.tree.projects) == 1 and summary else None
        # start.html keeps the thread key "index.html": comments made when the front page was index.html stay on it
        self.write("start.html", page(SETTINGS["title"], body, "", None, self.tree), key="index.html",
                   source=summary_source)

    def help_page(self) -> None:
        """help.html: the reader's help (kea/help/*.md, the same text as on GitHub, the hub and in the PDF), with the
        route drawn in the site's tags. The comments part only on a site served with comments."""
        from kea import help as kea_help
        names = tuple(name for name in kea_help.NAMES if mode.MODE == "review" or name not in kea_help.REVIEW_ONLY)
        body = (crumbs([("Help", None)], "") +
                "<div class='not-annotatable'>"
                + kea_help.render(names, tag=lambda kind, label: self.legend(kind), route=self.route_html(self.legend))
                + "<h2>About Kea</h2><p>This site is built with Kea. The same help, how to use Kea and how to install "
                  "it: <a href='https://github.com/mfiers/Kea'>github.com/mfiers/Kea</a> "
                  "(<a href='https://mfiers.github.io/Kea/'>mfiers.github.io/Kea</a>).</p></div>")
        self.write("help.html", page("Help", body, "", None, self.tree))

    def legend(self, kind: str) -> str:
        """A page type as on every page: the word in its colour, then the tag with its icon and a sample number."""
        from kea.docsite import icons
        prefixes = self.tree.schema.get("number_prefix", {})
        number = f"{prefixes[kind]}1" if kind in prefixes else ""
        tag = f" <span class='tag t-{kind}'>{icons.svg(kind)}{number}</span>" if number else ""
        return f"<span class='fullname k-{kind}'>{esc(TYPE_LABELS.get(kind, kind))}{tag}</span>"

    def drop_labels(self, node) -> str:
        """The other pages a Drop of this page would remove (graph.drop_set), for the page menu's confirmation."""
        from kea.docsite import graph
        return ", ".join(self.tree.nodes[key].label for key in graph.drop_set(self.tree, node.key)[1:])

    @staticmethod
    def route_html(legend) -> str:
        """The route from experiment to conclusion as one line of the site's tags (the help's <!-- ROUTE -->)."""
        arrow = lambda word: f"<span class='route-arrow'><span>{esc(word)}</span>→</span>"
        line = "".join([legend("experiment"), arrow("asks"), legend("question"), arrow("expects"), legend("hypothesis"),
                        arrow("tested by"), legend("step"), arrow("makes"), legend("result"), arrow("supports or opposes"),
                        legend("conclusion"), arrow("answers the"), legend("question")])
        return f"<div class='route not-annotatable'>{line}</div>"

    def site_pages(self) -> list[tuple[str, str, str]]:
        """Site-wide pages from doc/_site/*.md (title, short in front matter) into site/<name>.html.
        Returns (href, title, short) for the home page."""
        from kea.docsite.nodes import DOC, split_front_matter
        listed = []
        for source in sorted((DOC / "_site").glob("*.md")):
            header, text = split_front_matter(source.read_text(encoding="utf-8"), source)
            relative = f"site/{source.stem}.html"
            prefix = prefix_for(relative)
            context = self.context(next(iter(self.tree.projects), ""), prefix)
            title = str(header.get("title", source.stem))
            body = (crumbs([(title, None)], prefix) + f"<h1>{esc(title)}</h1>"
                    + (f"<div class='short'>{esc(header['short'])}</div>" if header.get("short") else "")
                    + f"<article>{render_markdown(text, context)}</article>")
            self.broken += [f"_site/{source.name}: [[{target}]]" for target in context.broken]
            self.write(relative, page(title, body, prefix, None, self.tree), f"site/{source.stem}", source)
            listed.append((relative, title, str(header.get("short", ""))))
        return listed

    def feedback_page(self) -> None:
        key_to_href = {key: relative for relative, (key, _) in self.pages.items()}
        body = crumbs([("Comments", None)], "") + comments.overview_body(key_to_href, self.tree.projects)
        self.write("feedback.html", page("Comments", body, "", None, self.tree))

    def comments_page(self) -> None:
        """comments.html (Plan → Current comments): who commented what, on which page, in which state; one filter
        per person. Rows as JSON from the comments known at build; served, static/comments.js loads the live list."""
        from kea.feedback import states, store
        info = states.context()
        threads = []
        for thread in store.threads():
            item = thread.to_dict()
            item["state"], item["state_label"] = states.state_of(thread, info)
            threads.append(item)
        hrefs = {key: relative for relative, (key, _) in self.pages.items()}
        data = json.dumps({"threads": threads, "pages": hrefs}).replace("</", "<\\/")
        body = (crumbs([("Plan", "plan.html"), ("Current comments", None)], "")
                + "<h1>Current comments</h1><div class='short'>Who commented what, and where: the comments still open, "
                  "marked or in the plan, newest first. Choose a person to see only theirs, or show all comments, "
                  "answered ones included. Each comment in full, with its answers, is on its page and under "
                  "History → Comments.</div>"
                + "<div id='comments-view' class='not-annotatable'><p class='help'>Loading…</p></div>"
                + f"<script type='application/json' id='comments-data'>{data}</script>"
                + "<script src='_assets/comments.js'></script>")
        self.write("comments.html", page("Current comments", body, "", None, self.tree, wide=True))

    ROUTE_ORDER = {"experiment": 0, "question": 1, "hypothesis": 2, "step": 3, "result": 4, "conclusion": 5}
    STAGE_TEXT = {"done": ("✓", "done"), "you": ("●", "waiting for you"), "agent": ("▶", "Claude's turn · next plan"),
                  "running": ("⟳", "running"), "later": ("·", ""), "closed": ("–", "closed"),
                  "free": ("–", "not needed")}

    def progress_page(self) -> None:
        """progress.html (Progress in the menu bar): where the round stands (Review → Harvest → Implement →
        Release; the current step is marked live by _feedback/cycle.js, #progress-live), the pages that wait for a
        sign-off, the next steps that are Claude's (they go into the plan at the next Harvest and run at Implement),
        the route of every question, and who signed off on what."""
        prefix = ""
        tree = self.tree
        def link(node) -> str:
            """The page's tag first (C1), then its title, as one link; a page without a tag (the experiment) gets its kind as a
            label. The hover names the kind, number, title, summary and status."""
            kind = node.type.capitalize()
            note = f"{kind}{(' · status: ' + node.status) if node.status else ''} · click to open"
            badge = (f"<span class='tag t-{esc(node.type)}'>{tag_inner(node)}</span>" if node.tag
                     else f"<span class='kind-pill'>{esc(kind)}</span>")
            # one link: the tag (or the kind) and the title
            return (f"<a class='row-link' href='{esc(node_href(node, prefix))}' title='{esc(hover_text(node, note))}'>"
                    f"{badge} <span class='row-title'>{esc(node.title)}</span></a>")
        hrefs = {key: relative for relative, (key, _) in self.pages.items() if key in tree.nodes}
        parts = [crumbs([("Progress", None)], prefix), "<h1>Progress</h1>",
                 "<div class='short'>Where the review round stands, what waits for you, and where each question "
                 "stands on its route.</div>",
                 ROUND_STEPS,
                 f"<div id='progress-live' class='progress-live not-annotatable' data-pages='{esc(json.dumps(hrefs))}'>"
                 "<p class='help'>The current step and Claude's session show here when the site is served with "
                 "comments.</p></div>"]
        if not graph.signs(tree):
            parts.append("<p class='help not-annotatable'>This project runs with <code>pace: free</code>: no page waits "
                         "for a sign-off; Approve records a signature only.</p>")
        elif tree.pace == "design":
            parts.append("<p class='help not-annotatable'>Two rounds per experiment: Claude writes the whole design "
                         "from your brief (questions, hypotheses, planned steps) and you sign it page by page; then "
                         "Claude runs every step whose design is signed and writes the results and draft conclusions, "
                         "which you review. Your review holds back only the pages that rely on them.</p>")
        order = lambda node: (node.project, self.ROUTE_ORDER.get(node.type, 9), natural(node.number or node.id))  # noqa: E731
        ready = sorted((node for node in tree.nodes.values() if not node.waiting and graph.go_action(tree, node)),
                       key=order)
        waiting = signing.sign_order(tree)                # top down: the order "Approve & next" walks
        # one row per question, its two levels apart, each leading to the question's sign-off page (Kea 1.39.0)
        index_rows = []
        for project in tree.projects:
            for question in questions.questions(tree, project):
                found = graph.question_signoffs(tree, question)
                if not found or not any(found.values()):
                    continue
                cells = []
                for level in ("plan", "interpretation"):
                    items = found[level]
                    open_keys = [item.key for item in items if graph.signoff_state(item) == "waiting"]
                    if not items:
                        cells.append("<td class='help'>—</td>")
                    elif open_keys:
                        cells.append(f"<td><span class='rs rs-you so-live-count' data-keys='{esc(' '.join(open_keys))}'>"
                                     f"● {len(open_keys)} to sign</span></td>")
                    else:
                        cells.append("<td><span class='rs rs-done'>✓ all signed</span></td>")
                index_rows.append(f"<tr><td class='rq'>{link(question)}"
                                  + (f" <span class='help'>({esc(project)})</span>" if len(tree.projects) > 1 else "")
                                  + f"</td>{''.join(cells)}<td><a href='{esc(self.signoff_href(question, prefix))}'>"
                                  "Sign-offs →</a></td></tr>")
        if index_rows:
            parts.append("<h2 id='signoffs'>Sign-offs per question</h2><p class='help'>Two levels, signed apart: the "
                         "<b>plan</b> (what we will do: the question, hypotheses, steps, premises, decisions) and the "
                         "<b>interpretation</b> (what the data shows: results and conclusions). Each question's sign-off "
                         "page shows everything it asks you to sign, open, with one button per level.</p>"
                         "<div class='scroll'><table class='progress-table so-index'><thead><tr><th>Question</th>"
                         "<th>Plan</th><th>Interpretation</th><th></th></tr></thead><tbody>" + "".join(index_rows)
                         + "</tbody></table></div>")
            parts.append(signing.trust_switch_html(tree))          # trust mode for the whole project (Kea 1.42)
        parts.append(f"<details class='so-all'{'' if index_rows else ' open'}><summary><h2 style='display:inline'>Every page that needs your sign-off "
                     f"<span class='count' title='Pages still waiting for a sign-off'>{len(waiting)}</span></h2>"
                     "</summary>")
        held = sorted((node for node in tree.nodes.values() if node.held_by), key=order)
        changed_above = [node for node in waiting if node.upstream_changed]
        if held or changed_above:       # propagation.py: sign-offs that count only with what they were built on
            parts.append("<div class='upstream-notice not-annotatable'>"
                         + (f"<p class='changed-above' data-keys='{esc(' '.join(node.key for node in changed_above))}'>"
                            f"<b>{len(changed_above)} of these were signed before a page they are built on "
                            "changed</b>; each shows what changed. Approve if it still holds, Revise if not.</p>"
                            if changed_above else "")
                         + (f"<p class='held-below' data-count='{len(held)}' data-above='"
                            + esc(" ".join(sorted({key for node in held for key in node.held_by})))
                            + f"'><b>{len(held)} signed page(s) are held</b>: still signed, but a page above them "
                            "needs your sign-off again (it is in the list below). They "
                            "need no click: each counts as signed again once the pages above it are signed again "
                            "(unless one of those changed; then it shows up in this list).</p>" if held else "")
                         + "</div>")
        if waiting:
            first = node_href(waiting[0], prefix)
            parts.append("<p class='help' id='sign-help'>Top down, one page at a time: read the page, then press <b>✓ Approve &amp; "
                         "next</b> on it; it signs that page only and opens the next one. Nothing starts when you "
                         "click: Claude writes the sign-offs onto the pages at the next Harvest.</p>"
                         f"<p class='not-annotatable'><a class='sign-start' id='sign-start' href='{esc(first)}' title='Open the first page in this list that is not signed yet; on it, ✓ Approve &amp; next signs it and opens the next.'>"
                         "Start signing at the top →</a></p>")
            rows = []
            for number, node in enumerate(waiting, 1):
                stands = ("<span class='rs rs-you' title='Someone signed this page, but its wording changed since (beyond a minor edit), so the signature no longer holds. Read it again and approve it, or ask for a revision.'>● changed since signed</span>" if signing.stale(node)
                          else "<span class='rs rs-you' title='Claude stopped here for your review. Read the page and press ✓ Approve on it, or Change ▸ to revise or drop it. The sign-off is written onto the page at the next Harvest.'>● needs your sign-off</span>")
                rows.append(f"<tr data-page='{esc(node.key)}'><td class='nowrap help' title='Position in the sign-off order: top down through the tree'>{number}</td><td class='rq'>{link(node)}"
                            + (f" <span class='help'>({esc(node.project)})</span>" if len(tree.projects) > 1 else "")
                            + f"</td><td>{stands}<div class='live-cell help'></div></td></tr>")
            parts.append("<div class='scroll'><table class='progress-table'><thead><tr><th>#</th><th>Page</th>"
                         "<th>Where it stands</th></tr></thead><tbody>" + "".join(rows) + "</tbody></table></div>")
        else:
            parts.append("<p class='help'>No page needs a sign-off.</p>")
        parts.append("</details>")
        parts.append(f"<h2>Claude's next steps <span class='count' title='Steps that go into the plan at the next Harvest'>{len(ready)}</span></h2>")
        if ready:
            parts.append("<p class='help'>These pages are signed off (or need no sign-off), and the next step is "
                         "Claude's. Nothing to press on the page: the step goes into the plan at the next "
                         "<b>Harvest</b> and runs when a PI presses <b>Implement</b>. To hold one back, comment on the "
                         "page before the Harvest.</p>")
            rows = []
            for node in ready:
                signed = graph.signatures(node)
                names = ", ".join(dict.fromkeys(str(item.get("by") or "?") for item in signed))
                stands = (f"<span class='rs rs-done' title='Signed off by {esc(names)}; the next step is Claude&#39;s'>✓ signed off</span> <span class='help'>by {esc(names)}</span>"
                          if signed else "<span class='rs rs-free' title='This kind of page needs no sign-off (or the project runs with pace: free)'>no sign-off needed</span>")
                action = graph.go_action(tree, node)
                rows.append(f"<tr><td class='rq'>{link(node)}"
                            + (f" <span class='help'>({esc(node.project)})</span>" if len(tree.projects) > 1 else "")
                            + f"</td><td>{stands}</td><td title='What Claude does next for this page, once a PI presses Implement'>{esc(action[0].upper() + action[1:])}</td>"
                              "<td class='next-when help' title='It goes into the plan at the next Harvest, and runs only when a PI presses Implement'>next Harvest → plan; runs at Implement</td></tr>")
            parts.append("<div class='scroll'><table class='progress-table'><thead><tr><th>Page</th><th>Signed</th>"
                         "<th>Next step</th><th>When</th></tr></thead><tbody>" + "".join(rows) + "</tbody></table></div>")
        else:
            parts.append("<p class='help'>None: Claude's next steps appear here once their pages are signed off.</p>")
        for project, home in tree.projects.items():
            found = questions.questions(tree, project)
            title = f"Route · {home.title}" if len(tree.projects) > 1 else "Route of each question"
            parts.append(f"<h2>{esc(title)}</h2>")
            if home.waiting:
                parts.append(f"<p class='route-note rs-live' data-keys='{esc(home.key)}'><span class='rs rs-you'>● waiting "
                             f"for you</span> the experiment itself: {link(home)}</p>")
            if not found:
                parts.append("<p class='help'>No questions yet.</p>")
                continue
            free = not graph.signs(tree)
            head = "".join(f"<th>{esc(label)}</th>" for index, (_, label) in enumerate(graph.STAGES) if not (free and index == 0))
            rows = []
            for question in found:
                route = graph.question_route(tree, question)
                cells = []
                for index, stage in enumerate(route["stages"]):
                    if free and index == 0:
                        continue
                    icon, word = self.STAGE_TEXT[stage["state"]]
                    stage_pages, note, live = stage["pages"], stage["note"] or word, ""
                    if stage["state"] == "you":
                        # a held page needs no click: what waits for you is the page at the top of its hold; the
                        # cell names those pages, leads to the question's sign-off page, and turns ✓ live once
                        # they are all approved on the site (cycle.js: data-keys)
                        needs: dict[str, Node] = {}
                        for item in stage_pages:
                            for key, _ in (propagation.roots(tree, item) if item.held_by else [(item.key, None)]):
                                needs.setdefault(key, tree.nodes[key])
                        if any(item.held_by for item in stage_pages):
                            note += "; held pages wait for the sign-off of " + ", ".join(
                                item.label for item in needs.values()) + " (they need no click themselves)"
                        stage_pages = list(needs.values())
                        live = f" rs-live' data-keys='{esc(' '.join(needs))}"
                    shown = [node for node in stage_pages if node.tag and node is not question]
                    pages = " ".join(node_link(node, prefix) for node in shown[:6])
                    more = f" +{len(shown) - 6}" if len(shown) > 6 else ""
                    label = f"{icon}{(' ' + esc(word)) if word else ''}"
                    mark = (f"<a class='rs rs-you' href='{esc(self.signoff_href(question, prefix))}' title='Sign on the "
                            f"sign-off page of {esc(question.number or question.label)}'>{label} →</a>"
                            if stage["state"] == "you" and mode.MODE != "public"
                            else f"<span class='rs rs-{stage['state']}'>{label}</span>")
                    cells.append(f"<td class='rs-cell rs-{stage['state']}{live}' title='{esc(note)}'>{mark}"
                                 + (f"<div class='rs-pages'>{pages}{more}</div>" if pages and stage['state'] != 'done' else "")
                                 + "</td>")
                rows.append(f"<tr><td class='rq'>{link(question)}</td>{''.join(cells)}</tr>")
            parts.append(f"<div class='scroll'><table class='progress-table route'><thead><tr><th>Question</th>{head}"
                         f"</tr></thead><tbody>{''.join(rows)}</tbody></table></div>")
        signed = [(item, node) for node in tree.nodes.values() for item in graph.signatures(node)]
        signed.sort(key=lambda pair: str(pair[0].get("date") or ""), reverse=True)
        parts.append(f"<h2>Sign-offs <span class='count'>{len(signed)}</span></h2>")
        if signed:
            state_text = {"current": "holds", "minor": "holds, minor edits since", "legacy": "before 1.29, unbound",
                          "asked": "holds, changed as asked since (trust mode)",
                          "changed": "page changed since: no longer holds"}
            rows = [f"<tr><td>{link(node)}</td><td>{esc(str(item.get('by') or '?'))}</td>"
                    f"<td title='{esc(signing.describe(item, node, self.tree))}'>{state_text[signing.state(item, node)]}</td>"
                    f"<td>{esc(str(item.get('version') or ''))}</td><td class='nowrap'>{esc(str(item.get('date') or ''))}</td>"
                    f"<td>{'in chat (recorded by the agent)' if item.get('how') == 'chat' else 'on the site' if item.get('how') == 'site' else esc(str(item.get('how') or ''))}</td></tr>"
                    for item, node in signed[:60]]
            parts.append("<div class='scroll'><table class='progress-table'><thead><tr><th>Page</th><th>Signed by</th>"
                         "<th>State</th><th>Version</th><th>Date</th><th>How</th></tr></thead><tbody>" + "".join(rows) + "</tbody></table></div>"
                         + (f"<p class='help'>The {len(signed) - 60} older sign-offs are on the pages themselves.</p>"
                            if len(signed) > 60 else ""))
        else:
            parts.append("<p class='help'>No page is signed off yet.</p>")
        self.write("progress.html", page("Progress", "".join(parts), prefix, None, self.tree, wide=True))

    def plan_pages(self) -> None:
        """plan.html (current cycle) and cycles/<cycle>.html for every plan in doc/_cycles/."""
        from kea.feedback import cycle as review_cycle
        from kea.docsite.nodes import DOC, split_front_matter
        current = review_cycle.state()
        project = next(iter(self.tree.projects), "")
        plans = {}
        for source in sorted((DOC / "_cycles").glob("cycle-*.md")):
            header, body = split_front_matter(source.read_text(encoding="utf-8"), source)
            plans[int(header.get("cycle", source.stem.split("-")[-1]))] = (header, body, source)

        def render_plan(number: int, prefix: str, live: bool) -> str:
            if number not in plans:
                return (f"<h1>Plan for cycle {number}</h1><div class='short'>No plan yet. Claude writes one when it "
                        "goes through the comments; it lists, per comment, what will change.</div>"
                        + (ROUND_STEPS if live else "") + "<div id='fb-plan-actions' data-items='0' class='not-annotatable'></div>")
            header, body, source = plans[number]
            context = self.context(project, prefix)
            items = len(re.findall(r"^### ", body, flags=re.M))
            label = history.cycle_version_label(number, versions.releases(""))
            body = re.sub(r"^### (\d+)\.\s+(.*)$",
                          lambda match: f"<h3 id='item-{match.group(1)}'>{esc(label + ' ') if label else ''}#"
                                        f"{match.group(1)} · {esc(match.group(2))}</h3>", body, flags=re.M)
            actions = (ROUND_STEPS + f"<div id='fb-plan-actions' data-items='{items}' class='not-annotatable'>"
                       "<span class='help'>The Implement button appears when the comment server is running.</span></div>"
                       if live else "")
            release = ""
            if header.get("run"):
                release = (f"<div class='box not-annotatable'>Implemented in run "
                           f"{changes.run_link(str(header['run']), prefix)}.</div>")
            shown = header.get("status", "open")
            if number == current.cycle and shown != "implemented":     # the live state, not the file's
                shown = current.state
            html_body = (f"<h1>{esc(header.get('title', f'Plan for cycle {number}'))}</h1>"
                         f"<div class='not-annotatable'><span class='pill s-{esc(shown)}'"
                         f"{' id=' + chr(39) + 'fb-plan-state' + chr(39) if number == current.cycle else ''}>"
                         f"{esc(shown)}</span> <span class='help'>cycle {number} · {items} item(s)"
                         f"{' · updated ' + esc(header['updated']) if header.get('updated') else ''}</span></div>"
                         f"{actions}{release}<article>{render_markdown(body, context)}</article>"
                         + ("<div id='fb-plan-implement' class='not-annotatable'></div>" if live else ""))
            self.broken += [f"plan {number}: [[{target}]]" for target in context.broken]
            return html_body

        prefix = prefix_for("plan.html")
        state_text = {"collecting": "collecting comments; Claude folds them into this plan when someone presses Harvest",
                      "harvest-requested": "harvest requested: Claude is folding the comments into this plan",
                      "harvested": "harvested: the plan stands until the next harvest; comments go on everywhere",
                      "implement-requested": "implementation requested",
                      "implementing": "being implemented"}.get(current.state, current.state)
        body = (crumbs([("Plan", None)], prefix)
                + f"<p class='help not-annotatable'>Review cycle {current.cycle}: {esc(state_text)}. "
                  f"Earlier plans: <a href='cycles/index.html'>all cycles</a>.</p>"
                + render_plan(current.cycle, prefix, True))
        source = plans.get(current.cycle, (None, None, None))[2]
        self.write("plan.html", page(f"Plan · cycle {current.cycle}", body, prefix, None, self.tree),
                   f"plan/cycle-{current.cycle}", source)
        for number, (_, _, source) in plans.items():
            relative = f"cycles/cycle-{number:03d}.html"
            prefix = prefix_for(relative)
            body = crumbs([("Plans", f"{prefix}cycles/index.html"), (f"cycle {number}", None)], prefix) + \
                render_plan(number, prefix, False)
            self.write(relative, page(f"Plan · cycle {number}", body, prefix, None, self.tree),
                       f"plan/cycle-{number}", source)
        prefix = prefix_for("cycles/index.html")
        items = "".join(f"<li><a href='cycle-{number:03d}.html'>{esc(header.get('title', number))}</a> "
                        f"<span class='pill s-{esc(header.get('status', ''))}'>{esc(header.get('status', ''))}</span></li>"
                        for number, (header, _, _) in sorted(plans.items(), reverse=True))
        body = (crumbs([("Plans", None)], prefix) + "<h1>Review cycles</h1><div class='short'>Readers comment "
                "anywhere. A PI presses “Harvest comments”: Claude folds every comment into one plan for the whole "
                "site, grouped by experiment, and the plan stands until the next harvest; the plan page counts the "
                "comments made since. Then “Implement the plan”: Claude implements it, writes the change log and "
                "releases a new version; comments not in the plan stay for the next cycle.</div>"
                f"<ul>{items or '<li class=help>no plans yet</li>'}</ul>")
        self.write("cycles/index.html", page("Review cycles", body, prefix, None, self.tree))

    # ------------------------------------------------------------------ main

    def stability_pill(self, node: Node) -> str:
        info = self.stability.of(node.source)
        return (f" <span class='pill stab-{info.state}' title='Site releases: when this page last changed. Green = "
                f"unchanged for {versions.SETTLED_AFTER}+ releases, amber = changed in the latest release or now.'>"
                f"{esc(info.text)}</span>")

    def page_version(self, node: Node) -> str:
        """The page's version id (as in its permanent identifier), '' without a uid."""
        if not node.header.get("uid"):
            return ""
        from kea.docsite import identity
        return str(identity.version_of(node))

    def version_note(self, node: Node) -> str:
        """' (v0.2.0)': the site release in which the page first appeared, '' before its first release."""
        created = self.stability.of(node.source).created_in
        return f" ({created})" if created else " (next release)"

    def experiment_version(self, project: str) -> str:
        own = versions.releases(project)
        return own[-1].label if own else ""

    def render_all(self) -> None:
        """Every page, in dependency order (the plan and home pages use what earlier pages collected)."""
        self.site_releases = versions.releases("")
        self.stability = versions.Stability(self.site_releases)
        self.stability.prepare([node.source for node in self.tree.nodes.values()])
        self.under_review = self.review_counts()
        render.SOLE_PROJECT = next(iter(self.tree.projects)) if len(self.tree.projects) == 1 else ""
        from kea.docsite import slides
        render.PRESENTATIONS = slides.menu_shown(self.tree.doc_root or slides.DOC, mode.MODE == "public")
        self.sole_extras = ""
        for node in self.tree.nodes.values():
            self.node_page(node)
        for node in self.tree.retired.values():
            self.retired_page(node)
        for project in self.tree.projects:
            self.map_page(project)
            self.relations_page(project)
            self.objects_page(project)
        self.code_pages()
        self.run_pages()
        runs = self.change_pages() if mode.WITH_CHANGELOG else []
        if mode.MODE != "public":
            self.plan_pages()
            for question in sorted((node for node in self.tree.nodes.values() if node.type == "question"),
                                   key=lambda node: node.key):
                self.signoff_page(question)
            self.progress_page()
        self.site_listing = self.site_pages()
        if render.PRESENTATIONS:          # presentations (slides.py, Kea 1.41): built like an experiment's pages
            self.tree.notes += slides.render(self, mode.MODE == "public")
        self.home_page(runs)
        if render.SOLE_PROJECT:        # the experiment page is the start: again, now with what the project page had
            self.sole_extras = self.start_extras(runs)
            broken, notes = len(self.broken), len(self.tree.notes)
            self.node_page(self.tree.projects[render.SOLE_PROJECT])
            del self.broken[broken:], self.tree.notes[notes:]
        self.help_page()
        if mode.MODE != "public":
            self.feedback_page()
            self.comments_page()
            self.history_page()
        self.data_page()
        self.explore_page()

    def explore_page(self) -> None:
        """The graph view: every page as one tree (explore.py writes the data, explore.js draws and walks it)."""
        from kea.docsite import explore
        hrefs = {key: relative for relative, (key, _) in self.pages.items() if ":" in key}
        (self.site / "_graph.json").write_text(json.dumps(explore.graph(self.tree, hrefs), ensure_ascii=False))
        start = render.home_href("")
        body = (f"<style>{explore.CSS}</style>"
                f"<div id='xg' class='xg not-annotatable' data-start='{start}' role='application' aria-label='Graph of every page. Arrow keys "
                "or W A S D move, Space opens a page, Esc goes back, question mark lists the keys.'>"
                f"<noscript><p>The graph needs JavaScript. Every page is also reachable from the <a href='{start}'>start "
                "page</a>.</p></noscript></div><script defer src='_assets/explore.js'></script>")
        self.write("explore.html", page("Graph", body, "", None, self.tree, here="Graph"))

    def data_page(self) -> None:
        """Every artefact and every data file the documentation refers to, with size, checksum and download."""
        prefix = ""
        artefact_rows = []
        for node in sorted((node for node in self.tree.nodes.values() if node.type == "artefact"),
                           key=lambda item: (item.project, len(item.number), item.number)):
            relative = str(node.header.get("path", ""))
            path = PROJECT_ROOT / relative
            size = artefacts.human_size(path.stat().st_size) if path.is_file() else ("folder" if path.is_dir() else "missing")
            link, entry = artefacts.download_html(relative, prefix)
            if entry:
                self.downloads.add(entry)
            artefact_rows.append(f"<tr><td>{node_link(node, prefix)}</td><td><a href='{prefix}{node.url}'>"
                                 f"{esc(node.title)}</a></td><td><code>{esc(relative)}</code></td><td>{size}</td>"
                                 f"<td>{link.removeprefix(' · ')}</td></tr>")
        referenced = sorted(self.data_files - {str(node.header.get("path", "")) for node in self.tree.nodes.values()
                                               if node.type == "artefact"})
        other_rows = artefacts.file_rows(referenced, prefix, self.downloads)
        note = {"review": "Downloads go through the site server (files up to 1 GB).",
                "local": "Links open the files in the project folder.",
                "public": "This public copy does not include the data files; ask the authors."}[mode.MODE]
        resource_rows = "".join(
            f"<tr><td>{node_link(node, prefix)}</td><td><a href='{prefix}{node.url}'>{esc(node.title)}</a></td>"
            f"<td>{esc(node.header.get('kind', ''))}</td><td>{esc(node.header.get('rrid', ''))}</td>"
            f"<td>{esc(node.header.get('version', ''))}</td>"
            f"<td>{esc(node.header.get('retrieved', ''))}</td>"
            f"<td><code>{esc(str(node.header.get('sha256', ''))[:12])}</code></td></tr>"
            for node in sorted((node for node in self.tree.nodes.values() if node.type == "resource"),
                               key=lambda item: (item.project, natural(item.number))))
        figure_rows = "".join(
            f"<tr><td>{node_link(node, prefix)}</td><td><a href='{prefix}{node.url}'>{esc(node.title)}</a></td>"
            f"<td><code>{esc(node.header.get('image', ''))}</code></td><td><code>{esc(node.header.get('script', ''))}"
            f"</code></td><td><code>{esc(node.header.get('table', ''))}</code></td></tr>"
            for node in sorted((node for node in self.tree.nodes.values()
                                if node.type == "figure" and node.header.get("image")),
                               key=lambda item: (item.project, natural(item.number))))
        body = (crumbs([("Data", None)], prefix) + "<h1>Data</h1><div class='short'>Every file the documentation "
                f"refers to: the resources it takes from outside, the artefacts it made (each with its own page), "
                f"the figure files and the other data files named as sources. {note}</div>"
                + (f"<h2>Resources</h2><table class='not-annotatable'><tr><th></th><th>what</th><th>kind</th>"
                   f"<th>RRID</th><th>version</th><th>retrieved</th><th>sha256</th></tr>{resource_rows}</table>"
                   if resource_rows else "")
                + (f"<h2>Artefacts ({len(artefact_rows)})</h2><table class='not-annotatable'><tr><th></th><th>what</th>"
                   f"<th>path</th><th>size</th><th></th></tr>{''.join(artefact_rows)}</table>" if artefact_rows else
                   "<h2>Artefacts</h2><p class='help'>None yet: an artefact is a file the analysis made, with its own "
                   "page (type <code>artefact</code>).</p>")
                + (f"<h2>Other data files named as sources</h2><table class='not-annotatable'><tr><th>file</th>"
                   f"<th>size</th><th>sha256</th><th></th></tr>{other_rows}</table>"
                   if other_rows and mode.data_links() else "")
                + (f"<h2>Figure files</h2><table class='not-annotatable'><tr><th></th><th>figure</th><th>image</th>"
                   f"<th>script</th><th>table</th></tr>{figure_rows}</table>" if figure_rows else ""))
        self.write("data.html", page("Data", body, prefix, None, self.tree))

    def history_page(self) -> None:
        key_to_href = {key: relative for relative, (key, _) in self.pages.items()}
        body = crumbs([("History", "changes/index.html"), ("Review cycles", None)], "") + history.body(self.tree, "", key_to_href)
        self.write("history.html", page("History of review cycles", body, "", None, self.tree, wide=True))


def cycle_cell(cycle: str) -> str:
    """'cycle N' in the release table, linked to the plan page when doc/_cycles/cycle-NNN.md exists (a release can
    come from a cycle without a written plan; its page is then not built)."""
    from kea.docsite.nodes import DOC
    if not (cycle.isdigit() and int(cycle) > 0) or mode.MODE == "public":
        return ""
    if not (DOC / "_cycles" / f"cycle-{int(cycle):03d}.md").is_file():
        return f"cycle {esc(cycle)}"
    return f"<a href='../cycles/cycle-{int(cycle):03d}.html'>cycle {esc(cycle)}</a>"
