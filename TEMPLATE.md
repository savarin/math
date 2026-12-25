# Using this template

`math` is a mould for publishing one theorem twice: once as a paper a person can read, and once as a
Lean proof a machine can check. It is wired so that a skeptic has to trust exactly one short file.
Everything else is either checked by machine or there to help a reader.

Each new result becomes its own repository, cloned from this one. There, `README.md` is the result's
front page and this file stays the manual. Keeping them apart lets later fixes to the template merge
cleanly into every result repository.

## The five zones

    math/
    ├─ FRONT DESK        README.md            what this result is, how to check it, what's been verified
    │                    TEMPLATE.md          this manual
    │                    BLUEPRINT.md         the proof's route: each paper lemma → its Lean file
    │                    formalization.yaml   who did what, sources, AI use (the registry reads this)
    │                    comparator.json      which theorem the checker must verify, and which axioms are allowed
    │
    ├─ FOR PEOPLE        paper/               README.md (the paper's page) · preprint.tex → preprint.pdf
    │                                         style.sty (the look) · refs.bib · figures/
    │
    ├─ FOR THE MACHINE   lean/                Challenge.lean · Solution.lean · Proof.lean
    │                                         Proof/: Defs.lean · one file per paper lemma · Main.lean
    │
    ├─ CHECKS            scripts/             check_boundary.py · negative_control.sh · run_comparator.sh
    │                                         check_records.py (the records follow this standard)
    │                                         record_run.py (run the four checks once, save the records)
    │                                         build.py (a capped build) · checks/ (further checks, evidence)
    │                    .github/workflows/   build on every push; Palomar's own check, started by hand
    │                    verification/        the saved records of each check run the README lists
    │                    reviews/             audits of the paper, one file per audit
    │                    support/             what the result needs beyond the paper, the Lean and the runs
    │                                         (certificate data and its checker, a vendored library's provenance,
    │                                         records of earlier checks), and any difference from this template
    │
    └─ PLUMBING          lakefile.toml · lean-toolchain · lake-manifest.json · .gitignore · LICENSE
                         (pinned Lean and Mathlib versions, so a build today matches a build next year)

## Four kinds of file

Every file has one of four kinds, and `scripts/check_records.py` checks each kind's rule as far as a script can:

- **Machinery** (the scripts, workflows, `TEMPLATE.md`, `paper/style.sty`, the opening of `reviews/README.md`,
  `LICENSE`, `.gitignore`, `lean-toolchain`): the same bytes as the template version named in
  `scripts/template-files.json`. A result that must differ names the file and the reason in `support/README.md`
  under "Differences from the template".
- **Shaped documents** (`README.md`, `BLUEPRINT.md`, the reviews index, `formalization.yaml`, `comparator.json`, the
  Lake files, the paper's front matter, `paper/README.md`): the content is the result's, the shape is the
  template's.
- **Free content** (`lean/Proof/`, the paper's body, `support/`, `scripts/checks/`): only the place and the names
  are fixed.
- **Frozen evidence** (the audits in `reviews/`, copies in `reviews/revisions/`, the run records in
  `verification/`): never edited once committed. Every SHA-256 an audit cites must match a file version in the
  history, or have a row in the reviews index's table of cited files kept elsewhere: a link at a fixed commit for
  someone else's file, or "lost: …" or "not published: …" with the reason. A copy belongs in `revisions/` only when
  the revision read is not a commit of this repository, or when an audit, or a record listed in the reviews index
  under "Records kept with the revisions", names it, so that a packet given to a reader stays whole. Such records
  (the author's notes on what changed between readings, the list of files a reader was given) stay in
  `revisions/`, each listed with what it is; a reviewer checks that each is what its line says.

The script checks structure; whether a section answers its question is for a reviewer.

## The idea that holds it together: one file to trust

         a reader must trust this                    the machine checks all of this
      ┌──────────────────────────┐            ┌──────────────────────────────────────┐
      │ lean/Challenge.lean       │  same      │ lean/Solution.lean                    │
      │  the statement, ending    │◄─words────►│  the statement again, proved from ↓   │
      │  in one deliberate hole   │ (Comparator│ lean/Proof/  one file per paper lemma │
      └──────────────────────────┘   checks)  └──────────────────────────────────────┘

To believe the result, you read `Challenge.lean` and ask whether it says what you think it says.
That's about 30 lines. You never need to read the proof. Comparator, Lean's checker, confirms that
`Solution.lean` proves exactly that statement, using only Lean's three standard axioms: `propext`,
`Quot.sound` and `Classical.choice`.

So the Challenge keeps three rules, and `scripts/check_boundary.py` enforces them:

- it imports only Mathlib;
- it defines inline every term it uses;
- it has exactly one `sorry` for each theorem in `comparator.json` (a `sorry` inside a comment does
  not count).

## The placeholder, end to end

The template ships with a complete, trivial result, 1 + 1 = 2 in ℝ, so every piece is exercised
before any real mathematics arrives:

    paper/preprint.tex Lemma 2.1 (Example lemma). 1 + 1 = 2.       Lean: lean/Proof/ExampleLemma.lean
           │ same name
    lean/Proof/ExampleLemma.lean   theorem example_lemma : (1:ℝ) + 1 = 2 := by norm_num
    lean/Proof/Main.lean           theorem main_theorem  := example_lemma
    lean/Solution.lean             theorem main_theorem  := Proof.main_theorem
    lean/Challenge.lean            theorem main_theorem : (1:ℝ) + 1 = 2 := by sorry    ← the one hole

The checks then try to break it. `negative_control.sh` rewrites the statement to 1 + 1 = 3, and
Comparator must reply "statement do not match". It does. A check that would pass anything proves
nothing; this shows ours wouldn't.

## Starting a new result

Name the repository `<catalog>-<ID>-<2 to 4 words from the problem's title>`: name the question, not
the answer, so the name stays right for a proof, a disproof or a partial result. A formalization of
someone else's published theorem is named and written differently; see "Formalizing a published theorem"
below. Clone the template instead of using GitHub's "Use this template" button, so that later fixes can
still be pulled in:

    git clone git@github.com:savarin/math.git <repository>
    cd <repository>
    git remote rename origin template
    git remote add origin git@github.com:savarin/<repository>.git

Nothing in the tree needs renaming. Replace the text in:

- `README.md`, `paper/`, `BLUEPRINT.md` and `formalization.yaml`;
- `paper/README.md`: write it with `uv run scripts/check_records.py --write-paper-readme`, then its
  Highlights by hand (see "The paper's page");
- `lean/Challenge.lean` and its namespace `Result`, then `lean/Solution.lean` and `lean/Proof/`;
- `comparator.json` and `scripts/negative-control.json`;
- the package name in `lakefile.toml` and `lake-manifest.json`: the catalog ID in lower case
  (`nla-sp-01`), or the repository's name for a formalization of a published theorem. A name with
  hyphens needs French quotes in the manifest, `"«nla-sp-01»"`, or Lake refuses to start;
- `support/README.md`: what `support/` holds, each file named with what it is, or that the proof needs
  nothing there. A machinery file that must differ is listed there under "Differences from the template",
  with the reason.

## Formalizing a published theorem

A repository can also give a Lean proof of someone else's published theorem, outside any catalog, as
`lean-heinavaara` and `lean-clarkson` do. Name it `lean-<the author or the topic>`, with no catalog ID:
the checker then reads it as a formalization and holds it to the rules below. The rest of this guide
applies unchanged.

- The README's title is the repository's name: `# lean-heinavaara`. The paragraph under it keeps the
  first two of the three parts that the README's opening comment lists: the theorem, opening "Let …",
  and one example to check in your head. One line follows as a paragraph of its own: "This formalizes
  <the result>." For Clarkson's theorem it reads "This formalizes Clarkson's inequalities and the
  convexity of Lp." A numbered theorem carries its source's version, since numbering changes between
  versions: "Theorem 1.4 of Heinävaara's *Tracial joint spectral measures* (arXiv:2310.03227v1)". The
  line names a difference only if it is in the Lean statement itself: "with f(0) = 0 added". The rest
  goes in the Status table and `paper/README.md`: the full citation, any source read only through a
  later paper, results the source lacks, and repairs to its proof.
- `paper/` holds only `README.md`, the source's page. It opens with the sentence "This repository
  formalizes a published theorem; it holds no paper of its own." Four bullets follow: **Source**
  (author, title, link, theorem and pages), **Formalized** (what the Lean states and every difference
  from the source), **Statement review** and **Proof map**.
- The Status table's first row is Source in place of Paper: the citation with its theorem and pages,
  then the statement review's verdict; its Lean proof row ends "maps each source step". The second
  table's first column is also Source, with one row for each numbered result of the source's proof.
- The fifth section is "Attribution and audience" in place of "Novelty and audience". It opens "The
  theorem is <author>'s (<source>, <year>); this repository adds a Lean proof", says what the Lean adds,
  gives the AI disclosure word for word as in automation.notes, and ends "The Lean proof is for readers
  who know …".
- `formalization.yaml` names the published work, at a pinned version, as the source, with relationship
  `formalizes`. `BLUEPRINT.md`'s key-lemma table begins `| Source | Lean file …`.
- With no paper, `reviews/` holds the statement review against the source and any audit of the Lean,
  and its index has no "What changed since the last audit" section.

## Building and checking

    lake exe cache get                     # Mathlib's prebuilt files
    lake build                             # the statement, the library and the Solution
    uv run scripts/build.py                # the same, with a time cap, for a shared machine
    uv run scripts/check_boundary.py --challenge-only   # the statement, while proofs are open
    uv run scripts/check_boundary.py       # the boundary rules and the axioms
    bash scripts/run_comparator.sh         # Comparator, as Palomar runs it
    bash scripts/negative_control.sh       # the check is not vacuous
    uv run scripts/record_run.py           # the four checks once, records saved in verification/
    uv run scripts/check_records.py        # README and layout follow the standard
    uv run scripts/check_records.py --write-paper-readme   # paper/README.md from the paper's files
    cd paper && latexmk -pdf preprint.tex  # the PDF; by-products are git-ignored

Python scripts run with `uv run`; the ones above need only the standard library. A script that needs a
package declares it in an inline `# /// script` block, so `uv run` installs it on the fly.

Lake needs its packages as git clones at the pinned revisions. Copying `.lake/packages` from a
checkout whose packages have no git history makes Lake try to fetch Mathlib again. Comparator
sandboxes the build with bubblewrap, which exists only on Linux; on a trusted checkout elsewhere, run
`LOCAL=1 bash scripts/negative_control.sh`.

A sibling result repository on the same pins already has the packages as clones. Copy them with
`cp -c -R ../<sibling>/.lake/packages .lake/` (on macOS this uses no extra disk); nothing is rebuilt.

## Writing the Lean proof

- Shared definitions go in `lean/Proof/Defs.lean`. Facts that are not paper lemmas get files of their
  own, listed in `BLUEPRINT.md` as supporting facts.
- Define each object in the form Lean handles best, and prove the paper's formula for it as a lemma.
  A function defined by an integral, say, can make continuity immediate where its closed form would not.
- If a step needs only the sign of a constant, prove the sign, not the value.
- Write down what went wrong or nearly did under "Pitfalls" in `BLUEPRINT.md`, as it happens.
- Aim the negative control at the heart of the result: weaken the key hypothesis (a threshold d/2
  becoming d), not a triviality.
- Put numerical sanity checks and any further controls in `scripts/checks/`, each with a line in its
  README; so does every extra file in `scripts/`, such as a build helper CI needs. Numerical checks
  are evidence, not proof, and the paper says so wherever it cites one.
- Palomar's rules for every `.lean` file: it declares `module` after its header comment, as the
  template's files do, and has at most 10,000 lines. Its second checker, NanoDa, fails on one-line
  alias theorems (`theorem foo := bar` at a new instance) and on heavy definitional unfolding; prove
  such steps directly.
- A partial formalization proves some of the paper's lemmas in Lean but not its main theorem: a result
  submitted on its written proof, with Lean to follow. The README then says so in fixed words: the main
  theorem's row in the paper-to-Lean table reads `none` and `paper only`, the Lean proof row reads
  "partial: …", and one sentence after the table's closing line says what the Lean states. Nothing in
  the records may read as if the main theorem were checked in Lean.

## Writing the paper

**One rule: the reader never holds more than one new thing at a time.**

The proof is already correct when it reaches `paper/`. The paper's job is to make it easy:
a reader should never be more than a page away from something they can check by hand.

### Shape

A well-paced 14-page paper spends its pages like this (2 blocks = 1 page). A quarter comes
before the first proof, and it pays off: by then the reader knows what is proved, why it is
hard, and what the simplest case looks like.

    set the scene      ███████        3.5   a classical proof, examples, the question, its history
    easy result        ██             1     a small case or counterexample, every number written out
    main proof         █████████████  6.5   one lemma per idea, then the assembly
    open questions     ██             1
    credits, AI, refs  ███            1.5

### Page one

The theorem, the idea of its proof in one paragraph with a picture, and one example worked by hand.

### Habits

- **Numbers after every definition.** Hlawka's inequality fails in ℓ∞: x = (1,1,−1),
  y = (1,−1,1), z = (−1,1,1) give 4 on the left and 6 on the right. Thirty seconds to check.
- **A witness for every claim.** "1/2 cannot be improved": A = diag(0, d) and V = diag(d/2, 0)
  give Q = 0, so ‖P − Q‖ = 1.
- **The problem as a numbered Question**, with who posed it and the best result before ours.
- **One new idea per lemma, introduced by why it comes next.** "The next lemma lifts this bound
  from numbers to Hermitian matrices."
- **Every computation shown.** If a step takes four lines, write four lines, not "one checks".
- **Say why the punchline works.** "1/2 enters at one place: the drift speed v/(d − v) must
  stay below 1."
- **Say what the proof does not give.** "The bound never drops below 0.914: the subspaces are
  less than a right angle apart, not necessarily close."
- **Name the reader** and what they need: "graduate students who know the spectral theorem;
  no Lean needed."
- **A precise AI disclosure**: what the AI found, what the author checked, who is responsible.

### Paper and Lean

Each lemma's name in the paper is a Lean file name: Lemma "Speed limit" is proved in
`lean/Proof/SpeedLimit.lean`, and `BLUEPRINT.md` lists every pair. A reader can check any
paragraph against its Lean proof.

Say once, near the start, where the formal statement lives (`lean/Challenge.lean` in the named
repository) and what it covers. If the Lean proves less than the paper (matrices but not
operators, say), name the part checked only on paper.

### The paper's page

`paper/README.md` is what a visitor to `paper/` sees. `uv run scripts/check_records.py --write-paper-readme` writes
it from the paper's files: the title, the date on page one, the page count, the source's SHA-256, the sections and
the files. Rerun it whenever the paper changes; the checker fails while the page and the files disagree.

One part is written by hand: `## Highlights`, at most three bullets on what is special, such as the open problem,
the angle the proof takes, or what it leaves open. Each says only what the paper says and names the section that
says it ("Section 3", "the abstract", or an unnumbered section's title in double quotes), so a reader can check it
in one step. Where the paper credits an idea to others, the bullet does too. No claims of novelty, priority or
importance.

### Done when

- [ ] page one has the theorem, the idea, a picture and a hand-worked example
- [ ] every definition has an example; every lemma has a why-next sentence
- [ ] no "clearly" or "one checks" hides more than one line
- [ ] a remark says what the proof does not give
- [ ] every lemma names its Lean file, with `\lean{...}` as the last thing in its statement
- [ ] a reader new to the paper has marked every step they had to reconstruct, and each mark is fixed
- [ ] no author, address or email
- [ ] `paper/README.md` rewritten with `--write-paper-readme`, and its Highlights written by hand

## Writing the records

Every result repository has the same README: six sections in a fixed order, fixed sentences, and counts
that match the files. The comments in this template's `README.md` give each rule; write the result's
README by replacing the placeholder text and keeping the comments' wording. Working notes stay out of
the repository: what a reader needs is in the README, BLUEPRINT, `verification/` and `reviews/`.
`uv run scripts/check_records.py` checks the layout and the README against the files. Run it before
each commit that touches the records.

- Commit in this order: first anything a run covers (Lean, Lake files, `comparator.json`, scripts,
  support files); then `uv run scripts/record_run.py`, which refuses to start if those files differ
  from the last commit; then the records, README row included, in a commit of their own. The run
  then covers exactly what is on the branch.
- Each commit message says what changed: a type (`feat`, `fix`, `docs`, `chore`), a summary of at most
  70 characters, then a bullet for each change. A version or a hash alone is not a summary:
  `docs: record 68c8562's passing build, Comparator and negative control`, not
  `docs: record the run of 68c8562`.
- Records name no file a reader cannot open and no path on your machine; `record_run.py` replaces
  local paths in its outputs with `.` and `~`.
- Update the catalog-status sentence on the day the catalog's status changes.
- Before pushing, read the README side by side with one other result repository's. The checker
  catches broken rules; only a side-by-side read catches a new kind of difference.

## Writing the reviews

`reviews/` holds the audits of the written proof. Its README opens with the template's two sentences, then
indexes the audits.

One file per audit, named `<yyyy-mm-dd>-ai-<kind>[-<n>].md` after what was checked, not the tool that
ran it (`2026-12-13-ai-reader-test-1.md`). The kinds: `referee` (the written proof, line by line),
`mathematics-check` (every derivation of the paper), `reader-test` (a fresh reader of the paper),
`statement-review` (the Lean statement against the problem), `lean-review` (the Lean proof's structure)
and `records-audit` (the public records). A human audit uses `human` in place of `ai`. Anything else an
audit produced or read, such as parts, input lists or scripts, goes in a folder of the same name beside
it, `2026-12-13-ai-reader-test-1/`. Each audit says, in this order:

1. **Verdict**, in one line: correct, correct after fixes, or gap found.
2. **What was read**: the file, its revision and its SHA-256. If that revision is not a commit of
   this repository, keep a byte-for-byte copy in `revisions/`, so anyone can check the hash. A cited
   file that is someone else's is linked at a fixed commit instead; one that is lost, or must not be
   published, says so with its reason. Both go in a `| SHA-256 | File | Where |` table under
   `## Cited files kept elsewhere`, after the index's other sections.
3. **Who**: the reviewer as the subject, by model or name ("GPT 6.1 Sol read…"), and whether they
   took any part in writing the text they checked.
4. **What was checked**, step by step, and how: by hand, numerically, or in Lean.
5. **What was not checked**, said plainly.

After the audits, under `## What changed since the last audit`, list what changed in the paper since the
last one, so that no audit is credited with text it never read. A record kept in `revisions/` beside the
copies, such as the author's notes on what changed between readings or the list of files a reader was
given, is listed under `## Records kept with the revisions`, one line each:
`` - `revisions/<file>`: what it is ``.

An example verdict line:

> Correct. Read `paper/preprint.tex` at `1b4fde1` (SHA-256 `3f2a…`); every step re-derived by hand;
> the remark in Section 3 not checked.

## Submitting to Palomar

Registration publishes the commit and freezes it for good, so the records must be right first.

1. Run `uv run scripts/check_records.py`. Then have a reader with no context read the records as
   Palomar's reviewer would: every count, hash, commit and file name against the files; every claim
   against its evidence; no folder, agent or project name a public reader cannot see.
2. Make the repository public and run Palomar's preflight (the workflow started by hand); a private
   repository's runner is too small for it.
3. Submit the commit. Fix every finding of the review, warnings included, in a new commit and
   resubmit. Changes you find yourself that are only minor wording or consistency are not worth
   another round.

## Taking template updates

`scripts/template-files.json` names the template version a result follows and the SHA-256 of each
machinery file. To see what is behind the template's current version:

    uv run scripts/check_records.py --template ../math

To take an update, copy the files it lists from the template and commit them with a message that says
what the update brings, with the version in a bullet:

    chore: take the template's rules for revisions, guides and reused Lean

    - revisions/ keeps a copy of a committed file only when an audit or a listed record names it
    - template version 2026-12-23, from 2026-12-19.2

Then make a fresh run if a file a run covers changed. Do not merge the template's branch: its example README, paper and Lean collide with the result's own. When the template
changes a machinery file, it rewrites the manifest with
`uv run scripts/check_records.py --write-manifest <yyyy-mm-dd>` in the same commit.

## Reading order

1. `README.md`, the front door
2. `lean/Challenge.lean`, the one file to trust
3. `lean/Solution.lean` and `lean/Proof/`, how the proof is wired
4. `comparator.json` and `scripts/check_boundary.py`, what "checked" means
5. `scripts/negative_control.sh`, checking the checker
6. `paper/README.md`, the paper's page; "Writing the paper" above, how we write
7. `paper/preprint.tex` and `style.sty`, the paper itself
8. `BLUEPRINT.md`, the map between the halves
9. `formalization.yaml`, credit and metadata
10. `.github/workflows/` and `lakefile.toml`, building it anywhere
11. `reviews/README.md`, who checked the paper; "Writing the reviews" above, what an audit must say
