import React from "react";
import { AbsoluteFill } from "remotion";
import { COLOR, COPY, FONT, HOST } from "./config.js";
import {
  clamp01,
  easeOutBack,
  easeOutCubic,
  span,
} from "./ease.js";
import { FurnaceMark } from "./FurnaceMark.jsx";

/**
 * The mark assembles out of its own pixels, then the wordmark, then the
 * address. The end card never stops moving: a slow push that runs to the last
 * frame, and a glow that breathes like the furnace behind the mark.
 */
export const Lockup = ({ local, length }) => {
  const push = 1 + 0.05 * span(local, 0, length);
  const breath = 0.8 + 0.2 * Math.sin(local * 0.045);
  const glow = easeOutCubic(span(local, 0, 30));
  const tile = easeOutBack(span(local, 0, 14), 1.3);
  const tileOpacity = clamp01(span(local, 0, 4));
  const letters = COPY.wordmark.split("");
  const tagline = easeOutCubic(span(local, 60, 16));
  const address = easeOutCubic(span(local, 90, 16));
  // The last move is the settle: the quantised cells hand over to the
  // repository's own PNG, with a small pulse so the hand-over reads.
  const lock = span(local, 106, 12);
  const pulse = 1 + 0.035 * Math.sin(Math.PI * lock);

  return (
    <AbsoluteFill>
      <AbsoluteFill
        style={{
          background: `radial-gradient(1300px 760px at 50% 44%, rgba(228, 74, 10, 0.28), rgba(228, 74, 10, 0.09) 46%, rgba(10, 11, 13, 0) 76%)`,
          opacity: glow * breath,
        }}
      />
      <AbsoluteFill
        style={{
          alignItems: "center",
          justifyContent: "center",
          flexDirection: "column",
          gap: 64,
          transform: `scale(${push})`,
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 64 }}>
          <div
            style={{
              width: 360,
              height: 360,
              borderRadius: 80,
              background: `linear-gradient(140deg, ${COLOR.tileFrom}, ${COLOR.tileTo})`,
              border: `2px solid ${COLOR.tileEdge}`,
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              opacity: tileOpacity,
              transform: `scale(${(0.72 + 0.28 * tile) * pulse})`,
              boxShadow: "0 30px 80px rgba(0, 0, 0, 0.55)",
            }}
          >
            <FurnaceMark
              local={local - 2}
              size={284}
              officialOpacity={span(local, 106, 12)}
            />
          </div>
          <div style={{ display: "flex", alignItems: "baseline" }}>
            {letters.map((letter, index) => {
              const t = span(local, 40 + index * 4, 12);
              const settle = easeOutBack(t, 1.5);
              return (
                <span
                  key={`${letter}-${index}`}
                  style={{
                    fontFamily: FONT.wordmark,
                    fontSize: 210,
                    lineHeight: 1,
                    color: COLOR.ivory,
                    opacity: clamp01(t * 2.2),
                    transform: `translateY(${(1 - settle) * 46}px)`,
                    display: "inline-block",
                  }}
                >
                  {letter}
                </span>
              );
            })}
          </div>
        </div>
        <div
          style={{
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            gap: 26,
          }}
        >
          <div
            style={{
              fontFamily: FONT.sans,
              fontWeight: 500,
              fontSize: 42,
              letterSpacing: "-0.01em",
              color: "rgba(250, 248, 244, 0.86)",
              opacity: tagline,
              transform: `translateY(${(1 - tagline) * 18}px)`,
            }}
          >
            {COPY.tagline}
          </div>
          <div
            style={{
              fontFamily: FONT.mono,
              fontSize: 30,
              letterSpacing: "0.02em",
              color: "rgba(250, 248, 244, 0.58)",
              opacity: address,
              transform: `translateY(${(1 - address) * 14}px)`,
            }}
          >
            {HOST}
          </div>
        </div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
