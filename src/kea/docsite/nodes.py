"""Load the documentation tree (doc/<project>/<type>/<id>.md), number it and validate it against doc/_schema.yaml.

Every node is one Markdown file with YAML front matter. A node's key is ``<project>:<id>``; the key is also the
comment-thread key on the site, so threads survive moving a page between folders. Pages under ``doc/_changes/``
are run entries (see :mod:`docsite.changes`), not nodes.

Input: doc/ (Markdown with front matter), doc/_schema.yaml.
Output: a :class:`Tree` (nodes, numbering, reverse edges, problems found); nothing is written.
"""
from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from kea.config import PROJECT_ROOT  # noqa: E402  (re-exported)
DOC = PROJECT_ROOT / "doc"
LINK_PATTERN = re.compile(r"\[\[([^\[\]|]+)(?:\|([^\[\]|]*))?(?:\|([^\[\]]*))?\]\]")
TYPE_LABELS = {"experiment": "Experiment", "premise": "Premise", "question": "Question", "hypothesis": "Hypothesis",
               "step": "Step", "result": "Result", "conclusion": "Conclusion", "decision": "Decision",
               "figure": "Figure", "artefact": "Artefact", "caveat": "Caveat", "term": "Term",
               "reference": "Reference", "resource": "Resource", "page": "Page"}
TYPE_PLURALS = {"experiment": "Experiments", "premise": "Premises", "question": "Questions", "hypothesis": "Hypotheses",
                "step": "Steps", "result": "Results", "conclusion": "Conclusions", "decision": "Decisions",
                "figure": "Figures", "artefact": "Artefacts", "caveat": "Caveats", "term": "Terms",
                "reference": "References", "resource": "Resources", "page": "Pages"}
# reverse names of relations, shown on the target page
REVERSE_LABELS = {"answers": "Answered by", "tests": "Tested by", "supports": "Supported by",
                  "opposes": "Opposed by", "supported_by": "Supports", "opposed_by": "Opposes",
                  "relies_on": "Used by", "shown_in": "Shows", "made_by": "Makes", "from_artefact": "Used in",
                  "derived_from": "Used to make", "decided_in": "Applies to", "supersedes": "Superseded by",
                  "limits": "Limited by", "addressed_by": "Addresses", "cites": "Cited by", "uses": "Used in",
                  "part_of": "Contains"}
FORWARD_LABELS = {"answers": "Answers", "tests": "Tests", "supports": "Supports", "opposes": "Opposes",
                  "supported_by": "Supported by", "opposed_by": "Opposed by", "relies_on": "Builds on",
                  "shown_in": "Shown in", "made_by": "Made by", "from_artefact": "From", "derived_from": "Made from",
                  "decided_in": "Decided in", "supersedes": "Supersedes", "limits": "Limits",
                  "addressed_by": "Addressed by", "cites": "Cites", "uses": "Uses", "part_of": "Part of"}
# merge equivalent edges written from either side, so reverse lists don't duplicate
EQUIVALENT = {"supported_by": "supports", "opposed_by": "opposes"}


FAST_LOADER = getattr(yaml, "CSafeLoader", yaml.SafeLoader)     # libyaml when PyYAML has it: the same YAML, faster


def safe_yaml(text: str):
    """yaml.safe_load with libyaml's parser when available (front matter is read thousands of times per build)."""
    return yaml.load(text, Loader=FAST_LOADER)


def split_front_matter(text: str, path: Path) -> tuple[dict, str]:
    """(header dict, body) of a Markdown file with a leading '---' YAML block."""
    if not text.startswith("---\n"):
        raise ValueError(f"{path}: no front matter")
    end = text.find("\n---", 4)
    if end < 0:
        raise ValueError(f"{path}: front matter not closed")
    try:
        header = safe_yaml(_quote_plain_values(text[4:end])) or {}
    except yaml.YAMLError as error:
        raise ValueError(f"{path}: YAML error: {error}") from error
    return header, text[end + 4:].lstrip("\n")


def _quote_plain_values(header_text: str) -> str:
    """Quote unquoted title/short values that contain ': ' (plain YAML would read them as a mapping)."""
    lines = []
    for line in header_text.splitlines():
        match = re.match(r"^(title|short): (.*)$", line)
        if match and ": " in match.group(2) and not match.group(2).startswith(("'", '"')):
            line = f"{match.group(1)}: " + "'" + match.group(2).replace("'", "''") + "'"
        lines.append(line)
    return "\n".join(lines)


@dataclass
class Node:
    """One page of the tree."""
    project: str
    id: str
    type: str
    title: str
    short: str
    body: str
    source: Path
    header: dict
    parent: str | None = None
    status: str | None = None
    order: float = 100.0
    number: str = ""
    relations: dict[str, list[str]] = field(default_factory=dict)   # relation -> keys (project:id)
    reasons: dict[str, str] = field(default_factory=dict)           # target key -> why the link holds (because:)
    incoming: dict[str, list[str]] = field(default_factory=dict)    # relation -> keys of nodes pointing here
    recheck: list[str] = field(default_factory=list)                # why to recheck it (graph.py), [] if not
    waiting: bool = False                                           # waits for the owner's approval (pace: design, guided)
    held_by: list[str] = field(default_factory=list)                # signed pages above it that no longer count (propagation.py)
    upstream_changed: list = field(default_factory=list)            # [(page key, hash when signed)]: changed since its sign-off
    chain_ok: bool = True                                           # its sign-off counts with what it was built on

    @property
    def key(self) -> str:
        return f"{self.project}:{self.id}"

    @property
    def url(self) -> str:
        """Page path relative to the site root."""
        return f"{self.project}/{self.id}.html"

    @property
    def label(self) -> str:
        """Short label used in links: the number (P1, C2) or, without one, the title."""
        return self.number or self.title

    @property
    def tag(self) -> str:
        """What the page's pill shows: its number (R2, T5), or for a reference its author and year
        ("Akiyama et al. 1994"); '' for pages without either."""
        if self.number:
            return self.number
        return author_year(self) if self.type == "reference" else ""

    @property
    def tag_title(self) -> str:
        """The title as shown next to the pill: a reference's title without the author and year the pill holds."""
        if self.type == "reference" and not self.number:
            tag = author_year(self)
            if tag and self.title.startswith(tag):
                rest = self.title[len(tag):].lstrip(" ,:;.–—-")
                return rest or self.title
        return self.title


YEAR = r"(?:1[6-9]|20)\d\d[a-z]?"


def author_year(node: "Node") -> str:
    """'Akiyama et al. 1994' for a reference: from the start of its title when it begins that way, else from
    authors:/year: or citation:, else the title."""
    title = str(node.title or "")
    found = re.match(rf"^([^,:;()]{{1,60}}?\b{YEAR})\b", title)
    if found:
        return found.group(1).strip()
    header = node.header
    year = str(header.get("year") or "")
    authors = header.get("authors")
    citation = str(header.get("citation") or "")
    if not year:
        match = re.search(rf"\(({YEAR})\)|\b({YEAR})\b", citation)
        year = (match.group(1) or match.group(2)) if match else ""
    if isinstance(authors, list) and authors:
        first, several = str(authors[0]).split(",")[0].split()[-1], len(authors) > 1
    else:
        first = citation.split(",")[0].strip()
        several = bool(re.search(r" & | and |et al", citation.split(f"({year})")[0] if year else citation))
    if first and year and len(first) < 40:
        return f"{first}{' et al.' if several else ''} {year}"
    return title[:40]


@dataclass
class Tree:
    nodes: dict[str, Node]
    projects: dict[str, Node]          # project -> its home page (type experiment)
    schema: dict
    problems: list[str] = field(default_factory=list)   # errors: broken links, schema violations
    notes: list[str] = field(default_factory=list)      # warnings: links to projects without pages yet
    compromised: dict[str, list[str]] = field(default_factory=dict)   # key -> why to recheck it (graph.py)
    pace: str = "free"                                   # kea.yaml pace: design / guided / free (graph.py)
    trust_mode: bool = False                                  # kea.yaml trust_mode: (Kea 1.42; signing.trust_mode_on)
    trust_switches: dict = field(default_factory=dict)   # trust mode switched on the site: question key or "" -> on
    doc_root: Path | None = None                         # the doc/ folder it was loaded from (graph.apply)
    retired: dict = field(default_factory=dict)          # key -> Node: pages with retired: (propagation.py)
    runs: dict = field(default_factory=dict)             # step key -> runs, newest first (runs.py, doc/_runs/)

    def resolve(self, target: str, project: str) -> Node | None:
        """A node from a link target 'id' (same project) or 'project:id'."""
        key = target if ":" in target else f"{project}:{target}"
        if key in self.nodes or ":" in target:
            return self.nodes.get(key)
        matches = [node for node in self.nodes.values() if node.id == target]   # Obsidian style: a bare id
        return matches[0] if len(matches) == 1 else None                        # elsewhere, if unique on the site

    def resolve_retired(self, target: str, project: str) -> Node | None:
        """A retired page (kea drop --apply) from a link target, None if there is none."""
        key = target if ":" in target else f"{project}:{target}"
        return self.retired.get(key)

    def reason(self, first: str, second: str) -> str:
        """Why the link between two pages holds (because: on either page), '' when not stated."""
        one, other = self.nodes.get(first), self.nodes.get(second)
        return (one.reasons.get(second, "") if one else "") or (other.reasons.get(first, "") if other else "")

    def children(self, node: Node) -> list[Node]:
        return sorted((child for child in self.nodes.values()
                       if child.project == node.project and child.parent == node.id),
                      key=lambda child: (child.order, natural(child.number), child.id))


RRID_PATTERN = re.compile(r"RRID:[A-Za-z]+_[A-Za-z0-9_:.-]+")
RESOURCE_FIELDS = ("kind", "version", "retrieved")     # what makes a resource reproducible (sha256 for files)


LEGACY_EXPERIMENT_TYPE = "goal"          # the experiment's home page was type goal before Kea 1.12


def with_defaults(schema: dict) -> dict:
    """The project's schema plus what Kea's template has and the project's copy lacks (numbering prefixes,
    statuses and relations of kinds added in later Kea versions, e.g. resource O, term T). The project's own
    entries always win."""
    from kea.config import PACKAGE_DIR
    template = yaml.safe_load((PACKAGE_DIR / "templates" / "_schema.yaml").read_text()) or {}
    merged = dict(schema)
    for section in ("number_prefix", "status_values", "relations"):
        own = dict(schema.get(section) or {})
        used = set(own.values()) if section == "number_prefix" else set()
        for key, value in (template.get(section) or {}).items():
            if key not in own and not (section == "number_prefix" and value in used):
                own[key] = value
        merged[section] = own
    return merged


def _as_key(value: str, project: str) -> str:
    return value if ":" in value else f"{project}:{value}"


def _relations(raw: dict, project: str) -> tuple[dict[str, list[str]], dict[str, str], list[str]]:
    """Links in front matter: each target an id, or {id: …, because: …} with the reason the link holds (Toulmin's
    warrant: why this result supports that conclusion). Returns relation -> keys, key -> reason, problems."""
    relations: dict[str, list[str]] = {}
    reasons: dict[str, str] = {}
    problems: list[str] = []
    if not isinstance(raw, dict):
        return relations, reasons, ["relations must be a mapping (relation: [ids])"]
    for name, values in raw.items():
        keys = relations.setdefault(str(name), [])
        for item in values if isinstance(values, list) else [values] if values else []:
            if isinstance(item, dict):
                target = str(item.get("id") or "").strip()
                if not target:
                    problems.append(f"{name}: a link written as a mapping needs id: (and because:)")
                    continue
                key = _as_key(target, project)
                because = str(item.get("because") or "").strip()
                if because:
                    reasons[key] = because
            else:
                key = _as_key(str(item), project)
            keys.append(key)
    return relations, reasons, problems


def load_tree(doc: Path = DOC, baseline: bool = False) -> Tree:
    """Read every node of every project, number them, add reverse edges, and validate (also the graph as a whole and
    the pages to recheck, docsite/graph.py; baseline=True also records new links in doc/_checks.yaml)."""
    schema = with_defaults(yaml.safe_load((doc / "_schema.yaml").read_text()) or {})
    nodes: dict[str, Node] = {}
    problems: list[str] = []
    project_dirs = [path for path in doc.iterdir() if path.is_dir() and not path.name.startswith("_")
                    and ((path / "experiment" / "home.md").exists() or (path / "goal" / "home.md").exists())]
    # other folders in doc/ are plain documents; goal/home.md is the name before Kea 1.12 (type goal = experiment)
    notes: list[str] = []
    for project_dir in sorted(project_dirs):
        for source in sorted(project_dir.rglob("*.md")):
            if source.name.startswith("_"):
                continue
            try:
                header, body = split_front_matter(source.read_text(encoding="utf-8"), source)
            except ValueError as error:
                problems.append(str(error))
                continue
            missing = [name for name in ("id", "type", "title", "short") if not header.get(name)]
            if missing:
                problems.append(f"{source.relative_to(doc)}: missing {', '.join(missing)}")
                continue
            relations, reasons, link_problems = _relations(header.get("relations") or {}, project_dir.name)
            problems.extend(f"{source.relative_to(doc)}: {problem}" for problem in link_problems)
            node_type = str(header["type"])
            if node_type == LEGACY_EXPERIMENT_TYPE:
                node_type = "experiment"
                notes.append(f"{source.relative_to(doc)}: type goal is called experiment since Kea 1.12; set "
                             f"type: experiment and move the file to {project_dir.name}/experiment/home.md")
            node = Node(project=project_dir.name, id=str(header["id"]), type=node_type,
                        title=str(header["title"]), short=str(header["short"]), body=body, source=source,
                        header=header, parent=header.get("parent"), status=header.get("status"),
                        order=float(header.get("order", 100)), relations=relations, reasons=reasons)
            if node.key in nodes:
                problems.append(f"{source.relative_to(doc)}: duplicate id {node.key}")
                continue
            nodes[node.key] = node
    # retired pages (kea drop --apply) leave the tree: no map, route, sign order or count; their page stays
    retired = {key: node for key, node in nodes.items() if node.header.get("retired") and node.id != "home"}
    for key in retired:
        del nodes[key]
    projects = {node.project: node for node in nodes.values() if node.id == "home"}
    tree = Tree(nodes=nodes, projects=projects, schema=schema, problems=problems)
    tree.retired = retired
    tree.notes.extend(notes)
    _number(tree, doc)
    _validate(tree)
    from kea.docsite import identity            # permanent ids (uid:): malformed or duplicate = problem
    id_problems, id_notes = identity.problems_and_notes(tree)
    tree.problems.extend(id_problems)
    tree.notes.extend(id_notes)
    _reverse_edges(tree)
    from kea.docsite import graph, runs
    graph.apply(tree, doc, baseline)
    runs.attach(tree, doc)                      # what ran for each step (doc/_runs/, kea run)
    return tree


NUMBERS_FILE = "_numbers.yaml"      # doc/_numbers.yaml: the highest number given per prefix, so none is given twice
NUMBER_FIELD = re.compile(r"^([A-Z])(\d+)$")


def _first_added(home: Node) -> float:
    """When the experiment's home page was first committed (epoch seconds; +inf when git does not know it)."""
    try:
        found = subprocess.run(["git", "log", "--diff-filter=A", "--format=%at", "--", home.source.name],
                               cwd=home.source.parent, capture_output=True, text=True, timeout=10).stdout.split()
        return float(found[-1]) if found else float("inf")
    except (OSError, subprocess.SubprocessError, ValueError):
        return float("inf")


def experiment_order(tree: Tree) -> list[str]:
    """The experiments in the order they were made (first commit of their home page; then by name)."""
    if "_experiment_order" not in tree.__dict__:
        tree.__dict__["_experiment_order"] = sorted(tree.projects, key=lambda project: (_first_added(tree.projects[project]), project))
    return tree.__dict__["_experiment_order"]


def reading_order(tree: Tree, project: str) -> list[Node]:
    """A project's pages depth first from its home page (children by `order` then id); the pages outside the tree
    after them, by id; terms last, in glossary order."""
    home = tree.projects[project]
    found: list[Node] = []
    stack = [home]
    seen: set[str] = set()
    while stack:
        node = stack.pop()
        if node.key in seen:
            continue
        seen.add(node.key)
        found.append(node)
        stack.extend(reversed(tree.children(node)))
    found += sorted((node for node in tree.nodes.values() if node.project == project and node.key not in seen),
                    key=lambda node: node.id)
    terms = [node for node in found if node.type == "term"]
    return [node for node in found if node.type != "term"] + sorted(terms, key=glossary_order)


def _number(tree: Tree, doc: Path | None = None) -> None:
    """P1, Q1, … one series per type for the whole site (Kea 1.41.5: R7 is one page, whichever experiment it is in).
    A page keeps its number: `number:` in its front matter (written by `kea build`, see :func:`fix_numbers`; not
    signed, not part of the page's version). A page without one gets the next number of its type after the highest
    ever given (doc/_numbers.yaml keeps it, so a deleted page's number is not given again), in reading order, the
    experiments in the order they were made. Retired pages keep theirs. Before 1.41.5 numbers were counted per
    experiment at every build (so they moved when a page was added in between)."""
    prefixes = tree.schema.get("number_prefix", {})
    doc = doc or next((node.source.parents[2] for node in tree.projects.values()), None)
    try:
        given = {str(key): int(value) for key, value in
                 (yaml.safe_load((doc / NUMBERS_FILE).read_text()) or {}).items()} if doc else {}
    except (OSError, ValueError, AttributeError, yaml.YAMLError):
        given = {}
    taken: dict[str, str] = {}                     # number -> page key
    tree.unnumbered = []
    for node in sorted([*tree.nodes.values(), *getattr(tree, "retired", {}).values()], key=lambda item: item.key):
        prefix = prefixes.get(node.type)
        value = str(node.header.get("number") or "")
        match = NUMBER_FIELD.match(value)
        if not prefix or not value:
            continue
        if not match or match.group(1) != prefix:
            tree.problems.append(f"{node.key}: number: {value} is not a {node.type} number ({prefix}1, {prefix}2 …)")
            continue
        if value in taken:
            tree.notes.append(f"{node.key}: number {value} is {taken[value]}'s already; this page gets a new one "
                              "(kea build writes it)")
            continue
        taken[value] = node.key
        node.number = value
        given[prefix] = max(given.get(prefix, 0), int(match.group(2)))
    projects = experiment_order(tree) \
        if any(not node.number and prefixes.get(node.type) for node in tree.nodes.values()) else list(tree.projects)
    for project in projects:
        for node in reading_order(tree, project):
            prefix = prefixes.get(node.type)
            if prefix and not node.number:
                given[prefix] = given.get(prefix, 0) + 1
                node.number = f"{prefix}{given[prefix]}"
                tree.unnumbered.append(node)
    tree.numbers_given = given


def fix_numbers(tree: Tree, doc: Path) -> list[str]:
    """Write `number:` into every page that has none yet (after its id: line) and the highest numbers into
    doc/_numbers.yaml; returns what it numbered. Called by `kea build`, so a number, once shown, stays."""
    done = []
    for node in getattr(tree, "unnumbered", []):
        text = node.source.read_text(encoding="utf-8")
        if not text.startswith("---"):
            continue
        head, separator, rest = text[3:].partition("\n---")
        lines = head.split("\n")
        at = next((index for index, line in enumerate(lines) if line.startswith("id:")), 0)
        lines.insert(at + 1, f"number: {node.number}")
        node.source.write_text("---" + "\n".join(lines) + separator + rest, encoding="utf-8")
        node.header["number"] = node.number
        done.append(f"{node.number} {node.key}")
    target = doc / NUMBERS_FILE
    wanted = {key: getattr(tree, "numbers_given", {})[key] for key in sorted(getattr(tree, "numbers_given", {}))}
    try:
        current = yaml.safe_load(target.read_text()) if target.exists() else None
    except (OSError, yaml.YAMLError):
        current = None
    if wanted and current != wanted:
        target.write_text("# The highest number given per type (kea build): a number is never given twice, not even "
                          "after its page is deleted.\n" + yaml.safe_dump(wanted, sort_keys=True), encoding="utf-8")
    tree.unnumbered = []
    return done


GENE_SYMBOL = re.compile(r"[A-Z][A-Z0-9]*\d[A-Z0-9-]*|[A-Z][a-z0-9]*\d[a-z0-9]*")   # S100A8, CD74, Trem2


def natural(value: str) -> list:
    """Sort key that orders numbers by value: S100A2 before S100A10."""
    return [(0, int(part), "") if part.isdigit() else (1, 0, part.lower()) for part in re.split(r"(\d+)", str(value))]


def term_group(term: Node) -> str:
    """The group a term is listed in: front matter `group:` (e.g. Genes, Proteins, Cell types), else 'Genes' for
    a title that looks like a gene symbol (letters with a digit, no spaces), else '' (key terms)."""
    group = str(term.header.get("group") or "").strip()
    if group:
        return group
    return "Genes" if len(term.title) <= 12 and GENE_SYMBOL.fullmatch(term.title) else ""


def glossary_order(term: Node) -> tuple:
    """Key terms first, then each group by name; within them by title, numbers by value (T1, T2 … follow it)."""
    group = term_group(term)
    return (group != "", group.lower(), natural(term.title))


def _allowed(rule: dict, source_type: str, target_type: str) -> bool:
    return ("any" in rule["from"] or source_type in rule["from"]) and ("any" in rule["to"] or target_type in rule["to"])


def _validate(tree: Tree) -> None:
    schema_relations = tree.schema.get("relations", {})
    statuses = tree.schema.get("status_values", {})
    limited = {key for item in tree.nodes.values() if item.type == "caveat" for key in item.relations.get("limits", [])}
    for node in tree.nodes.values():
        where = node.source.relative_to(DOC) if node.source.is_relative_to(DOC) else node.source
        _minimal_graph_notes(tree, where, node, limited)
        _readability_notes(tree, where, node)
        if node.type not in TYPE_LABELS:
            tree.problems.append(f"{where}: unknown type {node.type!r}" + (
                " (a dataset is a resource with kind: dataset)" if node.type == "dataset" else ""))
        if node.type == "term" and str(node.header.get("link") or "first").strip().lower() not in ("first", "every"):
            tree.problems.append(f"{where}: link: {node.header.get('link')!r} (use first or every)")
        if node.id != "home" and node.parent and f"{node.project}:{node.parent}" not in tree.nodes:
            tree.problems.append(f"{where}: parent {node.parent!r} does not exist")
        if node.id != "home" and not node.parent:
            tree.problems.append(f"{where}: no parent")
        parent_node = tree.nodes.get(f"{node.project}:{node.parent}") if node.parent else None
        if node.type in ("artefact", "figure") and parent_node is not None and parent_node.type == "experiment":
            # files and figures belong to what made or uses them (a step or a result), never to the experiment
            tree.problems.append(f"{where}: {node.type} directly under the experiment (put it under the step that "
                                 "made it or the result that uses it)")
        if node.type == "experiment":
            direct = [name for name in ("sources", "from_artefact") if node.header.get(name) or node.relations.get(name)]
            if direct:
                tree.problems.append(f"{where}: an experiment page links no files ({', '.join(direct)}: belongs on "
                                     "the step or result that uses them)")
        if node.type in statuses and node.status not in statuses[node.type]:
            tree.problems.append(f"{where}: status {node.status!r} not in {statuses[node.type]}")
        if node.type == "hypothesis" and "fixed_before_results" not in node.header:
            tree.problems.append(f"{where}: hypothesis without fixed_before_results")
        if node.type == "hypothesis" and node.header.get("fixed_before_results") is True:
            unstated = [name for name in ("prediction", "criterion") if not str(node.header.get(name) or "").strip()]
            if unstated:       # fixing the wording is not enough: what counts as support must be fixed too
                tree.problems.append(f"{where}: hypothesis fixed before results without {' and '.join(unstated)} "
                                     "(prediction: what you expect to observe; criterion: what result counts as "
                                     "support and what counts against)")
        _check_choice(tree, where, node, "analysis", ANALYSIS_VALUES, ("result", "conclusion", "step", "figure"))
        _check_choice(tree, where, node, "certainty", CERTAINTY_VALUES, ("conclusion",))
        _check_choice(tree, where, node, "kind", CAVEAT_KINDS, ("caveat",))
        if node.type in ("result", "conclusion") and node.status == "exploratory":
            tree.notes.append(f"{where}: status exploratory: since Kea 1.17 write analysis: exploratory and a status "
                              f"({'done' if node.type == 'result' else 'supported or not_supported'})")
        internal = re.findall(r"\b[PQHSRCDFAWTO]\d{1,2}\b", node.short)
        if internal:
            tree.notes.append(f"{where}: summary line uses internal labels {', '.join(sorted(set(internal)))} "
                              "(write it for the reader)")
        spelled = sorted({match.group(0) for match in KIND_WITH_DIGIT.finditer(_without_code(node.body + " " + node.short))})
        if spelled:
            tree.notes.append(f"{where}: names pages as {', '.join(repr(item) for item in spelled[:3])}; link them "
                              "instead ([[c-x]] shows the tag, e.g. 'Conclusion C2'), so the kind and number match "
                              "the site")
        placeholders = [phrase for phrase in TEMPLATE_PLACEHOLDERS if phrase in node.short or phrase in node.body]
        if placeholders:
            tree.notes.append(f"{where}: still has the template's placeholder text ({placeholders[0]!r}…): replace it "
                              "before readers see the site")
        if len(node.short.split()) > 45:
            tree.notes.append(f"{where}: summary line has {len(node.short.split())} words (aim for at most ~40)")
        if node.type == "caveat" and not node.relations.get("limits"):
            tree.problems.append(f"{where}: caveat without limits (say what it limits)")
        if node.type == "resource":
            missing = [name for name in RESOURCE_FIELDS if not node.header.get(name)]
            if node.header.get("kind") in ("file", "dataset") and not node.header.get("sha256"):
                missing.append("sha256")
            if missing:
                tree.notes.append(f"{where}: resource without {', '.join(missing)} (needed to reproduce the analysis)")
            rrid = str(node.header.get("rrid") or "")
            if rrid.lower() == "none":          # searched, none exists
                rrid = "none"
            elif rrid and not RRID_PATTERN.fullmatch(rrid):
                tree.problems.append(f"{where}: rrid {rrid!r} is not of the form RRID:SCR_0000000")
            if not rrid and node.header.get("kind") in ("software", "database"):
                tree.notes.append(f"{where}: no rrid (look it up on scicrunch.org/resources; `kea rrid` checks it; "
                                  "`rrid: none` when there is none)")
        if node.type == "artefact" and not node.header.get("path"):
            tree.problems.append(f"{where}: artefact without path")
        for relation, targets in node.relations.items():
            rule = schema_relations.get(relation)
            if rule is None:
                tree.problems.append(f"{where}: unknown relation {relation!r}")
                continue
            for target in targets:
                target_node = tree.nodes.get(target)
                if target_node is None and target in tree.retired:
                    if relation != "supersedes":
                        tree.problems.append(f"{where}: {relation} {tree.retired[target].id}, a retired page "
                                             f"({tree.retired[target].header['retired'].get('because', '') if isinstance(tree.retired[target].header['retired'], dict) else ''}): "
                                             "link a live page instead, or drop the link")
                elif target_node is None:
                    _missing(tree, where, target)
                elif node.type in ("artefact", "figure") and target_node.type == "experiment":
                    tree.problems.append(f"{where}: {relation} links a {node.type} to the experiment (link it to the "
                                         "step or result instead)")
                elif not _allowed(rule, node.type, target_node.type):
                    tree.problems.append(f"{where}: {relation} from {node.type} to {target_node.type} not allowed")
                elif relation == "relies_on":
                    typed = [name for name, other in schema_relations.items()
                             if name not in UNTYPED_RELATIONS and "any" not in other["from"] + other["to"]
                             and _allowed(other, node.type, target_node.type)]
                    if typed:
                        tree.notes.append(f"{where}: relies_on {target_node.label}: a typed relation fits "
                                          f"({', '.join(typed)}); say how it relies on it")
        for match in LINK_PATTERN.finditer(node.body):
            target = match.group(1).strip()
            if target.startswith(("code:", "data:")):
                continue
            if tree.resolve(target, node.project) is None and tree.resolve_retired(target, node.project) is None:
                _missing(tree, where, target if ":" in target else f"{node.project}:{target}")
    for project, home in tree.projects.items():
        if home.type != "experiment":
            tree.problems.append(f"{project}/home: must be of type experiment")
        members = [node for node in tree.nodes.values() if node.project == project]
        kinds = {node.type for node in members}
        if "result" in kinds and "premise" not in kinds:
            tree.notes.append(f"{project}: results but no premises: what does the analysis take as given (data, "
                              "methods, earlier findings)? Write premise pages, so a reader can question them")
        unreasoned = sum(1 for node in members for relation, targets in node.relations.items() for target in targets
                         if target in tree.nodes and _into_conclusion(node, relation, tree.nodes[target])
                         and not tree.reason(node.key, target))
        if unreasoned:
            tree.notes.append(f"{project}: {unreasoned} support link(s) of conclusions without a reason; write "
                              "{id: …, because: …} (why this result supports or opposes that conclusion)")
        uncertain = [node.label for node in members if node.type == "conclusion" and node.status != "deprecated"
                     and not node.header.get("certainty")]
        if uncertain:
            tree.notes.append(f"{project}: conclusion(s) {', '.join(uncertain[:6])} without certainty: (high, "
                              "moderate, low, very_low)")


# Fields on pages (Kea 1.17), from the literature on argument and evidence: confirmatory vs exploratory is a
# property of the analysis, not a stage of its life (status); certainty is Toulmin's qualifier (as in GRADE); the
# kind of a caveat is the threat to validity it names (Shadish, Cook & Campbell 2002).
ANALYSIS_VALUES = ("confirmatory", "exploratory")
CERTAINTY_VALUES = ("high", "moderate", "low", "very_low")
CAVEAT_KINDS = ("internal", "external", "construct", "statistical", "other")
UNTYPED_RELATIONS = ("relies_on", "supersedes", "cites")
SUPPORT_RELATIONS = ("supports", "opposes", "supported_by", "opposed_by")


def _check_choice(tree: Tree, where, node: Node, name: str, allowed: tuple, types: tuple) -> None:
    value = node.header.get(name)
    if value is None or node.type not in types:
        return
    if str(value) not in allowed:
        tree.problems.append(f"{where}: {name}: {value!r} (use {', '.join(allowed)})")


def _into_conclusion(node: Node, relation: str, target: Node) -> bool:
    """A link that carries a conclusion: evidence -> conclusion (supports, opposes) or written on the conclusion."""
    if relation in ("supports", "opposes"):
        return target.type == "conclusion"
    return relation in ("supported_by", "opposed_by") and node.type == "conclusion"


def analysis_of(node: Node) -> str:
    """confirmatory, exploratory or '' (status exploratory is the spelling before Kea 1.17)."""
    value = str(node.header.get("analysis") or "")
    return value or ("exploratory" if node.status == "exploratory" else "")


# Sentences of kea init's templates (templates/home.md): a page that still holds one has not been written yet.
TEMPLATE_PLACEHOLDERS = ("One sentence on what this experiment asks and why",
                         "Executive summary: what the experiment asks, what it found",
                         "What is in and out, the data, and whether the experiment is exploratory")
KIND_WITH_DIGIT = re.compile(r"\b(?:[Pp]remise|[Qq]uestion|[Hh]ypothesis|[Ss]tep|[Rr]esult|[Cc]onclusion|[Dd]ecision|"
                             r"[Cc]aveat)s? \d{1,2}\b(?! ?(?:%|cells|donors|days|genes|times))")


# A minimal graph (skill: "A minimal graph"): one idea per page, short pages, limits as caveat pages. Notes, not
# problems: the build names the page and what to split or move; the words are the reader's prose (no code, tables,
# headings, link markup or front matter).
# Raised in Kea 1.41.7 (Mark: "write more for a lay audience - biologist focussed"): a page explains in full sentences
BODY_WORDS = {"question": 140, "hypothesis": 140, "premise": 140, "caveat": 140, "term": 140, "decision": 200,
              "conclusion": 220, "result": 320, "step": 380, "experiment": 380}
TITLE_WORDS = 16
# a question that asks two things: "…, and how …", "… and whether …", or two question marks
SECOND_ASK = re.compile(r"(?:,|;)\s+(?:and|or)\s+(?:how|what|whether|which|why|when|where|who|does|do|is|are|can)\b|"
                        r"\band\s+(?:whether|how)\b", re.I)
LIMIT_WORDS = re.compile(r"\b(?:limitations?|caveats?|a weakness|cannot be ruled out|can ?not exclude|is limited by|"
                         r"are limited by|should be interpreted with caution|confound(?:s|ed|ing)? (?:by|with))\b", re.I)


# an experiment's text stating how far it got: belongs in answer: (Kea 1.32.2)
PROGRESS_WORDS = re.compile(r"\(written \d{4}-\d\d-\d\d, v\d[^)]*\)|\bNothing (?:has|have) been \w+(?: or \w+)? yet\b|"
                            r"(?:^|\. )So far\b", re.I | re.M)


# Written for a biologist (skill: "Written for a biologist", Kea 1.41.7): the review's words stay out of the science, a
# link points to a method but does not replace saying what it is, and code names are written in words.
WORKFLOW_WORDS = re.compile(r"\bas (?:corrected and )?signed\b|\boption \(?[a-z]\)?(?= of\b| as\b|,|\))|\bclean slate\b|"
                            r"\bt20\d\d_\d\d_\d\d_[0-9a-f]{6}\b|^\s*Draft\.|\bfor sign-off\b|\bthe round before\b|"
                            r"\bplan item \d|\bcycle \d+, item\b", re.I | re.M)
LINK_AS_NOUN = re.compile(r"\b(?:measure|null|method|test|model|definition|criterion|rule|option|threshold|approach|"
                          r"filter|score|index|procedure|design|correction) (?:of|in|from) \[\[", re.I)
PROSE_TYPES = ("question", "hypothesis", "result", "conclusion", "caveat", "premise", "experiment", "decision")


def _readability_notes(tree: Tree, where, node: Node) -> None:
    """Notes where a page's prose is written for the review rather than for a biologist reading it."""
    if node.type not in PROSE_TYPES:
        return
    prose = re.sub(r"```.*?```", " ", node.title + "\n" + node.short + "\n" + node.body, flags=re.S)
    found = sorted({match.group(0).strip() for match in WORKFLOW_WORDS.finditer(_without_code(prose))})
    if found:
        tree.notes.append(f"{where}: review words in the text ({', '.join(repr(item) for item in found[:3])}): say what "
                          "the science is; who signed what, options, drafts and threads belong in the plan and replies")
    linked = LINK_AS_NOUN.findall(prose)
    if linked:
        tree.notes.append(f"{where}: says what a method is only by a link ({linked[0]!r}…): say it in words (what was "
                          "measured, against what); the link is a pointer for who wants the detail")
    codes = re.findall(r"`[^`\n]+`", prose)
    if node.type != "experiment" and len(codes) >= 3:
        tree.notes.append(f"{where}: {len(codes)} code names in the text ({', '.join(codes[:3])}): write them in words "
                          "(the integrated expression space, not `X_scVI`), giving a code once in parentheses if needed")


def prose_words(text: str) -> int:
    """Words a reader reads in a page's text: without code, tables, headings, comments and link markup."""
    text = _without_code(text)
    text = re.sub(r"<!--.*?-->", " ", text, flags=re.S)
    lines = [line for line in text.splitlines() if not line.lstrip().startswith(("|", "#", "![["))]
    text = re.sub(r"\[\[[^\]|]*\|([^\]]*)\]\]", r"\1", " ".join(lines))
    text = re.sub(r"\[\[[^\]]*\]\]", "X", text)
    return len(re.findall(r"[\w][\w'’.-]*", text))


def _minimal_graph_notes(tree: Tree, where, node: Node, limited: set[str]) -> None:
    """Notes where a page holds more than one idea, is longer than one idea needs, or keeps a limit in its text."""
    title_words = len(node.title.split())
    if title_words > TITLE_WORDS:
        tree.notes.append(f"{where}: title has {title_words} words (aim for at most {TITLE_WORDS}: name one thing)")
    if node.type == "question":
        asks = node.title.count("?") + len(SECOND_ASK.findall(node.title))
        body_asks = len(re.findall(r"\?(?:\s|\*|$)", _without_code(node.body)))
        if asks > 1 or body_asks > 1:
            tree.notes.append(f"{where}: the question asks {max(asks, body_asks)} things; split it into one "
                              "question page each (sub-questions under it, or siblings)")
    budget = BODY_WORDS.get(node.type)
    words = prose_words(node.body)
    if budget and words > budget:
        tree.notes.append(f"{where}: text has {words} words (aim for at most {budget} on a {node.type}): cut it, or "
                          "move what is a page of its own (a premise, decision, caveat, term, sub-question) to one")
    if node.type == "experiment":
        found = PROGRESS_WORDS.search(node.body)
        if found:
            tree.notes.append(f"{where}: the text states progress ({found.group(0)!r}); progress goes in answer: "
                              "(outside the signed text), or every update holds the questions below it. Move the "
                              f"sentences word for word, then kea sign {node.key} --minor --because \"progress moved to answer:\"")
    if node.type not in ("caveat", "experiment") and node.key not in limited:
        found = LIMIT_WORDS.search(_without_code(node.body + " " + node.short))
        if found:
            tree.notes.append(f"{where}: names a limit in its text ({found.group(0)!r}) but no caveat limits it: "
                              "make the limit a caveat page with limits: this page")


def _without_code(text: str) -> str:
    return re.sub(r"```.*?```|`[^`\n]*`", " ", text, flags=re.S)


def _missing(tree: Tree, where, target: str) -> None:
    project = target.split(":", 1)[0]
    if project not in tree.projects:
        tree.notes.append(f"{where}: link to {target}: project {project!r} has no pages yet")
    else:
        tree.problems.append(f"{where}: link to unknown page {target}")


def _reverse_edges(tree: Tree) -> None:
    for node in tree.nodes.values():
        for relation, targets in node.relations.items():
            for target in targets:
                target_node = tree.nodes.get(target)
                if target_node is None:
                    continue
                if relation in EQUIVALENT:      # 'C supported_by R' is shown on R as 'Supports C'
                    reverse = REVERSE_LABELS[relation]
                else:
                    reverse = REVERSE_LABELS.get(relation, relation)
                bucket = target_node.incoming.setdefault(reverse, [])
                if node.key not in bucket:
                    bucket.append(node.key)
    # merge: if R lists "supports: [C]" and C lists "supported_by: [R]", show each edge once per side
    for node in tree.nodes.values():
        for relation, targets in list(node.relations.items()):
            forward = FORWARD_LABELS.get(relation, relation)
            for target in targets:
                if target in node.incoming.get(forward, []):
                    node.incoming[forward].remove(target)
        node.incoming = {name: keys for name, keys in node.incoming.items() if keys}
