#!/usr/bin/env python3
"""Draw the Service charge payment map (PNG + PDF) from the statement data in index.html.
Usage: python3 tools/make_map_pdf.py OUT_DIR
Colours: purple = living/building but never paid; grey = not living or building and nothing paid; red = 5+ months unpaid; yellow = 1-4 unpaid;
green = up to date (all due months to the current month covered). Not-charged plots are left uncoloured. Needs receipts-r5m8xw/nav.jpg + navp.json (public base map)."""
import datetime as dt, json, os, re, sys
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
D = json.loads(re.search(r"const D=(\{.*?\});\s*\n", open(os.path.join(ROOT, "index.html")).read(), re.S).group(1))
POLY = json.load(open(os.path.join(ROOT, "receipts-r5m8xw", "navp.json")))
base = Image.open(os.path.join(ROOT, "receipts-r5m8xw", "nav.jpg")).convert("RGB")
NOT_CHARGED = {"1", "106", "148", "156", "194", "262"}   # communal plots and 262 (N/A): not charged, not shown
COL = {"never": (74, 20, 140), "red": (192, 57, 43), "yellow": (241, 196, 15), "green": (30, 132, 73)}
MN = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

def classify():
    t = dt.date.today(); NC = min(20, (t.year - 2025) * 12 + t.month - 4 - (0 if t.day >= 6 else 1))  # months due: May 25 = 1; a month is due from the 6th
    out, counts = {}, dict.fromkeys(list(COL) + ["idle"], 0)
    for k, v in D["V"].items():
        st = D["U"][k][1]; nd = v.get("nd", 0)
        paid = any(v["cov"][i] for i in range(nd, NC)) or v["credit"] > 0 or any(v["rec"])
        if k in NOT_CHARGED: continue
        if st not in ("Resident", "Building") and not paid:    # not living/building and nothing paid: left as the base map (grey), counted for the legend
            counts["idle"] += sum(1 for q in k.split("-") if q in POLY)
            continue
        un = sum(1 for i in range(nd, NC) if not v["cov"][i])
        c = "never" if not paid else "red" if un >= 5 else "yellow" if un >= 1 else "green"
        for p in k.split("-"):
            if p not in POLY: print("no polygon for plot", p); continue
            out[p] = (c, {"Resident": "R", "Building": "B"}.get(st, ""))
            counts[c] += 1
    return out, counts

def font(sz): return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", sz)

import numpy as np
from scipy.ndimage import distance_transform_edt

def label_spot(poly):
    """Point deepest inside the plot (pole of inaccessibility) and its depth in px. The plain
    average of the vertices is pulled sideways by repeated points, which misplaced small plots."""
    pts = [tuple(q) for q in poly]
    xs, ys = [q[0] for q in pts], [q[1] for q in pts]
    x0, y0 = int(min(xs)) - 2, int(min(ys)) - 2
    w, h = int(max(xs)) - x0 + 3, int(max(ys)) - y0 + 3
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).polygon([(x - x0, y - y0) for x, y in pts], fill=1)
    dist = distance_transform_edt(np.array(m))
    iy, ix = np.unravel_index(np.argmax(dist), dist.shape)
    return ix + x0, iy + y0, float(dist[iy, ix])

def draw_label(d, poly, text, letter, fg):
    cx, cy, depth = label_spot(poly)
    size = int(max(12, min(25, 2 * depth * 0.85 / (0.68 * len(text)))))
    if letter:
        d.text((cx, cy - size * 0.45), text, font=font(size), fill=fg, anchor="mm", stroke_width=0)
        d.text((cx, cy + size * 0.55), letter, font=font(max(12, int(size * 0.84))), fill=fg, anchor="mm")
    else:
        d.text((cx, cy), text, font=font(size), fill=fg, anchor="mm")

def main(outdir):
    cls, counts = classify()
    last = dt.datetime.strptime(max(p[0] for p in D["P"]), "%Y-%m-%d")
    due = last if last.day > 5 else last - __import__('datetime').timedelta(days=last.day)  # a month is due only after the 5th
    over = Image.new("RGBA", base.size, (0, 0, 0, 0)); d = ImageDraw.Draw(over)
    for p, (c, letter) in cls.items():
        d.polygon([tuple(q) for q in POLY[p]], fill=COL[c] + (235,), outline=(60, 30, 25, 255), width=2)
    img = Image.alpha_composite(base.convert("RGBA"), over); d = ImageDraw.Draw(img)
    for p, (c, letter) in cls.items():
        fg = (0, 0, 0) if c == "yellow" else (255, 255, 255)
        draw_label(d, POLY[p], p, letter, fg)
    # hide the "CO-ORDINATES" note and draw the legend there
    d.rectangle([1240, 2185, 2255, 2515], outline=(0, 0, 0), width=3, fill=(255, 255, 255, 255))
    lab = [("never", "Living or building, never paid: %d plots"), ("red", "5 or more months unpaid: %d plots"),
           ("yellow", "1 to 4 months unpaid: %d plots"),
           ("green", "Up to date (paid to %s'%s): %%d plots" % (MN[due.month - 1], str(due.year)[2:]))]
    y = 2198
    for c, t in lab:
        d.rectangle([1270, y, 1315, y + 42], fill=COL[c], outline=(0, 0, 0), width=2)
        d.text((1340, y + 21), t % counts[c], font=font(33), fill=(0, 0, 0), anchor="lm"); y += 58
    d.rectangle([1270, y, 1315, y + 42], fill=(226, 239, 222), outline=(0, 0, 0), width=2)
    d.text((1340, y + 21), "Not living or building, nothing paid: %d plots" % counts["idle"], font=font(33), fill=(0, 0, 0), anchor="lm"); y += 58
    d.text((1270, y + 8), "R = living here   B = building", font=font(28), fill=(0, 0, 0), anchor="lm")
    head = Image.new("RGBA", (img.width, 190), (255, 255, 255, 255)); h = ImageDraw.Draw(head)
    h.text((60, 80), "Zaria Village: Service charge payment map", font=font(74), fill=(0, 0, 0), anchor="lm")
    h.text((60, 148), "May 2025 to %s %d, position at %d %s %d" % (MN[due.month - 1], due.year, last.day, MN[last.month - 1], last.year),
           font=font(36), fill=(80, 80, 80), anchor="lm")
    final = Image.new("RGB", (img.width, img.height + 190), "white")
    final.paste(head.convert("RGB"), (0, 0)); final.paste(img.convert("RGB"), (0, 190))
    os.makedirs(outdir, exist_ok=True)
    name = "Zaria_Payment_Map_%d%s%d" % (last.day, MN[last.month - 1], last.year)
    final.save(os.path.join(outdir, name + ".png"))
    final.save(os.path.join(outdir, name + ".pdf"), resolution=200)
    print(name, counts)

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else ".")
