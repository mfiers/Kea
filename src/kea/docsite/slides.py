"""Presentations (Kea 1.41): slides made from the analysis, in one section of the site, any number of presentations.

A presentation is built like an experiment: pages in doc/, comments on the site, Claude writes. It is not part of
the review cycle: "Build slides" on a presentation wakes Claude at once (kea watch exit 40), with no harvest and no
plan, and the slide sorter's order holds at once (kept on the hub until the deck file records it).

Source (doc/ stays the only source of truth; Markdown, one line per paragraph):

    doc/_presentations/<deck>/deck.md      title, short, audience, date, minutes, status (draft | finished),
                                           slides: [slide ids, in order]; the text is the brief
    doc/_presentations/<deck>/<slide>.md   id, title (the headline), layout (title | section | figure | bullets |
                                           statement), from: [pages it shows], pinned: {page key: version when made},
                                           figure: (a figure page; default: the first page's figure); the text is
                                           the slide, and what follows "## Notes" the speaker notes

Every slide names the pages it was made from: a small chip in its corner links to each. A page that is not signed
off (pace design or guided) gets an asterisk; a page that changed since the slide was made (its version differs
from pinned:) is marked "changed since this slide".

Site: presentations/index.html (every presentation), presentations/<deck>/index.html (the slide sorter, Build
slides, Present, PDF), presentations/<deck>/<slide>.html (one slide, its sources and notes, commentable),
presentations/<deck>/show.html (full screen; p opens the presenter view with notes, next slide and a clock; the
browser's print makes the PDF, one slide per page). Draft presentations are left out of public builds.

Comments: on any page of the analysis, the dock's "Slides ▸" asks for a slide from it in a presentation (a thread
with the tag "slide" on the presentation's page, naming the page as [[key]]); on a slide, "Change" and "Drop".

    kea slides list                                   presentations, slides, Build requests
    kea slides new <deck> --title "…" [--audience … --date … --minutes N --short …]
    kea slides add <deck> <page> [--after SLIDE] [--id ID] [--layout L]
                                                      a draft slide from a page (Claude then writes it well)
    kea slides pin <deck> <slide>                     the slide now matches its pages: pin their current versions
    kea slides drop <deck> <slide>                    take a slide out (the file goes; git keeps it)
    kea slides status <deck> draft|finished
    kea slides pending                                what Build slides asks for: decks, requests, the sorter's order
    kea slides sync <deck>                            write the sorter's order (from the hub) into deck.md
    kea slides done <deck>                            the build is done: the hub takes deck.md's order, the request ends

Input: doc/_presentations/, the tree (pages, figures, sign-offs), the comment threads and cycle log.
Output: the pages above (via the builder), _presentations.json (the dock's list), the CLI's edits to doc/.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from kea.docsite.nodes import DOC, Node, Tree, split_front_matter

FOLDER = "_presentations"
SECTION = "presentations"                     # site folder and thread key prefix (feedback.cycle.PRESENTATIONS_PREFIX)
NAME = re.compile(r"^[a-z0-9][a-z0-9-]{0,47}$")
RESERVED = ("index", "show", "deck", "new")   # not a slide id ("new": Build for new presentations)
LAYOUTS = ("title", "section", "figure", "bullets", "statement")
NOTES = re.compile(r"^##\s+(?:Speaker\s+)?Notes\s*$", re.I | re.M)
STATUSES = ("draft", "finished")
MAX_WORDS = {"title": 25, "section": 35, "figure": 55, "statement": 35, "bullets": 70}   # more does not fit the slide


# ---------------------------------------------------------------------------------------------------- the source
@dataclass
class Slide:
    id: str
    deck: str
    source: Path
    header: dict
    text: str                                   # the slide itself (Markdown)
    notes: str                                  # speaker notes (Markdown)

    @property
    def title(self) -> str:
        return str(self.header.get("title") or self.id)

    @property
    def layout(self) -> str:
        layout = str(self.header.get("layout") or "bullets")
        return layout if layout in LAYOUTS else "bullets"

    @property
    def sources(self) -> list[str]:
        value = self.header.get("from") or []
        return [str(item) for item in (value if isinstance(value, list) else [value])]

    @property
    def pinned(self) -> dict:
        value = self.header.get("pinned") or {}
        return {str(key): str(version) for key, version in value.items()} if isinstance(value, dict) else {}

    @property
    def key(self) -> str:
        return f"{SECTION}/{self.deck}/{self.id}"

    @property
    def url(self) -> str:
        return f"{SECTION}/{self.deck}/{self.id}.html"


@dataclass
class Deck:
    name: str
    source: Path
    header: dict
    text: str
    slides: list[Slide] = field(default_factory=list)      # in deck.md's order
    unlisted: list[Slide] = field(default_factory=list)    # slide files that slides: does not name

    @property
    def title(self) -> str:
        return str(self.header.get("title") or self.name)

    @property
    def status(self) -> str:
        return "finished" if str(self.header.get("status") or "draft") == "finished" else "draft"

    @property
    def key(self) -> str:
        return f"{SECTION}/{self.name}"

    @property
    def url(self) -> str:
        return f"{SECTION}/{self.name}/index.html"

    @property
    def order(self) -> list[str]:
        value = self.header.get("slides") or []
        return [str(item) for item in value] if isinstance(value, list) else []


def root(doc: Path = DOC) -> Path:
    return doc / FOLDER


def split_notes(body: str) -> tuple[str, str]:
    """(slide text, speaker notes): the notes follow a '## Notes' heading."""
    match = NOTES.search(body)
    if not match:
        return body.strip(), ""
    return body[:match.start()].strip(), body[match.end():].strip()


def read_slide(path: Path, deck: str) -> Slide:
    header, body = split_front_matter(path.read_text(encoding="utf-8"), path)
    text, notes = split_notes(body)
    return Slide(str(header.get("id") or path.stem), deck, path, header, text, notes)


def load(doc: Path = DOC) -> list[Deck]:
    """Every presentation, newest date first; slides in deck.md's order (files it does not name: unlisted)."""
    decks = []
    if not root(doc).is_dir():
        return decks
    for folder in sorted(path for path in root(doc).iterdir() if path.is_dir() and NAME.match(path.name)):
        deck_file = folder / "deck.md"
        if not deck_file.exists():
            continue
        header, text = split_front_matter(deck_file.read_text(encoding="utf-8"), deck_file)
        deck = Deck(folder.name, deck_file, header, text.strip())
        found = {slide.id: slide for slide in (read_slide(path, folder.name) for path in sorted(folder.glob("*.md"))
                                                if path.name != "deck.md")}
        deck.slides = [found[name] for name in deck.order if name in found]
        deck.unlisted = [slide for name, slide in found.items() if name not in deck.order]
        decks.append(deck)
    return sorted(decks, key=lambda deck: (str(deck.header.get("date") or ""), deck.name), reverse=True)


def dump(header: dict, body: str) -> str:
    front = yaml.safe_dump(header, sort_keys=False, allow_unicode=True, width=100000, default_flow_style=None)
    return f"---\n{front}---\n{body.strip()}\n" if body.strip() else f"---\n{front}---\n"


def write_deck(deck: Deck) -> None:
    deck.source.write_text(dump(deck.header, deck.text), encoding="utf-8")


def write_slide(slide: Slide) -> None:
    body = slide.text + (f"\n\n## Notes\n\n{slide.notes}" if slide.notes else "")
    slide.source.write_text(dump(slide.header, body), encoding="utf-8")


def resolve_page(tree: Tree, target: str) -> Node | None:
    """A page from a key (pit:r-a), an id (r-a, unique on the site) or a label (R3, pit:R3)."""
    target = target.strip().strip("[]")
    found = tree.resolve(target, next(iter(tree.projects), ""))
    if found is not None:
        return found
    project, _, name = target.rpartition(":")
    matches = [node for node in tree.nodes.values() if (node.number or "").lower() == name.lower()
               and (not project or node.project == project)]
    return matches[0] if len(matches) == 1 else None


def check(tree: Tree, decks: list[Deck]) -> list[str]:
    """Notes for the build: slides that name unknown pages, slide files the order leaves out, ids it names twice."""
    notes = []
    for deck in decks:
        where = f"{FOLDER}/{deck.name}"
        for slide in deck.slides + deck.unlisted:
            if slide.id in RESERVED or not NAME.match(slide.id):
                notes.append(f"{where}/{slide.source.name}: the slide id {slide.id!r} cannot be used (lower-case "
                             f"letters, digits and '-'; not {', '.join(RESERVED)})")
            for target in slide.sources:
                if resolve_page(tree, target) is None:
                    notes.append(f"{where}/{slide.source.name}: from: {target!r} is not a page")
            words = len(re.sub(r"\[\[[^\]]*\]\]|[#*_>|-]", " ", slide.text).split())
            if words > MAX_WORDS.get(slide.layout, 70):
                notes.append(f"{where}/{slide.source.name}: {words} words on a {slide.layout} slide (at most "
                             f"{MAX_WORDS.get(slide.layout, 70)}): move the rest into the notes")
        if deck.unlisted:
            notes.append(f"{where}: slide(s) not in slides: of deck.md: {', '.join(item.id for item in deck.unlisted)}")
        missing = [name for name in deck.order if name not in {slide.id for slide in deck.slides}]
        if missing:
            notes.append(f"{where}: slides: names slide(s) without a file: {', '.join(missing)}")
    return notes


# ---------------------------------------------------------------------------------------------------- drafts
LINK = re.compile(r"\[\[([^\]|#]+)")
UPSTREAM = ("made_by", "tests", "answers", "relies_on", "derived_from", "from_artefact", "supported_by", "opposed_by")


def caveats_of(tree: Tree, node: Node) -> list[Node]:
    """The caveats that limit the page, the pages it rests on (its step, hypothesis, question …), or that its text
    links: the speaker notes always carry them."""
    pages = [node] + [tree.nodes[key] for relation in UPSTREAM for key in node.relations.get(relation, [])
                      if key in tree.nodes]
    keys = [key for page in pages for key in page.incoming.get("Limited by", [])]
    for target in LINK.findall(node.body):
        linked = tree.resolve(target.strip(), node.project)
        if linked is not None and linked.type == "caveat":
            keys.append(linked.key)
    return [tree.nodes[key] for key in dict.fromkeys(keys) if key in tree.nodes]


def figures_of(tree: Tree, node: Node) -> list[Node]:
    """The figures that show a page (as the page itself shows them: shown_in, shows:, figures under it)."""
    if node.type == "figure":
        return [node]
    keys = list(node.relations.get("shown_in", [])) + list(node.incoming.get("Shown in", []))
    keys += [child.key for child in tree.children(node) if child.type == "figure"]
    return [tree.nodes[key] for key in dict.fromkeys(keys) if key in tree.nodes and tree.nodes[key].type == "figure"]


def first_paragraph(text: str) -> str:
    for block in re.split(r"\n\s*\n", text or ""):
        block = block.strip()
        if block and not block.startswith(("|", "#", "!", "<", "```")):
            return block
    return ""


def draft(tree: Tree, node: Node) -> tuple[dict, str, str]:
    """(header, slide text, notes) of a first slide from a page: a draft Claude then writes well. The layout follows
    the page's kind; the notes always carry the page's caveats."""
    layout = {"question": "section", "conclusion": "statement", "experiment": "section"}.get(node.type, "bullets")
    figures = figures_of(tree, node)
    if figures and node.type in ("result", "figure", "conclusion"):
        layout = "figure"
    header: dict = {"id": "", "title": node.title, "layout": layout, "from": [node.key]}
    if figures and layout == "figure":
        header["figure"] = figures[0].key
    bullets = []
    if node.short:
        bullets.append(node.short)
    for name, label in (("prediction", "Prediction"), ("criterion", "Supported when"), ("answer", "So far")):
        if node.header.get(name):
            bullets.append(f"{label}: {node.header[name]}")
    text = "\n".join(f"- {item}" for item in bullets)
    notes = [first_paragraph(node.body)] if first_paragraph(node.body) else []
    caveats = caveats_of(tree, node)
    if caveats:
        notes.append("Caveats:\n" + "\n".join(f"- {item.title} ([[{item.key}]])" for item in caveats))
    analysis = node.header.get("analysis")
    if analysis:
        notes.append(f"This analysis is {analysis}.")
    return header, text, "\n\n".join(item for item in notes if item)


def pins(tree: Tree, targets: list[str]) -> dict:
    from kea.docsite import identity
    found = {}
    for target in targets:
        node = resolve_page(tree, target)
        if node is not None:
            found[node.key] = identity.version_of(node)
    return found


def new_slide_id(deck: Deck, node: Node | None, wanted: str = "") -> str:
    taken = {slide.id for slide in deck.slides + deck.unlisted} | set(RESERVED)
    base = wanted or (node.id if node is not None else "slide")
    base = re.sub(r"[^a-z0-9-]+", "-", base.lower()).strip("-")[:40] or "slide"
    candidate, number = base, 2
    while candidate in taken:
        candidate, number = f"{base}-{number}", number + 1
    return candidate


# ---------------------------------------------------------------------------------------------------- the CLI
def find_deck(decks: list[Deck], name: str) -> Deck | None:
    return next((deck for deck in decks if deck.name == name), None)


def cmd_new(args, doc: Path) -> int:
    if not NAME.match(args.deck) or args.deck in RESERVED:
        print(f"{args.deck!r}: a presentation's name is lower-case letters, digits and '-' (not {', '.join(RESERVED)})")
        return 2
    folder = root(doc) / args.deck
    if (folder / "deck.md").exists():
        print(f"{FOLDER}/{args.deck} exists already")
        return 2
    folder.mkdir(parents=True)
    header = {"title": args.title, "short": args.short or "", "audience": args.audience or "", "date": args.date or "",
              "minutes": args.minutes or "", "status": "draft", "slides": ["title"]}
    header = {key: value for key, value in header.items() if value != ""}
    deck = Deck(args.deck, folder / "deck.md", header, args.brief or "")
    write_deck(deck)
    subtitle = " · ".join(str(item) for item in (args.audience, args.date) if item)
    write_slide(Slide("title", args.deck, folder / "title.md", {"id": "title", "title": args.title, "layout": "title",
                                                                 "from": []}, subtitle, ""))
    print(f"wrote {deck.source.relative_to(doc.parent)} and its title slide")
    return 0


def cmd_add(args, doc: Path, tree: Tree) -> int:
    deck = find_deck(load(doc), args.deck)
    if deck is None:
        print(f"no presentation {args.deck!r} (kea slides new {args.deck} --title …)")
        return 2
    node = resolve_page(tree, args.page)
    if node is None:
        print(f"{args.page!r} is not a page, or names one in more than one experiment (then: experiment:{args.page})")
        return 2
    header, text, notes = draft(tree, node)
    if args.layout:
        header["layout"] = args.layout
    slide_id = new_slide_id(deck, node, args.id)
    header["id"] = slide_id
    header["pinned"] = pins(tree, header["from"] + ([header["figure"]] if header.get("figure") else []))
    slide = Slide(slide_id, deck.name, deck.source.parent / f"{slide_id}.md", header, text, notes)
    write_slide(slide)
    order = deck.order
    position = order.index(args.after) + 1 if args.after in order else len(order)
    order.insert(position, slide_id)
    deck.header["slides"] = order
    write_deck(deck)
    print(f"wrote {slide.source.relative_to(doc.parent)} (slide {position + 1} of {len(order)}, from {node.key}); "
          "now write it well: headline, figure, bullets with the numbers, notes with the caveats")
    return 0


def cmd_pin(args, doc: Path, tree: Tree) -> int:
    deck = find_deck(load(doc), args.deck)
    slide = next((item for item in (deck.slides + deck.unlisted if deck else []) if item.id == args.slide), None)
    if slide is None:
        print(f"no slide {args.slide!r} in {args.deck!r}")
        return 2
    targets = slide.sources + ([str(slide.header["figure"])] if slide.header.get("figure") else [])
    slide.header["pinned"] = pins(tree, targets)
    write_slide(slide)
    print(f"pinned {', '.join(slide.header['pinned']) or 'nothing'} at their current versions")
    return 0


def cmd_drop(args, doc: Path) -> int:
    deck = find_deck(load(doc), args.deck)
    slide = next((item for item in (deck.slides + deck.unlisted if deck else []) if item.id == args.slide), None)
    if slide is None:
        print(f"no slide {args.slide!r} in {args.deck!r}")
        return 2
    slide.source.unlink()
    deck.header["slides"] = [name for name in deck.order if name != slide.id]
    write_deck(deck)
    print(f"dropped {slide.id} from {deck.name} (its file is gone; git keeps it)")
    return 0


def cmd_status(args, doc: Path) -> int:
    deck = find_deck(load(doc), args.deck)
    if deck is None or args.status not in STATUSES:
        print(f"usage: kea slides status <deck> {'|'.join(STATUSES)}")
        return 2
    deck.header["status"] = args.status
    write_deck(deck)
    print(f"{deck.name}: {args.status}" + (" (shown on public sites too)" if args.status == "finished" else ""))
    return 0


def open_requests(threads: list, deck: str) -> list:
    """Open threads on the presentation's pages (for "new": on the Presentations page), oldest first."""
    from kea.feedback import cycle
    if deck == "new":
        wanted = lambda page: page == SECTION                                     # noqa: E731
    else:
        wanted = lambda page: page == f"{SECTION}/{deck}" or page.startswith(f"{SECTION}/{deck}/")   # noqa: E731
    return sorted((thread for thread in threads if wanted(thread.page) and cycle.needs_attention(thread)),
                  key=lambda thread: thread.created_at)


def cmd_list(doc: Path) -> int:
    from kea.feedback import cycle, store
    current = cycle.state()
    threads = store.threads()
    decks = load(doc)
    if not decks:
        print(f"no presentations yet (kea slides new <deck> --title …; they live in doc/{FOLDER}/)")
    for deck in decks:
        asked = current.slides_requested.get(deck.name)
        print(f"{deck.name:24} {deck.status:9} {len(deck.slides):3} slide(s)  {deck.title}"
              + (f"  · {len(open_requests(threads, deck.name))} open request(s)" if open_requests(threads, deck.name) else "")
              + (f"  · BUILD asked by {asked['by']} at {asked['at']}" if asked else ""))
    if open_requests(threads, "new"):
        print(f"{len(open_requests(threads, 'new'))} request(s) for a new presentation on the Presentations page")
    return 0


def cmd_pending(doc: Path) -> int:
    from kea.feedback import backend, cycle, store
    client = backend.get()
    try:
        client.sync()
    except backend.RemoteError as error:
        print(f"(could not sync with the hub: {error})")
    current = cycle.state()
    threads = store.threads()
    decks = {deck.name: deck for deck in load(doc)}
    names = list(current.slides_requested)
    if not names:
        print("no Build slides request is waiting")
    for name in names:
        asked = current.slides_requested[name]
        print(f"\n== {name}: Build slides asked by {asked['by']} at {asked['at']}")
        deck = decks.get(name)
        if name != "new" and deck is None:
            print(f"   no doc/{FOLDER}/{name}/deck.md: create it (kea slides new {name} --title …) or answer why not")
        hub_order = current.deck_orders.get(name)
        if deck is not None and hub_order and hub_order != deck.order:
            print(f"   the sorter's order differs from deck.md: kea slides sync {name}\n     sorter: {', '.join(hub_order)}"
                  f"\n     deck.md: {', '.join(deck.order)}")
        requests = open_requests(threads, name)
        if not requests:
            print("   no open request: check the slides against their pages (changed since?), then kea slides done")
        for thread in requests:
            where = thread.page.removeprefix(f"{SECTION}/{name}").strip("/") or ("the presentation" if name != "new"
                                                                                 else "the Presentations page")
            quote = f" on “{thread.quote[:80]}”" if thread.quote else ""
            tags = f"[{', '.join(thread.tags)}] " if thread.tags else ""
            text = " ".join((thread.text or "").split())
            print(f"   {thread.thread_id} {tags}{thread.author} on {where}{quote}: {text[:300]}")
            for reply in thread.replies:
                print(f"      ↳ {reply.author}: {' '.join(reply.text.split())[:200]}")
    if names:
        print("\nFor each: kea slides sync <deck> if the order differs; make the slides (kea slides add <deck> <page>, "
              "then write them; change and drop as asked; kea slides pin after updating a slide to a changed page); "
              "commit with Answers-comment: lines; kea reply <thread> \"…\" --status page-changed --commit <sha>; "
              "kea slides done <deck>; make site; kea publish. No plan, no release.")
    return 0


def cmd_sync(args, doc: Path) -> int:
    from kea.feedback import backend, cycle
    client = backend.get()
    try:
        client.sync()
    except backend.RemoteError as error:
        print(f"(could not sync with the hub: {error})")
    deck = find_deck(load(doc), args.deck)
    if deck is None:
        print(f"no presentation {args.deck!r}")
        return 2
    hub_order = cycle.state().deck_orders.get(deck.name) or []
    known = {slide.id for slide in deck.slides + deck.unlisted}
    order = [name for name in hub_order if name in known] + [name for name in deck.order if name not in hub_order]
    if order == deck.order:
        print(f"{deck.name}: deck.md has the sorter's order already")
        return 0
    deck.header["slides"] = order
    write_deck(deck)
    print(f"{deck.name}: wrote the sorter's order into deck.md: {', '.join(order)}")
    return 0


def cmd_done(args, doc: Path) -> int:
    from kea.feedback import backend
    client = backend.get()
    client.take_lease()
    if args.deck != "new":
        deck = find_deck(load(doc), args.deck)
        if deck is None:
            print(f"no presentation {args.deck!r}")
            return 2
        if deck.order:
            client.append_cycle("deck-order", "claude", deck=deck.name, order=",".join(deck.order))
    client.append_cycle("slides-done", "claude", deck=args.deck, **({"commit": args.commit} if args.commit else {}))
    print(f"{args.deck}: slides built; the request is closed (make site and kea publish if not done yet)")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="kea slides", description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list")
    sub.add_parser("pending")
    new = sub.add_parser("new")
    new.add_argument("deck")
    new.add_argument("--title", required=True)
    new.add_argument("--short", default="")
    new.add_argument("--audience", default="")
    new.add_argument("--date", default="")
    new.add_argument("--minutes", type=int, default=None)
    new.add_argument("--brief", default="", help="what the presentation is for (the deck page's text)")
    add = sub.add_parser("add")
    add.add_argument("deck")
    add.add_argument("page", help="a page: R3, pit:r-donor-order, r-donor-order")
    add.add_argument("--after", default="", help="the slide it follows (default: at the end)")
    add.add_argument("--id", default="", help="the slide's id (default: the page's id)")
    add.add_argument("--layout", choices=LAYOUTS, default="")
    for name in ("pin", "drop"):
        command = sub.add_parser(name)
        command.add_argument("deck")
        command.add_argument("slide")
    status = sub.add_parser("status")
    status.add_argument("deck")
    status.add_argument("status", choices=STATUSES)
    sync = sub.add_parser("sync")
    sync.add_argument("deck")
    done = sub.add_parser("done")
    done.add_argument("deck")
    done.add_argument("--commit", default="")
    args = parser.parse_args(argv)
    doc = DOC
    if args.command == "list":
        return cmd_list(doc)
    if args.command == "pending":
        return cmd_pending(doc)
    if args.command == "new":
        return cmd_new(args, doc)
    if args.command == "drop":
        return cmd_drop(args, doc)
    if args.command == "status":
        return cmd_status(args, doc)
    if args.command == "sync":
        return cmd_sync(args, doc)
    if args.command == "done":
        return cmd_done(args, doc)
    from kea.docsite.nodes import load_tree
    tree = load_tree(doc)
    return cmd_add(args, doc, tree) if args.command == "add" else cmd_pin(args, doc, tree)


# ---------------------------------------------------------------------------------------------------- the site
SLIDE_CSS = """
/* presentations (docsite/slides.py, Kea 1.41): a slide is 16:9 and sized by its width (container units), so the
   sorter's thumbnails, the slide page and the full screen show the same slide */
.kslide{container-type:inline-size;position:relative;aspect-ratio:16/9;width:100%;background:#fff;color:#1f2430;
  border:1px solid var(--line,#d8dde6);border-radius:6px;overflow:hidden;box-sizing:border-box}
.ks-in{position:absolute;inset:0;display:flex;flex-direction:column;padding:4.2cqw 5cqw 3cqw}
.ks-title{margin:0 0 2.2cqw;font:650 3.6cqw/1.18 system-ui,-apple-system,'Segoe UI',sans-serif;color:#111827;border:0;
  letter-spacing:-.01em}
.ks-body{flex:1;min-height:0;display:flex;gap:3cqw;font:400 2.15cqw/1.42 system-ui,-apple-system,'Segoe UI',sans-serif}
.ks-text{flex:1;min-width:0;overflow:hidden}.ks-text p{margin:0 0 1.2cqw}.ks-text ul,.ks-text ol{margin:0;padding-left:2.4cqw}
.ks-text li{margin:0 0 1.2cqw}.ks-text li::marker{color:#4fb3a9}.ks-text strong{color:#00564d}
.ks-text a,.ks-text .tag{font-size:.8em}.ks-text table{font-size:.72em;border-collapse:collapse}
.ks-text td,.ks-text th{padding:.2em .6em;border-bottom:1px solid #e5e8ee}
.ks-fig{flex:0 0 58%;min-width:0;position:relative;margin:0}
.ks-fig img{position:absolute;inset:0;width:100%;height:100%;object-fit:contain}
.ks-foot{display:flex;align-items:center;gap:1.4cqw;margin-top:1.6cqw;font:500 1.15cqw/1.2 system-ui,sans-serif;color:#8a93a3}
.ks-deck{flex:1;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.ks-ev{display:flex;gap:.6cqw;flex-wrap:wrap;justify-content:flex-end}
.ks-ev a,.ks-ev span{padding:.15cqw .7cqw;border:1px solid #d8dde6;border-radius:.8cqw;color:#5b6577;text-decoration:none;
  white-space:nowrap}
.ks-ev a:hover{color:#00564d;border-color:#4fb3a9}.ks-ev .changed{border-color:#c26b00;color:#a35400}
.ks-ev .missing{border-style:dashed;color:#b3261e}
.ks-num{min-width:2.4cqw;text-align:right}
.ks-star{font:500 1.05cqw system-ui,sans-serif;color:#8a93a3;margin-right:auto}
.kslide.l-title .ks-in,.kslide.l-section .ks-in{justify-content:center;background:linear-gradient(135deg,#f1faf9,#fff 60%)}
.kslide.l-title .ks-title{font-size:5.4cqw;margin-bottom:2cqw}.kslide.l-title .ks-body{flex:0 0 auto;font-size:2.4cqw;color:#4b5563}
.kslide.l-title .ks-foot,.kslide.l-section .ks-foot{position:absolute;left:5cqw;right:5cqw;bottom:3cqw}
.kslide.l-section .ks-kicker{font:700 1.6cqw system-ui,sans-serif;letter-spacing:.08em;text-transform:uppercase;color:#00695c;
  margin-bottom:1.2cqw}
.kslide.l-section .ks-title{font-size:4.6cqw}.kslide.l-section .ks-body{flex:0 0 auto;color:#4b5563;margin-bottom:5cqw}
.kslide.l-statement .ks-in{justify-content:center}.kslide.l-statement .ks-title{font-size:4.4cqw;line-height:1.25;
  max-width:80%;border-left:.9cqw solid #4fb3a9;padding-left:2.4cqw}
.kslide.l-statement .ks-body{flex:0 0 auto;padding-left:3.3cqw;color:#4b5563}
.kslide.l-statement .ks-fig{flex:0 0 40%}
/* the sorter */
.ks-sorter{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(230px,100%),1fr));gap:18px 16px;list-style:none;padding:0;
  margin:14px 0 24px}
.ks-sorter li{position:relative;cursor:grab;min-width:0}.ks-sorter li.ks-dragging{opacity:.35}
.ks-sorter li.ks-over .kslide{outline:3px solid #4fb3a9;outline-offset:2px}
.ks-thumb{position:relative}.ks-open{position:absolute;inset:0;border-radius:6px}   /* links in a slide: no nesting */
.ks-sorter .kslide{pointer-events:none;box-shadow:0 1px 3px rgba(0,0,0,.08)}
.ks-cap{display:flex;gap:6px;align-items:baseline;margin-top:5px;font:13px system-ui,sans-serif;color:#4b5563}
.ks-cap b{color:#111827}.ks-cap .ks-t{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.ks-flag{font-size:11.5px;color:#a35400}
.ks-actions{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:12px 0}
.ks-actions a.ks-btn,.ks-actions button{padding:8px 14px;border-radius:8px;border:1px solid var(--line,#d8dde6);background:#fff;
  color:#1f2430;font:600 14px system-ui,sans-serif;cursor:pointer;text-decoration:none}
.ks-actions .ks-go{background:#00695c;border-color:#00695c;color:#fff}.ks-actions .ks-go:hover{background:#00564d}
.ks-actions .ks-build{background:#1f5f99;border-color:#1f5f99;color:#fff}.ks-actions button:disabled{opacity:.6;cursor:default}
.ks-live{font:13.5px system-ui,sans-serif;color:#4b5563}
.ks-requests{margin:6px 0 16px;padding:8px 14px;border-left:4px solid #1f5f99;background:#f4f8fc;font:14px system-ui,sans-serif}
.ks-requests:empty{display:none}.ks-requests ul{margin:4px 0;padding-left:18px}.ks-requests li{margin:3px 0}
.ks-meta{font:14px system-ui,sans-serif;color:#4b5563;margin:4px 0 8px}
.ks-pill{display:inline-block;padding:1px 8px;border-radius:10px;font:600 12px system-ui,sans-serif}
.ks-pill.draft{background:#fff3cd;color:#7a5600}.ks-pill.finished{background:#e8f5e9;color:#1e5e22}
main>.kslide,main>.ks-nav,main>.ks-ask{max-width:1100px}
.ks-nav{display:flex;gap:10px;align-items:center;margin:8px 0 12px;font:14px system-ui,sans-serif}
.ks-nav .ks-where{color:#4b5563}.ks-nav a{text-decoration:none}
.ks-made{margin:14px 0;font:14px system-ui,sans-serif}.ks-made li{margin:3px 0}
.ks-made .changed{color:#a35400;font-weight:600}
.ks-notes{margin:18px 0;padding:6px 16px 10px;background:var(--soft,#f3f5f8);border-radius:8px}
.ks-notes h2{font-size:15px;margin:8px 0 4px;border:0;text-transform:uppercase;letter-spacing:.06em;color:#6b7488}
.ks-ask{display:flex;flex-wrap:wrap;gap:8px;margin:10px 0}.ks-ask textarea{width:100%;min-height:4.5em;font:14px system-ui,sans-serif;
  padding:6px;border:1px solid var(--line,#d8dde6);border-radius:6px;box-sizing:border-box}
.ks-new{margin:10px 0 18px;padding:8px 16px 14px;border:1px solid var(--line,#d8dde6);border-radius:10px;background:#fbfcfd}
.ks-new textarea{width:100%;min-height:6em;box-sizing:border-box;font:14px system-ui,sans-serif;padding:6px;
  border:1px solid var(--line,#d8dde6);border-radius:6px}
@media (max-width:640px){.ks-sorter{grid-template-columns:repeat(2,minmax(0,1fr));gap:12px 10px}}
"""

SHOW_CSS = """
html,body{margin:0;height:100%;background:#0f1115;overflow:hidden}
body.ks-show{display:flex;align-items:center;justify-content:center}
.ks-stage{width:min(100vw,calc(100vh*16/9));}
.ks-stage .kslide{border:0;border-radius:0;display:none}.ks-stage .kslide.on{display:block}
.ks-stage .ks-notes-src{display:none}
.ks-hint{position:fixed;bottom:8px;right:12px;font:12px system-ui,sans-serif;color:#6b7280;transition:opacity .6s}
.ks-hint.off{opacity:0}
body.ks-presenter{display:grid;grid-template-columns:62% 38%;grid-template-rows:auto 1fr;gap:14px;padding:14px;box-sizing:border-box;
  background:#14171c;color:#e6eaf1;font:16px system-ui,sans-serif;overflow:auto}
.ks-presenter .ks-stage{width:100%;grid-row:1/3}.ks-presenter .ks-stage .kslide{display:none}
.ks-presenter .ks-stage .kslide.on{display:block}
.ks-side{display:flex;flex-direction:column;gap:12px;min-height:0}
.ks-next{opacity:.85}.ks-next .kslide{display:block;border:0}
.ks-clock{display:flex;gap:18px;align-items:baseline;font:600 22px system-ui,sans-serif}.ks-clock small{font-size:14px;color:#9aa3b2}
.ks-pnotes{flex:1;overflow:auto;font-size:18px;line-height:1.5;background:#1c2027;border-radius:8px;padding:10px 16px}
.ks-pnotes a{color:#9fd8d1}
@media print{@page{size:13.333in 7.5in;margin:0}html,body{background:#fff;overflow:visible;height:auto}
  body.ks-show{display:block}.ks-stage{width:13.333in}.ks-stage .kslide{display:block!important;width:13.333in;height:7.5in;
  aspect-ratio:auto;break-after:page;page-break-after:always}.ks-hint{display:none}}
"""


class Renderer:
    """The presentation pages, drawn with the site's renderer (figures, links, the page frame)."""

    def __init__(self, site_renderer, decks: list[Deck], public: bool):
        self.site = site_renderer
        self.tree: Tree = site_renderer.tree
        self.decks = [deck for deck in decks if deck.status == "finished"] if public else decks
        self.public = public
        self.signing = self.tree.pace in ("design", "guided")

    def context(self, slide: Slide | None, prefix: str):
        project = next(iter(self.tree.projects), "")
        if slide is not None:
            for target in slide.sources:
                node = resolve_page(self.tree, target)
                if node is not None:
                    project = node.project
                    break
        return self.site.context(project, prefix)

    def markdown(self, text: str, slide: Slide | None, prefix: str) -> str:
        from kea.docsite.render import render_markdown
        context = self.context(slide, prefix)
        result = render_markdown(text, context) if text.strip() else ""
        self.site.broken += [f"{FOLDER}/{slide.deck if slide else ''}: [[{target}]]" for target in context.broken]
        return result

    def figure_of(self, slide: Slide) -> Node | None:
        if slide.layout not in ("figure", "statement") and not slide.header.get("figure"):
            return None
        target = slide.header.get("figure")
        if target:
            node = resolve_page(self.tree, str(target))
            return node if node is not None and node.type == "figure" else None
        if slide.layout != "figure":
            return None
        for source in slide.sources:
            node = resolve_page(self.tree, source)
            if node is not None and figures_of(self.tree, node):
                return figures_of(self.tree, node)[0]
        return None

    def evidence(self, slide: Slide) -> list[dict]:
        """The pages a slide shows: {node, target, unsigned, changed}; the figure counts as one."""
        from kea.docsite import graph, identity
        targets = list(slide.sources)
        figure = self.figure_of(slide)
        if figure is not None and figure.key not in targets:
            targets.append(figure.key)
        items, seen = [], set()
        for target in targets:
            node = resolve_page(self.tree, target)
            if node is not None and node.key in seen:
                continue
            if node is not None:
                seen.add(node.key)
            pinned = slide.pinned.get(node.key) if node is not None else None
            items.append({"node": node, "target": target,
                          "unsigned": bool(node is not None and self.signing and not graph.approved(node)),
                          "changed": bool(node is not None and pinned and identity.version_of(node) != pinned)})
        return items

    def chips(self, slide: Slide, prefix: str) -> str:
        from kea.docsite.render import esc
        parts = []
        for item in self.evidence(slide):
            node = item["node"]
            if node is None:
                parts.append(f"<span class='missing' title='Not a page: {esc(item['target'])}'>{esc(item['target'])}?</span>")
                continue
            hover = f"{node.type} {node.number}: {node.title}".replace("  ", " ")
            if item["unsigned"]:
                hover += " · not yet signed off"
            if item["changed"]:
                hover += " · changed since this slide was made"
            parts.append(f"<a class='{'changed' if item['changed'] else ''}' href='{prefix}{node.url}' title='{esc(hover)}'>"
                         f"{esc(node.tag or node.title[:24])}{'*' if item['unsigned'] else ''}"
                         f"{' Δ' if item['changed'] else ''}</a>")
        return "".join(parts)

    def slide_html(self, deck: Deck, slide: Slide, number: int, prefix: str, notes: bool = False) -> str:
        """One slide (the same markup everywhere: sorter thumbnail, slide page, full screen)."""
        from kea.docsite.render import esc
        figure = self.figure_of(slide)
        figure_html = ""
        if figure is not None:
            name = self.site.figure_image(figure)
            figure_html = (f"<figure class='ks-fig'><img src='{prefix}figures/{esc(name)}' alt='{esc(figure.title)}'></figure>"
                           if name else f"<figure class='ks-fig'><span class='missing'>figure image missing</span></figure>")
        text = self.markdown(slide.text, slide, prefix)
        unsigned = any(item["unsigned"] for item in self.evidence(slide))
        kicker = ""
        if slide.layout == "section":
            first = next((resolve_page(self.tree, target) for target in slide.sources if resolve_page(self.tree, target)), None)
            kicker = f"<div class='ks-kicker'>{esc(first.number or first.type)}</div>" if first is not None else ""
        body = (f"<div class='ks-body'>{figure_html if slide.layout == 'figure' else ''}<div class='ks-text'>{text}</div>"
                f"{figure_html if slide.layout == 'statement' else ''}</div>")
        foot = (f"<footer class='ks-foot not-annotatable'><span class='ks-deck'>{esc(deck.title)}</span>"
                + ("<span class='ks-star'>* not yet signed off</span>" if unsigned else "")
                + f"<span class='ks-ev'>{self.chips(slide, prefix)}</span><span class='ks-num'>{number}</span></footer>")
        notes_html = (f"<aside class='ks-notes-src' hidden>{self.markdown(slide.notes, slide, prefix)}</aside>"
                      if notes else "")
        return (f"<section class='kslide l-{slide.layout}' data-id='{esc(slide.id)}' data-n='{number}'>"
                f"<div class='ks-in'>{kicker}<h2 class='ks-title'>{esc(slide.title)}</h2>{body}{foot}</div>{notes_html}</section>")

    def write_page(self, relative: str, title: str, body: str, key: str, source: Path | None) -> None:
        from kea.docsite.render import page, prefix_for
        prefix = prefix_for(relative)
        html_text = page(title, body + f"<script defer src='{prefix}_assets/slides.js'></script>", prefix, None,
                         self.tree, here=title, wide=True).replace("</style>", SLIDE_CSS + "</style>", 1)
        self.site.write(relative, html_text, key, source)

    def render(self) -> None:
        if not self.decks and self.public:
            return
        self.index_page()
        for deck in self.decks:
            self.deck_page(deck)
            for number, slide in enumerate(deck.slides, 1):
                self.slide_page(deck, slide, number)
            self.show_page(deck)
        if not self.public:
            (self.site.site / "_presentations.json").write_text(json.dumps(
                [{"deck": deck.name, "title": deck.title, "status": deck.status, "href": deck.url,
                  "slides": len(deck.slides), "short": deck.header.get("short") or "",
                  "date": str(deck.header.get("date") or ""), "audience": deck.header.get("audience") or "",
                  "list": [{"id": slide.id, "title": slide.title, "from": slide.sources} for slide in deck.slides]}
                 for deck in self.decks], ensure_ascii=False))

    def index_page(self) -> None:
        from kea.docsite.render import crumbs, esc
        rows = "".join(
            f"<tr><td><a href='{esc(deck.name)}/index.html'><b>{esc(deck.title)}</b></a>"
            + (f"<div class='help'>{esc(deck.header['short'])}</div>" if deck.header.get("short") else "")
            + f"</td><td class='nowrap'><span class='ks-pill {deck.status}'>{deck.status}</span></td>"
            f"<td class='nowrap'>{len(deck.slides)}</td><td class='nowrap'>{esc(deck.header.get('date') or '')}</td>"
            f"<td>{esc(deck.header.get('audience') or '')}</td></tr>" for deck in self.decks)
        table = (f"<table class='listing'><thead><tr><th>Presentation</th><th>Status</th><th>Slides</th><th>Date</th>"
                 f"<th>Audience</th></tr></thead><tbody>{rows}</tbody></table>" if rows else
                 "<p class='help'>No presentation yet.</p>")
        new = ("" if self.public else
               "<div id='ks-index' class='not-annotatable' data-deck='new'></div>"
               "<p class='help'>To add a page of the analysis to a presentation, open the page and use "
               "<b>Slides ▸</b> in the buttons at the bottom right.</p>")
        body = (crumbs([("Presentations", None)], "../") + "<h1>Presentations</h1>"
                "<div class='short'>Talks made from this analysis. Every slide links to the pages it shows; a page not "
                "yet signed off is marked with an asterisk.</div>" + table + new)
        self.write_page(f"{SECTION}/index.html", "Presentations", body, SECTION, None)

    def deck_page(self, deck: Deck) -> None:
        from kea.docsite.render import crumbs, esc
        relative = f"{SECTION}/{deck.name}/index.html"
        prefix = "../../"
        thumbs = "".join(
            f"<li data-id='{esc(slide.id)}' draggable='true'><div class='ks-thumb'>{self.slide_html(deck, slide, number, prefix)}"
            f"<a class='ks-open' href='{esc(slide.id)}.html' draggable='false' title='Open slide {number}' "
            f"aria-label='Open slide {number}: {esc(slide.title)}'></a></div>"
            f"<div class='ks-cap'><b class='ks-n'>{number}</b><span class='ks-t'>{esc(slide.title)}</span>"
            + ("<span class='ks-flag' title='A page it shows changed since the slide was made'>Δ</span>"
               if any(item["changed"] for item in self.evidence(slide)) else "")
            + "</div></li>" for number, slide in enumerate(deck.slides, 1))
        meta = " · ".join(str(item) for item in (deck.header.get("audience"), deck.header.get("date"),
                                                  f"{deck.header['minutes']} min" if deck.header.get("minutes") else "",
                                                  f"{len(deck.slides)} slides") if item)
        unsigned = sum(any(item["unsigned"] for item in self.evidence(slide)) for slide in deck.slides)
        body = (crumbs([("Presentations", "../index.html"), (deck.title, None)], prefix)
                + f"<h1>{esc(deck.title)}</h1>"
                + (f"<div class='short'>{esc(deck.header['short'])}</div>" if deck.header.get("short") else "")
                + f"<p class='ks-meta'><span class='ks-pill {deck.status}'>{deck.status}</span> {esc(meta)}</p>"
                + f"<div class='ks-actions not-annotatable' id='ks-deck' data-deck='{esc(deck.name)}'>"
                  f"<a class='ks-btn ks-go' href='show.html'>▶ Present</a>"
                  f"<a class='ks-btn' href='show.html?presenter' target='_blank' rel='noopener' title='Notes, the next "
                  f"slide and a clock, in a window of its own; it drives the full-screen window'>Presenter view</a>"
                  f"<a class='ks-btn' href='show.html?print' title='One slide per page: save as PDF in the print "
                  f"dialog'>PDF</a></div>"
                + (f"<p class='help'>* {unsigned} slide(s) show a page not yet signed off.</p>" if unsigned else "")
                + "<div class='ks-requests not-annotatable' id='ks-requests'></div>"
                + (f"<article>{self.markdown(deck.text, None, prefix)}</article>" if deck.text else "")
                + "<h2>Slides</h2><p class='help not-annotatable'>Drag a slide to move it: the new order holds at once. "
                  "Open a slide to comment on it, ask for a change, or drop it.</p>"
                + f"<ol class='ks-sorter not-annotatable' data-deck='{esc(deck.name)}'>{thumbs}</ol>")
        self.write_page(relative, deck.title, body, deck.key, deck.source)

    def slide_page(self, deck: Deck, slide: Slide, number: int) -> None:
        from kea.docsite.render import crumbs, esc
        prefix = "../../"
        slides = deck.slides
        before = slides[number - 2] if number > 1 else None
        after = slides[number] if number < len(slides) else None
        nav = ("<nav class='ks-nav not-annotatable'>"
               + (f"<a href='{esc(before.id)}.html' title='{esc(before.title)}'>‹ previous</a>" if before else "<span></span>")
               + f"<span class='ks-where'>slide {number} of {len(slides)}</span>"
               + (f"<a href='{esc(after.id)}.html' title='{esc(after.title)}'>next ›</a>" if after else "")
               + f"<a href='show.html#{number}' style='margin-left:auto'>▶ Present from here</a></nav>")
        made = []
        for item in self.evidence(slide):
            node = item["node"]
            if node is None:
                made.append(f"<li class='changed'>{esc(item['target'])}: not a page</li>")
                continue
            from kea.docsite.render import node_link
            notes = []
            if item["unsigned"]:
                notes.append("* not yet signed off")
            if item["changed"]:
                notes.append("<span class='changed'>changed since this slide was made</span>")
            made.append(f"<li>{node_link(node, prefix)} {esc(node.title)}"
                        + (f" — {' · '.join(notes)}" if notes else "") + "</li>")
        body = (crumbs([("Presentations", "../index.html"), (deck.title, "index.html"), (f"Slide {number}", None)], prefix)
                + nav + self.slide_html(deck, slide, number, prefix)
                + "<div class='ks-ask not-annotatable' id='ks-slide' data-deck='" + esc(deck.name) + "' data-slide='"
                + esc(slide.id) + "'></div>"
                + (f"<div class='ks-made not-annotatable'><b>Made from</b><ul>{''.join(made)}</ul></div>" if made else "")
                + (f"<section class='ks-notes'><h2>Speaker notes</h2>{self.markdown(slide.notes, slide, prefix)}</section>"
                   if slide.notes else ""))
        self.write_page(slide.url, f"{slide.title} · {deck.title}", body, slide.key, slide.source)

    def show_page(self, deck: Deck) -> None:
        """Full screen (no menu, no comments): written directly, not through the comment layer."""
        from kea.docsite.render import CSS, esc, font_faces
        prefix = "../../"
        slides = "".join(self.slide_html(deck, slide, number, prefix, notes=True)
                         for number, slide in enumerate(deck.slides, 1))
        html_text = (f"<!doctype html><html lang='en'><head><meta charset='utf-8'>"
                     f"<meta name='viewport' content='width=device-width,initial-scale=1'><title>{esc(deck.title)}</title>"
                     f"<link rel='icon' href='{prefix}_assets/kea-badge.ico'><style>{font_faces(prefix)}{CSS}{SLIDE_CSS}"
                     f"{SHOW_CSS}</style></head><body class='ks-show'>"
                     f"<div class='ks-stage' id='ks-stage' data-deck='{esc(deck.name)}' data-back='index.html'>{slides}</div>"
                     f"<div class='ks-hint'>← → move · f full screen · p presenter view · Esc back</div>"
                     f"<script src='{prefix}_assets/slides.js'></script></body></html>")
        target = self.site.site / SECTION / deck.name / "show.html"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(html_text, encoding="utf-8")


def render(site_renderer, public: bool) -> list[str]:
    """Write the presentation pages; the notes for the build."""
    decks = load(site_renderer.tree.doc_root or DOC)
    Renderer(site_renderer, decks, public).render()
    return check(site_renderer.tree, decks)


def menu_shown(doc: Path, public: bool) -> bool:
    """The menu bar links Presentations on a review site always, on a public one when a presentation is finished."""
    if not public:
        return True
    return any(deck.status == "finished" for deck in load(doc))


if __name__ == "__main__":
    sys.exit(main())
