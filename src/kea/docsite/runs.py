"""Runs of a step (Kea 1.40): `kea run <step>` executes the step from a clean, committed state and keeps a record of
exactly what ran; the site shows every run on the step's page and a page per run with the code as it was.

1. What a step runs: an unsigned ``run:`` block in the step's front matter (the text says what the step does; this
   says how it is executed)::

       run:
         command: make mixing                       # a Makefile target, or any shell command
         outputs: [data/final/s-mixing/v001/]       # files or folders the run writes (never there before it)
         inputs: [data/raw/cells.h5ad]              # optional: files it reads (checksummed before the run)

2. `kea run <step>` refuses unless every page of the step's design is signed (pace: design or guided; or
   ``--unsigned "why"``, recorded), the git tree is clean (nothing modified or untracked outside data/feedback/ and
   kea.yaml's ``run_ignore:``), and no declared output exists yet (outputs are never overwritten: a rerun writes a
   new version; or ``--overwrite "why"``, recorded). It then runs the command, with its output on screen and in a
   log, and writes a record: ``doc/_runs/<experiment>/<step id>/<UTC time>-<commit>.yaml``. The record holds the
   commit, the command and what Make would run for it (make -n), the scripts it names with their git blob hashes,
   inputs and outputs with sizes and sha256, files the run changed that it did not declare, the environment (python,
   uv, Kea, platform, host, user, cores, lock files' sha256, the project venv's packages), start, end, seconds,
   exit status, the log's sha256 and its last lines (secrets scrubbed), deviations from the signed plan
   (``--deviation``), and the agent run (``--run`` or KEA_AGENT_RUN). A finished run sets the step's ``status:
   done`` (status is unsigned), and the record, that status and the declared outputs git tracks are committed in
   one commit. A failed run is recorded too. Records are never edited: a rerun adds one.

3. The site (pages.py): a Runs tab on the step page and a line atop it (the last run); a page per run with the code
   of every script as it was at that commit (marked when the file differs now), inputs, outputs (checked against
   the files now), environment and log tail (not on a public site); result, figure and artefact pages say which run
   made their files.

Input: the tree, doc/_runs/, git. Output: Tree.runs (key -> runs, newest first) and notes, run records, HTML.
"""
from __future__ import annotations

import argparse
import datetime as dt
import functools
import getpass
import glob
import hashlib
import os
import platform
import re
import shlex
import socket
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from kea.config import PROJECT_ROOT, SETTINGS

FORMAT = 1                                     # the record's layout (kea_run: 1)
IGNORED_ALWAYS = ("data/feedback/", "data/intermediate/docsite/")   # written by Kea itself while work goes on
LOG_DIR = "data/logs"
TAIL_LINES = 100
LISTED_FILES = 200                             # a folder with more files is recorded as one aggregate checksum
CHECKED_BYTES = 50_000_000                     # the build re-checks output files up to this size against the record
LOCK_FILES = ("uv.lock", "pyproject.toml", "requirements.txt", "environment.yml", "conda-lock.yml", "renv.lock",
              "Snakefile", "package-lock.json")
SECRET_WORDS = re.compile(r"(?i)\b([A-Z0-9_]*(?:password|passwd|secret|token|api[_-]?key|key)[A-Z0-9_]*)\s*([=:])\s*(\S+)")


@dataclass
class Run:
    """One record from doc/_runs/."""
    path: Path
    data: dict = field(default_factory=dict)

    @property
    def id(self) -> str:
        return str(self.data.get("id") or self.path.stem)

    @property
    def step(self) -> str:
        return str(self.data.get("step") or "")

    @property
    def ok(self) -> bool:
        return self.data.get("status") == "done"

    def url(self) -> str:
        """The run's page, from the site root."""
        project, _, step_id = self.step.partition(":")
        return f"{project}/runs/{step_id}/{self.id}.html"

    def started(self) -> str:
        return str(self.data.get("started") or "")

    def when(self) -> str:
        """'2026-11-29 14:02 UTC' from the start time."""
        text = self.started()
        return text.replace("T", " ")[:16] + " UTC" if text else "?"     # 2026-11-29T14:02:10.123456Z

    def duration(self) -> str:
        seconds = float(self.data.get("seconds") or 0)
        if seconds < 90:
            return f"{seconds:.0f} s"
        if seconds < 5400:
            return f"{seconds / 60:.0f} min"
        return f"{seconds / 3600:.1f} h"


# ---------------------------------------------------------------------------------------------------- the records

def runs_dir(doc: Path) -> Path:
    return doc / "_runs"


def load(doc: Path) -> tuple[dict[str, list[Run]], list[str]]:
    """Every record under doc/_runs, per step key, newest first; and notes on records that cannot be read."""
    found: dict[str, list[Run]] = {}
    notes: list[str] = []
    for path in sorted(runs_dir(doc).glob("*/*/*.yaml")):
        try:
            data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        except yaml.YAMLError as error:
            notes.append(f"{path.relative_to(doc)}: run record cannot be read ({str(error).splitlines()[0]})")
            continue
        if not isinstance(data, dict) or not data.get("step"):
            notes.append(f"{path.relative_to(doc)}: not a run record (no step:)")
            continue
        found.setdefault(str(data["step"]), []).append(Run(path, data))
    for runs in found.values():
        runs.sort(key=lambda run: run.started(), reverse=True)
    return found, notes


def spec(node) -> dict:
    """The step's run: block, normalised: {command, outputs: [...], inputs: [...]} ({} when it has none)."""
    block = node.header.get("run")
    if not isinstance(block, dict):
        return {}
    as_list = lambda value: [str(item) for item in (value if isinstance(value, list) else [value] if value else [])]  # noqa: E731
    return {"command": str(block.get("command") or "").strip(), "outputs": as_list(block.get("outputs")),
            "inputs": as_list(block.get("inputs"))}


def attach(tree, doc: Path) -> None:
    """Tree.runs from doc/_runs, and notes: records of steps that are not in the tree, run: blocks that are not
    usable, done steps without a record (one note for all of them)."""
    tree.runs, notes = load(doc)
    for key in tree.runs:
        if key not in tree.nodes and key not in getattr(tree, "retired", {}):
            notes.append(f"doc/_runs: records of {key}, which is not a page")
    unrecorded = []
    for node in tree.nodes.values():
        if node.type != "step":
            continue
        block = node.header.get("run")
        if block is not None and not (isinstance(block, dict) and block.get("command")):
            notes.append(f"{node.key}: run: needs at least a command (run: {{command: make x, outputs: [...]}})")
        if node.status == "done" and not tree.runs.get(node.key):
            unrecorded.append(node.label or node.id)
    if unrecorded:
        notes.append(f"{len(unrecorded)} done step(s) without a run record ({', '.join(unrecorded[:8])}"
                     f"{', …' if len(unrecorded) > 8 else ''}): run steps with `kea run <step>` (Kea 1.40), which "
                     "records what ran; steps run before it have no record")
    tree.notes.extend(notes)


def outputs_by_path(tree) -> dict[str, tuple[Run, dict]]:
    """Every file a finished run wrote, newest run first: path -> (run, its entry with size and sha256)."""
    found: dict[str, tuple[Run, dict]] = {}
    runs = sorted((run for runs in getattr(tree, "runs", {}).values() for run in runs if run.ok),
                  key=lambda run: run.started(), reverse=True)
    for run in runs:
        for entry in run.data.get("outputs") or []:
            for item in [entry] + list(entry.get("listing") or []):
                if item.get("path") and item.get("sha256") and "files" not in item:
                    found.setdefault(str(item["path"]), (run, item))
            if entry.get("path"):
                found.setdefault(str(entry["path"]).rstrip("/"), (run, entry))
    return found


def run_of_file(tree, relative: str) -> tuple[Run, dict] | None:
    """The newest finished run that wrote this file (or the folder it is in)."""
    index = outputs_by_path(tree)
    relative = relative.strip().split("#")[0]
    if relative in index:
        return index[relative]
    for path, found in index.items():
        if relative.startswith(path.rstrip("/") + "/"):
            return found
    return None


# ------------------------------------------------------------------------------------------------- checks and facts

def git(project: Path, *args: str, check: bool = False) -> str:
    result = subprocess.run(["git", *args], capture_output=True, text=True, cwd=project)
    if check and result.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)}: {result.stderr.strip()}")
    return result.stdout


def ignored_prefixes() -> tuple[str, ...]:
    extra = SETTINGS.get("run_ignore") or []
    return IGNORED_ALWAYS + tuple(str(item) for item in (extra if isinstance(extra, list) else [extra]))


def dirty_files(project: Path) -> list[str]:
    """Modified, staged or untracked files that would make the run's commit not the code that ran."""
    lines = git(project, "status", "--porcelain=v1", "--untracked-files=all").splitlines()
    paths = [line[3:].split(" -> ")[-1].strip('"') for line in lines if len(line) > 3]
    return [path for path in paths if not path.startswith(ignored_prefixes())]


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def expand(patterns: list[str], project: Path) -> list[str]:
    """Declared paths with globs expanded (a pattern that matches nothing stays, to be reported missing)."""
    paths = []
    for pattern in patterns:
        if any(char in pattern for char in "*?["):
            matched = sorted(str(Path(item).relative_to(project)) for item in glob.glob(str(project / pattern)))
            paths.extend(matched or [pattern])
        else:
            paths.append(pattern)
    return paths


def file_entries(patterns: list[str], project: Path) -> list[dict]:
    """[{path, size, sha256}] per file; a folder: {path, files, size, sha256 over 'path<TAB>sha' lines, listing (up
    to LISTED_FILES files)}; {path, missing: true} for what is not there."""
    entries = []
    for relative in expand(patterns, project):
        path = project / relative
        if path.is_file():
            entries.append({"path": relative, "size": path.stat().st_size, "sha256": sha256_file(path)})
        elif path.is_dir():
            files = sorted(item for item in path.rglob("*") if item.is_file())
            listing = [{"path": str(item.relative_to(project)), "size": item.stat().st_size, "sha256": sha256_file(item)}
                       for item in files]
            combined = hashlib.sha256("".join(f"{item['path']}\t{item['sha256']}\n" for item in listing).encode())
            entry = {"path": relative.rstrip("/") + "/", "files": len(listing), "size": sum(item["size"] for item in listing),
                     "sha256": combined.hexdigest()}
            if len(listing) <= LISTED_FILES:
                entry["listing"] = listing
            entries.append(entry)
        else:
            entries.append({"path": relative, "missing": True})
    return entries


def make_dry_run(command: str, project: Path) -> list[str]:
    """What `make -n` says the command would run (a make command only; [] otherwise or when make -n fails)."""
    words = shlex.split(command)
    if not words or words[0] != "make":
        return []
    result = subprocess.run(["make", "-n", *words[1:]], capture_output=True, text=True, cwd=project, timeout=120)
    return [line for line in result.stdout.splitlines() if line.strip()] if result.returncode == 0 else []


def scripts_named(command: str, expanded: list[str], project: Path, commit: str) -> list[dict]:
    """Tracked files the command or its expansion names (scripts, configs) and the local modules those Python
    scripts import, each with its git blob at the commit; the Makefile whenever make runs."""
    tracked = set(git(project, "ls-files").splitlines())
    named: dict[str, None] = {}
    if command.split()[:1] == ["make"] and "Makefile" in tracked:
        named["Makefile"] = None
    for line in [command] + expanded:
        try:
            words = shlex.split(line, comments=True)
        except ValueError:
            words = line.split()
        for word in words:
            for candidate in (word, word.split("=", 1)[-1]):
                candidate = candidate.strip("'\"").removeprefix("./")
                if candidate in tracked:
                    named[candidate] = None
    search = ["."] + [path for line in [command] + expanded
                      for path in re.findall(r"PYTHONPATH=(\S+)", line) for path in path.strip("'\"").split(":")]
    queue = [path for path in named if path.endswith(".py")]
    while queue:                                     # local modules the Python scripts import, and theirs
        for module in local_imports(project / queue.pop(), project, tracked, search):
            if module not in named:
                named[module] = None
                queue.append(module)
    entries = []
    for path in named:
        blob = git(project, "rev-parse", f"{commit}:{path}").strip()
        entries.append({"path": path, "blob": blob, "size": (project / path).stat().st_size if (project / path).exists() else 0})
    return entries


def local_imports(script: Path, project: Path, tracked: set[str], search: list[str]) -> list[str]:
    """Tracked .py files a Python script imports (from its own folder or a PYTHONPATH folder of the command)."""
    import ast
    try:
        module = ast.parse(script.read_text(encoding="utf-8", errors="replace"))
    except (SyntaxError, OSError):
        return []
    names = set()
    for item in ast.walk(module):
        if isinstance(item, ast.Import):
            names.update(alias.name for alias in item.names)
        elif isinstance(item, ast.ImportFrom) and item.module and not item.level:
            names.add(item.module)
    folders = [str(script.parent.relative_to(project))] + search
    found = []
    for name in sorted(names):
        parts = name.split(".")
        for folder in folders:
            base = Path(folder) / Path(*parts)
            for candidate in (base.with_suffix(".py"), base / "__init__.py"):
                relative = candidate.as_posix().removeprefix("./")
                if relative in tracked:
                    found.append(relative)
                    break
            else:
                continue
            break
    return found


def environment(project: Path) -> dict:
    from kea import __version__

    def output(*command: str) -> str:
        try:
            result = subprocess.run(list(command), capture_output=True, text=True, cwd=project, timeout=60)
        except (OSError, subprocess.TimeoutExpired):
            return ""
        return (result.stdout or result.stderr).strip()
    facts = {"python": output("python3", "--version"), "uv": output("uv", "--version"), "kea": __version__,
             "platform": platform.platform(), "host": socket.gethostname(), "user": getpass.getuser(),
             "cores": os.cpu_count() or 0,
             "locks": {name: sha256_file(project / name) for name in LOCK_FILES if (project / name).is_file()}}
    venv_python = project / ".venv" / "bin" / "python"
    if venv_python.exists():
        packages = output("uv", "pip", "freeze", "--python", str(venv_python)) or output(str(venv_python), "-m", "pip", "freeze")
        facts["packages"] = [line for line in packages.splitlines() if line and not line.startswith("#")][:500]
    return facts


def secret_values(project: Path) -> list[str]:
    """Values never written into a record: those in .env and of environment variables that look secret."""
    values = []
    env_file = project / ".env"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8", errors="replace").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                values.append(line.split("=", 1)[1].strip().strip("'\""))
    values += [value for name, value in os.environ.items()
               if re.search(r"(?i)password|secret|token|key", name) and value]
    return sorted({value for value in values if len(value) >= 6}, key=len, reverse=True)


def scrub(text: str, secrets: list[str]) -> str:
    for value in secrets:
        text = text.replace(value, "***")
    return SECRET_WORDS.sub(lambda match: f"{match.group(1)}{match.group(2)}***", text)


def cycle_number(project: Path) -> int | None:
    try:
        from kea.feedback import cycle
        return int(cycle.state(project / "data" / "feedback" / "cycle.jsonl").cycle)
    except Exception:                                  # no hub log, or another layout: the record goes without
        return None


def set_done(source: Path) -> bool:
    """status: done in the page's front matter (unsigned: no sign-off changes); False when already done."""
    text = source.read_text(encoding="utf-8")
    match = re.match(r"---\n(.*?)\n---\n", text, flags=re.S)
    if not match or re.search(r"^status:\s*done\s*$", match.group(1), flags=re.M):
        return False
    front = re.sub(r"^status:.*$", "status: done", match.group(1), count=1, flags=re.M)
    if front == match.group(1):
        front += "\nstatus: done"
    source.write_text(text[:match.start(1)] + front + text[match.end(1):], encoding="utf-8")
    return True


# --------------------------------------------------------------------------------------------------------- kea run

def refusals(tree, node, project: Path, unsigned: str, overwrite: str) -> list[str]:
    """Why the step may not run now ([] when it may)."""
    from kea.docsite import graph
    reasons = []
    run = spec(node)
    if not run.get("command"):
        reasons.append(f"{node.label or node.id} has no run: block. Add to its front matter, e.g.\n"
                       "  run:\n    command: make <target>\n    outputs: [data/final/<step>/v001/]")
    if node.status == "dropped":
        reasons.append(f"{node.label} is dropped")
    if graph.signs(tree) and not unsigned:
        unsigned_pages = [item for item in graph.design_of(tree, node) if not graph.approved(item)]
        if unsigned_pages:
            reasons.append("its design is not signed: " + ", ".join(item.label or item.id for item in unsigned_pages)
                           + " (sign-offs first; or --unsigned \"why\" when the owner said so in chat)")
        from kea.docsite import review
        if tree.doc_root is not None:
            waiting = review.unreviewed(tree, tree.doc_root, graph.design_of(tree, node))
            if waiting:
                owner = graph.owner_question(tree, node)
                which = owner.number or owner.label if owner is not None else "<question>"
                reasons.append("its design changed as the owner asked, and no independent review has read it yet: "
                               + ", ".join(item.label or item.id for item in waiting)
                               + f" (Trust mode: kea review {which}, give the brief to a fresh session, then kea review "
                               f"{which} --record <file>)")
    dirty = dirty_files(project)
    if dirty:
        reasons.append("the git tree is not clean (commit the code first: the record names the commit that ran):\n  "
                       + "\n  ".join(dirty[:20]) + ("\n  …" if len(dirty) > 20 else ""))
    present = [path for path in expand(run.get("outputs") or [], project) if (project / path).exists()]
    if present and not overwrite:
        reasons.append("its outputs exist already (never overwritten: give this run a new version, e.g. v002, in "
                       "run.outputs and the Makefile; or --overwrite \"why\"):\n  " + "\n  ".join(present))
    return reasons


def execute(command: str, project: Path, log_path: Path, environment_extra: dict) -> tuple[int, str]:
    """Run the command in the project with its output on screen and in the log; (exit code, status)."""
    log_path.parent.mkdir(parents=True, exist_ok=True)
    status = "done"
    with log_path.open("w", encoding="utf-8") as log:
        process = subprocess.Popen(["bash", "-o", "pipefail", "-c", command], cwd=project, stdout=subprocess.PIPE,
                                   stderr=subprocess.STDOUT, text=True, bufsize=1, env={**os.environ, **environment_extra})
        try:
            for line in process.stdout:
                sys.stdout.write(line)
                log.write(line)
            code = process.wait()
        except KeyboardInterrupt:
            process.terminate()
            code = process.wait()
            status = "interrupted"
    if status == "done" and code != 0:
        status = "failed"
    return code, status


def ensure_logs_ignored(project: Path) -> bool:
    """data/logs/ in .gitignore (a log left behind would make the next run's tree dirty); True when added."""
    probe = f"{LOG_DIR}/probe.log"
    if subprocess.run(["git", "check-ignore", "-q", probe], cwd=project).returncode == 0:
        return False
    ignore = project / ".gitignore"
    text = ignore.read_text(encoding="utf-8") if ignore.exists() else ""
    ignore.write_text(text + ("" if not text or text.endswith("\n") else "\n")
                      + f"# logs of kea run (each run's record keeps the log's sha256 and last lines)\n{LOG_DIR}/\n",
                      encoding="utf-8")
    return True


def run_step(tree, node, project: Path, doc: Path, *, unsigned: str = "", overwrite: str = "",
             deviations: list[str] | None = None, agent_run: str = "", commit_it: bool = True,
             dry_run: bool = False, out=print) -> int:
    """kea run: the checks, the run, the record, the commit. The exit code is the command's (3: refused)."""
    reasons = refusals(tree, node, project, unsigned, overwrite)
    if reasons:
        out(f"kea run {node.label or node.id}: refused\n- " + "\n- ".join(reasons))
        return 3
    run = spec(node)
    commit = git(project, "rev-parse", "HEAD", check=True).strip()
    expanded = make_dry_run(run["command"], project)
    scripts = scripts_named(run["command"], expanded, project, commit)
    if dry_run:
        out(f"kea run {node.label}: would run `{run['command']}` at {commit[:8]}"
            + ("".join(f"\n  {line}" for line in expanded) if expanded else "")
            + "\nscripts: " + (", ".join(item["path"] for item in scripts) or "none named")
            + "\noutputs: " + (", ".join(run["outputs"]) or "none declared"))
        return 0
    started = dt.datetime.now(dt.timezone.utc)                  # full precision: runs in one second still sort
    run_id = f"{started.strftime('%Y%m%dT%H%M%SZ')}-{commit[:7]}"
    record_path = runs_dir(doc) / node.project / node.id / f"{run_id}.yaml"
    log_path = project / LOG_DIR / f"{node.project}-{node.id}-{run_id}.log"
    added_ignore = ensure_logs_ignored(project)
    inputs = file_entries(run["inputs"], project)
    out(f"kea run {node.label} ({node.key}) at {commit[:8]}: {run['command']}")
    code, status = execute(run["command"], project, log_path,
                           {"KEA_RUN_ID": run_id, "KEA_STEP": node.key, "KEA_RUN_RECORD": str(record_path)})
    finished = dt.datetime.now(dt.timezone.utc)
    outputs = file_entries(run["outputs"], project)
    missing = [entry["path"] for entry in outputs if entry.get("missing")]
    if status == "done" and missing:
        status = "failed"
    declared = tuple(entry["path"].rstrip("/") for entry in outputs)
    changed = [path for path in dirty_files(project) if path != ".gitignore" and not path.startswith(LOG_DIR + "/")
               and not any(path == item or path.startswith(item + "/") for item in declared)]
    secrets = secret_values(project)
    log_text = log_path.read_text(encoding="utf-8", errors="replace") if log_path.exists() else ""
    lines = log_text.splitlines()
    record = {
        "kea_run": FORMAT, "id": run_id, "step": node.key, "step_label": node.label or "", "step_title": node.title,
        "status": status, "exit_code": code, "commit": commit, "branch": git(project, "rev-parse", "--abbrev-ref", "HEAD").strip(),
        "clean": True, "command": scrub(run["command"], secrets), "expanded": [scrub(line, secrets) for line in expanded],
        "scripts": scripts,
        "inputs": inputs, "outputs": outputs, "missing_outputs": missing, "undeclared_changes": changed,
        "environment": environment(project),
        "started": started.isoformat().replace("+00:00", "Z"), "finished": finished.isoformat().replace("+00:00", "Z"),
        "seconds": round((finished - started).total_seconds(), 1),
        "log": {"path": str(log_path.relative_to(project)), "sha256": sha256_file(log_path) if log_path.exists() else "",
                "lines": len(lines), "tail": scrub("\n".join(lines[-TAIL_LINES:]), secrets)},
        "deviations": list(deviations or []),
        "agent_run": agent_run or os.environ.get("KEA_AGENT_RUN", ""), "cycle": cycle_number(project),
    }
    if unsigned:
        record["unsigned_because"] = unsigned
    if overwrite:
        record["overwrite_because"] = overwrite
    record_path.parent.mkdir(parents=True, exist_ok=True)
    record_path.write_text(yaml.safe_dump(record, sort_keys=False, allow_unicode=True, width=120), encoding="utf-8")
    to_commit = [str(record_path.relative_to(project))] + ([".gitignore"] if added_ignore else [])
    if status == "done" and set_done(node.source):
        to_commit.append(str(node.source.relative_to(project)))
    tracked_outputs = [entry["path"] for entry in outputs if not entry.get("missing")
                       and subprocess.run(["git", "check-ignore", "-q", entry["path"].rstrip("/")], cwd=project).returncode != 0]
    to_commit += tracked_outputs
    word = {"done": "done", "failed": f"failed (exit {code})", "interrupted": "interrupted"}[status]
    out(f"\nkea run {node.label}: {word} in {Run(record_path, record).duration()}; record {record_path.relative_to(project)}"
        + (f"\n  missing outputs: {', '.join(missing)}" if missing else "")
        + (f"\n  changed files it does not declare (not committed): {', '.join(changed)}" if changed else ""))
    if commit_it:
        git(project, "add", "--", *to_commit, check=True)
        message = (f"Run {node.label or node.id} ({node.id}): {word} in {Run(record_path, record).duration()}\n\n"
                   f"Command: {record['command']}\nCode: {commit[:12]}\nRecord: {record_path.relative_to(project)}\n"
                   + (f"\nRun: {record['agent_run']}\n" if record["agent_run"] else ""))
        git(project, "commit", "-q", "-m", message, "--", *to_commit, check=True)
        out(f"  committed: {', '.join(to_commit)}")
    return code if status != "done" else 0


def verify(tree, project: Path, out=print) -> int:
    """kea run --verify: every finished run's outputs against the files now (1: a file changed or is gone)."""
    bad = 0
    for key, runs in sorted(tree.runs.items()):
        latest = next((run for run in runs if run.ok), None)
        if latest is None:
            continue
        for entry in latest.data.get("outputs") or []:
            items = entry.get("listing") or [entry]
            for item in items:
                path = project / str(item.get("path", ""))
                if "files" in item or not item.get("sha256"):
                    continue
                state = "missing" if not path.exists() else "same" if sha256_file(path) == item["sha256"] else "changed"
                if state != "same":
                    bad += 1
                    out(f"{key} run {latest.id}: {item['path']} {state}")
    out(f"{bad} output file(s) differ from their run" if bad else "every output file matches its run")
    return 1 if bad else 0


def find_step(tree, target: str):
    """(step, '') from an id (s-mixing), a key (pit:s-mixing) or a label (S3, pit:S3); (None, why) otherwise."""
    project, _, name = target.rpartition(":")
    found = tree.resolve(target, next(iter(tree.projects), ""))
    if found is None:
        found = [node for node in tree.nodes.values() if node.type == "step" and (node.label or "").lower() == name.lower()
                 and (not project or node.project == project)]
        if len(found) > 1:
            return None, f"{target!r} is a step in more than one experiment: " + ", ".join(
                f"{node.project}:{node.label}" for node in found)
        found = found[0] if found else None
    if found is None or found.type != "step":
        return None, f"{target!r} is not a step"
    return found, ""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="kea run", description=__doc__.split("\n")[0])
    parser.add_argument("step", nargs="?", help="the step (S3, s-mixing or experiment:s-mixing)")
    parser.add_argument("--dry-run", action="store_true", help="check and show what would run; run nothing")
    parser.add_argument("--unsigned", default="", metavar="WHY", help="run although its design is not signed (recorded)")
    parser.add_argument("--overwrite", default="", metavar="WHY", help="run although its outputs exist (recorded)")
    parser.add_argument("--deviation", action="append", default=[], help="a deviation from the signed plan (repeatable)")
    parser.add_argument("--run", default="", help="the agent run id (doc/_changes/<run>.md); default $KEA_AGENT_RUN")
    parser.add_argument("--no-commit", action="store_true", help="write the record but do not commit")
    parser.add_argument("--list", action="store_true", help="list the runs (of one step, or all)")
    parser.add_argument("--verify", action="store_true", help="check every finished run's outputs against the files")
    args = parser.parse_args(argv)
    from kea.docsite.nodes import DOC, load_tree
    tree = load_tree()
    if args.verify:
        return verify(tree, PROJECT_ROOT)
    node = None
    if args.step:
        node, error = find_step(tree, args.step)
        if node is None:
            print(f"kea run: {error}", file=sys.stderr)
            return 2
    if args.list:
        keys = [node.key] if node else sorted(tree.runs)
        for key in keys:
            for run in tree.runs.get(key, []):
                print(f"{key}  {run.id}  {run.data.get('status')}  {run.duration()}  {run.data.get('command')}")
        return 0
    if node is None:
        parser.print_help()
        return 2
    return run_step(tree, node, PROJECT_ROOT, DOC, unsigned=args.unsigned, overwrite=args.overwrite,
                    deviations=args.deviation, agent_run=args.run, commit_it=not args.no_commit, dry_run=args.dry_run)


# ------------------------------------------------------------------------------------------------------- the site

@functools.lru_cache(maxsize=1)
def commit_pages() -> dict[str, str]:
    """full sha -> short sha of the commits that have a page under commits/."""
    from kea.docsite import changes
    return {commit.full: commit.short for commit in changes.all_commits()}


def commit_html(full: str, prefix: str) -> str:
    from kea.docsite import mode
    from kea.docsite.render import esc
    short = commit_pages().get(full) if mode.WITH_CHANGELOG else None
    return (f"<a href='{prefix}commits/{esc(short)}.html'><code>{esc(full[:8])}</code></a>" if short
            else f"<code>{esc(full[:8])}</code>")


STATUS_MARK = {"done": ("✓", "run-ok", "finished"), "failed": ("✗", "run-failed", "failed"),
               "interrupted": ("■", "run-failed", "interrupted")}


def status_html(run: Run) -> str:
    from kea.docsite.render import esc
    mark, cls, word = STATUS_MARK.get(str(run.data.get("status")), ("?", "run-failed", str(run.data.get("status"))))
    code = run.data.get("exit_code")
    return f"<span class='run-status {cls}'>{mark} {esc(word)}{'' if code in (0, None) else f' (exit {esc(str(code))})'}</span>"


def summary_line(tree, node, prefix: str) -> str:
    """Atop a step page: how it runs and its last run (visible without opening a tab); '' for a step without
    either."""
    from kea.docsite.render import esc
    run_spec, runs = spec(node), getattr(tree, "runs", {}).get(node.key, [])
    if not run_spec and not runs:
        return ""
    parts = []
    if run_spec.get("command"):
        parts.append(f"<b>Runs:</b> <code>{esc(run_spec['command'])}</code>")
    if runs:
        last = runs[0]
        parts.append(f"<b>Last run:</b> <a href='{esc(prefix + last.url())}'>{esc(last.when())}</a> {status_html(last)} · "
                     f"{esc(last.duration())} · code at {commit_html(str(last.data.get('commit', '')), prefix)}"
                     + (f" · <a href='#tab=runs'>all {len(runs)} runs</a>" if len(runs) > 1 else ""))
    elif node.status == "done":
        parts.append("<span class='help'>ran before Kea 1.40: no run record</span>")
    else:
        parts.append("<span class='help'>not run yet</span>")
    return f"<div class='run-line not-annotatable'>{' · '.join(parts)}</div>"


def made_by_line(tree, node, prefix: str) -> str:
    """Atop a result, figure or artefact page: the run that wrote its files (sources:, figure file, artefact path)."""
    from kea.docsite.render import esc
    files = []
    for entry in node.header.get("sources") or []:
        for kind, value in (entry.items() if isinstance(entry, dict) else [("data", entry)]):
            if kind == "data":
                files.append(str(value).split("#")[0].strip())
    for name in ("file", "path"):
        if isinstance(node.header.get(name), str):
            files.append(node.header[name].strip())
    found: dict[str, Run] = {}
    for relative in files:
        hit = run_of_file(tree, relative)
        if hit:
            found.setdefault(hit[0].id, hit[0])
    if not found:
        return ""
    links = []
    for run in found.values():
        step = tree.nodes.get(run.step)
        label = (step.label or step.id) if step else run.data.get("step_label") or run.step
        links.append(f"{esc(label)}'s run of <a href='{esc(prefix + run.url())}'>{esc(run.when())}</a> at "
                     f"{commit_html(str(run.data.get('commit', '')), prefix)}")
    return f"<div class='run-line not-annotatable'><b>Made by</b> {'; '.join(links)}</div>"


def now_state(item: dict) -> str:
    """'same', 'changed', 'missing' or 'unchecked' for a recorded file against the file now (cached checksums)."""
    from kea.docsite import artefacts
    path = PROJECT_ROOT / str(item.get("path", ""))
    if item.get("missing"):
        return "missing"
    if not path.exists():
        return "missing"
    if "files" in item or not item.get("sha256") or not path.is_file() or path.stat().st_size > CHECKED_BYTES:
        return "unchecked"
    return "same" if artefacts.sha256_of(path) == item["sha256"] else "changed"


NOW_WORDS = {"same": ("run-ok", "✓ same now"), "changed": ("run-failed", "✗ changed since the run"),
             "missing": ("run-failed", "missing now"), "unchecked": ("help", "not checked")}


def files_table(entries: list[dict], check_now: bool) -> str:
    from kea.docsite.artefacts import human_size
    from kea.docsite.render import esc
    if not entries:
        return "<p class='help'>None declared.</p>"
    rows = []
    for entry in entries:
        items = [entry] + [dict(item, sub=True) for item in entry.get("listing") or []]
        for item in items:
            if entry.get("listing") and item is entry:
                state_cell = f"<td class='help'>{entry.get('files')} files</td>" if check_now else ""
            elif check_now:
                cls, word = NOW_WORDS[now_state(item)]
                state_cell = f"<td class='{cls}'>{word}</td>"
            else:
                state_cell = ""
            size = "—" if item.get("missing") else human_size(int(item.get("size") or 0))
            checksum = "missing" if item.get("missing") else f"<code title='{esc(str(item.get('sha256')))}'>{esc(str(item.get('sha256', ''))[:12])}…</code>"
            indent = " style='padding-left:22px'" if item.get("sub") else ""
            rows.append(f"<tr><td{indent}><code>{esc(str(item.get('path')))}</code></td><td>{size}</td><td>{checksum}</td>{state_cell}</tr>")
    head = "<tr><th>file</th><th>size</th><th>sha256</th>" + ("<th>now</th>" if check_now else "") + "</tr>"
    return f"<div class='scroll'><table class='run-files'>{head}{''.join(rows)}</table></div>"


def runs_tab(tree, node, prefix: str) -> tuple[str, str, str, str] | None:
    """The step page's Runs tab: how it runs, then every run, newest first."""
    from kea.docsite.render import esc
    run_spec, runs = spec(node), getattr(tree, "runs", {}).get(node.key, [])
    if not run_spec and not runs:
        return None
    parts = []
    if run_spec:
        parts.append(f"<p><b>How it runs:</b> <code>kea run {esc(node.label or node.id)}</code> runs "
                     f"<code>{esc(run_spec.get('command', ''))}</code> from a clean commit"
                     + (f"; it writes {', '.join(f'<code>{esc(path)}</code>' for path in run_spec['outputs'])}"
                        if run_spec.get("outputs") else "")
                     + (f"; it reads {', '.join(f'<code>{esc(path)}</code>' for path in run_spec['inputs'])}"
                        if run_spec.get("inputs") else "") + ".</p>")
    if runs:
        rows = "".join(
            f"<tr><td><a href='{esc(prefix + run.url())}'>{esc(run.when())}</a></td><td>{status_html(run)}</td>"
            f"<td>{esc(run.duration())}</td><td>{commit_html(str(run.data.get('commit', '')), prefix)}</td>"
            f"<td><code>{esc(str(run.data.get('command', '')))}</code></td>"
            f"<td>{sum(1 for entry in run.data.get('outputs') or [] if not entry.get('missing'))}</td>"
            f"<td>{esc(str((run.data.get('environment') or {}).get('host', '')))}</td></tr>" for run in runs)
        parts.append("<div class='scroll'><table class='run-list'><tr><th>started</th><th>status</th><th>took</th>"
                     "<th>code at</th><th>command</th><th>outputs</th><th>host</th></tr>" + rows + "</table></div>")
    else:
        parts.append("<p class='help'>" + ("Ran before Kea 1.40: no run record. The next run with "
                                           "<code>kea run</code> records exactly what ran." if node.status == "done"
                                           else "Not run yet.") + "</p>")
    return ("runs", "Runs", str(len(runs)) if runs else "", "<div class='not-annotatable'>" + "".join(parts) + "</div>")


def code_at(commit: str, path: str) -> str | None:
    from kea.docsite import comments
    return comments.blob(commit, path)


def run_page_body(tree, run: Run, prefix: str, code_href) -> str:
    """A run's page: what ran, from which commit, on what, with what result."""
    from kea.docsite import codepages, mode
    from kea.docsite.render import crumbs, esc, node_link
    data = run.data
    step = tree.nodes.get(run.step)
    label = (step.label if step else data.get("step_label")) or run.step
    project = run.step.partition(":")[0]
    trail = [(project, f"{prefix}{project}/home.html")]
    if step is not None:
        trail.append((f"{label} {step.title}", f"{prefix}{step.url}"))
    trail.append((f"run {run.when()}", None))
    commit = str(data.get("commit", ""))
    env = data.get("environment") or {}
    facts = [("Step", node_link(step, prefix) if step is not None else esc(run.step)),
             ("Status", status_html(run)),
             ("When", f"{esc(run.when())} → {esc(str(data.get('finished', '')).replace('T', ' ')[:16])} UTC · took {esc(run.duration())}"),
             ("Code at", commit_html(commit, prefix) + f" <span class='help'>({esc(str(data.get('branch', '')))}, clean tree)</span>"),
             ("Command", f"<code>{esc(str(data.get('command', '')))}</code>"),
             ("Where", esc(f"{env.get('user', '?')}@{env.get('host', '?')} · {env.get('cores', '?')} cores · {env.get('platform', '')}"))]
    if data.get("agent_run"):
        from kea.docsite import changes
        facts.append(("Agent run", changes.run_link(str(data["agent_run"]), prefix)
                      + (f" · cycle {esc(str(data['cycle']))}" if data.get("cycle") else "")))
    if data.get("unsigned_because"):
        facts.append(("Ran unsigned", f"<b class='run-failed'>its design was not signed</b>: {esc(str(data['unsigned_because']))}"))
    if data.get("overwrite_because"):
        facts.append(("Overwrote outputs", esc(str(data["overwrite_because"]))))
    parts = [crumbs(trail, prefix),
             f"<h1>Run of {esc(label)} <span class='help'>{esc(run.when())}</span></h1>",
             f"<div class='short'>{esc(str(data.get('step_title', '')))}</div>",
             "<table class='run-facts not-annotatable'>"
             + "".join(f"<tr><th>{name}</th><td>{value}</td></tr>" for name, value in facts) + "</table>"]
    if data.get("deviations"):
        parts.append("<h2>Deviations from the signed plan</h2><ul class='not-annotatable'>"
                     + "".join(f"<li>{esc(str(item))}</li>" for item in data["deviations"]) + "</ul>")
    if data.get("expanded"):
        parts.append("<h2>What make ran</h2><pre class='run-pre not-annotatable'>"
                     + esc("\n".join(str(line) for line in data["expanded"])) + "</pre>")
    scripts = data.get("scripts") or []
    parts.append(f"<h2>Code that ran ({len(scripts)} file{'s' if len(scripts) != 1 else ''}, as at "
                 f"{esc(commit[:8])})</h2>")
    if not scripts:
        parts.append("<p class='help not-annotatable'>The command names no tracked file; the code is the commit above.</p>")
    for item in scripts:
        path = str(item.get("path", ""))
        text = code_at(commit, path)
        current = PROJECT_ROOT / path
        now = current.read_text(encoding="utf-8", errors="replace") if current.is_file() else None
        state = ("<span class='run-ok'>same as the file now</span>" if text is not None and text == now
                 else "<span class='run-failed'>differs from the file now</span>" if now is not None
                 else "<span class='run-failed'>no longer in the project</span>")
        href = code_href(path, prefix)
        current_link = f" · <a href='{esc(href)}'>the file now</a>" if href and now is not None and text != now else ""
        body = (f"<div class='code-wrap'>{codepages.highlighted(codepages.CodeFile(path=path, text=text))}</div>"
                if text is not None else "<p class='help'>Not in the repository at this commit any more.</p>")
        shown_open = path != "Makefile" and len(scripts) <= 6        # the code is the point of the page: open
        parts.append(f"<details class='run-code not-annotatable'{' open' if shown_open else ''}><summary><code>{esc(path)}</code> "
                     f"<span class='help'>blob {esc(str(item.get('blob', ''))[:10])}</span> · {state}{current_link}</summary>{body}</details>")
    parts.append("<h2>Inputs</h2>" + files_table(data.get("inputs") or [], check_now=False))
    parts.append("<h2>Outputs</h2>" + files_table(data.get("outputs") or [], check_now=True))
    if data.get("undeclared_changes"):
        parts.append("<p class='not-annotatable'><b>Files the run changed that it does not declare:</b> "
                     + ", ".join(f"<code>{esc(str(path))}</code>" for path in data["undeclared_changes"]) + "</p>")
    locks = env.get("locks") or {}
    env_rows = [("Python", env.get("python", "")), ("uv", env.get("uv", "")), ("Kea", env.get("kea", ""))]
    env_rows += [(name, f"sha256 {str(value)[:12]}…") for name, value in locks.items()]
    parts.append("<h2>Environment</h2><table class='run-facts not-annotatable'>"
                 + "".join(f"<tr><th>{esc(str(name))}</th><td><code>{esc(str(value))}</code></td></tr>" for name, value in env_rows if value)
                 + "</table>")
    if env.get("packages"):
        parts.append(f"<details class='not-annotatable'><summary>Packages in the project's .venv ({len(env['packages'])})"
                     f"</summary><pre class='run-pre'>{esc(chr(10).join(env['packages']))}</pre></details>")
    log = data.get("log") or {}
    if mode.MODE != "public" and log.get("tail"):
        parts.append(f"<h2>Log <span class='help'>last {min(TAIL_LINES, int(log.get('lines') or 0))} of "
                     f"{esc(str(log.get('lines')))} lines · full log <code>{esc(str(log.get('path', '')))}</code> on the "
                     f"machine that ran it · sha256 {esc(str(log.get('sha256', ''))[:12])}…</span></h2>"
                     f"<pre class='run-pre run-log not-annotatable'>{esc(str(log['tail']))}</pre>")
    record_relative = run.path.relative_to(run.path.parents[3]).as_posix() if len(run.path.parents) > 3 else run.path.name
    parts.append(f"<details class='not-annotatable'><summary>The record (<code>doc/{esc(record_relative)}</code>)</summary>"
                 f"<pre class='run-pre'>{esc(run.path.read_text(encoding='utf-8', errors='replace') if mode.MODE != 'public' else _public_record(run))}</pre></details>")
    return "".join(parts)


def _public_record(run: Run) -> str:
    """The record without the log tail (a public site shows no log)."""
    data = dict(run.data)
    data["log"] = {key: value for key, value in (data.get("log") or {}).items() if key != "tail"}
    return yaml.safe_dump(data, sort_keys=False, allow_unicode=True, width=120)
