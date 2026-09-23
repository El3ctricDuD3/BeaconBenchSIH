"""Render the technical report to a paginated PDF and report the page count.

    python docs/page_count.py

TASK-C3 requires a rendered page count inside 10 to 15. No PDF toolchain (pandoc, LaTeX,
wkhtmltopdf) is installed and adding one is not worth a dependency argument, so this lays the
document out with Pillow, which is already an allowed dependency, and saves a real multi-page
PDF. Pillow measures the actual glyph advances of the font it carries inside itself, so the line
breaks and therefore the page count are measured rather than assumed, and are the same on every
machine with the same Pillow.

This is a faithful paginator, not a typesetter. It renders headings, paragraphs, lists,
tables and code blocks at A4 with the geometry printed below. A LaTeX build would differ by a
page either way; the point is a defensible number a reviewer can reproduce, not a typeset
artefact.

Output: docs/out/technical-report.pdf (gitignored, like every generated artefact).
"""

import argparse
import re
import sys
from pathlib import Path

import PIL
from PIL import Image, ImageDraw, ImageFont, features

ROOT = Path(__file__).resolve().parent.parent
REPORT = ROOT / "docs" / "technical-report.md"
OUTDIR = ROOT / "docs" / "out"

# A4 at 96 DPI, 20 mm margins. Printed with the result so the number can be checked.
DPI = 96
PAGE_W, PAGE_H = int(8.27 * DPI), int(11.69 * DPI)
MARGIN = int(0.787 * DPI)
BODY_W = PAGE_W - 2 * MARGIN
BODY_PT = 10.5
LEADING = 1.35

# Heading point sizes by level, and the space above each.
H_PT = {1: 19, 2: 15, 3: 12.5, 4: 11}
H_SPACE_ABOVE = {1: 0, 2: 16, 3: 11, 4: 8}

# One font, the same on every machine: the Aileron Regular that Pillow carries inside itself.
# This was a list of system fonts tried in turn, DejaVu first. Windows has no DejaVu and fell
# through to Segoe UI, 15 pages; Ubuntu has it, and DejaVu is wider, 19 pages for the same
# report. So the count depended on the machine, and CI's run of this script failed while every
# Windows run passed. `kind` is kept for the callers but no longer picks a face: only glyph
# widths move line breaks, headings rarely wrap, and code lines never do.
_cache = {}


def font(kind, pt):
    key = round(pt, 1)
    if key not in _cache:
        # Checked first: given a size, load_default() goes straight to FreeType and, on a
        # build without it, raises an ImportError of its own before any later check could run.
        if not features.check("freetype2"):
            raise SystemExit("this Pillow was built without FreeType, so it has no scalable "
                             "font to measure with and any page count would be meaningless")
        _cache[key] = ImageFont.load_default(size=int(round(pt * DPI / 72.0)))
    return _cache[key]


def strip_md(s):
    """Inline markup contributes no width of its own once rendered."""
    s = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", s)     # links
    s = re.sub(r"\*\*\*(.+?)\*\*\*", r"\1", s)
    s = re.sub(r"\*\*(.+?)\*\*", r"\1", s)
    s = re.sub(r"(?<!\w)\*(.+?)\*(?!\w)", r"\1", s)
    s = re.sub(r"`([^`]*)`", r"\1", s)
    return s


def wrap(text, f, width):
    """Greedy wrap using real glyph advances. Returns a list of lines."""
    words, lines, cur = text.split(), [], ""
    for w in words:
        trial = f"{cur} {w}".strip()
        if f.getlength(trial) <= width or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)
    return lines or [""]


def blocks(md):
    """Yield (kind, payload) for each renderable block, in order."""
    lines, i, in_code = md.splitlines(), 0, False
    while i < len(lines):
        raw = lines[i]
        s = raw.strip()
        if s.startswith("```"):
            in_code = not in_code
            i += 1
            continue
        if in_code:
            yield ("code", raw)
            i += 1
            continue
        if not s:
            yield ("gap", None)
        elif s.startswith("|"):
            # a table row; the separator row renders as a rule, not as text
            yield ("rule", None) if set(s) <= set("|-: ") else ("row", s)
        elif re.match(r"^(-{3,}|_{3,})$", s):
            yield ("rule", None)
        elif s.startswith("#"):
            lvl = len(s) - len(s.lstrip("#"))
            yield ("h", (min(lvl, 4), strip_md(s.lstrip("#").strip())))
        elif re.match(r"^([-*]|\d+\.)\s+", s):
            yield ("li", strip_md(re.sub(r"^([-*]|\d+\.)\s+", "", s)))
        elif s.startswith(">"):
            yield ("li", strip_md(s.lstrip("> ")))
        else:
            yield ("p", strip_md(s))
        i += 1


def layout(md, write_pdf=True):
    """Paginate, optionally rendering. Returns the page count."""
    pages, img, d, y = [], None, None, 0

    def new_page():
        nonlocal img, d, y
        if img is not None:
            pages.append(img)
        img = Image.new("RGB", (PAGE_W, PAGE_H), "white")
        d = ImageDraw.Draw(img)
        y = MARGIN

    def room(h):
        return y + h <= PAGE_H - MARGIN

    new_page()
    body, mono = font("regular", BODY_PT), font("mono", BODY_PT - 1.5)
    prev_gap = True

    for kind, payload in blocks(md):
        if kind == "gap":
            if not prev_gap:
                y += int(BODY_PT * DPI / 72.0 * 0.5)
            prev_gap = True
            continue
        prev_gap = False

        if kind == "h":
            lvl, text = payload
            f = font("bold", H_PT[lvl])
            lh = int(H_PT[lvl] * DPI / 72.0 * LEADING)
            ls = wrap(text, f, BODY_W)
            need = H_SPACE_ABOVE[lvl] + lh * len(ls)
            # never leave a heading stranded at the foot of a page
            if not room(need + lh):
                new_page()
            else:
                y += H_SPACE_ABOVE[lvl]
            for ln in ls:
                d.text((MARGIN, y), ln, font=f, fill="black")
                y += lh
            y += int(lh * 0.25)
            continue

        if kind == "rule":
            if not room(8):
                new_page()
            d.line([(MARGIN, y + 3), (PAGE_W - MARGIN, y + 3)], fill=(180, 180, 180), width=1)
            y += 8
            continue

        if kind == "code":
            lh = int((BODY_PT - 1.5) * DPI / 72.0 * 1.25)
            if not room(lh):
                new_page()
            d.text((MARGIN + 8, y), payload[:200], font=mono, fill=(40, 40, 40))
            y += lh
            continue

        if kind == "row":
            # Table rows WRAP. An earlier version clipped them to the measure, which lost
            # the end of every long Appendix A row and, worse, understated the page count:
            # a clipped row occupies one line where a real render takes two or three. The
            # page count is the number this script exists to produce, so the layout must
            # not be the thing that shortens it.
            lh = int((BODY_PT - 1) * DPI / 72.0 * 1.3)
            f = font("regular", BODY_PT - 1)
            cells = [strip_md(c.strip()) for c in payload.strip("|").split("|")]
            for ln in wrap("  ".join(c for c in cells if c), f, BODY_W):
                if not room(lh):
                    new_page()
                d.text((MARGIN, y), ln, font=f, fill="black")
                y += lh
            continue

        indent = 14 if kind == "li" else 0
        lh = int(BODY_PT * DPI / 72.0 * LEADING)
        for ln in wrap(payload, body, BODY_W - indent):
            if not room(lh):
                new_page()
            d.text((MARGIN + indent, y), ln, font=body, fill="black")
            y += lh

    pages.append(img)

    if write_pdf:
        OUTDIR.mkdir(parents=True, exist_ok=True)
        out = OUTDIR / "technical-report.pdf"
        pages[0].save(out, "PDF", resolution=DPI, save_all=True, append_images=pages[1:])
        print(f"wrote {out}")
    return len(pages)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--min", type=int, default=10)
    ap.add_argument("--max", type=int, default=15)
    ap.add_argument("--no-pdf", action="store_true")
    a = ap.parse_args()

    if not REPORT.exists():
        print(f"FAIL  {REPORT} does not exist")
        return 1
    md = REPORT.read_text(encoding="utf-8")
    n = layout(md, write_pdf=not a.no_pdf)
    # The provenance appendices are this project's own apparatus, not one of ISRO's eight
    # sections. Both counts are printed so nobody has to take on trust which one is being
    # gated. The gate uses the FULL document, which is the conservative choice.
    sections = layout(md.split("## Appendix A", 1)[0], write_pdf=False)

    words = len(strip_md(md).split())
    print(f"\ngeometry: A4 at {DPI} DPI, {PAGE_W}x{PAGE_H} px, {MARGIN} px margins")
    print(f"body:     {BODY_PT} pt, {LEADING} leading, {BODY_W} px measure")
    print(f"font:     {' '.join(font('regular', BODY_PT).getname())}, built into Pillow "
          f"{PIL.__version__}, FreeType {features.version('freetype2')}")
    print(f"words:    {words}")
    print(f"\nISRO sections 1-8:   {sections} pages")
    print(f"appendices A and B:  {n - sections} pages")
    print(f"\nrendered page count: {n}   (required {a.min} to {a.max} inclusive, "
          f"gated on the full document)")
    if not a.min <= n <= a.max:
        print(f"RESULT: FAIL  ({n} pages is outside {a.min} to {a.max})")
        return 1
    print("RESULT: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
