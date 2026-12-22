#!/usr/bin/env python3
"""Vector copy of the old AWK Media logo: the script "AWK Media", black on white (Canva, April 2025).

Antek, 22.12.2026: back to the old logo. Its only source is a raster, zrodlo-awk-media.png (2560x1440: the script
line and, under it, "SOCIAL MEDIA MARKETING AGENCY"). This script traces the script line only and writes:
    awk-media.svg   the whole word mark "AWK Media"
    awk.svg         "AWK" alone, for square icons where the whole word mark would be unreadable
Run from the repository root:  python _strona/logo/trace.py      (needs opencv-python and numpy)
_strona/media.py builds the served files (logo-awk.svg, logo-awk-white.svg, icons, logo.png, OG images) from them.
"""
from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
SRC = HERE / "zrodlo-awk-media.png"
BAND = (520, 760)  # rows of the script line; the tagline starts at row 798
UP = 4             # upscale before thresholding, for smoother outlines
EPS = 0.9          # outline simplification, in upscaled pixels (0.22 px of the source)
AWK_MAX_X = 500    # shapes that start left of this x (traced units) belong to "AWK"


def trace() -> tuple[list[dict], float, float]:
    gray = cv2.cvtColor(cv2.imread(str(SRC), cv2.IMREAD_UNCHANGED)[:, :, :3], cv2.COLOR_BGR2GRAY)
    band = gray[BAND[0]:BAND[1], :]
    cols = np.where((band < 128).any(axis=0))[0]
    crop = band[:, int(cols.min()) - 10:int(cols.max()) + 10]
    big = cv2.resize(crop, None, fx=UP, fy=UP, interpolation=cv2.INTER_CUBIC)
    _, bw = cv2.threshold(big, 128, 255, cv2.THRESH_BINARY_INV)
    contours, _ = cv2.findContours(bw, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    shapes = []
    for c in contours:
        if cv2.contourArea(c) < 4 * UP * UP:  # specks
            continue
        pts = cv2.approxPolyDP(c, EPS, True)[:, 0, :].astype(float) / UP
        shapes.append({"pts": pts, "x0": cv2.boundingRect(c)[0] / UP})
    allpts = np.concatenate([s["pts"] for s in shapes])
    lo, hi = allpts.min(axis=0), allpts.max(axis=0)
    for s in shapes:
        s["pts"] = s["pts"] - lo
        s["x0"] -= lo[0]
    return shapes, round(float(hi[0] - lo[0]), 2), round(float(hi[1] - lo[1]), 2)


def svg(shapes: list[dict], w: float, h: float) -> str:
    d = "".join("M" + " ".join(f"{round(x, 2):g} {round(y, 2):g}" for x, y in s["pts"]) + "Z" for s in shapes)
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w:g} {h:g}"><path fill-rule="evenodd" d="{d}"/></svg>\n'


def main() -> None:
    shapes, w, h = trace()
    (HERE / "awk-media.svg").write_text(svg(shapes, w, h), encoding="utf-8", newline="\n")
    awk = [s for s in shapes if s["x0"] < AWK_MAX_X]
    awk_w = round(float(max(s["pts"][:, 0].max() for s in awk)), 2)
    (HERE / "awk.svg").write_text(svg(awk, awk_w, h), encoding="utf-8", newline="\n")
    print(f"awk-media.svg {w:g}x{h:g}, {len(shapes)} shapes; awk.svg {awk_w:g}x{h:g}, {len(awk)} shapes")


if __name__ == "__main__":
    main()
