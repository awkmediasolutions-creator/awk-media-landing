#!/usr/bin/env python3
"""Vector copy of the old AWK Media logo: a bold "AWK" over "AWK MEDIA", black on white (Canva, 20.04.2025).

Antek, 22.12.2026: back to the old logo, the file "Untitled design.png" (Canva design DAGlJ6vpwe0, made with Canva's
AI image tool). Its only copy is a 500x500 raster, zrodlo-logo-awk.png, on a light grey radial gradient. This script
traces it and writes:
    awk-media.svg   the whole logo: the "AWK" mark with "AWK MEDIA" under it, as in the original
    awk.svg         the "AWK" mark alone, for the square icons, where the small line would be unreadable
Run from the repository root:  python _strona/logo/trace.py      (needs opencv-python and numpy)
_strona/media.py builds the served files (logo-awk.svg, logo-awk-white.svg, icons, logo.png, OG images) from them.
"""
from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
SRC = HERE / "zrodlo-logo-awk.png"
UP = 8         # upscale before thresholding, for smoother outlines
EPS = 1.2      # outline simplification, in upscaled pixels (0.15 px of the source)
BLUR = 1.2     # Gaussian blur of the coverage, in source pixels: irons out the compression noise of the 500 px source
BG_KERNEL = 81 # wider than any stroke: a grey closing with it removes the ink and leaves the background gradient


def coverage() -> np.ndarray:
    """Ink coverage 0..1 per source pixel, with the grey gradient divided out (background = 0, ink = 1)."""
    gray = cv2.cvtColor(cv2.imread(str(SRC), cv2.IMREAD_UNCHANGED)[:, :, :3], cv2.COLOR_BGR2GRAY).astype(np.float32)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (BG_KERNEL, BG_KERNEL))
    bg = cv2.GaussianBlur(cv2.morphologyEx(gray, cv2.MORPH_CLOSE, kernel), (0, 0), 8)
    return np.clip(1 - gray / np.maximum(bg, 1), 0, 1)


def trace() -> tuple[list[dict], float, float]:
    cov = coverage()
    rows = np.where((cov > 0.5).any(axis=1))[0]
    cols = np.where((cov > 0.5).any(axis=0))[0]
    y0, x0 = int(rows.min()) - 8, int(cols.min()) - 8
    crop = cov[y0:int(rows.max()) + 9, x0:int(cols.max()) + 9]
    big = cv2.GaussianBlur(cv2.resize(crop, None, fx=UP, fy=UP, interpolation=cv2.INTER_CUBIC), (0, 0), BLUR * UP)
    bw = (big > 0.5).astype(np.uint8) * 255
    contours, _ = cv2.findContours(bw, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    shapes = []
    for c in contours:
        if cv2.contourArea(c) < 4 * UP * UP:  # specks
            continue
        pts = cv2.approxPolyDP(c, EPS, True)[:, 0, :].astype(float) / UP
        x, y, w, h = cv2.boundingRect(c)
        shapes.append({"pts": pts, "y0": y / UP, "y1": (y + h) / UP})
    allpts = np.concatenate([s["pts"] for s in shapes])
    lo, hi = allpts.min(axis=0), allpts.max(axis=0)
    for s in shapes:
        s["pts"] = s["pts"] - lo
        s["y0"] -= lo[1]
        s["y1"] -= lo[1]
    return shapes, round(float(hi[0] - lo[0]), 2), round(float(hi[1] - lo[1]), 2)


def split(shapes: list[dict]) -> float:
    """y of the gap between the mark and the "AWK MEDIA" line: the widest band no shape covers."""
    spans = sorted((s["y0"], s["y1"]) for s in shapes)
    best, gap_y, reach = 0.0, 0.0, spans[0][1]
    for a, b in spans[1:]:
        if a - reach > best:
            best, gap_y = a - reach, (a + reach) / 2
        reach = max(reach, b)
    return gap_y


def svg(shapes: list[dict], w: float, h: float, dy: float = 0.0, dx: float = 0.0) -> str:
    d = "".join("M" + " ".join(f"{round(x - dx, 2):g} {round(y - dy, 2):g}" for x, y in s["pts"]) + "Z"
                for s in shapes)
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w:g} {h:g}"><path fill-rule="evenodd" d="{d}"/></svg>\n'


def main() -> None:
    shapes, w, h = trace()
    (HERE / "awk-media.svg").write_text(svg(shapes, w, h), encoding="utf-8", newline="\n")
    gap_y = split(shapes)
    mark = [s for s in shapes if s["y1"] < gap_y]
    pts = np.concatenate([s["pts"] for s in mark])
    (mx0, my0), (mx1, my1) = pts.min(axis=0), pts.max(axis=0)
    mw, mh = round(float(mx1 - mx0), 2), round(float(my1 - my0), 2)
    (HERE / "awk.svg").write_text(svg(mark, mw, mh, dy=float(my0), dx=float(mx0)), encoding="utf-8", newline="\n")
    print(f"awk-media.svg {w:g}x{h:g}, {len(shapes)} shapes; awk.svg {mw:g}x{mh:g}, {len(mark)} shapes")


if __name__ == "__main__":
    main()
