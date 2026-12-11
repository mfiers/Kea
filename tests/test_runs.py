"""kea run (docsite/runs.py, Kea 1.40): a step runs only from a clean commit, with its design signed and its outputs
new; the record names the commit, the code (with blob hashes), inputs and outputs (sha256), environment, time,
exit status and log; it is committed with the step's status; the site shows the runs on the step page, a page per
run with the code as it was, and on a result the run that made its file."""
from __future__ import annotations

import subprocess
from pathlib import Path

import yaml

from kea.docsite import artefacts, comments, nodes, runs
from kea.docsite.pages import SiteRenderer

from test_graph import _doc, _page

MAKEFILE = "out:\n\tmkdir -p data/final/s-a/v001\n\tpython3 src/table.py > data/final/s-a/v001/table.tsv\n"
SCRIPT = '"""Writes the table."""\nimport helpers\nprint("donor\\tvalue")\nprint("d1\\t1")\n'


def git(project: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=project, capture_output=True, text=True, check=True).stdout


def project_with_a_step(tmp_path: Path, pace: str = "free", command: str = "make out") -> Path:
    doc = _doc(tmp_path)
    (tmp_path / "kea.yaml").write_text(f"title: T\npace: {pace}\n")
    _page(doc, "p/step/s-a.md", "id: s-a\ntype: step\ntitle: Run\nshort: Runs.\nparent: q-a\nstatus: planned\n"
          f"run:\n  command: {command}\n  outputs: [data/final/s-a/v001/]\n  inputs: [src/table.py]\n"
          "relations:\n  tests: [h-a]\n  relies_on: [p-a]")
    _page(doc, "p/result/r-a.md", "id: r-a\ntype: result\ntitle: Found\nshort: Found it.\nparent: q-a\nstatus: done\n"
          "sources: [data/final/s-a/v001/table.tsv]\nrelations:\n  answers: [q-a]\n  made_by: [s-a]")
    (tmp_path / "Makefile").write_text(MAKEFILE)
    (tmp_path / "src").mkdir()
    (tmp_path / "src/table.py").write_text(SCRIPT)
    (tmp_path / "src/helpers.py").write_text("VALUE = 1\n")          # imported by the script: part of what ran
    (tmp_path / ".env").write_text("SITE_PASSWORD=very-secret-word\n")
    (tmp_path / ".gitignore").write_text(".env\n")
    git(tmp_path, "init", "-q")
    git(tmp_path, "config", "user.email", "test@example.org")
    git(tmp_path, "config", "user.name", "Test")
    excludes = tmp_path.parent / f"{tmp_path.name}-excludes"         # not the developer's global ignore (data/ there
    excludes.write_text("__pycache__/\n")                             # would hide the outputs)
    git(tmp_path, "config", "core.excludesfile", str(excludes))
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-q", "-m", "start")
    return doc


def run(tmp_path: Path, doc: Path, **options) -> tuple[int, str]:
    said: list[str] = []
    tree = nodes.load_tree(doc)
    code = runs.run_step(tree, tree.nodes["p:s-a"], tmp_path, doc, out=said.append, **options)
    return code, "\n".join(said)


def test_a_run_from_a_clean_commit_records_what_ran_and_commits_it(tmp_path):
    doc = project_with_a_step(tmp_path)
    head = git(tmp_path, "rev-parse", "HEAD").strip()
    code, said = run(tmp_path, doc, deviations=["two donors instead of three"], agent_run="2026-11-29-j")
    assert code == 0, said
    [record_path] = list((doc / "_runs/p/s-a").glob("*.yaml"))
    record = yaml.safe_load(record_path.read_text())
    assert record["status"] == "done" and record["exit_code"] == 0 and record["commit"] == head and record["clean"]
    assert record["command"] == "make out" and any("python3 src/table.py" in line for line in record["expanded"])
    assert {item["path"] for item in record["scripts"]} == {"Makefile", "src/table.py", "src/helpers.py"}
    assert record["scripts"][1]["blob"] == git(tmp_path, "rev-parse", f"{head}:src/table.py").strip()
    [output] = record["outputs"]
    assert output["path"] == "data/final/s-a/v001/" and output["files"] == 1
    assert output["listing"][0]["sha256"] == runs.sha256_file(tmp_path / "data/final/s-a/v001/table.tsv")
    assert record["inputs"][0]["path"] == "src/table.py" and record["inputs"][0]["sha256"]
    assert record["seconds"] >= 0 and record["started"].endswith("Z") and record["environment"]["host"]
    assert "python3 src/table.py" in record["log"]["tail"] and record["log"]["sha256"]
    assert record["deviations"] == ["two donors instead of three"] and record["agent_run"] == "2026-11-29-j"
    # one commit: the record, the step's status, the outputs git tracks, and the log folder ignored
    assert git(tmp_path, "status", "--porcelain").strip() == ""
    message = git(tmp_path, "log", "-1", "--format=%B")
    assert message.startswith("Run S1 (s-a): done") and f"Code: {head[:12]}" in message and "Run: 2026-11-29-j" in message
    committed = git(tmp_path, "show", "--name-only", "--format=", "HEAD").split()
    assert str(record_path.relative_to(tmp_path)) in committed and "doc/p/step/s-a.md" in committed
    assert "data/final/s-a/v001/table.tsv" in committed and ".gitignore" in committed
    tree = nodes.load_tree(doc)
    assert tree.nodes["p:s-a"].status == "done" and [item.id for item in tree.runs["p:s-a"]] == [record["id"]]


def test_a_run_is_refused_on_a_dirty_tree_existing_outputs_or_an_unsigned_design(tmp_path):
    doc = project_with_a_step(tmp_path, pace="guided")
    code, said = run(tmp_path, doc)
    assert code == 3 and "its design is not signed" in said and "S1" in said     # nothing signed yet
    (tmp_path / "src/table.py").write_text(SCRIPT + "print('d2\\t2')\n")
    code, said = run(tmp_path, doc, unsigned="Mark said in chat to run it")
    assert code == 3 and "not clean" in said and "src/table.py" in said
    git(tmp_path, "commit", "-qam", "more")
    code, said = run(tmp_path, doc, unsigned="Mark said in chat to run it")
    assert code == 0, said
    record = yaml.safe_load(next((doc / "_runs/p/s-a").glob("*.yaml")).read_text())
    assert record["unsigned_because"] == "Mark said in chat to run it"
    code, said = run(tmp_path, doc, unsigned="again")
    assert code == 3 and "outputs exist already" in said and "data/final/s-a/v001/" in said


def test_a_failed_run_is_recorded_and_secrets_stay_out_of_the_record(tmp_path):
    doc = project_with_a_step(tmp_path, command="'echo SITE_PASSWORD=very-secret-word; echo token: abc123def; exit 4'")
    code, said = run(tmp_path, doc)
    assert code == 4 and "failed (exit 4)" in said
    record_text = next((doc / "_runs/p/s-a").glob("*.yaml")).read_text()
    record = yaml.safe_load(record_text)
    assert record["status"] == "failed" and record["missing_outputs"] == ["data/final/s-a/v001/"]
    assert "very-secret-word" not in record_text and "abc123def" not in record_text and "***" in record["log"]["tail"]
    assert nodes.load_tree(doc).nodes["p:s-a"].status == "planned"            # a failed run leaves the status


def test_the_site_shows_the_runs_the_code_as_it_ran_and_the_run_behind_a_result(tmp_path, monkeypatch):
    doc = project_with_a_step(tmp_path)
    assert run(tmp_path, doc)[0] == 0
    (tmp_path / "src/table.py").write_text(SCRIPT + "# later edit\n")       # the script changes after the run
    for module in (runs, comments):
        monkeypatch.setattr(module, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(artefacts, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(artefacts, "CACHE", tmp_path / "sha_cache.json")
    monkeypatch.setattr(runs, "commit_pages", lambda: {})
    tree = nodes.load_tree(doc)
    renderer = SiteRenderer(tree, tmp_path / "site")
    step, result = tree.nodes["p:s-a"], tree.nodes["p:r-a"]
    line = runs.summary_line(tree, step, "../")
    assert "<code>make out</code>" in line and "Last run:" in line and "✓ finished" in line
    key, label, count, tab = runs.runs_tab(tree, step, "../")
    assert key == "runs" and count == "1" and "kea run S1" in tab and "data/final/s-a/v001/" in tab
    made = runs.made_by_line(tree, result, "../")
    assert "Made by" in made and "S1's run of" in made
    renderer.run_pages()
    [page_path] = list((tmp_path / "site/p/runs/s-a").glob("*.html"))
    html = page_path.read_text()
    assert "Run of S1" in html and "Code that ran (3 files" in html
    assert "differs from the file now" in html and "Writes the table." in html      # the code as it ran
    assert "✓ same now" in html and "python3 src/table.py" in html                  # output checked; make -n
    assert "very-secret-word" not in html
    other = tmp_path / "other"
    other.mkdir()
    assert any("done step(s) without a run record (S1)" in note for note in nodes.load_tree(_doc(other)).notes)


def test_a_step_is_found_by_its_label_id_or_key(tmp_path):
    tree = nodes.load_tree(project_with_a_step(tmp_path))
    for target in ("S1", "s1", "s-a", "p:s-a", "p:S1"):
        assert runs.find_step(tree, target)[0].key == "p:s-a", target
    assert runs.find_step(tree, "Q1")[0] is None and "not a step" in runs.find_step(tree, "q-a")[1]
