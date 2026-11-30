## Comments and the review cycle

On a site served with comments, sign in with the site password and your name, or with ORCID on a hub that offers it. Then:

- Select any text for Comment, Edit (just that passage) or a one-click tag: a request for the next run (explain, expand, shorten, delete, challenge, needs source) or the manuscript section the passage belongs in.
- The buttons at the bottom right act on the whole page: Comment; ✓ Approve on a page that waits for your sign-off; Change ▸ (Edit, Revise, Drop); More ▸ (Propose the next step of the reasoning for this kind of page: a hypothesis on a question, a caveat on a result, a control on a step, …; Next run; Manuscript). Every button records a request; none starts Claude.
- 📎 Attach file, beside Send and Reply, adds files to your comment: a table of values that are missing, a figure, a PDF (csv, tsv, txt, json, pdf, png or xlsx; up to 10 MB each). The file is stored on the site's server and everyone who can read the comments can download it, so leave out names, identifiers and other personal data. Claude uses a data file only through the plan: it is kept unchanged as a new input with your comment as its source, merged by a script that never overwrites a value already there (conflicts are listed for you), and the results built on it wait for a new sign-off.
- The pencils in the left margin edit the title or summary in place; the pencil after a section heading edits that section. Every edit is saved as a suggestion, shown as a diff, and goes into the next plan.

Nothing changes until the comments are harvested. A round has four steps, shown at the top of Progress and the plan page with the current one marked, and named in the menu bar:

1. Review. Readers comment, tag, edit, propose and sign off for as long as the round takes. Claude does nothing: the agent waits (`kea watch`) without reading anything; a long round costs nothing.
2. Harvest. A PI presses Harvest. The agent writes the sign-offs onto the pages, then folds every comment into one plan of numbered items (what will change, on which pages, the version it will make) and answers each comment with its item. For every stage that is now signed, the next step on the route becomes an item too ("Next step: run the plan of Q1"). A harvest runs nothing else. The plan stands until the next harvest; the plan page counts the comments made since, and "Harvest again" adds them.
3. Implement. A PI reads the plan and presses Implement. Comments pause. The agent does what the plan lists, and nothing more: it changes the pages item by item, takes the next steps listed (writing what it is doing on Progress as it goes), checks every number against its file, works through the rechecks, commits each change and answers each comment with its commit: page changed, answered, or won't fix with the reason.
4. Release. A new version and git tag, with the run's change log. Open pages reload and comments reopen. Comments left out of the plan stay for the next cycle. The History page links each comment to its plan item, commit and pages. Plan → Current comments lists who commented what and where, with a filter per person.

Signing off. On a page that waits for you, "✓ Approve & next →" signs that page only, bound to the version you read, and opens the next page that waits, top down through the tree; ‹ n of N › moves between them without signing. Your sign-off is recorded at once and the page says "✓ Signed · waits for Harvest"; nothing else happens until a PI presses Harvest. Progress lists the pages to sign in the same order, with "Start signing at the top". Wherever the page is listed (the tables of other pages, Progress, the question strip), its "waiting for approval" turns into "signed · waits for Harvest" as soon as you approve, without a new build.

Progress (Review in the menu bar, with the number of pages that wait for a sign-off) is the overview: the four steps of the round with the current one marked and one line on what happens now and what comes next; Sign-offs per question (the plan and the interpretation of each question, how many pages of each wait, and the way to its sign-off page), then every page that needs your sign-off, folded; Claude's next steps (signed pages whose next step is Claude's: they go into the plan at the next Harvest and run at Implement); the route of every question (approved, plan, run, results, conclusions: done, waiting for you, Claude's turn, running, closed); and every sign-off with its name, version and date.

The plan page shows the same four steps and the agent's session (watching, with the time since its last heartbeat; working; ended; stopped unexpectedly), and offers Harvest and Implement to PIs. The menu bar names the step for every reader; PIs get the button that moves the round on: Harvest · N when comments and sign-offs wait, 📖 Read the plan once the plan stands (with ⇣ Harvest again · N beside it when comments came in after the plan; Progress then marks the round as back in Review and the plan as out of date), and what Claude is doing while it works. The menu bar never offers Implement: the ▶ Implement the plan button sits at the end of the plan page, so whoever starts Claude has read what it will do. The plan page also keeps the other controls (Harvest again, Cancel).

## Presentations

Presentations, in the menu bar, holds talks made from this analysis: any number of them, each a list of slides. Every slide links to the pages it shows (the small tags in its corner); a page not yet signed off is marked with an asterisk, and a page that changed since the slide was made is marked Δ.

- A new presentation: on the Presentations page, say what it is for (title, audience, date, length, what it should show) and press Make it now: Claude makes it at once.
- A slide from a page: on any page of the analysis, press Slides ▸ in the buttons at the bottom right, choose the presentation and, if you like, say what the slide should show or where it should go.
- On a slide: comment on any text of the slide or its speaker notes, Ask for a change, or Drop slide.
- Build slides, on the presentation or a slide, asks Claude to make every request now: no harvest and no plan. The presentation shows who asked and when, and reloads when the slides are built.
- The slide sorter, on the presentation's page: drag a slide to move it. The new order holds at once, for everyone.
- ▶ Present shows the slides full screen: the arrow keys move, f is full screen, p opens the presenter view (speaker notes, the next slide and a clock) in a second window that drives the first, Esc goes back. PDF prints one slide per page: choose "Save as PDF" in the print dialog.

Draft presentations are seen by everyone who can open the review site; finished ones also appear on a public site.

