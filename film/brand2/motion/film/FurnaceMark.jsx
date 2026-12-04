import React, { useMemo } from "react";
import { Img, staticFile } from "remotion";
import cells from "../../src/logo-cells.json";
import { clamp01, easeOutBack, easeOutCubic, hash01, span } from "./ease.js";

// Every cell of the quantised official mark, with the geometry the motion needs
// computed once at module load. The animation is a pure function of `local`.
const PARTS = ["furnace", "fire", "gold", "wisp", "bubble"];

const bounds = (part) => {
  const list = cells.cells.filter((cell) => cell.part === part);
  const ys = list.map((cell) => cell.y);
  return {
    list,
    minY: Math.min(...ys),
    maxY: Math.max(...ys),
  };
};

const DATA = Object.fromEntries(PARTS.map((part) => [part, bounds(part)]));

// The two smoke bubbles are the detached wisp components; split them by x.
const BUBBLES = (() => {
  const list = DATA.bubble.list;
  const mid = (Math.min(...list.map((c) => c.x)) + Math.max(...list.map((c) => c.x))) / 2;
  const groups = [list.filter((c) => c.x < mid), list.filter((c) => c.x >= mid)];
  return groups.map((group, index) => {
    const cx = group.reduce((sum, c) => sum + c.x + c.w / 2, 0) / group.length;
    const cy = group.reduce((sum, c) => sum + c.y + c.h / 2, 0) / group.length;
    return { index, cx, cy, cells: group };
  });
})();

// Where the fire sits, for the glow behind the mouth.
const FIRE_CENTRE = (() => {
  const list = DATA.fire.list;
  const cx = list.reduce((sum, c) => sum + c.x + c.w / 2, 0) / list.length;
  const cy = list.reduce((sum, c) => sum + c.y + c.h / 2, 0) / list.length;
  return { cx, cy };
})();

const cellStyle = ({ opacity, dx, dy, scale }) => ({
  opacity,
  transform: `translate(${dx}px, ${dy}px) scale(${scale})`,
  transformBox: "fill-box",
  transformOrigin: "center",
});

export const FurnaceMark = ({ local, size = 512, officialOpacity = 0 }) => {
  const rects = useMemo(() => {
    const out = [];

    // 1. The furnace body is built from the ground up: blocks drop and lock.
    {
      const { list, minY, maxY } = DATA.furnace;
      const range = Math.max(1, maxY - minY);
      list.forEach((cell, i) => {
        const delay = 10 + ((maxY - cell.y) / range) * 20 + hash01(i) * 5;
        const t = span(local, delay, 9);
        if (t <= 0) return;
        const settle = easeOutBack(t, 1.2);
        out.push(
          <rect
            key={`f${i}`}
            x={cell.x}
            y={cell.y}
            width={cell.w}
            height={cell.h}
            fill={cell.color}
            style={cellStyle({
              opacity: clamp01(t * 3),
              dx: 0,
              dy: -34 * (1 - settle),
              scale: 0.5 + 0.5 * settle,
            })}
          />
        );
      });
    }

    // 2. The fire catches once the body can hold it, then breathes.
    {
      const { list, minY, maxY } = DATA.fire;
      const range = Math.max(1, maxY - minY);
      list.forEach((cell, i) => {
        const delay = 32 + ((cell.y - minY) / range) * 9 + hash01(i + 900) * 3;
        const t = span(local, delay, 8);
        if (t <= 0) return;
        const breathe = 0.9 + 0.1 * Math.sin(local * 0.55 + hash01(i) * 6.28);
        out.push(
          <rect
            key={`i${i}`}
            x={cell.x}
            y={cell.y}
            width={cell.w}
            height={cell.h}
            fill={cell.color}
            style={cellStyle({
              opacity: clamp01(t * 2.5) * breathe,
              dx: 0,
              dy: 6 * (1 - easeOutCubic(t)),
              scale: 0.3 + 0.7 * easeOutBack(t, 1.6),
            })}
          />
        );
      });
    }

    // 3. The gold pours: it runs down the spout from the mouth.
    {
      const { list, minY, maxY } = DATA.gold;
      const range = Math.max(1, maxY - minY);
      list.forEach((cell, i) => {
        const delay = 36 + ((cell.y - minY) / range) * 14 + hash01(i + 2000) * 2;
        const t = span(local, delay, 5);
        if (t <= 0) return;
        out.push(
          <rect
            key={`g${i}`}
            x={cell.x}
            y={cell.y}
            width={cell.w}
            height={cell.h}
            fill={cell.color}
            style={cellStyle({
              opacity: clamp01(t * 2),
              dx: 0,
              dy: -12 * (1 - easeOutCubic(t)),
              scale: 1,
            })}
          />
        );
      });
    }

    // 4. The wisp climbs out of the chimney and keeps drifting.
    {
      const { list, minY, maxY } = DATA.wisp;
      const range = Math.max(1, maxY - minY);
      list.forEach((cell, i) => {
        const delay = 44 + ((maxY - cell.y) / range) * 12 + hash01(i + 3000) * 4;
        const t = span(local, delay, 10);
        if (t <= 0) return;
        const rise = easeOutCubic(t);
        const drift = Math.sin(local * 0.16 + hash01(i + 4000) * 6.28) * 2.2 * rise;
        out.push(
          <rect
            key={`w${i}`}
            x={cell.x}
            y={cell.y}
            width={cell.w}
            height={cell.h}
            fill={cell.color}
            style={cellStyle({
              opacity: clamp01(t * 1.8),
              dx: drift,
              dy: 26 * (1 - rise),
              scale: 0.7 + 0.3 * rise,
            })}
          />
        );
      });
    }

    // 5. The two bubbles pop last, and they pop out of order.
    BUBBLES.forEach((bubble) => {
      const delay = 56 + bubble.index * 7;
      const t = span(local, delay, 9);
      if (t <= 0) return;
      const scale = easeOutBack(t, 2.4);
      bubble.cells.forEach((cell, i) => {
        const dx = (cell.x + cell.w / 2 - bubble.cx) * (scale - 1);
        const dy = (cell.y + cell.h / 2 - bubble.cy) * (scale - 1);
        out.push(
          <rect
            key={`b${bubble.index}-${i}`}
            x={cell.x}
            y={cell.y}
            width={cell.w}
            height={cell.h}
            fill={cell.color}
            style={cellStyle({
              opacity: clamp01(t * 3),
              dx,
              dy,
              scale: 1,
            })}
          />
        );
      });
    });

    return out;
  }, [local]);

  // The mouth glows once the fire has caught, and flickers with it.
  const glow = span(local, 30, 14);
  const flicker = 0.82 + 0.18 * Math.sin(local * 0.7);
  const box = cells.bbox;
  const pad = 6;
  const scale = size / (box.height + pad * 2);
  const width = (box.width + pad * 2) * scale;

  return (
    <div style={{ position: "relative", width, height: size }}>
      <svg
        viewBox={`${box.x - pad} ${box.y - pad} ${box.width + pad * 2} ${box.height + pad * 2}`}
        width={width}
        height={size}
        style={{ display: "block", overflow: "visible" }}
      >
      <defs>
        <radialGradient id="mouth-glow" cx="50%" cy="50%" r="50%">
          <stop offset="0%" stopColor="#ffb347" stopOpacity="0.9" />
          <stop offset="55%" stopColor="#ff5a1f" stopOpacity="0.35" />
          <stop offset="100%" stopColor="#ff5a1f" stopOpacity="0" />
        </radialGradient>
      </defs>
      <ellipse
        cx={FIRE_CENTRE.cx}
        cy={FIRE_CENTRE.cy}
        rx={86}
        ry={68}
        fill="url(#mouth-glow)"
        opacity={glow * flicker * 0.7}
      />
        {rects}
      </svg>
      {officialOpacity > 0 ? (
        <Img
          src={staticFile("brand/assay-mark-512.png")}
          style={{
            position: "absolute",
            left: -(box.x - pad) * scale,
            top: -(box.y - pad) * scale,
            width: cells.width * scale,
            height: cells.height * scale,
            maxWidth: "none",
            maxHeight: "none",
            opacity: officialOpacity,
            imageRendering: "auto",
          }}
        />
      ) : null}
    </div>
  );
};

export const MARK_VIEWBOX = { width: cells.width, height: cells.height };
