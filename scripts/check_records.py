#!/usr/bin/env python3
"""Check that a result repository's records follow the template's standard.

Usage, from the repository root:   uv run scripts/check_records.py [another repository] [--template ../math]
In the template only:              uv run scripts/check_records.py --write-manifest <version>
Write paper/README.md's facts:     uv run scripts/check_records.py --write-paper-readme

It checks the rules of TEMPLATE.md's rule table that a script can check:
- the layout: the top-level entries, paper/, lean/, support/, verification/, reviews/ and the Comparator file;
- the machinery: every file listed in scripts/template-files.json matches its hash there, unless support/README.md
  names it under "## Differences from the template", with a reason;
- the shaped documents: README (title, opening sentence, six sections, fixed sentences, counts against the files,
  a partial formalization's fixed wording when the main theorem is paper only,
  nothing a Verification run covers changed since its commit), BLUEPRINT headings, the reviews index, the yaml
  fields, comparator.json, the Lake package name, the paper's front matter, and paper/README.md: its facts as
  --write-paper-readme gives them from the paper's files, and its Highlights, written by hand, at most three
  bullets, each naming the part of the paper it reports (a numbered section, page one, the abstract, or an
  unnumbered section's title in double quotes);
- the frozen evidence: every SHA-256 an audit cites matches a file version in the history, or has a row in the
  reviews index's table of cited files kept elsewhere (a link at a fixed commit, "lost: …" or "not published: …"),
  and a copy in reviews/revisions/ of a file the history already holds stays only when an audit, or a record
  listed under "Records kept with the revisions" in the reviews index, names it.
With --template it also lists every machinery file behind the template's current version, and compares the Lake
files with the template's. It prints one line per check and exits 1 if any fails. This script, record_run.py and
template-files.json are not covered by a run: they check and record, and decide nothing about the proof.

Profiles: the template itself (title `# math`) skips the catalog checks; a formalization of a published theorem (a
folder name with no catalog ID) has the repository's name as its title, a paper/ holding only README.md (the source),
a Source row and source table in place of the paper's, and "Attribution and audience" in place of "Novelty and
audience".
"""
import hashlib
import json
import re
import subprocess
import sys
import zlib
from pathlib import Path

ARGS = sys.argv[1:]
TEMPLATE_ROOT = Path(ARGS[ARGS.index("--template") + 1]).resolve() if "--template" in ARGS else None
MANIFEST_VERSION = ARGS[ARGS.index("--write-manifest") + 1] if "--write-manifest" in ARGS else None
WRITE_PAPER_PAGE = "--write-paper-readme" in ARGS
POSITIONAL = [a for i, a in enumerate(ARGS)
              if not a.startswith("--") and (i == 0 or ARGS[i - 1] not in ("--template", "--write-manifest"))]
ROOT = Path(POSITIONAL[0]).resolve() if POSITIONAL else Path(__file__).resolve().parent.parent
CATALOGS = {"NLA": "OpenProblemsInNLA"}
SECTIONS = ["Status", "Main results", "How to check it", "Verification", "Novelty and audience", "License"]
TOP = {".github", ".gitignore", "BLUEPRINT.md", "comparator.json", "formalization.yaml", "lake-manifest.json",
       "lakefile.toml", "lean-toolchain", "lean", "LICENSE", "paper", "README.md", "reviews", "scripts",
       "TEMPLATE.md", "verification", "support"}
PAPER = {"README.md", "preprint.tex", "preprint.pdf", "refs.bib", "style.sty", "figures"}
SCRIPTS = {"build.py", "check_boundary.py", "check_records.py", "negative_control.sh", "negative-control.json",
           "record_run.py", "run_comparator.sh", "checks", "template-files.json"}
LEAN = {"Challenge.lean", "Solution.lean", "Proof.lean", "Proof"}
ALL = ("result", "formalization", "template")
MACHINERY = {".gitignore": ALL, "LICENSE": ALL, "lean-toolchain": ALL, "TEMPLATE.md": ALL,
             ".github/workflows/build.yml": ALL, ".github/workflows/palomar-preflight.yml": ALL,
             "scripts/build.py": ALL, "scripts/check_boundary.py": ALL, "scripts/check_records.py": ALL,
             "scripts/negative_control.sh": ALL, "scripts/record_run.py": ALL, "scripts/run_comparator.sh": ALL,
             "paper/style.sty": ("result", "template"), "reviews/README.md#guide": ALL}
MANIFEST = "scripts/template-files.json"
BLUEPRINT = ["Target", "Proof route", "Key lemmas", "Pitfalls", "Code mapping"]
AXIOMS = {"propext", "Classical.choice", "Quot.sound"}
COMPARATOR_KEYS = ["challenge_module", "solution_module", "theorem_names", "definition_names", "permitted_axioms",
                   "enable_nanoda"]
YAML_KEYS = ["version", "project", "classification", "sources", "status", "automation", "fidelity", "review",
             "alignment"]
RELATED = "related_formalizations"   # optional, right after sources: Lean this result reuses or ports
RELATIONSHIPS = "builds-on|adapts|independent|supersedes|other"
DIFFERENCES = "## Differences from the template"
ELSEWHERE = "## Cited files kept elsewhere"
RECORDS = "## Records kept with the revisions"
KINDS = "referee|mathematics-check|reader-test|statement-review|lean-review|records-audit"
REVIEW = re.compile(rf"^\d{{4}}-\d{{2}}-\d{{2}}-(ai|human)-({KINDS})(-(\d+|round-one))?(\.md)?$")
COMMANDS = ["lake exe cache get && lake build", "uv run scripts/check_boundary.py", "bash scripts/run_comparator.sh",
            "bash scripts/negative_control.sh"]
COVERED = ["lean", "lakefile.toml", "lake-manifest.json", "lean-toolchain", "comparator.json", "scripts",
           "support"]
UNCOVERED = [":(exclude)scripts/check_records.py", ":(exclude)scripts/record_run.py", f":(exclude){MANIFEST}",
             ":(exclude)support/README.md", ":(exclude)scripts/checks/README.md"]
PAPER_PAGE = "paper/README.md"
HAND = "- By hand:"
HIGHLIGHTS_PLACEHOLDER = (f"{HAND} at most three bullets on what is special here, such as the open problem, the "
                          "angle the proof takes, or what it leaves open; each says only what the paper says, and "
                          "names the section that says it.")
PLACE = re.compile(r"\b(Sections? [0-9A-Z]|[Pp]age one|[Tt]he abstract)")
NUMBERS = "zero one two three four five six seven eight nine ten eleven twelve".split()
LINKS = {
    "paper_tail_this": "AI checks only; the last read this revision: [reviews/](reviews/README.md)",
    "statement": "; imports only Mathlib; the boundary check passes",
    "proof": "proved, using only the three standard axioms; [BLUEPRINT.md](BLUEPRINT.md) maps each paper step",
    "proof_formal": "proved, using only the three standard axioms; [BLUEPRINT.md](BLUEPRINT.md) maps each source step",
    "proof_partial": "partial: the rows marked proved below, using only the three standard axioms; the main theorem "
                     "is checked on paper only; [BLUEPRINT.md](BLUEPRINT.md) maps each paper step",
    "supporting": "Supporting facts have files of their own, listed in [BLUEPRINT.md](BLUEPRINT.md).",
    "checks": "[scripts/checks/](scripts/checks/README.md).",
    "verification": "Each check on record, with its revision and date; full records in [verification/](verification/).",
    "license": "Apache-2.0; see [LICENSE](LICENSE).",
}

failures = []


def check(ok, what):
    print(("ok    " if ok else "FAIL  ") + what)
    if not ok:
        failures.append(what)


def git(*args):
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True)


def tracked():
    out = git("ls-files")
    if out.returncode:
        return [str(p.relative_to(ROOT)) for p in ROOT.rglob("*") if p.is_file() and ".lake" not in p.parts]
    return out.stdout.split()


def strip_comments(text):
    return re.sub(r"<!--.*?-->", "", text, flags=re.S)


def lean_code_lines(text):
    out, depth, i = [], 0, 0
    while i < len(text):
        if text.startswith("/-", i):
            depth, i = depth + 1, i + 2
        elif depth and text.startswith("-/", i):
            depth, i = depth - 1, i + 2
        else:
            if not depth or text[i] == "\n":
                out.append(text[i])
            i += 1
    return sum(1 for line in "".join(out).splitlines() if line.strip() and not line.strip().startswith("--"))


def table(section, header):
    lines = section.splitlines()
    for k, line in enumerate(lines):
        if line.strip() == header:
            rows = []
            for row in lines[k + 2:]:
                if not row.startswith("|"):
                    break
                rows.append([c.strip() for c in row.strip().strip("|").split("|")])
            return rows
    return None


def yaml_folded(text, parent, key):
    """The folded value of `key:` inside the top-level block `parent:`, without a YAML library."""
    lines, inside, value, indent = text.splitlines(), False, None, None
    for line in lines:
        if not line.startswith(" ") and line.strip():
            inside = line.startswith(parent + ":")
            if value is not None:
                break
            continue
        if not inside:
            continue
        if value is None:
            m = re.match(rf"^(\s+){key}:\s*(>-|>|\|)?\s*(.*)$", line)
            if m:
                indent, value = len(m.group(1)), [m.group(3).strip('"')] if m.group(3) else []
            continue
        if line.strip() and len(line) - len(line.lstrip()) <= indent:
            break
        value.append(line.strip())
    return " ".join(v for v in (value or []) if v)


def read(path, root=None):
    f = (root or ROOT) / path
    return f.read_text() if f.exists() else None


def guide_part(text):
    """The text of reviews/README.md before its first `## ` heading: the template's opening."""
    return re.split(r"^## ", text, maxsplit=1, flags=re.M)[0].rstrip() + "\n"


def machinery_hash(path, root=None):
    if path.endswith("#guide"):
        text = read(path.split("#")[0], root)
        return None if text is None else hashlib.sha256(guide_part(text).encode()).hexdigest()
    f = (root or ROOT) / path
    return hashlib.sha256(f.read_bytes()).hexdigest() if f.exists() else None


def differences():
    """`support/README.md`'s listed differences from the template: path -> reason."""
    text = read("support/README.md") or ""
    if DIFFERENCES not in text:
        return {}
    part = re.split(r"^## ", text.split(DIFFERENCES, 1)[1], maxsplit=1, flags=re.M)[0]
    return {m.group(1): m.group(2).strip() for m in re.finditer(r"^- `([^`]+)`: (.*)$", part, flags=re.M)}


def write_manifest(version):
    files = {p: machinery_hash(p) for p in MACHINERY}
    (ROOT / MANIFEST).write_text(json.dumps({"version": version, "files": files}, indent=2) + "\n")
    print(f"wrote {MANIFEST}: version {version}, {len(files)} files")


def machinery(profile):
    listed = differences()
    check(all(reason for reason in listed.values()), "every listed difference gives its reason")
    manifest = json.loads(read(MANIFEST)) if read(MANIFEST) else None
    check(manifest is not None, f"{MANIFEST} records the template version")
    if manifest:
        applicable = [p for p in MACHINERY if profile in MACHINERY[p]]
        differ = [p for p in applicable if machinery_hash(p) != manifest["files"].get(p)]
        unlisted = [p for p in differ if p.split("#")[0] not in listed]
        check(not unlisted, f"machinery matches template {manifest['version']}: differs {unlisted or 'none'}")
        stale = [p for p in listed if p.split("#")[0] in {q.split("#")[0] for q in applicable}
                 and p not in {q.split("#")[0] for q in differ}]
        check(not stale, f"every listed machinery difference still differs: {stale or 'all do'}")
    if TEMPLATE_ROOT:
        current = json.loads(read(MANIFEST, TEMPLATE_ROOT))
        check(bool(manifest) and manifest["version"] == current["version"],
              f"follows the template's current version {current['version']}: "
              f"{manifest['version'] if manifest else 'no version recorded'}")
        behind = [p for p in MACHINERY if profile in MACHINERY[p] and machinery_hash(p) != current["files"].get(p)
                  and p.split("#")[0] not in listed]
        check(not behind, f"no machinery behind the template: behind {behind or 'none'}")


def braced(text, start):
    """The text inside the brace group that opens at text[start]."""
    depth = 0
    for i in range(start, len(text)):
        if text[i] in "{}" and text[i - 1] != "\\":
            depth += 1 if text[i] == "{" else -1
            if depth == 0:
                return text[start + 1:i]
    return text[start + 1:]


def plain(tex):
    """A LaTeX title as Markdown: line breaks and ties become spaces, emphasis becomes *...*; math stays."""
    tex = re.sub(r"\\texorpdfstring\{[^{}]*\}\{([^{}]*)\}", r"\1", tex)
    tex = re.sub(r"\\(?:emph|textit)\{([^{}]*)\}", r"*\1*", tex)
    tex = re.sub(r"\\\\(\[[^\]]*\])?", " ", tex).replace("~", " ").replace("---", "—").replace("--", "–")
    return " ".join(tex.split())


def pdf_pages(path):
    """A PDF's page count, read from its page tree, compressed or not."""
    data = path.read_bytes()
    chunks = [data]
    for m in re.finditer(rb"stream\r?\n", data):
        try:
            chunks.append(zlib.decompressobj().decompress(data[m.end():]))
        except zlib.error:
            pass
    counts = [int(c) for chunk in chunks
              for d in re.findall(rb"<<((?:(?!<<|>>).)*?/Type\s*/Pages\b(?:(?!<<|>>).)*?)>>", chunk, flags=re.S)
              for c in re.findall(rb"/Count\s+(\d+)", d)]
    return max(counts) if counts else None


def highlights(text):
    """The Highlights section of paper/README.md, the one part written by hand, or the placeholder."""
    m = re.search(r"^## Highlights\n(.*?)(?=^## |\Z)", text, flags=re.M | re.S)
    return m.group(1).strip() if m and m.group(1).strip() else HIGHLIGHTS_PLACEHOLDER


def paper_page(files, old):
    """paper/README.md as the paper's files give it, keeping the Highlights written by hand in `old`."""
    tex = read("paper/preprint.tex") or ""
    m = re.search(r"\\title(\[[^\]]*\])?\{", tex)
    title = plain(braced(tex, m.end() - 1)) if m else "(no title)"
    date = re.search(r"^\\date\{Preprint, (\d{1,2} [A-Z][a-z]+ \d{4})\.", tex, flags=re.M)
    pdf, source = ROOT / "paper/preprint.pdf", ROOT / "paper/preprint.tex"
    pages = (pdf_pages(pdf) if pdf.exists() else None) or "?"
    sha = hashlib.sha256(source.read_bytes()).hexdigest()[:8] if source.exists() else "?"
    contents, number, appendix = [], 0, False
    body = tex.split("\\begin{document}", 1)[-1]
    for m in re.finditer(r"^\\(appendix\b|section(\*?)(\[[^\]]*\])?\{)", body, flags=re.M):
        if m.group(1).startswith("appendix"):
            number, appendix = 0, True
            continue
        name = plain(braced(body, m.end() - 1))
        if m.group(2):
            contents.append(f"- {name}")
        else:
            number += 1
            contents.append(f"- **{chr(64 + number) if appendix else number}** {name}")
    names = {f.split("/", 1)[1] for f in files if f.startswith("paper/") and f != PAPER_PAGE}
    roles = {"preprint.pdf": f"the paper, {pages} pages", "preprint.tex": f"its source, SHA-256 `{sha}…`",
             "refs.bib": "the references", "style.sty": "the style shared by papers made from the template"}
    rows = [f"| [{n}]({n}) | {role} |" for n, role in roles.items() if n in names]
    figures = sorted(n for n in names if n.startswith("figures/"))
    if "figures/README.md" in figures:
        rows.append("| [figures/](figures/README.md) | the figures' sources, each described there |")
    else:
        rows += [f"| [{n}]({n}) | a figure's source |" for n in figures]
    return "\n".join([
        "# Paper", "", f"*{title}*", "",
        f"A preprint dated {date.group(1) if date else '(no date)'}, not peer reviewed: "
        f"[preprint.pdf](preprint.pdf), {pages} pages.",
        "[BLUEPRINT.md](../BLUEPRINT.md) maps each step to its Lean file.", "",
        "## Highlights", "", highlights(old), "", "## Contents", "", *contents, "",
        "## Files", "", "| File | What it is |", "|---|---|", *rows, "",
        "Build the PDF here with `latexmk -pdf preprint.tex`.", "", "## Checks", "",
        "Who checked this paper, what each audit read, and what changed since: [reviews/](../reviews/README.md).",
        ""])


def write_paper_page(files):
    old = read(PAPER_PAGE) or ""
    (ROOT / PAPER_PAGE).write_text(paper_page(files, old))
    hand = highlights(read(PAPER_PAGE))
    print(f"wrote {PAPER_PAGE}" + (": now write its Highlights by hand" if hand.startswith(HAND) else ""))


def paper_readme(files):
    old = read(PAPER_PAGE) or ""
    check(old == paper_page(files, old), f"{PAPER_PAGE} has the paper's title, date, pages, SHA-256, sections and "
          "files: rewrite them with --write-paper-readme")
    hand = highlights(old)
    bullets = [" ".join(b.split()) for b in re.split(r"^- ", hand, flags=re.M)[1:]]
    check(not hand.startswith(HAND) and hand.startswith("- "), f"{PAPER_PAGE}'s Highlights are written by hand")
    check(1 <= len(bullets) <= 3, f"{PAPER_PAGE}'s Highlights have one to three bullets: {len(bullets)}")
    tex = read("paper/preprint.tex") or ""
    unnumbered = [plain(braced(tex, m.end() - 1)) for m in re.finditer(r"^\\(?:sub)*section\*\{", tex, flags=re.M)]
    unplaced = [b.split(".")[0][:40] for b in bullets
                if not PLACE.search(b) and not any(f'"{t}"' in b for t in unnumbered)]
    check(not unplaced, f"each Highlight names the section it reports: unplaced {unplaced or 'none'}")


def lake(profile, ident):
    want = {"template": "math", "result": ident.lower(), "formalization": ROOT.name}[profile]
    lakefile = read("lakefile.toml")
    m = re.search(r'^name = "([^"]+)"', lakefile, flags=re.M)
    check(bool(m) and m.group(1) == want, f"Lake package name `{want}`: {m.group(1) if m else 'none'}")
    manifest = json.loads(read("lake-manifest.json"))
    quoted = f"«{want}»" if "-" in want else want
    check(manifest.get("name") == quoted, f"lake-manifest.json name `{quoted}`: {manifest.get('name')}")
    if TEMPLATE_ROOT:
        theirs = json.loads(read("lake-manifest.json", TEMPLATE_ROOT))
        check(manifest.get("packages") == theirs.get("packages"), "lake-manifest.json packages are the template's")
        libraries = [p.split("/", 1)[1] for p in differences() if re.fullmatch(r"lean/[A-Z][A-Za-z]*", p)]
        base = set(read("lakefile.toml", TEMPLATE_ROOT).splitlines())
        extra = [ln for ln in lakefile.splitlines() if ln not in base and not ln.startswith("name = ")
                 and not (libraries and (ln.startswith(("#", "defaultTargets", "[[lean_lib]]")) or not ln.strip()
                                         or any(lib in ln for lib in libraries)))]
        check(not extra, f"lakefile.toml is the template's, apart from the name and listed libraries: extra {extra or 'none'}")


def comparator_and_yaml():
    config = json.loads(read("comparator.json"))
    check(list(config) == COMPARATOR_KEYS, f"comparator.json has the template's keys: {list(config)}")
    check(set(config.get("permitted_axioms", [])) == AXIOMS, "comparator.json permits only the three standard axioms")
    check(config.get("enable_nanoda") is True, f"comparator.json enables NanoDa: {config.get('enable_nanoda')}")
    text = read("formalization.yaml")
    keys = re.findall(r"^([A-Za-z_]+):", text, flags=re.M)
    want = YAML_KEYS[:4] + [RELATED] + YAML_KEYS[4:] if RELATED in keys else YAML_KEYS
    check(keys == want, f"formalization.yaml has the template's fields, {RELATED} optional after sources: {keys}")
    if RELATED in keys:
        block = text.split(f"\n{RELATED}:", 1)[1].split("\nstatus:", 1)[0]
        entries = re.split(r"^  - (?=id:)", block, flags=re.M)[1:]
        bad = [e.split("\n")[0] for e in entries
               if not re.search(rf'^    relationship: "({RELATIONSHIPS})"$', e, flags=re.M)
               or not re.search(r"^    note:", e, flags=re.M)]
        check(entries and not bad, f"each {RELATED} entry has an id, a relationship and a note: "
                                   f"{len(entries)} entries, wanting {bad or 'none'}")
    axioms = re.search(r"^\s+axioms:\s*\[(.*)\]", text, flags=re.M)
    named = {a.strip().strip('"') for a in axioms.group(1).split(",")} if axioms else set()
    check(named == AXIOMS, f"formalization.yaml status.axioms are the three standard axioms: {sorted(named)}")


def blueprint(formal):
    text = strip_comments(read("BLUEPRINT.md") or "")
    check(text.startswith("# Blueprint\n"), "BLUEPRINT title `# Blueprint`")
    heads = re.findall(r"^## (.+)$", text, flags=re.M)
    check(heads[:len(BLUEPRINT)] == BLUEPRINT, f"BLUEPRINT sections begin {' | '.join(BLUEPRINT)}: {heads}")
    first = "Source" if formal else "Paper"
    check(f"| {first} | Lean file | Declaration | Status |" in text, f"BLUEPRINT key-lemma table `| {first} | Lean file …`")


def reviews_index(files, profile):
    text = read("reviews/README.md") or ""
    if profile == "template":
        return
    heads = re.findall(r"^## (.+)$", text, flags=re.M)
    want = ["Audits in this folder"] + (["What changed since the last audit"] if profile == "result" else [])
    check(heads[:len(want)] == want, f"reviews index sections begin {' | '.join(want)}: {heads}")
    check("| Audit | Read | Verdict |" in text, "reviews index table `| Audit | Read | Verdict |`")
    audits = sorted(f.split("/")[1] for f in files if f.startswith("reviews/") and f.count("/") == 1
                    and f.endswith(".md") and f != "reviews/README.md")
    unlinked = [a for a in audits if f"({a})" not in text]
    check(not unlinked, f"reviews index links every audit: unlinked {unlinked or 'none'}")


def history_blobs():
    """SHA-256 of every file version in the history, and the blobs held outside reviews/revisions/."""
    commits = git("rev-list", "--all").stdout.split()
    blobs, outside = set(), set()
    for c in commits:
        for line in git("ls-tree", "-r", c).stdout.splitlines():
            meta, path = line.split("\t", 1)
            kind, blob = meta.split()[1:3]
            if kind == "blob":
                blobs.add(blob)
                if not path.startswith("reviews/revisions/"):
                    outside.add(blob)
    out = subprocess.run(["git", "-C", str(ROOT), "cat-file", "--batch"], input=("\n".join(sorted(blobs)) + "\n").encode(),
                         capture_output=True).stdout
    sha, i = set(), 0
    while i < len(out):
        header_end = out.index(b"\n", i)
        size = int(out[i:header_end].split()[2])
        sha.add(hashlib.sha256(out[header_end + 1:header_end + 1 + size]).hexdigest())
        i = header_end + 1 + size + 1
    return sha, outside


def kept_elsewhere():
    """The reviews index's table of cited files kept elsewhere: fingerprint -> where."""
    text = read("reviews/README.md") or ""
    heading = re.search(rf"^{re.escape(ELSEWHERE)}[ \t]*$", text, flags=re.M)
    if not heading:
        return {}
    part = re.split(r"^## ", text[heading.end():], maxsplit=1, flags=re.M)[0]
    return {re.sub(r"[^0-9a-f]", "", r[0]): r[2] for r in table(part, "| SHA-256 | File | Where |") or []
            if len(r) == 3}


def kept_records():
    """The reviews index's list of records kept with the revisions: path under reviews/ -> what it is."""
    text = read("reviews/README.md") or ""
    heading = re.search(rf"^{re.escape(RECORDS)}[ \t]*$", text, flags=re.M)
    if not heading:
        return {}
    part = re.split(r"^## ", text[heading.end():], maxsplit=1, flags=re.M)[0]
    return {m.group(1): m.group(2).strip() for m in re.finditer(r"^- `(revisions/[^`]+)`: (.*)$", part, flags=re.M)}


def named_copies(copies, audits, records):
    """The copies in reviews/revisions/ that an audit, or a listed record, names, directly or through records it names.
    A name is the copy's path from the repository root, from reviews/, or from the naming file's folder."""
    def names(source, path):
        text = read(source) or ""
        local = path[len(source.rsplit("/", 1)[0]) + 1:] if path.startswith(source.rsplit("/", 1)[0] + "/") else None
        return path in text or path[len("reviews/"):] in text or (local is not None and local in text)
    sources = list(audits) + ["reviews/" + r for r in records]
    seen, reached = set(sources), set()
    while sources:
        source = sources.pop()
        for path in copies:
            if path not in reached and names(source, path):
                reached.add(path)
                if path.endswith((".md", ".json", ".txt")) and path not in seen:
                    seen.add(path)
                    sources.append(path)
    return reached


def table_digests(text):
    """Fingerprints in the SHA-256 column of a Markdown table: a header cell names SHA-256, each row's cell a digest."""
    found, column = set(), None
    for line in text.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")] if line.lstrip().startswith("|") else None
        if cells is None:
            column = None
        elif column is None:
            column = next((i for i, c in enumerate(cells) if c == "SHA-256"), None)
        elif column < len(cells):
            found.update(re.findall(r"`([0-9a-f]{6,64})(?:…)?`", cells[column]))
    return found


def evidence(files):
    audits = [f for f in files if f.startswith("reviews/") and f.count("/") == 1 and f.endswith(".md")
              and f != "reviews/README.md"]
    if not audits or git("rev-parse", "HEAD").returncode:
        return
    sha, outside = history_blobs()
    kept = kept_elsewhere()
    unmatched, unkept, used = [], [], set()
    for a in audits:
        text = read(a)
        for cited in set(re.findall(r"(?<!Aggregate )SHA-256[^`]{0,30}`([0-9a-f]{6,64})", text)) | table_digests(text):
            if any(h.startswith(cited) for h in sha):
                continue
            key = next((k for k in kept if len(k) >= 8 and (k.startswith(cited) or cited.startswith(k))), None)
            if key is None:
                unmatched.append(f"{a.split('/')[1]}: {cited}")
                continue
            used.add(key)
            where = kept[key]
            if not (re.search(r"https://\S*/[0-9a-f]{40}/", where) or where.startswith(("lost: ", "not published: "))):
                unkept.append(key[:8])
    check(not unmatched, "every SHA-256 an audit cites matches a file version here or has a row under "
          f"\"{ELSEWHERE[3:]}\" in reviews/README.md: unmatched {unmatched or 'none'}")
    check(not unkept, "each such row links the file at a fixed commit, or says \"lost: …\" or \"not published: …\": "
          f"{unkept or 'all do'}")
    found = [k[:8] for k in kept if any(h.startswith(k) for h in sha)]
    check(not found, f"no row lists a file the history holds: {found or 'none'}")
    spare = [k[:8] for k in kept if k not in used and k[:8] not in found]
    check(not spare, f"every row is cited by an audit: {spare or 'all are'}")
    copies = [ln.split("\t", 1) for ln in git("ls-tree", "-r", "HEAD", "reviews/revisions").stdout.splitlines()]
    current = {ln.split()[2] for ln in git("ls-tree", "-r", "HEAD").stdout.splitlines()
               if not ln.split("\t", 1)[1].startswith("reviews/")}
    records = kept_records()
    paths = [path for meta, path in copies]
    check(all(("reviews/" + r) in paths for r in records) and all(records.values()),
          f"every record under \"{RECORDS[3:]}\" is a file in reviews/revisions/ and says what it is: "
          f"{[r for r in records if ('reviews/' + r) not in paths or not records[r]] or 'all are'}")
    named = named_copies(paths, [f for f in files if f.startswith("reviews/") and f != "reviews/README.md"
                                 and not f.startswith("reviews/revisions/")], records)
    duplicates = [path for meta, path in copies if meta.split()[2] in outside
                  and path not in named and path[len("reviews/"):] not in records]
    live = [path for path in duplicates if path in {p for m, p in copies if m.split()[2] in current}]
    check(not duplicates, f"reviews/revisions/ keeps a copy of a file the history holds only when an audit or a listed "
          f"record names it: {len(duplicates)} unnamed, {len(live)} of them files still in the tree"
          f"{(', e.g. ' + duplicates[0]) if duplicates else ''}")


def front_matter():
    tex = read("paper/preprint.tex") or ""
    check(bool(re.search(r"\\title(\[[^\]]*\])?\{[^}]+", tex)), "paper has a title")
    check(bool(re.search(r"^\\date\{Preprint, \d{1,2} [A-Z][a-z]+ \d{4}\. Not peer reviewed\.\}$", tex, flags=re.M)),
          "page one says: Preprint, <day month year>. Not peer reviewed.")
    author = re.search(r"\\author\{([^}]*)\}", tex)
    check(not author or not author.group(1).strip(), "paper names no author")
    check("\\begin{abstract}" in tex, "paper has an abstract")


def layout(files, template, formal=False):
    tops = {f.split("/")[0] for f in files}
    check(tops == TOP, f"top-level entries are the template's: extra {sorted(tops - TOP) or 'none'}, "
          f"missing {sorted(TOP - tops) or 'none'}")
    configs = [f for f in files if "/" not in f and f.startswith("comparator") and f.endswith(".json")]
    check(configs == ["comparator.json"], f"one Comparator configuration: {configs}")
    paper = {f.split("/")[1] for f in files if f.startswith("paper/")}
    if formal:
        check(paper == {"README.md"}, f"paper/ holds only README.md, naming the published source: {sorted(paper)}")
    else:
        check(paper <= PAPER, f"paper/ holds only the paper: extra {sorted(paper - PAPER) or 'none'}")
    listed = differences()
    lean = {f.split("/")[1] for f in files if f.startswith("lean/") and f.count("/") >= 1}
    libraries = {p.split("/", 1)[1] for p in listed if re.fullmatch(r"lean/[A-Z][A-Za-z]*", p)}
    extra = sorted(lean - LEAN - libraries - {lib + ".lean" for lib in libraries})
    check(not extra, f"lean/ holds the statement, the proof and listed libraries: extra {extra or 'none'}")
    support = read("support/README.md")
    check(support is not None, "support/README.md says what support/ holds")
    unnamed = sorted(f for f in files if f.startswith("support/") and f != "support/README.md"
                     and f.split("/", 1)[1].split("/")[0] not in (support or ""))
    check(not unnamed, f"every file in support/ is named in its README: unnamed {unnamed or 'none'}")
    runs = {f.split("/")[1] for f in files if f.startswith("verification/")}
    loose = sorted(r for r in runs if not re.fullmatch(r"\d{4}-\d{2}-\d{2}-[0-9a-f]{7}", r))
    check(not loose, f"verification/ holds only run folders: also {loose or 'nothing'}")
    listed = (ROOT / "scripts/checks/README.md").read_text() if (ROOT / "scripts/checks/README.md").exists() else ""
    extra = {f.split("/")[1] for f in files if f.startswith("scripts/") and f.count("/") >= 1} - SCRIPTS
    unlisted = sorted(e for e in extra if e not in listed)
    check(not unlisted, f"extra files in scripts/ are named in scripts/checks/README.md: unlisted {unlisted or 'none'}")
    checks = {f.split("/")[2] for f in files if f.startswith("scripts/checks/") and f.count("/") >= 2} - {"README.md"}
    unlisted = sorted(c for c in checks if c not in listed)
    check(not unlisted, f"every file in scripts/checks/ has a line in its README: unlisted {unlisted or 'none'}")
    top = {f.split("/")[1] for f in files if f.startswith("reviews/") and f.count("/") == 1} - {"README.md"}
    folders = {f.split("/")[1] for f in files if f.startswith("reviews/") and f.count("/") >= 2} - {"revisions"}
    bad = sorted(n for n in top if not (n.endswith(".md") and REVIEW.match(n)))
    bad += sorted(n + "/" for n in folders if n.endswith(".md") or not REVIEW.match(n))
    check(not bad, f"reviews/ holds README.md, revisions/ and <date>-ai-<kind>[-<n>] reviews: {bad or 'all do'}")
    orphans = sorted(n for n in folders if REVIEW.match(n) and n + ".md" not in top)
    check(not orphans, f"every review folder has its review: {orphans or 'all do'}")
    if not template:
        check(any(f.startswith("verification/") for f in files), "verification/ holds the run records")


def readme(text, files, template, ident, catalog, formal=False):
    config = json.loads((ROOT / "comparator.json").read_text())
    names = config["theorem_names"]
    body = strip_comments(text)
    title = body.splitlines()[0]
    if template:
        check(title == "# math", "title of the template")
    elif formal:
        check(title == f"# {ROOT.name}", f"title is the repository's name, `# {ROOT.name}`")
    else:
        check(title.startswith(f"# {ident}: "), f"title reads `# {ident}: <the catalog's title>`")
    sections = [h.replace("Novelty", "Attribution") if formal else h for h in SECTIONS]
    heads = re.findall(r"^## (.+)$", body, flags=re.M)
    check(heads == sections, f"sections in order: {heads}")
    parts = re.split(r"^## .+$", body, flags=re.M)
    intro, sec = parts[0], dict(zip(heads, parts[1:]))
    if formal:
        check("This formalizes " in " ".join(intro.split()), "opening paragraph says \"This formalizes …\"")
    elif not template:
        want = f"This answers problem {ident.split('-', 1)[1]} of {catalog}"
        check(want in " ".join(intro.split()), f"opening paragraph says \"{want}\"")
    if heads != sections:
        return

    status = sec["Status"]
    rows = table(status, "| Part | State |") or []
    labels = [r[0] for r in rows]
    first = "Source" if formal else "Paper"
    lemmas = table(status, f"| {first} | Lean file | Proof |")
    # A partial formalization: the Lean proves some of the paper's results, but the main theorem is paper only.
    partial = bool(not formal and lemmas and lemmas[-1][0].startswith("Theorem")
                   and lemmas[-1][1:3] == ["none", "paper only"] and any(r[2] == "proved" for r in lemmas))
    check(labels[:3] == [first, "Lean statement, `lean/Challenge.lean`", "Lean proof"]
          and labels[3:] in ([], ["Proof data"]), f"Status rows: {labels}")
    if formal and len(rows) >= 3:
        check(rows[0][1].endswith("[reviews/](reviews/README.md)") and "statement review" in rows[0][1],
              "Source row: the source, then its statement review, linking reviews/")
    if not formal and len(rows) >= 3:
        paper = rows[0][1]
        sha = hashlib.sha256((ROOT / "paper/preprint.tex").read_bytes()).hexdigest()[:8]
        head = re.match(r"^(final|placeholder), \d+ pages \(`paper/preprint\.tex`, SHA-256 `([0-9a-f]{8})…`\)\. "
                        r"No human review\. (.*)$", paper)
        check(bool(head) and head.group(2) == sha, f"Paper row: fixed form, and SHA-256 {sha}… of paper/preprint.tex")
        if head:
            tail = head.group(3)
            earlier = re.match(r"^AI checks only; the last read `[0-9a-f]{8}…`, and reviews/ lists every change since: "
                               r"\[reviews/\]\(reviews/README\.md\)$", tail)
            fixed = tail == LINKS["paper_tail_this"] or earlier
            if template:
                fixed = fixed or tail == "No checks yet: [reviews/](reviews/README.md)"
            check(bool(fixed), "Paper row names the revision the last check read")
        count = NUMBERS[len(names)] if len(names) < len(NUMBERS) else str(len(names))
        noun = "theorem" if len(names) == 1 else "theorems"
        check(rows[1][1] == f"{count} {noun}{LINKS['statement']}", f"Lean statement row: \"{count} {noun}…\"")
        if partial:
            check(rows[2][1] == LINKS["proof_partial"], "Lean proof row: fixed form of a partial formalization")
        else:
            check(rows[2][1] == LINKS["proof"], "Lean proof row: fixed form")
    if formal and len(rows) >= 3:
        count = NUMBERS[len(names)] if len(names) < len(NUMBERS) else str(len(names))
        noun = "theorem" if len(names) == 1 else "theorems"
        check(rows[1][1] == f"{count} {noun}{LINKS['statement']}", f"Lean statement row: \"{count} {noun}…\"")
        check(rows[2][1] == LINKS["proof_formal"], "Lean proof row: fixed form")
    check(lemmas is not None, f"{first.lower()}-to-Lean table present")
    if lemmas:
        proofs = all(r[2] in ("proved", "proved, with the certificate", "paper only") for r in lemmas)
        check(proofs, "Proof column: proved, proved, with the certificate, or paper only")
        check(all((r[1] == "none") == (r[2] == "paper only") for r in lemmas), "paper-only rows have no Lean file")
        check((formal or lemmas[-1][0].startswith("Theorem")) and ("`lean/Solution.lean`" in lemmas[-1][1] or partial),
              "main theorem last, with lean/Solution.lean" + (", or paper only in a partial formalization" if partial
                                                               else ""))
        paths = [p for r in lemmas for p in re.findall(r"`(lean/[^`]+\.lean)`", r[1])]
        missing = [p for p in paths if p not in files]
        check(not missing, f"every Lean file in the table exists: missing {missing or 'none'}")
    check(LINKS["supporting"] in status, "closing line on supporting facts")

    main = sec["Main results"].strip().splitlines()
    space = names[0].rsplit(".", 1)[0]
    lead = (f"Stated in [lean/Challenge.lean](lean/Challenge.lean), namespace `{space}`; "
            "one line for each theorem Comparator checks.")
    check(bool(main) and main[0] == lead, "Main results lead line names the namespace")
    bullets = re.findall(r"^- `([^`]+)`:", sec["Main results"], flags=re.M)
    short = sorted(n.rsplit(".", 1)[1] for n in names)
    check(sorted(bullets) == short, f"one bullet per Comparator theorem: {bullets}")

    how = " ".join(sec["How to check it"].split())
    challenge = (ROOT / "lean/Challenge.lean").read_text()
    code, total = lean_code_lines(challenge), len(challenge.splitlines())
    m = re.search(r"`lean/Challenge\.lean` is the only file to trust: (\d+) lines of Lean code \((\d+) with "
                  r"comments\) that .+?\. Everything else is checked by machine:", how)
    check(bool(m) and (int(m.group(1)), int(m.group(2))) == (code, total),
          f"trust sentence gives {code} lines of code ({total} with comments)")
    block = [ln.strip() for ln in sec["How to check it"].splitlines() if ln.startswith("    ")]
    commands = [ln.split("#")[0].strip() for ln in block]
    check(commands[:4] == COMMANDS and all("#" in ln for ln in block),
          "the four commands, in order, each with its comment")
    check(len(block) >= 4 and "# must reject" in block[3], "negative control says what it must reject")
    checker = any(f.startswith("support/") and f != "support/README.md" for f in files)
    check(len(commands) == 4 or (checker and len(commands) == 5), "a fifth command only for a checker in support/")
    check(LINKS["checks"] in how, "line pointing to scripts/checks/")

    ver = sec["Verification"]
    check(LINKS["verification"] in " ".join(ver.split()), "Verification lead line")
    runs = table(ver, "| Revision | Toolchain | Build | Boundary check | Comparator | Negative control | Date |")
    check(bool(runs), "Verification table with the seven columns")
    toolchain = (ROOT / "lean-toolchain").read_text().strip().split(":")[-1]
    for r in runs or []:
        if r[0].startswith("Palomar"):
            continue
        commit = r[0].split()[0]
        known = re.fullmatch(r"[0-9a-f]{7,40}", commit) and git("cat-file", "-e", commit + "^{commit}").returncode == 0
        check(bool(known), f"run revision {commit} is a commit here")
        check(r[1] == toolchain, f"run toolchain {r[1]} matches lean-toolchain")
        check(bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", r[6])), f"run date {r[6]}")
        check("jobs" in r[2] and r[3].startswith("passed") and "passed" in r[4] and "rejected" in r[5],
              f"run {commit}: build, boundary, Comparator and negative-control cells report their results")
        check((ROOT / "verification" / f"{r[6]}-{commit[:7]}" / "run.json").exists(),
              f"run {commit}: records in verification/{r[6]}-{commit[:7]}/")
    m = re.search(r"No Lean source, Lake file, toolchain, Comparator configuration or check script has changed since "
                  r"([0-9a-f]{7,40}), so its runs cover every later commit\.", " ".join(ver.split()))
    check(bool(m), "closing sentence names the commit")
    if m:
        changed = git("diff", "--name-only", m.group(1), "--", *COVERED, *UNCOVERED).stdout.split()
        check(not changed, f"nothing covered has changed since {m.group(1)}: {changed or 'none'}")

    if formal:
        att = " ".join(sec["Attribution and audience"].split())
        check(bool(re.match(r"^The theorem is .+?'s \(.+?\); this repository adds a Lean proof", att)),
              "Attribution opens with the theorem's author and source")
        notes = yaml_folded((ROOT / "formalization.yaml").read_text(), "automation", "notes")
        said = re.search(r"([A-Z][^.]*? formalizes it in Lean\. .*?has not been examined in depth by human experts\.)", att)
        check(bool(said) and said.group(1) in notes, "AI disclosure, word for word as in automation.notes")
        check("The Lean proof is for readers who know " in att, "audience sentence")
        check(sec["License"].strip().startswith(LINKS["license"]), "License line")
        return
    nov = " ".join(sec["Novelty and audience"].split())
    if not template:
        tag = ident.split("-", 1)[1]
        check(nov.startswith(f"Before this proof the catalog listed {tag} as partially resolved; "),
              "Novelty opens with the catalog's status before and after")
        notes = yaml_folded((ROOT / "formalization.yaml").read_text(), "automation", "notes")
        said = re.search(r"([A-Z][^.]*? constructs the proof\. .*?the novelty of its ideas has not been established\.)", nov)
        check(bool(said) and said.group(1) in notes, "AI disclosure, word for word as in automation.notes")
        check("The paper is for readers who know " in nov, "audience sentence")
    check(sec["License"].strip().startswith(LINKS["license"]), "License line")


def main():
    files = tracked()
    text = (ROOT / "README.md").read_text()
    template = strip_comments(text).splitlines()[0].strip() == "# math"
    if WRITE_PAPER_PAGE:
        if not template and not re.match(r"^[A-Z]+-[A-Z]{2}-\d{2}", ROOT.name):
            print("--write-paper-readme runs only in a result repository or the template")
            return 1
        write_paper_page(files)
        return 0
    if MANIFEST_VERSION:
        if not template:
            print("--write-manifest runs only in the template")
            return 1
        write_manifest(MANIFEST_VERSION)
        return 0
    m = re.match(r"^([A-Z]+)-([A-Z]{2}-\d{2})", ROOT.name)
    ident = f"{m.group(1)}-{m.group(2)}" if m else ROOT.name
    catalog = CATALOGS.get(m.group(1), m.group(1)) if m else ""
    formal = not template and not m
    profile = "template" if template else "formalization" if formal else "result"
    layout(files, template, formal)
    machinery(profile)
    lake(profile, ident)
    comparator_and_yaml()
    blueprint(formal)
    reviews_index(files, profile)
    if profile == "result":
        front_matter()
    if profile in ("result", "template"):
        paper_readme(files)
    evidence(files)
    readme(text, files, template, ident, catalog, formal)
    print(f"{len(failures)} failed" if failures else "all records checks pass")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
