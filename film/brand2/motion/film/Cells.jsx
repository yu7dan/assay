import React from "react";
import { CELL, CELL_X, COLOR } from "./config.js";
import { clamp01, lerp, mixHex } from "./ease.js";

// A jagged crack across a cell, in a 0..100 box. It draws on with `draw`.
const CRACK = "10 92 31 58 45 73 63 33 77 49 91 9";
const CRACK_LENGTH = 132;

/**
 * One cell. From the outside every cell is the same ivory block; that is the
 * film's whole point. `scan` is how far the beam has got across it: a solid
 * cell shows a lattice, a hollow one turns furnace-orange and cracks.
 *
 * Every value is passed in, so the component is a pure function of its props.
 */
export const Cell = ({
  cx,
  cy,
  size = CELL.size,
  radius = CELL.radius,
  offsetY = 0,
  scaleX = 1,
  scaleY = 1,
  opacity = 1,
  broken = false,
  scan = 0,
  glow = 0,
  bar = 0,
  barHeight = 250,
  dim = 0,
}) => {
  const body = broken ? mixHex(COLOR.ivory, COLOR.accentHot, scan) : COLOR.ivory;
  const glowStrength = broken ? Math.max(glow, scan * 0.55) : glow * 0.25;
  const left = cx - size / 2;
  const top = cy - size / 2;

  return (
    <div
      style={{
        position: "absolute",
        left,
        top,
        width: size,
        height: size,
        opacity,
        transform: `translateY(${offsetY}px) scale(${scaleX}, ${scaleY})`,
        // squash against the floor, stretch from the top
        transformOrigin: "50% 100%",
      }}
    >
      {/* the bar above the cell: the leaderboard, where every bar is equal */}
      {bar > 0.001 ? (
        <div
          style={{
            position: "absolute",
            left: size * 0.2,
            bottom: size + 26,
            width: size * 0.6,
            height: barHeight * bar,
            borderRadius: 10,
            background: `linear-gradient(to top, rgba(250, 248, 244, 0.95), rgba(250, 248, 244, 0.55))`,
            opacity: 1 - dim * 0.5,
          }}
        />
      ) : null}

      {/* the light the cell throws on the room */}
      <div
        style={{
          position: "absolute",
          inset: -size * 0.55,
          borderRadius: size,
          background: `radial-gradient(circle, ${
            broken ? COLOR.accentHot : COLOR.gold
          } 0%, rgba(255, 90, 31, 0) 68%)`,
          opacity: glowStrength * 0.7,
          filter: "blur(12px)",
        }}
      />

      <div
        style={{
          position: "absolute",
          inset: 0,
          borderRadius: radius,
          backgroundColor: body,
          boxShadow: `0 ${size * 0.14}px ${size * 0.4}px rgba(0, 0, 0, 0.55), inset 0 -10px 22px rgba(17, 19, 24, 0.16)`,
          opacity: 1 - dim * 0.45,
        }}
      />

      {/* a solid cell: the beam shows a lattice with nothing missing */}
      {!broken && scan > 0.001 ? (
        <div
          style={{
            position: "absolute",
            inset: size * 0.17,
            borderRadius: 8,
            opacity: scan * 0.5 * (1 - dim * 0.6),
            backgroundImage: `linear-gradient(to right, ${COLOR.ink} 2px, transparent 2px), linear-gradient(to bottom, ${COLOR.ink} 2px, transparent 2px)`,
            backgroundSize: `${(size * 0.66) / 4}px ${(size * 0.66) / 4}px`,
          }}
        />
      ) : null}

      {/* a hollow cell: the crack opens as the beam passes */}
      {broken && scan > 0.001 ? (
        <svg
          viewBox="0 0 100 100"
          width={size}
          height={size}
          style={{ position: "absolute", inset: 0, overflow: "visible" }}
        >
          <polyline
            points={CRACK}
            fill="none"
            stroke={COLOR.night}
            strokeWidth={7}
            strokeLinecap="round"
            strokeLinejoin="round"
            strokeDasharray={CRACK_LENGTH}
            strokeDashoffset={CRACK_LENGTH * (1 - clamp01(scan * 1.25))}
            opacity={0.88}
          />
        </svg>
      ) : null}
    </div>
  );
};

/** The seven cells, driven by a per-index state function owned by the scene. */
export const CellRow = ({ stateAt }) => (
  <>
    {CELL_X.map((cx, index) => {
      const state = stateAt(index, cx);
      if (!state || state.opacity <= 0.001) return null;
      return <Cell key={index} cx={cx} cy={CELL.rowY} {...state} />;
    })}
  </>
);

/** The floor the cells stand on: a hairline that draws on from the centre. */
export const Floor = ({ draw = 1, y = CELL.rowY + CELL.size / 2 + 22, opacity = 1 }) => (
  <div
    style={{
      position: "absolute",
      left: 960 - 700 * draw,
      top: y,
      width: 1400 * draw,
      height: 2,
      background: `linear-gradient(to right, rgba(250,248,244,0), rgba(250,248,244,0.42) 18%, rgba(250,248,244,0.42) 82%, rgba(250,248,244,0))`,
      opacity,
    }}
  />
);

/** The beam: a vertical line of light that crosses the row. */
export const Beam = ({ x, opacity = 1, height = 760 }) => (
  <div
    style={{
      position: "absolute",
      left: x - 2,
      top: CELL.rowY - height / 2,
      width: 4,
      height,
      opacity,
      background: `linear-gradient(to bottom, rgba(255,233,201,0), ${COLOR.whiteHot} 22%, ${COLOR.whiteHot} 78%, rgba(255,233,201,0))`,
      boxShadow: `0 0 26px 6px ${COLOR.gold}, 0 0 90px 22px rgba(255, 90, 31, 0.55)`,
    }}
  />
);

export { lerp };
