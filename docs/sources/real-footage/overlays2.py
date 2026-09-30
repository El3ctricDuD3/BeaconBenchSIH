"""Six-frame look sheet per clip: full frame (gamma lifted) with the tracked mark, plus a 128 px native crop around the mark.
Ring = tracker's track position (only when locked). Cyan tick = the independent brightest-blob centroid (analyze2.py)."""
import csv, sys
from pathlib import Path
import numpy as np
import av
from PIL import Image, ImageDraw, ImageFont

OUT = Path(r"C:\Users\toshn\sih-2026\real-footage\out")
CLIPS = Path(r"C:\Users\toshn\sih-2026\real-footage\clips")
RF = Path(r"C:\Users\toshn\sih-2026\_rf\reporting\out")
PICK = {
    "clip1": [45, 240, 660, 735, 753, 1036],
    "clip2": [45, 209, 654, 720, 763, 1000],
    "clip3": [45, 300, 564, 615, 900, 1065],
    "clip4": [45, 450, 500, 570, 900, 1050],
}
F = ImageFont.load_default(size=15)


def panel(rgb, row, blob, lab):
    H, W = rgb.shape[:2]
    a = (255.0 * (rgb / 255.0) ** 0.6).astype(np.uint8)
    thumb = Image.fromarray(a).resize((480, 270), Image.BILINEAR)
    d = ImageDraw.Draw(thumb)
    k = 480 / W
    locked = row["locked"] == "1"
    if locked:
        tx, ty = float(row["track_x_px"]), float(row["track_y_px"])
        d.ellipse([tx * k - 8, ty * k - 8, tx * k + 8, ty * k + 8], outline=(255, 40, 40), width=2)
        cx, cy = tx, ty
    else:
        cx, cy = blob
    bx, by = blob
    d.line([bx * k - 12, by * k, bx * k - 8, by * k], fill=(0, 255, 255), width=1)
    d.line([bx * k + 8, by * k, bx * k + 12, by * k], fill=(0, 255, 255), width=1)
    cxi, cyi = int(round(cx)), int(round(cy))
    x0, y0 = min(max(cxi - 64, 0), W - 128), min(max(cyi - 64, 0), H - 128)
    crop = Image.fromarray(a[y0:y0 + 128, x0:x0 + 128]).resize((320, 320), Image.NEAREST)
    dc = ImageDraw.Draw(crop)
    if locked:
        px, py = (tx - x0) * 2.5, (ty - y0) * 2.5
        dc.ellipse([px - 30, py - 30, px + 30, py + 30], outline=(255, 40, 40), width=2)
    p = Image.new("RGB", (800, 340), (25, 25, 25))
    p.paste(thumb, (0, 25))
    p.paste(crop, (480, 20))
    ImageDraw.Draw(p).text((4, 4), lab, fill=(255, 255, 0), font=F)
    return p


def main(clip):
    tr = list(csv.DictReader(open(RF / f"frames_{clip}.csv")))
    me = list(csv.DictReader(open(OUT / f"{clip}_metrics.csv")))
    want = set(PICK[clip])
    panels = {}
    with av.open(str(CLIPS / f"{clip}.mov")) as c:
        st = c.streams.video[0]
        for i, fr in enumerate(c.decode(st)):
            if i in want:
                rgb = fr.to_ndarray(format="rgb24")
                r, m = tr[i], me[i]
                blob = (float(m["blob_x"]), float(m["blob_y"]))
                tx = float(r["track_x_px"]) if r["track_x_px"] else float("nan")
                ty = float(r["track_y_px"]) if r["track_y_px"] else float("nan")
                dd = float(np.hypot(tx - blob[0], ty - blob[1]))
                lab = (f"{clip} f{i} t={float(r['time_s']):.2f}s locked={r['locked']} max={m['max']} "
                       f"track=({tx:.0f},{ty:.0f}) blob=({blob[0]:.0f},{blob[1]:.0f}) d={dd:.0f}px")
                panels[i] = panel(rgb, r, blob, lab)
            if i >= max(want):
                break
    sheet = Image.new("RGB", (1600, 340 * 3), (0, 0, 0))
    for k, i in enumerate(PICK[clip]):
        sheet.paste(panels[i], ((k % 2) * 800, (k // 2) * 340))
    p = OUT / f"{clip}_look.jpg"
    sheet.save(p, quality=90)
    print("saved", p)


if __name__ == "__main__":
    for clip in sys.argv[1:] or PICK:
        main(clip)
