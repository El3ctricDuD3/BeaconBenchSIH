"""The freeze pass as a script: TASK-C10 part 2, checklist K4.

    python docs/submission/check_freeze.py
    python docs/submission/check_freeze.py --self-test

At whatever commit it runs on, it checks:

1. every number in the deck (slide text and chart values) and in the three portal text blocks
   of `SUBMISSION-TEXT.md` has a row in `FREEZE-TABLE.md`, either as a traced measurement or
   as a listed non-measurement (a slide number, an identifier, a year);
2. every traced measurement's `file:line` exists and that line holds the number, allowing for
   rounding and for a fraction quoted as a percentage;
3. the mechanical K4 items: 6 slides; the template's headings kept; at most 150 words on each
   content slide, counted exactly as TASK-C10's command counts them; the PDF under 10 MB with
   6 pages; each text block inside its character cap, counted as `SUBMISSION-TEXT.md`'s own
   command counts it; ASCII only.

It does not see numbers written as words ("one in nine") or drawn inside images, so the
table lists those by hand, and it does not check that the PDF was exported after the last
change to the deck. Nor can it tell that a number means what its key says: a row is only as
right as the person who traced it.

stdlib only.
"""

import posixpath
import re
import sys
import zipfile
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
SUBMISSION = ROOT / "docs" / "submission"
DECK = SUBMISSION / "SIH2026-IDEA-PS26169-BeaconBench-national.pptx"
TEMPLATE = SUBMISSION / "SIH2026-IDEA-Presentation-Format.pptx"
PDF = SUBMISSION / "national-draft.pdf"
TEXT = SUBMISSION / "SUBMISSION-TEXT.md"
TABLE = SUBMISSION / "FREEZE-TABLE.md"

SLIDES = 6
WORDS_PER_SLIDE = 150
PDF_MAX_BYTES = 10 * 1024 * 1024
BLOCKS = {"title": 100, "abstract": 10_000, "description": 50_000}

# Template text the template itself asks to be replaced, so the deck is not expected to keep it.
REPLACED = {
    "IDEA TITLE": "the title placeholder; title A goes there",
    "Your Team Name": "the team name goes there",
    "@SIH Idea submission- Template": "the footer, without the template's own label",
    "PS Category- Software/Hardware": "one category is chosen: Software",
}

A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
C = "{http://schemas.openxmlformats.org/drawingml/2006/chart}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"

# A number as the deck and the text write it, sign included: -0.55 or 3,479 or 89.2 or 1e-14.
# Never the digits inside a word or an identifier (A11, Cn2, H.264, Mastaadmi6), and a hyphen
# that joins a word to digits (Performance-1) is not a minus sign.
NUMBER = re.compile(r"(?<![\w.])[-−]?\d+(?:,\d{3})*(?:\.\d+)?(?:[eE][-+]?\d+)?(?![\w])")
# Any number in a source file, where JSON may write -0.3 or 3.2e-05 and prose 16,000.
FOUND = re.compile(r"-?\d+(?:,\d{3})*(?:\.\d+)?(?:[eE][-+]?\d+)?")
ROW = re.compile(r"^\|(.+)\|\s*$")


def plain(token):
    return token.replace(",", "").replace("−", "-")


def numbers(text):
    return {plain(m.group()) for m in NUMBER.finditer(text)}


def matches(quoted, found, percent):
    """True if `found`, rounded to the places `quoted` shows, is `quoted` (or is x100 of it)."""
    q = Decimal(plain(quoted))
    places = Decimal(1).scaleb(q.as_tuple().exponent)
    for scale in (1, 100) if percent else (1,):
        try:
            if (Decimal(plain(found)) * scale).quantize(places, rounding=ROUND_HALF_UP) == q:
                return True
        except InvalidOperation:  # too many digits at those places: a long ID, not this number
            continue
    return False


def slides(path):
    """Each slide in presentation order, as (slide XML, [its charts' XML])."""
    with zipfile.ZipFile(path) as z:
        def rels(part):
            return {r.get("Id"): r.get("Target") for r in ET.fromstring(z.read(part))}
        order = rels("ppt/_rels/presentation.xml.rels")
        out = []
        for sid in ET.fromstring(z.read("ppt/presentation.xml")).find(P + "sldIdLst"):
            part = "ppt/" + order[sid.get(R + "id")]
            folder, name = part.rsplit("/", 1)
            charts = [ET.fromstring(z.read(posixpath.normpath(f"{folder}/{target}")))
                      for target in rels(f"{folder}/_rels/{name}.rels").values()
                      if "/charts/" in f"/{target}"]
            out.append((ET.fromstring(z.read(part)), charts))
        return out


def paragraphs(root):
    return ["".join(t.text or "" for t in p.iter(A + "t")) for p in root.iter(A + "p")]


def slide_text(slide, charts):
    lines = paragraphs(slide)
    for chart in charts:
        lines += paragraphs(chart) + [v.text or "" for v in chart.iter(C + "v")]
    return "\n".join(lines)


def words(slide):
    """TASK-C10's count: words in the runs of top-level text boxes, as python-pptx sees them."""
    tree = slide.find(P + "cSld").find(P + "spTree")
    return sum(len((run.findtext(A + "t") or "").split())
               for shape in tree.findall(P + "sp") for body in shape.findall(P + "txBody")
               for para in body.findall(A + "p") for run in para.findall(A + "r"))


def text_blocks():
    """The three portal blocks, exactly as SUBMISSION-TEXT.md's own counting command takes them."""
    parts = TEXT.read_text(encoding="utf-8").split("`" * 3)[1::2]
    return dict(zip(BLOCKS, [b[1:-1] for b in parts if b[0] == "\n"]))


def table():
    """(traced rows, non-measurement rows) from FREEZE-TABLE.md's two tables."""
    traced, exempt, current = [], [], None
    for line in TABLE.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            current = {"## Traced": traced, "## Not measurements": exempt}.get(line.split(":")[0])
            continue
        m = ROW.match(line.strip())
        if current is None or not m or set(line) <= set("|-: "):
            continue
        cells = [c.strip() for c in m.group(1).split("|")]
        if cells[0] in ("key", "number"):
            continue
        current.append(cells)
    return traced, exempt


def places(cell):
    return {p.strip() for p in re.split(r"[;,]", cell) if p.strip()}


def main():
    problems = []

    deck = slides(DECK)
    where = {f"slide {i}": slide_text(s, c) for i, (s, c) in enumerate(deck, 1)}
    blocks = text_blocks()
    where.update(blocks)
    # TASK-A54: the demo video's captions and narration, as its build writes them
    video_script = SUBMISSION / "VIDEO-SCRIPT.md"
    if video_script.is_file():
        where["demo video"] = video_script.read_text(encoding="utf-8")
    else:
        problems.append(f"{video_script.relative_to(ROOT)} is missing: the demo video's numbers cannot be checked")

    # 3. Mechanical items first, so a broken file is reported before its numbers.
    if len(deck) != SLIDES:
        problems.append(f"deck has {len(deck)} slides, not {SLIDES}")
    for i, ((kept, _), (ours, _)) in enumerate(zip(slides(TEMPLATE), deck), 1):
        have = [p.strip() for p in paragraphs(ours)]
        for heading in (h.strip() for h in paragraphs(kept)):
            if heading and heading not in REPLACED and not any(heading in p for p in have):
                problems.append(f"slide {i}: the template's heading {heading!r} is gone")
    counts = [words(s) for s, _ in deck[1:]]
    for i, n in enumerate(counts, 2):
        if n > WORDS_PER_SLIDE:
            problems.append(f"slide {i}: {n} words, over {WORDS_PER_SLIDE}")
    pdf = PDF.read_bytes()
    pages = max((int(n) for n in re.findall(rb"/Count\s+(\d+)", pdf)), default=None)
    if len(pdf) >= PDF_MAX_BYTES:
        problems.append(f"PDF is {len(pdf):,} bytes, not under {PDF_MAX_BYTES:,}")
    if pages != SLIDES:
        problems.append(f"PDF page count reads {pages}, not {SLIDES}; open it and count")
    if len(blocks) != len(BLOCKS):
        problems.append(f"found {len(blocks)} text blocks in {TEXT.name}, not {len(BLOCKS)}")
    for name, cap in BLOCKS.items():
        body = blocks.get(name, "")
        if len(body) > cap:
            problems.append(f"{name}: {len(body):,} characters, over {cap:,}")
        if not body.isascii():
            problems.append(f"{name}: characters outside ASCII")

    # 1. Every number quoted somewhere has a row naming that place, and every place a row
    #    names still quotes its number.
    traced, exempt = table()
    rows = [(key, number, places(cell)) for key, number, cell, *_ in traced]
    rows += [(number, number, places(cell)) for number, cell, *_ in exempt]
    covered = {}
    for _, number, at in rows:
        for place in at:
            covered.setdefault(place, set()).update(numbers(number))
    unlisted = 0
    for place, text in where.items():
        for token in sorted(numbers(text) - covered.get(place, set()), key=Decimal):
            problems.append(f"{place} quotes {token}, which has no row naming {place}")
            unlisted += 1
    for label, number, at in rows:
        for place in sorted(at):
            if place not in where:
                problems.append(f"{label}: no place called {place!r}")
            elif numbers(number) and not numbers(number) & numbers(where[place]):
                problems.append(f"{label}: {place} no longer quotes {number}")

    # 2. Every traced row's file:line holds its number.
    keys = set()
    for key, number, _, source, *_ in traced:
        if key in keys:
            problems.append(f"{key}: duplicate key")
        keys.add(key)
        m = re.fullmatch(r"`([^`:]+):(\d+)`", source)
        if not m:
            problems.append(f"{key}: source {source!r} is not `file:line`")
            continue
        path, line = ROOT / m.group(1), int(m.group(2))
        if not path.is_file():
            problems.append(f"{key}: {m.group(1)} does not exist")
            continue
        lines = path.read_text(encoding="utf-8").splitlines()
        if not 1 <= line <= len(lines):
            problems.append(f"{key}: {m.group(1)} has no line {line}")
            continue
        for q in NUMBER.findall(number):
            if not any(matches(q, f, "%" in number) for f in FOUND.findall(lines[line - 1])):
                problems.append(f"{key}: {m.group(1)}:{line} does not hold {q}")

    print(f"slides: {len(deck)}; words on slides 2 to {len(deck)}: {', '.join(map(str, counts))}")
    print(f"PDF: {len(pdf):,} bytes, {pages} pages")
    print("text blocks: " + ", ".join(f"{n} {len(b):,} characters" for n, b in blocks.items()))
    print(f"freeze table: {len(traced)} traced numbers, {len(exempt)} listed as not measurements")
    print(f"numbers quoted without a row: {unlisted}")
    if problems:
        print(f"\n{len(problems)} problem(s):")
        for p in problems:
            print(f"  {p}")
        print("\nRESULT: FAIL")
        return 1
    print("\nEvery quoted number has a row, and every traced row's line holds its number.")
    print("RESULT: PASS")
    return 0


def self_test():
    assert matches("89.2", "0.8917", percent=True)
    assert matches("39.00", "39.0", percent=False)
    assert matches("35.30", "35.3", percent=False)
    assert matches("3,479", "3479", percent=False)
    assert matches("1e-14", "1e-14", percent=False)
    assert matches("7.00", "6.999999999999995", percent=True)
    assert FOUND.findall("0.9970 on 16,000 synthetic patches") == ["0.9970", "16,000"]
    assert not matches("89.2", "0.8917", percent=False)
    assert matches("8.22", "8.215", percent=False)
    assert not matches("449.33", "449.3", percent=False)
    assert not matches("1e-14", "12345678901234567890", percent=True)
    text = "A11 and Cn2 at 1e-14, H.264, 3,479 characters; 42.5% -> 89.2%, 10/10, arXiv:2508.08950."
    assert [m.group() for m in NUMBER.finditer(text)] == \
        ["1e-14", "3,479", "42.5", "89.2", "10", "10", "2508.08950"], NUMBER.findall(text)
    # A sign is part of the number, so a quote flipped to negative is a different number...
    assert numbers("fails at -449.33 px, or −0.55 px") == {"-449.33", "-0.55"}
    assert not matches("-449.33", "449.33", percent=False)
    # ...but a hyphen joining a word to digits is not a sign.
    assert numbers("Benchmark Performance-1, a 14-check gate, 5-20 px") == {"1", "14", "5", "20"}
    print("self-test: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(self_test() if "--self-test" in sys.argv[1:] else main())
