import React from "react";
import { BAND, COLOR, COPY, FONT } from "./config.js";
import {
  clamp01,
  easeInCubic,
  easeInOutCubic,
  easeOutCubic,
  span,
} from "./ease.js";

/**
 * The lower third. It carries the only number this film states and says what
 * the number is about, then leaves before the picture moves on.
 */
export const CaptionBand = ({ frame }) => {
  const rise = easeOutCubic(span(frame, BAND.from, BAND.rise));
  const fall = easeInOutCubic(span(frame, BAND.to, BAND.fall));
  if (rise <= 0 || fall >= 1) return null;
  const content =
    clamp01(span(frame, BAND.from + 4, 8)) * (1 - span(frame, BAND.to, 8));

  return (
    <div
      style={{
        position: "absolute",
        left: 0,
        right: 0,
        bottom: 0,
        height: BAND.height,
        transform: `translateY(${BAND.height * (1 - rise) + BAND.height * fall}px)`,
        backgroundColor: COLOR.night,
        borderTop: `1px solid ${COLOR.hairline}`,
      }}
    >
      <div
        style={{
          position: "absolute",
          left: 110,
          right: 110,
          top: 0,
          bottom: 0,
          display: "flex",
          alignItems: "center",
          gap: 36,
          opacity: content,
        }}
      >
        <span
          style={{
            fontFamily: FONT.sans,
            fontWeight: 700,
            fontSize: 68,
            lineHeight: 1,
            letterSpacing: "-0.02em",
            color: COLOR.accentHot,
            textShadow: `0 0 34px rgba(255, 90, 31, 0.55)`,
          }}
        >
          {COPY.number}
        </span>
        <span
          style={{
            fontFamily: FONT.mono,
            fontSize: 24,
            lineHeight: 1,
            letterSpacing: "0.01em",
            color: "rgba(250, 248, 244, 0.82)",
          }}
        >
          {COPY.attribution}
        </span>
      </div>
    </div>
  );
};

/** One line of the film's own words, set small and top left. */
const Super = ({ frame, from, to, text }) => {
  const enter = easeOutCubic(span(frame, from, 16));
  const leave = easeInCubic(span(frame, to - 12, 12));
  const opacity = enter * (1 - leave);
  if (opacity <= 0.001) return null;

  return (
    <div
      style={{
        position: "absolute",
        left: 110,
        top: 92,
        display: "flex",
        alignItems: "center",
        gap: 22,
        opacity,
        transform: `translateX(${(1 - enter) * -46 + leave * 30}px)`,
      }}
    >
      <span
        style={{
          width: 14,
          height: 14,
          borderRadius: 4,
          backgroundColor: COLOR.accentHot,
          boxShadow: `0 0 16px ${COLOR.accentHot}`,
        }}
      />
      <span
        style={{
          fontFamily: FONT.mono,
          fontSize: 30,
          lineHeight: 1,
          letterSpacing: "0.01em",
          color: "rgba(250, 248, 244, 0.9)",
        }}
      >
        {text}
      </span>
      {/* the rule under the line draws on with it */}
      <span
        style={{
          position: "absolute",
          left: 36,
          bottom: -16,
          width: 260 * enter,
          height: 2,
          background: `linear-gradient(to right, ${COLOR.accentHot}, rgba(255, 90, 31, 0))`,
        }}
      />
    </div>
  );
};

export const Supers = ({ frame }) => (
  <>
    {COPY.supers.map((super_) => (
      <Super key={super_.text} frame={frame} {...super_} />
    ))}
  </>
);
