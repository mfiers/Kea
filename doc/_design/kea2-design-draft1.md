# Kea2 design

Mark Fiers, with Claude. Draft of 2 December 2026, for review.

Sources: the report "Kea2: splitting Kea into three tools" (1 December), the voice notes "Kea2: staying on the science" (1 December), and the discussion of 1–2 December that settled the points below. This file sits in `doc/_design/` because folders starting with `_` are not read as Kea pages.

## 1. Why

Kea 1.x is opaque and cumbersome. It is hard to see what is happening, runs take hours or days, and the execution machinery keeps pulling the conversation away from the reasoning. Six signature states, process words (harvest, implement, recheck), hidden mechanics (exit codes, cycle events, builds) and rules written as prose for Claude produced "signing hell": on trajectories a holding rule kept a signed step from running (Q8 and S7, fixed in 1.42.1), and a run was killed for lack of memory while Claude waited on it (S21).

Kea2 keeps the science in the centre. Mark and Claude reason over a graph of questions, hypotheses and evidence; execution hooks into it, runs in the background, and comes back as results. Scripts, inputs and outputs are a detour taken only when chosen.

## 2. Principles

1. The reasoning is the centre; execution distracts as little as possible.
2. Two graphs that meet at two points: a plan goes down, a result comes up.
3. A signature means "someone with sign rights looked at this wording". It gates only the executor, never the reasoning.
4. Rules live in tools, not in prose: what Claude must not do, its tools do not offer.
5. Only bytes are ever deleted. Nodes and records are archived, never removed.
6. Prefer existing software (Snakemake, uv, iRODS) over own code; add a tool only when its benefit clearly outweighs its complexity.
7. Everything Claude does on its own is visible, attributed and undoable.
8. Few concepts, in a biologist's words.

## 3. The parts

- **Reasoning graph (a).** Questions, premises, hypotheses, plans, caveats, results, conclusions, decisions; terms and resources as support. Lives in a database on the hub. Mark, other people with sign rights and Claude build and discuss it.
- **Executor (b).** Jobs, runs and artefacts (files, tables, figures), with scripts, configs, environments and inputs. Runs on the analysis machine. Knows nothing about hypotheses.
- **Hub web interface (c).** The live view of both graphs, comments, the inbox, settings, the voice and app link (MCP), and static exports.
- **Between them:** an append-only event log (plan signed, job requested, run finished, result registered, comment added, setting changed), with a versioned format so each part can be upgraded on its own.

Shared jobs that belong to no single part: the agent loop (inbox and background Claude, section 5.6), people and permissions (section 9), and identity (every node has one stable id and number across all parts and exports).

## 4. Reasoning graph

### 4.1 Storage

The hub's database is the truth. Claude reads and writes through the hub's tools (MCP or API), never by editing files. Every node keeps its own version history. Every night the whole graph is exported to Markdown files with front matter, one per node, and committed to git: a readable, diffable record that survives without Kea. The export goes one way; edits in the files are not read back.

Consequence: when the hub is down, reasoning stops; the executor keeps running and its records wait (section 5.2).

### 4.2 Node types

Question, premise, hypothesis, plan, caveat, result, conclusion, decision; term and resource as support. Step, figure and artefact move to the executor. The plan replaces the old step on the reasoning side.

- A question is the entry point. Claude proposes several competing hypotheses under it, including a null hypothesis, each with its prediction and yardstick. Mark picks, edits or adds; only accepted hypotheses get plans. Accepting is a status (proposed, accepted, rejected), not a signature.
- A plan hangs off a hypothesis. It states what will be done, the yardstick, what counts as support, the scientific parameters with their allowed ranges and how each is chosen (5.4), the statistical test and the correction for its family (4.7). It copies the hypothesis's prediction and yardstick into itself, so its signature covers the exact wording that will be judged.
- A result lands on a plan and its hypothesis, supporting or opposing it. A conclusion rolls up to the question.
- Exploratory work without a hypothesis hangs off the question, has a plan like any other, and is labelled exploratory everywhere.

### 4.3 Signatures

- Any node can be signed. The meaning depends on the type: premise, accepted as an assumption; hypothesis, worth testing; plan, run it as written; result, the numbers are right; conclusion, the interpretation stands.
- A signature records who, when, and the exact version of the node. All people with sign rights in a project are equal: one signature is enough, and every signature is kept.
- A changed signed node shows "changed since <name> signed it". Nothing downstream is held; the neighbours get flags (4.5).
- The executor runs only a plan whose current version is signed. Signed is signed: a person's signature and Claude's automatic signature are equal for the executor.
- A signature dated before the run is also the proof that hypothesis and yardstick were fixed before the results existed.

### 4.4 Trust mode and automatic signatures

- A person switches trust mode on for a project or a question (on the hub's settings page or by voice). Claude can read the setting but never change it.
- In trust mode Claude builds the graph as far as it judges reasonable (hypotheses, caveats, plans), clears flags, and signs any node, results and conclusions included.
- Every automatic signature needs a contrarian review first: a fresh Claude session that sees only the node and its neighbourhood and lists the biggest problems. The signature links to that review.
- When significant questions remain unresolved, Claude does not sign. It adds a clear note naming them, and the node waits for a person.
- Automatic and human signatures always look different: on screen, in exports, by voice. A reader must never mistake one for the other.
- Consequence to keep in mind: an automatically signed result marks its files current, so the purge (6.5) can remove older versions on Claude's word. The grace period and the dry run are the safety net.

### 4.5 Local harvest and flags

- A change triggers a local harvest at once: Claude follows the typed relations out from the changed node (answers, tests, supports, opposes, relies on) and loads only that neighbourhood.
- Neighbours that may be affected get a flag: what changed, why this node may be affected, when.
- A flag is cleared by reading the node against the change: "not affected, because …", or an edit. In trust mode Claude may clear flags itself, recorded as Claude's call.
- A node with an open flag cannot be signed, by a person or by Claude. Only its own flag blocks it; flags further away do not.
- Open flags are listed in the inbox next to returned results.
- Reviews can be asked for at any time: of one node, a neighbourhood or the whole graph. A full-graph consistency check runs occasionally; it is never a gate.

### 4.6 Several writers and conflicts

No project lease. Several sessions (Mark, background Claudes, other people) write to one graph at once.

- Every write states the version it read. A write against an older version is refused and gets the current version and the difference back.
- Different parts changed (text versus a link, two different paragraphs): the writer reapplies its change on the current version.
- The same text changed:
  - a person changed it first: the person's text stays, Claude's change becomes a suggestion on the node;
  - another Claude changed it first: the second Claude reads the new text and thinks again; if it still disagrees, it leaves a suggestion with a note; after two refused attempts it stops and leaves a note;
  - two people: the second sees both versions side by side and merges by hand.
- A signature names the exact version; a signature on a version that is no longer current is refused. A person sees the difference and signs again or not; Claude reruns the contrarian review.
- Inbox items are claimed: the store grants the first claim, others skip the item, and a claim not renewed within 30 minutes lapses.
- An edit of an archived node is refused; if the content still matters, Claude moves it into a note on the parent.
- A plan that changes while its job runs: the run continues, its result arrives on the old plan version, marked "plan changed since", and is flagged (4.5).
- At most one background Claude per question at a time.
- Every conflict and how it was resolved is written to the event log.

### 4.7 Several hypotheses on the same data

- All confirmatory tests under one question on the same data form one family. The question shows the size of the family and its correction.
- Each plan states its test, threshold and the family's correction before results exist. Default: Holm. Benjamini–Hochberg for many screening tests, such as gene lists.
- A plan added to a family later raises the count; signed results in the family are flagged and checked against the new threshold.
- Exploratory results, tuning outside the plan, and parameters chosen after seeing results carry no confirmatory p-value claim; they show effect sizes and are labelled.
- Effect sizes with intervals and the n of the replicate unit come first; a p-value never stands alone.
- The contrarian review checks before a result is signed: is the family complete, was the correction fixed beforehand, is anything exploratory presented as confirmatory?

## 5. Executor

### 5.1 The contract

The executor and the reasoning graph exchange two messages and nothing else.

- **Job request (down):** plan id and version, the signed wording or its hash, the workflow, the config.
- **Run record (up):** run id, plan id and version, status (finished, failed), artefacts (SHA-256, size, locations, tier, sensitivity), deviations, log, timings, host.

The executor knows nothing of hypotheses, node types or trust mode. It has its own store of jobs, runs and artefacts and its own command line, and can be stopped, restarted and queried ("what is running, what failed") without the reasoning graph.

### 5.2 Ingest

- A small deterministic step on the reasoning side, with no language model, turns each run record into a result node: "returned, not yet interpreted", attached to its plan and hypothesis, with small figures and tables inline. A failed run marks the plan's run status as failed with its log.
- Ingest is idempotent by run id.
- The executor pushes records to the hub; the hub never reaches into the analysis machine. Records wait when the hub is down.
- Results from outside the executor (a wet-lab measurement, a collaborator's table, an older analysis) enter as hand-written run records with "source: manual" and are ingested the same way.

### 5.3 What a job is

Steps are rules in a Snakemake workflow. A job has five parts, and a change to each part is shown and treated differently.

| Part | What it is | In Snakemake | A change shows as | Care |
| --- | --- | --- | --- | --- |
| Parameters | named, typed values (QC cutoff, number of neighbours, test) | one `config.yaml` per job | `min_genes: 200 → 150` | set by the plan (5.4) |
| Inputs | data and database files, by content hash | rule `input:` | another file version | high: other data |
| Outputs | declared files with tier and sensitivity | rule `output:`, `temp()` | an output added or dropped | low |
| Environment | packages and versions | `uv.lock`, or `conda:` / `container:` | `scanpy 1.10 → 1.11` | medium: logged, read at review |
| Code | the committed script | `script:` at a git commit | a diff | highest: contrarian review reads the diff against the plan |

- Scripts take every choice from the config; no cutoffs written into code. The contrarian review looks for constants that should be parameters.
- Analyses are parameterised as far as possible: tuning a named parameter is tractable, a code edit can mean anything.

### 5.4 Parameters, deviations and tuning

- The plan declares each scientific parameter, the config key it maps to, its allowed range, and how its value is chosen ("QC cutoff 150–300 genes, by the knee of the distribution"). The choosing rule must not look at the yardstick's outcome.
- Every change to a job after its first run is logged as a deviation, with what changed and why, automatically and without asking.
- Tuning inside the allowed range: logged deviation, the signature stays. Outside the range: the plan changes and needs a new signature.
- Code changes after signing always go through the contrarian review with a stated reason.
- Every value actually run is kept and shown on the result ("tried 150, 200, 250"). A value chosen after seeing the yardstick is labelled post hoc.
- The result shows "n deviations from the plan", one click away. The contrarian review before a result is signed reads the deviations against the plan; one that touches method, data or yardstick makes the plan's wording change, its signature go stale, and the job wait for a new signature.

### 5.5 Reproducibility

A job is refused unless all of these hold:

1. Code: the script is committed and the run records the commit; a dirty tree is refused.
2. Environment: `uv.lock` for Python projects (preferred, run with `uv run --frozen`, lock hash recorded); a pinned micromamba environment or container only for what uv cannot install (R, compiled tools). An unpinned package is refused when the plan is signed.
3. Inputs: by SHA-256 of the content, not by path.
4. Config: the fully resolved config, defaults filled in, stored with the run.
5. Randomness: every seed is a parameter. Unseeded randomness is a contrarian-review finding.
6. Machine: host, CPU or GPU, executor version recorded. For now everything runs on one machine; the hub is remote.

"Re-run" reproduces a run from its record and compares outputs by hash, or within a stated tolerance for numbers that legitimately vary (for example on GPU), on demand or as part of a review.

### 5.6 The inbox and background Claude

- The inbox always exists: returned results not yet interpreted, failed runs, open flags, notes where Claude declined to sign. The next session on the project starts there.
- For questions in trust mode a watcher starts a background Claude on each event (run finished, run failed), with only the local context. It interprets, runs the contrarian review, signs or leaves a note; on a failure it fixes plumbing within the deviation rules (5.4) and resubmits.
- A background Claude may start new runs, only in trust mode and only for a plan that survived a contrarian review.
- Limits: at most N automatic retries of a failed run, then a note; one background Claude per question; a per-question budget for runs started without a person (default 5 runs, or a CPU-hour cap); when it runs out, Claude stops and leaves a note.
- Notifications are optional per project (default: a daily digest).

## 6. Assets

### 6.1 Records, not bytes

The executor records each artefact (SHA-256, size, locations, producing run). The bytes stay where they are. Large files never go into git or the hub.

- Hash: SHA-256, lowercase hex, everywhere. This matches mus, Anthive, vark and Kea 1.x. iRODS stores its own checksum as `sha2:` plus base64; convert only at that boundary (mus already does).
- Each artefact lists its locations, each with a type: a local path on a named machine, an iRODS path, an S3 object. The first implementation is local only.
- Large external datasets (a local single-cell database, data on S3) are pinned reference artefacts: tracked and located, never managed or purged.
- mus has a background role: `.mus` sidecars annotate files where needed. Anthive is one MCP server among many, not the backbone. iRODS is the storage backend once connected.

### 6.2 Tiers

| Tier | Examples | Where it lives | On the hub |
| --- | --- | --- | --- |
| Small | figures, small tables, summaries | copied to the hub, if the upload policy allows (6.3) | shown inline on the result |
| Large, kept | final outputs, key processed data, expensive intermediates with a short retention | iRODS (local disk until iRODS is connected), under plan and run id, with hash, plan version, status and retention | name, size, provenance, preview, a link that works for people with access |
| Intermediate | temporary workflow files | the executor's scratch | not recorded |

Tier and sensitivity are declared in the job's outputs, so nobody sorts files afterwards.

Intermediates are Snakemake's business: a `temp()` output is deleted as soon as every job reading it has finished (during the run). A failed run keeps the `temp()` files whose readers have not run, so a restart can reuse them. The glue runs `snakemake --delete-temp-output` when a job is abandoned, and warns about files in the work directory that are neither declared nor marked `temp()`, since nothing would ever delete them. An intermediate that takes hours to remake is declared as a kept output with a short retention (for example 30 days) instead of `temp()`.

### 6.3 Upload policy and sensitivity

- Each project has an upload policy set by a person on the hub's settings page: **open** (small outputs go up), **figures only**, or **nothing** (only names, sizes and provenance; trajectories today). Default: nothing.
- Each output declares its sensitivity: public, internal or identifying. Identifying outputs never go to the hub, whatever the policy. The contrarian review checks the declarations when the plan is signed.
- Before an upload a check looks for identifier-like columns and values (the project's donor and sample id patterns, dates of birth). A hit stops the upload and leaves a note in the inbox.
- What stays local still shows on the hub: name, size, hash, "kept on the server by policy".
- Policy and sensitivity decide first; the size limit applies only to what may go up at all.
- Loosening the policy sends nothing retroactively. Tightening it lists files already on the hub that no longer meet it and offers to remove them.

### 6.4 Versions and finalising

- Kept files are immutable: a re-run writes a new version, never overwrites.
- Each kept file has its own path (plan and run id) and a status: draft, current, superseded.
- A result points to one exact file version.
- Final is set through the science: signing a result marks its files current; earlier versions of the same output become superseded. No marking by hand.
- An explicit pin keeps files that matter without a result, such as reference datasets.

### 6.5 Purge

- Kea2 decides; iRODS carries it out. A file version may go when it is superseded, no signed result points to it, it is not pinned, and its retention has ended. Kea2 tags it in iRODS (`kea_status=purgeable`, `kea_purgeable_since=<date>`).
- An iRODS rule deletes tagged files once the grace period (default 30 days) has passed. It knows nothing about signatures.
- If a version is needed again during the grace period (a result is re-signed, someone pins it), Kea2 removes the tag.
- Every purge cycle starts with a dry run: what would go, how much space, per experiment. The inbox shows it ("142 GB eligible for deletion on 15 January").
- Until iRODS is connected, the glue deletes from Kea2's list with the same grace period and dry run.
- Only bytes are deleted. The artefact record stays, with "bytes purged on <date>"; a result pointing to it still shows what existed, and re-run can regenerate it. Nodes in both graphs are never deleted, only archived.

## 7. Hub web interface

- A live web app for the work: graph, nodes, inbox, flags, signatures, run statuses. No build, no publish step, nothing out of date.
- Comments are events on nodes. They land on the node and in the inbox. Outside trust mode Claude answers or acts in the next session; in trust mode it may act at once (with a contrarian review where the comment changes a plan).
- The Harvest and Implement buttons and the review cycle are gone. Their work is done by the inbox, local harvests and signatures.
- Static exports for outsiders: frozen, versioned snapshots (site, PDF, slides, a paper's supplement), made on demand, never edited, marked "snapshot of <date>".
- One MCP server on the hub for voice and the Claude app, with the reasoning tools and read access to run statuses.
- Kept from Kea 1.x as views or exports: graph view, progress, history, PDF, slides, citations, RRID check. Dropped: cycle pages, the build step, publishing.

### 7.1 Settings page (per project)

Upload policy, size limit, identifier patterns, trust mode (project and per question), run budget, notifications. Anyone with sign rights may change them, on the site or by voice; Claude can read them but its tools cannot change them. Every change is logged (who, when, from what to what).

## 8. Usability and transparency

1. **Few concepts.** Node states: draft, signed by a person, signed by Claude, changed since signed, archived; plus a flag on top. Run states: queued, running, failed, done. No word on screen needs the manual.
2. **One home screen, "Since you last looked":** Needs you (to sign, open flags, Claude's notes declining to sign), Running (jobs and background Claudes, with durations), New (what came back, what Claude did). Voice asks the same three things.
3. **Science first, machinery on request.** Each question shows its current answer in one sentence, what supports it and what is open. A result shows its figure and numbers; "How was this made" opens script, config, inputs, deviations and runs.
4. **Every node answers four things in one line:** what it is, who signed it and when, its state, what happens next ("Plan for H3 · signed by Claude after review, 1 Dec · running since 14:02 · result expected in about 3 h").
5. **A readable trail of everything Claude did on its own**, per question ("Claude fixed the memory error in S21: deviation, chunked input"), a daily digest of unattended work, and one-click undo for every autonomous action.
6. **A Pause switch per project** stops all background Claudes and every queued run that has not started.
7. **Every refusal says why and what to do** ("Can't sign R5: H3 has an open flag because P2 changed on 1 Dec. Check H3 →").
8. **Signing is reading:** the sign view shows the exact wording and the changes since the last signature; several drafts under one question can be signed in one go after seeing them.
9. **Safe defaults:** trust mode off, upload policy nothing, run budget 5, notifications as a daily digest. A new project works without the settings page.
10. **A short skill.** The tools enforce the rules, so the skill only teaches how to reason and write.
11. **Tested on people:** five tasks for a biologist who has never seen Kea2 (find what needs you, sign a plan, see why a run failed, find the figure behind a conclusion, pause everything), and time from question to signed plan compared with Kea 1.x.

Tension to watch: transparency against noise. Defaults are per-question summaries and a daily digest; detail on demand.

## 9. People and permissions

- People sign in to the hub (ORCID is available on the current hub).
- Per project: people with sign rights (all equal), readers who may comment, and the owner who grants rights.
- Claude acts through the hub's tools with its own identity; its actions are always attributed to Claude, with the session and, in trust mode, the review it relied on.

## 10. Defaults

| Setting | Default |
| --- | --- |
| Trust mode | off |
| Upload policy | nothing |
| Run budget without a person | 5 runs per question |
| Automatic retries of a failed run | 2 (proposal) |
| Inbox claim lapses after | 30 minutes |
| Purge grace period | 30 days |
| Retention of an expensive intermediate | 30 days |
| Family correction | Holm |
| Notifications | daily digest |

## 11. Open questions

1. Literature and outside evidence: references, citations, RRIDs and PubMed hits as evidence nodes beside results. Which node type, and how do they support or oppose?
2. The experiment level that groups questions in Kea 1.x is missing from the node types. Keep it, or let questions nest?
3. One reasoning graph per project or one per lab (shared premises, resources, terms, methods)?
4. What happens to Kea 1.x projects: migrate, freeze, or maintain? trajectories is mid-cycle.
5. A proper search for existing tools for versioning, finalising and purge (iRODS rules first; DataLad, DVC, lakeFS considered).
6. Names: Kea2, or a name per part?
7. How the contrarian review is run and bounded: which model, what it sees, how long, and what happens when it and Claude disagree.

## 12. Future, not now: data-aware job placement

Kept here for later; nothing of it is built now. Built now: artefact records list their locations, and when a second machine joins, a job runs where its largest input already lives, with a manual override.

Later, only if that rule proves clearly insufficient in a real project:

- Each machine is described once: compute speed and bandwidth to each storage location. Local data on a machine is free there and unavailable elsewhere unless copied.
- Runtime estimates come from earlier runs recorded by the executor.
- Per job and machine: cost = input transfer time + estimated runtime; pick the cheapest. Inputs already in a machine's scratch cost nothing, so related jobs cluster.
- Snakemake and Slurm do not weigh data locality themselves; this would be a small piece of glue, not a scheduler.

## 13. Order of work

1. Contracts on paper: event log format, node ids, job request and run record.
2. The executor first, as glue: Snakemake plus uv, run records, artefact records, ingest. Kea 1.x projects can use it at once, which takes `kea run` off the sign-off path.
3. The reasoning graph on the hub database, with signatures, trust mode, flags and the inbox; one MCP server.
4. The hub web interface on both, with settings, Pause and exports.
5. Migrate one finished or small project, not trajectories mid-cycle.
6. Freeze Kea 1.x: fixes only.
