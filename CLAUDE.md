<!-- kea:start -->
## Documentation site and review cycle (kea)

- One agent per project: run `kea lease take` before anything else; if it refuses, stop and tell the owner.
- `doc/` is the source of truth: `doc/<experiment>/<type>/<id>.md` with typed front matter (`doc/_schema.yaml`).
  Every agent run writes `doc/_changes/<run id>.md` and puts `Run: <run id>` in its commit messages; commits that
  answer comments carry `Answers-comment: <thread>`.
- `make site` (`kea build --strict`) builds the site; `make serve` (`kea serve`) serves it with comments
  (`SITE_PASSWORD` in `.env`, never printed or committed). With a Kea hub (`remote:` in kea.yaml,
  `KEA_REMOTE_KEY` in .env): `kea publish` after every build; data files up to 10 kB go up unless flagged
  (identifiers, opaque formats); ask the owner before larger ones go up (`kea publish --files`).
- Pace: one step along the route, then stop for the owner's review (experiment → questions → hypotheses and
  planned steps → results → conclusions); go further only when the owner says so in chat or the step is an item of the plan being implemented.
  Sign-offs go on the page with `kea sign` (never by hand): bound to the wording signed; minor edits with `kea sign <id> --minor --because …`; `kea context` names the next step.
- Before working on a question: `kea context <question>` (premises, decisions in force, caveats, evidence so far,
  open comments, gaps); fix hypotheses (`fixed_before_results: true`) and commit them before the test runs; after
  the run, re-check the caveats and update `answer:` and the summaries. `kea context <experiment>` shows open work.
- Run every step with `kea run <step>` (Kea 1.40), never its Makefile target by hand: give the step a `run:` block
  (`command:`, `outputs:`, optional `inputs:`), commit the code first; it refuses a dirty tree, an unsigned design
  and existing outputs, records what ran in `doc/_runs/` (commit, code, inputs, outputs, environment, time, log)
  and commits the record; the site shows it on the step page. Deviations from the signed plan: `--deviation "…"`.
- Presentations (Kea 1.41; skill: "Presentations"): `doc/_presentations/<deck>/deck.md` plus one Markdown file per
  slide; not part of the review cycle. Exit 40 of `kea watch` (a reader pressed Build slides) → `kea slides
  pending`; per presentation `kea slides sync <deck>` when the sorter's order differs, then the requests (a slide
  from a page: `kea slides add <deck> <page>`, then write it: a headline no stronger than the page, its figure, 2–4
  bullets with effect size, uncertainty and n, speaker notes with the caveats; change; drop: `kea slides drop`; `kea
  slides pin` after bringing a slide in line with a changed page) → commit (`Answers-comment:` lines) → `kea reply
  <thread> … --status page-changed --commit <sha>` → `kea slides done <deck>` → `make site`, `kea publish`, watch
  again. No plan, no version, no change entry. Slides only show what the pages say.
- Review cycle: `kea watch` waits; comments alone never wake it. Exit 10 (a PI pressed Harvest): fold the
  comments into `doc/_cycles/cycle-NNN.md` (`kea reply … --status planned`), then always `kea cycle plan-updated
  --commit …` (it ends the harvest). Exit 20 (Implement) → `kea cycle start`, implement, run entry, replies with
  commits → `kea cycle release --version X.Y.Z --kind … --reason …` → `make site`. Never implement a
  plan item before Implement unless the owner asks in chat. Sign-offs (Approve on the site) wait for the harvest like
  every comment: at the harvest, `kea sign --pending` writes them onto the pages, and the next step of every stage
  that is signed becomes a plan item (`kea context` names it); a harvest runs nothing else. During Implement, tell
  readers what you are doing with `kea progress "…"`.
- Changing a signed page (skill: sign-offs; Kea 1.32): minor → `kea sign <id> --minor --because`; substantive → `kea change <id> --because` (the pages built on it then wait for a sign-off each, showing the change; pages further down are held until those are signed); invalidating (a question's ask, a tested hypothesis's prediction) → a new page with `supersedes:` and `kea drop <old> --apply --replaced-by <new>` (retired, kept as a record; premises, decisions, terms, resources stay). Name the class and `kea impact <id>` in the plan item. Trust mode (Kea 1.42; switched by a PI on the site or by voice, or `trust_mode: true` in kea.yaml or on a question on the owner's word): an edit of a signed plan page that the signer asked for in a comment → `kea sign <id> --asked <thread> --because …` (signature kept, marked "changed as asked", nothing below held; never for results, conclusions or a tested hypothesis); before `kea run` on it, `kea review <question>` → a fresh subagent with only the brief lists the biggest problems → an outcome for each (fixed / caveat [[w-…]] / wrong — why) → `kea review <question> --record <file>`; add no waits the owner did not ask for. An experiment page's progress (so far, nothing yet, written date and version) goes in its `answer:` field, not its text: `answer:` is unsigned, so updating it holds nothing (moving it there is `--minor`).
- After any change, `kea recheck --list`: read every page downstream of a changed page against the change,
  update it if it is even slightly affected, then `kea recheck <id> --because "…"`; releases wait for this.
- Versions: MAJOR = a conclusion changes direction or is withdrawn; MINOR = new results or pages; PATCH = wording
  only; before 1.0 a major change counts as minor.
- Figure captions: title, take-home, then per panel take-home / Shows / Method / Statistics, written by the figure
  script from the saved table.
- Every number on a page comes from a file named in `sources:` or an artefact page.
- Minimal graph (skill: "A minimal graph"): anything that can be a page is a page (limits as caveats, assumptions as premises, choices as decisions); one idea per page, a question asks one thing; titles one line, texts as short as the idea allows; precise, never wordy. `kea build` notes breaches.
- Written for a biologist (skill: "Written for a biologist"; Kea 1.41.7): a page reads alone for a biologist who knows the field but not the project: open with the question and why, then what was done (full sentences, verbs), found and means; a link points but never replaces saying what a measure or method is; no review words ("as signed", "option (a)", "Draft.", thread ids) and no code names (`X_scVI`) in the prose; every abbreviation spelled out and every number read (unit, n, what 1 means); prefer a figure. Concise means no wasted words, not notebook shorthand.
- Scientific language (skill: "Scientific language"): verbs no stronger than the design (association, not
  cause), effect sizes with uncertainty and n of the replicate unit, nulls stated as nulls, post hoc labelled, literature kept
  apart from our data, no hype or empty hedges.
- Summary lines are written for the reader, without internal labels; dates in the text carry their version.
- Do not hard-wrap Markdown in `doc/`: one line per paragraph and per list item (readers edit pages in the site's editor, where wrapped lines look broken).
<!-- kea:end -->

## Archived sites (since 1.56.0, 2026-12-13)

- Kea3 is now simply Kea. Its graph is keahub.eu's front page. On the hub and in what readers see, say "Kea", not "Kea3". The `kea3_*` MCP tool names and the kea3 repository keep their names; a phone chat keeps its first tool list.
- Several graphs since 1.57.0: `kea3.yaml` lists them (`graphs:`), each at `https://<name>.keahub.eu/` since 1.58.0 (`/g/<name>/` leads there; a graph named like an archived project takes its subdomain and the archive moves to `keahub.eu/p/<name>/`), each with its own Kea3 service. Access is per ORCID iD per graph (users.json `graphs`), set by the graph's director on its Access page or with `kea hub users role … --graph`. Inside a graph, `#name` is a view and `@name` a person; `@kea` is this development session: read `kea3 mentions kea` (on the Kea3 store) for what people wrote to it.
- The Kea 1 sites on keahub (kea, s100, blood2brain, trajectories) and the Kea2 snapshot are archived (`kea hub archive <name>`): read only, kept at their addresses, never upgraded or rebuilt. The rules above about `kea publish`, harvests and cycles no longer apply to this project. The hub refuses them. `make site` still builds locally. The change entries in `doc/_changes/` and the git tags are the release record.

## Kea's own version numbers

- The page scripts (`src/kea/feedback/static/`) are copied into every built site and published with it; the hub's own Kea only serves the API (`src/kea/feedback/server.py`, `hub.py`, `store.py`, `cycle.py`, the publish format, `/api/status` fields).
- A change that needs the hub (or `kea serve`) to be upgraded before a site built with it works (a new or changed endpoint, status field, event type, tag rule or publish format) is at least a MINOR release (1.31 → 1.32), never a patch. A patch must run against a hub on any patch of the same minor version: the reader's menu turns the hub version red only when MAJOR.MINOR differ.
- In each change entry say whether the hub must be upgraded.

## The MCP link keeps up with the workflows

- The hub's MCP link (`src/kea/feedback/mcp.py`; voice, the Claude app) must offer every way a reader moves the work on the site. Any change to a workflow (a new or changed button, cycle action, tag, sign-off rule, page section people act on) changes the matching tool, its description and `INSTRUCTIONS` in the same release, and the change entry says "MCP: …" (or "MCP: no change").
- `mcp.SITE_ACTIONS` maps every cycle action (`server.CYCLE_ACTIONS`) and every tag to its tool, or to "site only: why"; `tests/test_mcp.py` fails when one is missing. New workflows that are neither an action nor a tag (a new status line, a new kind of page) are checked by hand: can a person on the phone hear it (overview, get_page) and do it?
- MCP changes run on the hub: say in the change entry that the hub must be upgraded for them.
