import React from "react";
import { AbsoluteFill } from "remotion";
import { COLOR } from "./config.js";
import { hash01 } from "./ease.js";

// Three depths of ember. The far ones are pin sharp and slow, the near ones are
// big, fast and out of focus — that is what makes the frame read as a space
// with a camera in it rather than a flat slide.
const EMBERS = [0, 1, 2].map((layer) => {
  const count = [54, 26, 9][layer];
  return Array.from({ length: count }, (_, i) => {
    const n = layer * 1000 + i * 7;
    return {
      x: hash01(n + 1) * 2100 - 90,
      y: hash01(n + 2) * 1300,
      speed: [0.35, 0.9, 2.6][layer] * (0.6 + hash01(n + 3) * 0.9),
      size: [2.2, 5, 20][layer] * (0.6 + hash01(n + 4) * 1.1),
      phase: hash01(n + 5) * 6.283,
      drift: [10, 26, 70][layer] * (0.5 + hash01(n + 6)),
      heat: hash01(n + 7),
    };
  });
});

const EmberLayer = ({ frame, layer, amount }) => (
  <AbsoluteFill>
    {EMBERS[layer].map((ember, i) => {
      const travel = 1300 + ember.size * 2;
      const y = (((ember.y - frame * ember.speed) % travel) + travel) % travel - 110;
      const x = ember.x + Math.sin(frame * 0.021 + ember.phase) * ember.drift;
      const flicker = 0.4 + 0.6 * Math.abs(Math.sin(frame * 0.07 + ember.phase * 3));
      const tint = ember.heat > 0.72 ? COLOR.gold : COLOR.accentHot;
      return (
        <div
          key={`${layer}-${i}`}
          style={{
            position: "absolute",
            left: x,
            top: y,
            width: ember.size,
            height: ember.size,
            borderRadius: ember.size,
            backgroundColor: tint,
            opacity: amount * flicker * [0.7, 0.6, 0.5][layer],
            boxShadow: `0 0 ${ember.size * 4}px ${tint}`,
          }}
        />
      );
    })}
  </AbsoluteFill>
);

/**
 * The night the whole film sits in: a warm light source, a far lattice of
 * hairlines, three depths of ember and a lens vignette. Everything is a pure
 * function of `frame`, so any frame renders on its own.
 */
export const Atmosphere = ({
  frame,
  glow = 1,
  glowX = 50,
  glowY = 52,
  embers = 1,
  lattice = 1,
  drift = 0,
}) => (
  <AbsoluteFill style={{ backgroundColor: COLOR.night }}>
    <AbsoluteFill
      style={{
        background: `radial-gradient(1500px 900px at ${glowX}% ${glowY}%, rgba(228, 74, 10, ${0.3 * glow}), rgba(228, 74, 10, ${0.1 * glow}) 42%, rgba(10, 11, 13, 0) 76%)`,
      }}
    />
    <AbsoluteFill
      style={{
        background: `radial-gradient(700px 420px at ${glowX}% ${glowY}%, rgba(255, 179, 71, ${0.2 * glow}), rgba(255, 179, 71, 0) 70%)`,
      }}
    />
    {/* the far lattice: the mark's own unit, at the scale of the room */}
    <AbsoluteFill
      style={{
        transform: `translateY(${-drift * 0.35}px)`,
        opacity: lattice,
        backgroundImage: `linear-gradient(to right, rgba(250, 248, 244, 0.05) 1px, transparent 1px), linear-gradient(to bottom, rgba(250, 248, 244, 0.05) 1px, transparent 1px)`,
        backgroundSize: "64px 64px",
        WebkitMaskImage:
          "radial-gradient(1100px 700px at 50% 50%, rgba(0,0,0,1) 0%, rgba(0,0,0,0.35) 55%, rgba(0,0,0,0) 100%)",
        maskImage:
          "radial-gradient(1100px 700px at 50% 50%, rgba(0,0,0,1) 0%, rgba(0,0,0,0.35) 55%, rgba(0,0,0,0) 100%)",
      }}
    />
    <EmberLayer frame={frame} layer={0} amount={embers} />
    <EmberLayer frame={frame} layer={1} amount={embers} />
    <AbsoluteFill style={{ filter: "blur(15px)" }}>
      <EmberLayer frame={frame} layer={2} amount={embers} />
    </AbsoluteFill>
  </AbsoluteFill>
);

/** The lens: a vignette over everything, and a faint warm bloom from below. */
export const Lens = ({ strength = 1 }) => (
  <AbsoluteFill
    style={{
      background: `radial-gradient(1500px 950px at 50% 48%, rgba(10, 11, 13, 0) 52%, rgba(0, 0, 0, ${0.62 * strength}) 100%)`,
    }}
  />
);
