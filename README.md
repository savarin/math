# math

<!-- In a result repository the title is `# <catalog>-<ID>: <the catalog's title for the problem, exactly>`,
for example `# NLA-RA-01: Optimal pivot count for RPCholesky trace approximation`. The paragraph under it has three
parts, in this order: (1) the result in words, opening "Let …", with any limit on the claim; (2) one example a
reader can check in their head; (3) "This answers problem <ID> of <catalog>, <who asked, or what it asks>[, in the
negative]; <the best earlier result>." Every section below keeps its heading and its fixed sentences;
`uv run scripts/check_records.py` checks them. A formalization of a published theorem has the repository's name as
its title, and one line follows the paragraph as a paragraph of its own: "This formalizes <the result>."
TEMPLATE.md, "Formalizing a published theorem", gives each of its differences. -->
The template for publishing one result per repository. It carries a placeholder result, 1 + 1 = 2 in ℝ, through
every step: statement, proof, paper and checks. [TEMPLATE.md](TEMPLATE.md) explains the layout and how to start a
new result.

## Status

<!-- Three fixed rows, plus a "Proof data" row only when the proof uses a certificate. In the Paper row, give the
paper's pages and the first eight hex digits of its SHA-256; then either "the last read this revision" or "the last
read `<first eight hex digits>…`, and reviews/ lists every change since". In a partial formalization, where the main
theorem is paper only, the Lean proof row reads "partial: the rows marked proved below, using only the three standard
axioms; the main theorem is checked on paper only; [BLUEPRINT.md](BLUEPRINT.md) maps each paper step". In a
formalization the first row is Source, the published theorem with its pages, in place of Paper. -->
| Part | State |
|---|---|
| Paper | placeholder, 2 pages (`paper/preprint.tex`, SHA-256 `f51016c9…`). No human review. No checks yet: [reviews/](reviews/README.md) |
| Lean statement, `lean/Challenge.lean` | one theorem; imports only Mathlib; the boundary check passes |
| Lean proof | proved, using only the three standard axioms; [BLUEPRINT.md](BLUEPRINT.md) maps each paper step |

<!-- One row per numbered lemma, proposition and theorem of the paper, in paper order, the main theorem last. The
Lean file is the one the paper's \lean{…} tag names; "none" with "paper only" for a result the Lean does not cover.
Add one sentence after the closing line only when the Lean states less than the paper. -->
| Paper | Lean file | Proof |
|---|---|---|
| Lemma 2.1, Example lemma | `lean/Proof/ExampleLemma.lean` | proved |
| Theorem 1.2 | `lean/Solution.lean`, proved in `lean/Proof/Main.lean` | proved |

Supporting facts have files of their own, listed in [BLUEPRINT.md](BLUEPRINT.md).

## Main results

<!-- One bullet for each theorem in comparator.json, by its short name, strongest result first; at most one short
paragraph after them, on definitions or on how the Lean form relates to the catalog's. -->
Stated in [lean/Challenge.lean](lean/Challenge.lean), namespace `Result`; one line for each theorem Comparator checks.

- `main_theorem`: 1 + 1 = 2 in ℝ.

## How to check it

<!-- Count the Challenge's lines of Lean code without comments or blank lines, then all its lines. Each command keeps
its comment; the build comment gives the project's build time from the Verification run, and the negative control's
comment the exact change it must reject. Add one line for a certificate only when the proof uses one. -->
`lean/Challenge.lean` is the only file to trust: 7 lines of Lean code (30 with comments) that state the theorem.
Everything else is checked by machine:

    lake exe cache get && lake build         # about 9 s for the project after the cache
    uv run scripts/check_boundary.py         # the one target, imports and axioms
    bash scripts/run_comparator.sh           # Comparator; Linux, or LOCAL=1 on macOS
    bash scripts/negative_control.sh         # must reject 1 + 1 = 3 in place of 1 + 1 = 2

Further checks, each described in its README: [scripts/checks/](scripts/checks/README.md).

## Verification

<!-- One row per run whose records are saved in verification/, each naming one commit: `uv run scripts/record_run.py`
runs the four checks on the last commit, saves the records and prints the row. A Palomar row once the
result is registered, with its public registry link and UTC date (never the status link). The closing sentence names
the commit of the last run; `uv run scripts/check_records.py` confirms that nothing it lists has changed since. Its
check scripts are every file in scripts/ except check_records.py and record_run.py, which check and record only. -->
Each check on record, with its revision and date; full records in [verification/](verification/).

| Revision | Toolchain | Build | Boundary check | Comparator | Negative control | Date |
|---|---|---|---|---|---|---|
| 07be22b | v4.37.0-rc1 | 1,775 jobs, 8.5 s; peak 1.7 GiB | passed; only the three standard axioms | Lean kernel: passed, 8.7 s; peak 1.8 GiB | baseline accepted; 1 + 1 = 3 rejected, 15.5 s | 2026-12-16 |
| 8664957 | v4.37.0-rc1 | 1,775 jobs, 3.5 s; peak 1.0 GiB | passed; only the three standard axioms | Lean kernel: passed, 6.8 s; peak 1.8 GiB | baseline accepted; 1 + 1 = 3 rejected, 14.8 s | 2026-12-16 |
| 238d3bd | v4.37.0-rc1 | 1,775 jobs, 5.4 s; peak 1.6 GiB | passed; only the three standard axioms | Lean kernel and NanoDa: passed, 10.1 s; peak 1.8 GiB | baseline accepted; 1 + 1 = 3 rejected, 17.2 s | 2026-12-18 |
| 103a782 | v4.37.0-rc1 | 1,775 jobs, 5 s; peak 1.7 GiB | passed; only the three standard axioms | Lean kernel and NanoDa: passed, 8 s; peak 1.8 GiB | baseline accepted; 1 + 1 = 3 rejected, 15 s | 2026-12-20 |

No Lean source, Lake file, toolchain, Comparator configuration or check script has changed since 103a782, so its
runs cover every later commit.

## Novelty and audience

<!-- Four parts, in this order. (1) "Before this proof the catalog listed <ID> as partially resolved; it now lists it
as <status> (pull request #<n>)." (2) Only when formalization.yaml says the proof adapts or builds on a source: "The
proof builds on <source, named as the paper names it>, cited in the paper; it makes no priority claim." (3) The AI
disclosure, from "<model> constructs the proof." to "…has not been established.", word for word as in automation.notes
in formalization.yaml and in the paper. (4) "The paper is for readers who
know <…>." Earlier results belong in the opening paragraph. A formalization has "Attribution and audience" in
its place, opening "The theorem is <author>'s (<source>, <year>); this repository adds a Lean proof". -->
In a result repository: the catalog's status before and after, the sources the proof builds on, the AI disclosure,
and who the paper is for.

## License

<!-- Then one sentence for each ported library: its path here, its source and commit, its license, and that its
notices are kept. -->
Apache-2.0; see [LICENSE](LICENSE).
