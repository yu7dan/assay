import React from "react";
import { AbsoluteFill } from "remotion";
import { COLOR, FURNACE } from "./config.js";
import { clamp01, hash01 } from "./ease.js";

const SPARKS = Array.from({ length: 34 }, (_, i) => ({
  x: hash01(i * 5 + 1),
  speed: 3.2 + hash01(i * 5 + 2) * 5.5,
  spread: (hash01(i * 5 + 3) - 0.5) * 2,
  size: 2 + hash01(i * 5 + 4) * 4,
  phase: hash01(i * 5 + 5) * 400,
}));

const BLOBS = Array.from({ length: 5 }, (_, i) => ({
  x: 0.16 + hash01(i * 3 + 11) * 0.68,
  y: 0.42 + hash01(i * 3 + 12) * 0.5,
  size: 0.3 + hash01(i * 3 + 13) * 0.34,
  phase: hash01(i * 3 + 14) * 6.283,
  rate: 0.5 + hash01(i * 3 + 15) * 0.9,
}));

/**
 * The furnace mouth: everything behind the cells. The fire is layered radial
 * gradients with slow drifting hot spots, so it reads as molten metal rather
 * than a flat orange rectangle.
 */
export const FurnaceBack = ({ frame, heat = 1, flare = 0 }) => {
  const { cx, cy, width, height, radius } = FURNACE;
  const power = clamp01(heat * 0.75 + flare * 0.6);

  return (
    <div
      style={{
        position: "absolute",
        left: cx - width / 2,
        top: cy - height / 2,
        width,
        height,
      }}
    >
      {/* the light the furnace throws into the room */}
      <div
        style={{
          position: "absolute",
          inset: -height * 0.9,
          background: `radial-gradient(circle at 50% 60%, rgba(255, 90, 31, ${0.5 * power}) 0%, rgba(228, 74, 10, ${0.22 * power}) 34%, rgba(228, 74, 10, 0) 68%)`,
          filter: "blur(26px)",
        }}
      />
      {/* the steel surround */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          borderRadius: radius,
          background: `linear-gradient(180deg, ${COLOR.steel}, ${COLOR.panel} 60%, #08090b)`,
          border: `1px solid ${COLOR.hairline}`,
          boxShadow: `0 40px 110px rgba(0, 0, 0, 0.75), inset 0 2px 0 rgba(250, 248, 244, 0.06)`,
        }}
      />
      {/* the mouth */}
      <div
        style={{
          position: "absolute",
          inset: 24,
          borderRadius: radius - 18,
          overflow: "hidden",
          background: `radial-gradient(125% 150% at 50% 108%, ${COLOR.whiteHot} 0%, ${COLOR.gold} 15%, ${COLOR.accentHot} 36%, ${COLOR.accent} 56%, #4a1608 80%, #140705 100%)`,
          opacity: 0.35 + 0.65 * power,
          boxShadow: `inset 0 0 90px rgba(10, 11, 13, 0.85)`,
        }}
      >
        {BLOBS.map((blob, i) => {
          const drift = frame * 0.012 * blob.rate;
          const x = (blob.x + Math.sin(drift + blob.phase) * 0.09) * width;
          const y = (blob.y + Math.cos(drift * 1.3 + blob.phase) * 0.07) * height;
          const size = blob.size * height * (1 + 0.12 * Math.sin(drift * 2 + blob.phase));
          return (
            <div
              key={i}
              style={{
                position: "absolute",
                left: x - size / 2,
                top: y - size / 2,
                width: size,
                height: size,
                borderRadius: size,
                background:
                  "radial-gradient(circle, rgba(255, 233, 201, 0.9) 0%, rgba(255, 179, 71, 0.5) 38%, rgba(255, 90, 31, 0) 70%)",
                opacity: (0.45 + 0.4 * flare) * power,
                filter: "blur(16px)",
              }}
            />
          );
        })}
        {/* the white-hot core, low in the mouth */}
        <div
          style={{
            position: "absolute",
            left: "18%",
            right: "18%",
            bottom: -height * 0.2,
            height: height * 0.72,
            borderRadius: "50%",
            background: `radial-gradient(circle, ${COLOR.whiteHot} 0%, rgba(255, 233, 201, 0) 70%)`,
            opacity: 0.55 * power + 0.4 * flare,
            filter: "blur(22px)",
          }}
        />
      </div>
    </div>
  );
};

/** The grate and the sparks: drawn over the cells, so they fall *into* the fire. */
export const FurnaceFront = ({ frame, heat = 1, flare = 0 }) => {
  const { cx, cy, width, height, radius } = FURNACE;
  const power = clamp01(heat * 0.75 + flare * 0.6);
  const bars = 11;

  return (
    <div
      style={{
        position: "absolute",
        left: cx - width / 2,
        top: cy - height / 2,
        width,
        height,
      }}
    >
      <div
        style={{
          position: "absolute",
          inset: 24,
          borderRadius: radius - 18,
          overflow: "hidden",
        }}
      >
        {Array.from({ length: bars }, (_, i) => (
          <div
            key={i}
            style={{
              position: "absolute",
              top: 0,
              bottom: 0,
              left: `${((i + 0.5) / bars) * 100}%`,
              width: 12,
              marginLeft: -6,
              background: `linear-gradient(180deg, #0b0c0f, #17191e)`,
              opacity: 0.9,
              boxShadow: "0 0 22px rgba(255, 90, 31, 0.35)",
            }}
          />
        ))}
      </div>

      {/* sparks: they leave the mouth, arc, and burn out */}
      <AbsoluteFill>
        {SPARKS.map((spark, i) => {
          const life = 110;
          const age = (frame + spark.phase) % life;
          const t = age / life;
          const x =
            cx -
            width / 2 +
            40 +
            spark.x * (width - 80) +
            spark.spread * t * 190;
          const y = cy - height / 2 + 40 - t * t * spark.speed * 46 - t * 60;
          return (
            <div
              key={i}
              style={{
                position: "absolute",
                left: x,
                top: y,
                width: spark.size,
                height: spark.size,
                borderRadius: spark.size,
                backgroundColor: t < 0.35 ? COLOR.whiteHot : COLOR.gold,
                opacity: power * (1 - t) * (1 - t) * 0.95,
                boxShadow: `0 0 ${spark.size * 4}px ${COLOR.accentHot}`,
              }}
            />
          );
        })}
      </AbsoluteFill>
    </div>
  );
};
