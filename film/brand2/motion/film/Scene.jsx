import React, { useEffect } from "react";
import { AbsoluteFill } from "remotion";
import crops from "../../src/site-crops.json";
import { CAMERA, COLOR, COPY, FONT, SHOT } from "./config.js";
import { clamp01, easeOutBack, easeOutCubic, lerp, span, swift, whip } from "./ease.js";
import { FurnaceMark } from "./FurnaceMark.jsx";
import { SiteLayer } from "./SiteLayer.jsx";

const cameraAt = (from, to, t) => ({
  cx: lerp(from.cx, to.cx, t),
  cy: lerp(from.cy, to.cy, t),
  zoom: lerp(from.zoom, to.zoom, t),
});

/** Shot 1 — the live home page, pulling back from its own headline. */
const HeroShot = ({ frame, blur = 0 }) => {
  const pull = swift(span(frame, 4, 52));
  const camera = cameraAt(CAMERA.hero.start, CAMERA.hero.end, pull);
  const drift = Math.max(0, frame - 56) * 0.22;
  return (
    <SiteLayer
      src="site/home-hero.jpg"
      crop={crops["home-hero"]}
      cx={camera.cx}
      cy={camera.cy + drift}
      zoom={camera.zoom}
      blur={blur}
    />
  );
};

/** Shot 2 — the live findings page, pushing in on the one number. */
const FindingsShot = ({ frame, blur = 0 }) => {
  const push = swift(span(frame, 92, 36));
  const camera = cameraAt(CAMERA.findings.start, CAMERA.findings.end, push);
  return (
    <SiteLayer
      src="site/findings-card.jpg"
      crop={crops["findings-card"]}
      cx={camera.cx}
      cy={camera.cy}
      zoom={camera.zoom}
      blur={blur}
    />
  );
};

/**
 * The lower third carries the only number the film states, and then grows into
 * the night the logo is built on. One element, two jobs: the transition is the
 * caption.
 */
const CaptionBand = ({ frame }) => {
  const rise = easeOutCubic(span(frame, 104, 12));
  const grow = swift(span(frame, SHOT.lockup.from, 12));
  const height = lerp(132, 1080, grow);
  const contentOpacity = clamp01(span(frame, 108, 8)) * (1 - span(frame, SHOT.lockup.from, 8));

  return (
    <div
      style={{
        position: "absolute",
        left: 0,
        right: 0,
        bottom: 0,
        height,
        transform: `translateY(${(1 - rise) * 160}px)`,
        opacity: frame >= 104 ? 1 : 0,
      }}
    >
      <div
        style={{
          position: "absolute",
          left: 0,
          right: 0,
          bottom: "100%",
          height: 120,
          background: `linear-gradient(to top, ${COLOR.ivory}, rgba(250, 248, 244, 0))`,
          opacity: 1 - grow,
        }}
      />
      <div
        style={{
          position: "absolute",
          inset: 0,
          backgroundColor: COLOR.night,
          borderTop: `1px solid ${COLOR.hairline}`,
        }}
      />
      <div
        style={{
          position: "absolute",
          left: 96,
          right: 96,
          top: 26,
          display: "flex",
          alignItems: "baseline",
          gap: 32,
          opacity: contentOpacity,
        }}
      >
        <span
          style={{
            fontFamily: FONT.sans,
            fontWeight: 700,
            fontSize: 64,
            lineHeight: 1,
            letterSpacing: "-0.02em",
            color: COLOR.accentHot,
          }}
        >
          {COPY.number}
        </span>
        <span
          style={{
            fontFamily: FONT.mono,
            fontSize: 24,
            lineHeight: 1,
            letterSpacing: "0.02em",
            color: "rgba(250, 248, 244, 0.78)",
          }}
        >
          {COPY.attribution}
        </span>
      </div>
    </div>
  );
};

/** Shot 3 — the mark assembles out of its own pixels, then the wordmark. */
const Lockup = ({ local }) => {
  const tile = easeOutBack(span(local, 6, 14), 1.3);
  const tileOpacity = clamp01(span(local, 6, 5));
  const letters = COPY.wordmark.split("");
  const tagline = easeOutCubic(span(local, 50, 16));

  return (
    <AbsoluteFill
      style={{
        alignItems: "center",
        justifyContent: "center",
        flexDirection: "column",
        gap: 64,
      }}
    >
      <div style={{ display: "flex", alignItems: "center", gap: 56 }}>
        <div
          style={{
            width: 300,
            height: 300,
            borderRadius: 68,
            background: `linear-gradient(140deg, ${COLOR.tileFrom}, ${COLOR.tileTo})`,
            border: `2px solid ${COLOR.tileEdge}`,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            opacity: tileOpacity,
            transform: `scale(${0.72 + 0.28 * tile})`,
            boxShadow: "0 30px 80px rgba(0, 0, 0, 0.55)",
          }}
        >
          <FurnaceMark local={local} size={236} officialOpacity={span(local, 64, 10)} />
        </div>
        <div style={{ display: "flex", alignItems: "baseline" }}>
          {letters.map((letter, index) => {
            const t = span(local, 34 + index * 4, 12);
            const settle = easeOutBack(t, 1.5);
            return (
              <span
                key={`${letter}-${index}`}
                style={{
                  fontFamily: FONT.wordmark,
                  fontSize: 186,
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
          fontFamily: FONT.sans,
          fontWeight: 500,
          fontSize: 36,
          letterSpacing: "-0.01em",
          color: "rgba(250, 248, 244, 0.82)",
          opacity: tagline,
          transform: `translateY(${(1 - tagline) * 18}px)`,
        }}
      >
        {COPY.tagline}
      </div>
    </AbsoluteFill>
  );
};

export const FilmScene = ({ frame, onAutoLayoutReady }) => {
  useEffect(() => {
    onAutoLayoutReady?.();
  }, [onAutoLayoutReady]);

  // One scroll carries the home page out and the findings page in.
  const scrollT = span(frame, SHOT.findings.from, 12);
  const scroll = whip(scrollT);
  const scrollBlur = Math.sin(Math.PI * scrollT) * 9;
  const lockupLocal = frame - SHOT.lockup.from;
  const covered = lockupLocal >= 12;

  return (
    <AbsoluteFill style={{ backgroundColor: COLOR.ivory, overflow: "hidden" }}>
      {!covered && frame < SHOT.findings.to ? (
        <div style={{ position: "absolute", inset: 0, transform: `translateY(${-1300 * scroll}px)` }}>
          <HeroShot frame={frame} blur={scrollBlur} />
        </div>
      ) : null}

      {!covered && frame >= SHOT.findings.from ? (
        <div style={{ position: "absolute", inset: 0, transform: `translateY(${1300 * (1 - scroll)}px)` }}>
          <FindingsShot frame={frame} blur={scrollBlur} />
        </div>
      ) : null}

      {frame >= 104 ? <CaptionBand frame={frame} /> : null}

      {frame >= SHOT.lockup.from + 6 ? <Lockup local={lockupLocal} /> : null}
    </AbsoluteFill>
  );
};
