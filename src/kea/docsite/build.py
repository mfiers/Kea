"""Build the documentation site from doc/ (the only source of truth) into report/site/.

Order: load and validate the tree (docsite.nodes) → render every page (docsite.pages: node pages, maps, relation
graphs, code pages, run and commit pages, plans, home, comments overview) → comment layer on every page
(docsite.comments: version, history, static threads, panel, cycle status) → download allow-list and _build.json
(build id, polled by open pages to offer a reload). The output folder is rebuilt from scratch every time; nothing in
it is edited by hand.

Usage: kea build [--strict]   (`make site`)
    --strict: exit 1 when the tree has problems (broken links, schema violations).

Input: doc/**, doc/_schema.yaml, doc/_cycles/cycle-NNN.md (plans), artefact and figure files named in the pages,
git, data/feedback/events.jsonl and cycle.jsonl.
Output: report/site/ (HTML, copied figure images, _feedback/ and _assets/ files, _files.json download allow-list,
        <title>-<version>.pdf of all pages when Typst is installed: docsite.pdf.site_pdf; --no-pdf does not
        compile it and keeps the last built one: docsite.pdf.last_pdf).
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import shutil
import sys
from pathlib import Path

from kea.config import SITE_DIR
from kea.docsite import changes, comments, mode
from kea.docsite.nodes import PROJECT_ROOT, Tree, load_tree
from kea.docsite.pages import ASSETS, SiteRenderer

SITE = SITE_DIR


def content_fingerprint(site: Path) -> str:
    """Short hash of what readers see: every page, asset and comment script, before the comment layer is added.
    The comment script compares it with the server's to offer a reload, so it must change only with the content."""
    import hashlib
    digest = hashlib.sha256()
    files = sorted(path for path in site.rglob("*") if path.is_file() and path.suffix in (".html", ".js", ".css", ".png", ".ico", ".json")
                   and not path.name.startswith("_build"))
    files += sorted(comments.STATIC.glob("*"))
    for path in files:
        digest.update(str(path.name if path.is_relative_to(comments.STATIC) else path.relative_to(site)).encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()[:12]


def build_site(tree: Tree, site: Path, build_mode: str = "review", with_changelog: bool = False,
               with_pdf: bool = True) -> tuple[dict, list[str]]:
    """Render all pages into an empty ``site`` folder and add the comment layer (review mode). Returns
    (summary, problems)."""
    mode.configure(build_mode, site, with_changelog)
    comments.reset_file_log()                     # commits may have been made since the last build in this process
    changes.reset_caches()
    if site.exists():
        shutil.rmtree(site)
    site.mkdir(parents=True)
    (site / "_assets").mkdir()
    for asset in [*ASSETS.glob("*.js"), *ASSETS.glob("*.png"), *ASSETS.glob("*.ico"), *ASSETS.glob("*.woff2")]:
        shutil.copy2(asset, site / "_assets" / asset.name)
    renderer = SiteRenderer(tree, site)
    from kea.docsite import pdf
    renderer.pdf = pdf.site_pdf(tree, site) if with_pdf else pdf.last_pdf(site)
    from kea.docsite import render
    render.PDF = renderer.pdf               # the menu bar links it on every page
    renderer.render_all()
    commit = comments.source_version(None)
    build_id = f"{commit}-{content_fingerprint(site)}"   # same content, same id: an identical rebuild is not "new"
    counts = comments.inject(site, renderer.pages, build_id=build_id, with_comments=mode.comments_enabled())
    if build_mode == "public":
        report = {"mode": "public", "built_at": dt.datetime.now().isoformat(timespec="seconds"), "commit": commit,
                  "left_out": ["comment layer, comment threads, plans, comments overview, history of review cycles",
                               "change log (run and commit pages)" if not with_changelog else
                               "data files, comment logs and plans in commit diffs (run entries are included and may "
                               "quote comments: read them)",
                               "data links and downloads", "previews of tables without access: public/aggregate"],
                  "previews_left_out": [item["what"] for item in mode.OMITTED if item["kind"] == "preview"]}
        (site / "_public_report.json").write_text(json.dumps(report, indent=1))
    (site / "_files.json").write_text(json.dumps(sorted(renderer.downloads) if build_mode == "review" else [],
                                                 indent=1))
    editable = {key: str(source.relative_to(PROJECT_ROOT)) for key, source in renderer.pages.values()
                if source is not None and (":" in key or key == "index.html") and source.is_relative_to(PROJECT_ROOT / "doc")}
    (site / "_sources.json").write_text(json.dumps(editable, indent=1, sort_keys=True))   # pages with an Edit button
    from kea.docsite import identity
    (site / "_ids.json").write_text(json.dumps(identity.index(tree), indent=1, sort_keys=True))   # /id/<uid> resolver
    plan_items = {}                                   # items per cycle plan (the menu bar's Implement button)
    for plan in sorted((PROJECT_ROOT / "doc" / "_cycles").glob("cycle-*.md")):
        number = plan.stem.split("-")[-1].lstrip("0") or "0"
        plan_items[number] = len(re.findall(r"^### ", plan.read_text(encoding="utf-8"), flags=re.M))
    from kea.docsite import signing
    hrefs = {key: relative for relative, (key, _) in renderer.pages.items()}
    # the pages that wait for a sign-off, top down (the site's "Approve & next" and ‹ › walk this list)
    # each with the sign-off page of its question (signoff, question: where the site sends a reader to sign it)
    from kea.docsite import graph as graph_module

    def where_signed(node) -> dict:
        home = graph_module.signoff_home(tree, node)
        return {"signoff": f"{home[0].project}/signoffs/{home[0].id}.html", "question": home[0].number or home[0].label,
                "level": home[1]} if home else {}
    sign_order = [{"key": node.key, "href": hrefs.get(node.key, ""), "label": node.label or "", "title": node.title,
                   "type": node.type, **where_signed(node)}
                  for node in signing.sign_order(tree)] if tree.pace in ("design", "guided") else []
    # every page, top down, always in the same order (the site's n/p keys walk it; kea.js)
    (site / "_order.json").write_text(json.dumps(
        [{"key": node.key, "href": hrefs[node.key], "label": node.label or "", "title": node.title}
         for node in signing.reading_order(tree) if hrefs.get(node.key)], ensure_ascii=False))
    # per experiment: its questions, the pages of each question by stage, every page's question (kea.js: the corner
    # thumbnail and the m minimap; whereami.py)
    from kea.docsite import whereami
    for project in tree.projects:
        if (site / project).is_dir():
            (site / project / "_where.json").write_text(json.dumps(whereami.plan(tree, project, hrefs), ensure_ascii=False))
    (site / "_build.json").write_text(json.dumps({"build_id": build_id, "commit": commit, "mode": build_mode,
                                                  "plan_items": plan_items, "sign_order": sign_order,
                                                  "previews_marked": True,      # kea publish relies on this
                                                  "built_at": dt.datetime.now().isoformat(timespec="seconds")}))
    from kea.docsite import linkcheck
    broken_in_site = linkcheck.broken_links(site)     # links the builder wrote to pages it never wrote
    summary = {"pages": len(renderer.pages), "injected": counts["pages"], "with_history": counts["with_history"],
               "downloads": len(renderer.downloads),
               "problems": len(tree.problems) + len(renderer.broken) + len(broken_in_site),
               "notes": len(tree.notes),
               "pdf": (renderer.pdf or {}).get("file", ("none (no experiment yet)" if not tree.projects else "none (typst not installed, or it failed: see above)") if with_pdf else "skipped")
               + ((" (kept from the last build)" if not with_pdf else " (reused)")
                  if (renderer.pdf or {}).get("reused") else "")}
    return summary, tree.problems + renderer.broken + broken_in_site


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--strict", action="store_true")
    parser.add_argument("--mode", choices=mode.MODES, default="review",
                        help="review: with comments (default); local: no comments, data links into the project "
                             "folder; public: no comments, no data, for hosting elsewhere")
    parser.add_argument("--out", "--site", dest="site", type=Path, default=None,
                        help="output folder (default: kea.yaml site_dir; local: report/site-local; public: "
                             "report/site-public)")
    parser.add_argument("--no-pdf", action="store_true", help="do not compile the PDF of all pages; the site "
                        "keeps the PDF of the last full build (and its menu link)")
    parser.add_argument("--with-changelog", action="store_true",
                        help="public: include run and commit pages (run entries may quote comments)")
    args = parser.parse_args(argv)
    default = {"review": SITE, "local": PROJECT_ROOT / "report" / "site-local",
               "public": PROJECT_ROOT / "report" / "site-public"}[args.mode]
    site = (args.site or default).resolve()
    if args.mode == "local" and not site.is_relative_to(PROJECT_ROOT):
        parser.error("a local build must lie inside the project folder (its data links point into it)")
    if site.is_relative_to(PROJECT_ROOT / "data") or site == PROJECT_ROOT or site in PROJECT_ROOT.parents:
        parser.error(f"refusing to build into {site}: it is the project, a parent of it, or inside data/")
    tree = load_tree(baseline=True)
    from kea.docsite import identity
    given = identity.add_missing(tree)           # a new page gets its permanent id here (Kea 1.41.9), not only from
    if given:                                    # kea check --fix: without it the hub's MCP link had no version for it
        print(f"gave {len(given)} new page(s) a permanent id (uid:; commit them)")
        tree = load_tree(baseline=True)
    from kea.docsite.nodes import DOC, fix_numbers
    numbered = fix_numbers(tree, DOC)            # a number once shown stays (Kea 1.41.5): commit these
    if numbered:
        print(f"numbered {len(numbered)} page(s), written as number: in their front matter (commit them): "
              + ", ".join(numbered[:12]) + (" …" if len(numbered) > 12 else ""))
    summary, problems = build_site(tree, site, args.mode, args.with_changelog, not args.no_pdf)
    for problem in problems:
        print(f"PROBLEM {problem}")
    for note in sorted(set(tree.notes)):
        print(f"note    {note}")
    print(json.dumps({**summary, "mode": args.mode, "out": str(site)}))
    return 1 if args.strict and summary["problems"] else 0


if __name__ == "__main__":
    sys.exit(main())
