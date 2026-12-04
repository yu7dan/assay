#!/usr/bin/env python3
"""Quantise the official assay mark into a motion-ready grid SVG.

Source of truth: assets/logo/assay-mark-512.png (this repository). The PNG is a
pixel-art furnace drawn on an irregular ~5-7 px lattice with antialiased edges,
so it is quantised onto a regular grid of cells instead of traced. Every cell
keeps the alpha-weighted mean colour of the source pixels it covers, so the
vector is the logo, not a redraw of it.

Outputs:
  public/brand/assay-mark.svg   one <rect> per cell, grouped by semantic part
  src/logo-cells.json           the same cells as data, for the Remotion scene
  out/logo-fit/metrics.json     coverage / silhouette numbers for the fit QA
"""

from __future__ import annotations

import argparse
import colorsys
import json
from pathlib import Path

import numpy as np
from PIL import Image

PARTS = ["furnace", "fire", "gold", "wisp", "bubble"]


def classify(rgb: np.ndarray, x: float, y: float) -> str:
    r, g, b = (float(v) / 255.0 for v in rgb)
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    if y < 150 and s < 0.62 and v > 0.5:
        return "wisp"
    if v > 0.86 and 0.07 <= h <= 0.2 and s > 0.35:
        return "gold"
    if s > 0.45 and (h < 0.09 or h > 0.95) and v > 0.35:
        return "fire"
    return "furnace"


def split_bubbles(cells: list[dict], cell: int) -> None:
    """Small detached wisp components are the two smoke bubbles."""
    index = {(c["x"], c["y"]): c for c in cells if c["part"] == "wisp"}
    seen: set[tuple[int, int]] = set()
    for key in list(index):
        if key in seen:
            continue
        stack = [key]
        component = []
        seen.add(key)
        while stack:
            cx, cy = stack.pop()
            component.append((cx, cy))
            for dx, dy in ((cell, 0), (-cell, 0), (0, cell), (0, -cell)):
                neighbour = (cx + dx, cy + dy)
                if neighbour in index and neighbour not in seen:
                    seen.add(neighbour)
                    stack.append(neighbour)
        if len(component) <= 24:
            for cx, cy in component:
                index[(cx, cy)]["part"] = "bubble"


def quantise(source: Path, cell: int, alpha_floor: float):
    image = Image.open(source).convert("RGBA")
    width, height = image.size
    data = np.asarray(image).astype(np.float64)
    alpha = data[..., 3] / 255.0
    cells = []
    for cy in range(0, height, cell):
        for cx in range(0, width, cell):
            block_a = alpha[cy : cy + cell, cx : cx + cell]
            coverage = float(block_a.mean())
            if coverage < alpha_floor:
                continue
            block_rgb = data[cy : cy + cell, cx : cx + cell, :3]
            weights = block_a.reshape(-1, 1)
            colour = (block_rgb.reshape(-1, 3) * weights).sum(0) / max(weights.sum(), 1e-6)
            colour = np.clip(np.round(colour), 0, 255).astype(int)
            cells.append(
                {
                    "x": cx,
                    "y": cy,
                    "w": min(cell, width - cx),
                    "h": min(cell, height - cy),
                    "color": "#%02x%02x%02x" % tuple(colour),
                    "coverage": round(coverage, 4),
                    "part": classify(colour, cx + cell / 2, cy + cell / 2),
                }
            )
    return image.size, cells


def silhouette_iou(source_path: Path, size, cells, cell, alpha_floor) -> dict:
    width, height = size
    image = Image.open(source_path).convert("RGBA")
    source = np.asarray(image)[..., 3] > 127
    render = np.zeros((height, width), dtype=bool)
    for c in cells:
        render[c["y"] : c["y"] + c["h"], c["x"] : c["x"] + c["w"]] = True
    inter = int(np.logical_and(source, render).sum())
    union = int(np.logical_or(source, render).sum())
    return {
        "cell": cell,
        "alphaFloor": alpha_floor,
        "cells": len(cells),
        "iou": round(inter / max(union, 1), 4),
        "sourceOnlyPx": int(np.logical_and(source, ~render).sum()),
        "renderOnlyPx": int(np.logical_and(render, ~source).sum()),
    }


def write_svg(size, cells, out: Path) -> None:
    width, height = size
    lines = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d" shape-rendering="crispEdges">' % (width, height, width, height),
        '  <title>assay mark — quantised from assets/logo/assay-mark-512.png</title>',
    ]
    for part in PARTS:
        lines.append('  <g id="%s">' % part)
        for c in cells:
            if c["part"] != part:
                continue
            lines.append(
                '    <rect x="%d" y="%d" width="%d" height="%d" fill="%s" />'
                % (c["x"], c["y"], c["w"], c["h"], c["color"])
            )
        lines.append("  </g>")
    lines.append("</svg>")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", default="assets/logo/assay-mark-512.png")
    parser.add_argument("--cell", type=int, default=4)
    parser.add_argument("--alpha-floor", type=float, default=0.42)
    parser.add_argument("--svg", default="public/brand/assay-mark.svg")
    parser.add_argument("--json", default="src/logo-cells.json")
    parser.add_argument("--metrics", default="out/logo-fit/metrics.json")
    args = parser.parse_args()

    source_path = Path(args.source)
    size, cells = quantise(source_path, args.cell, args.alpha_floor)
    split_bubbles(cells, args.cell)
    write_svg(size, cells, Path(args.svg))
    Path(args.json).parent.mkdir(parents=True, exist_ok=True)
    xs = [c["x"] for c in cells]
    ys = [c["y"] for c in cells]
    payload = {
        "width": size[0],
        "height": size[1],
        "cell": args.cell,
        "bbox": {
            "x": min(xs),
            "y": min(ys),
            "width": max(c["x"] + c["w"] for c in cells) - min(xs),
            "height": max(c["y"] + c["h"] for c in cells) - min(ys),
        },
        "cells": cells,
    }
    Path(args.json).write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
    metrics = silhouette_iou(source_path, size, cells, args.cell, args.alpha_floor)
    Path(args.metrics).parent.mkdir(parents=True, exist_ok=True)
    Path(args.metrics).write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(metrics))


if __name__ == "__main__":
    main()
