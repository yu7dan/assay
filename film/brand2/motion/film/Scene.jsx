import React, { useEffect } from "react";
import { AbsoluteFill, Audio, staticFile } from "remotion";
import { Atmosphere, Lens } from "./Atmosphere.jsx";
import { cameraAt, key } from "./camera.js";
import { CaptionBand, Supers } from "./Caption.jsx";
import { Beam, CellRow, Floor } from "./Cells.jsx";
import {
  CELL,
  CELL_X,
  COLOR,
  DURATION_FRAMES,
  FURNACE,
  LOCKUP_FROM,
  SHOT,
} from "./config.js";
import {
  clamp01,
  easeInCubic,
  easeInOutCubic,
  easeOutBack,
  easeOutCubic,
  easeOutQuint,
  lerp,
  span,
} from "./ease.js";
import { FurnaceBack, FurnaceFront } from "./Furnace.jsx";
import { Lockup } from "./Lockup.jsx";
import { ProofCards } from "./ProofCards.jsx";

// ---------------------------------------------------------------------------
// The camera. Set A is the room with the row and the furnace; set B is the same
// room after the flare, with the row back on the floor and the beam crossing it.
// ---------------------------------------------------------------------------

const CAMERA_A = [
  key(0, 0, 1.0, "hold"),
  key(118, 0, 1.05, "linear"),
  key(196, 190, 1.0, "inOut"),
  // the hold on the equal bars is a slow creep in, never a still frame
  key(296, 190, 1.05, "linear"),
  key(342, -220, 1.0, "inOut"),
  key(436, -220, 1.0, "linear"),
  key(480, -600, 1.45, "inOut"),
];

const CAMERA_B = [
  key(480, 0, 1.12, "hold"),
  key(540, 0, 1.0, "outCubic"),
  key(652, 0, 1.06, "linear"),
  key(716, -444, 0.42, "inOut"),
  key(840, -444, 0.42, "linear"),
];

// When each cell drops in, grows its bar, and is fed to the furnace.
const DROP_IN = 14;
const DROP_STAGGER = 9;
const BAR_FROM = 128;
const BAR_STAGGER = 6;
const FEED_FROM = 330;
const FEED_STAGGER = 15;
const FEED_FALL = 14;
const BEAM_FROM = 484;
const BEAM_TO = 536;

const isBroken = (index) => CELL.broken.includes(index);

/** A pulse that fires at `at` and dies away: the fire answering a cell. */
const pulse = (frame, at, decay = 9) =>
  frame < at ? 0 : Math.exp(-(frame - at) / decay);

/** Set A: the cells drop in, grow equal bars, then are fed to the furnace. */
const cellStateA = (frame) => (index) => {
  const start = DROP_IN + index * DROP_STAGGER;
  if (frame < start) return null;

  // the drop: fall, land, squash, settle
  const fall = easeInCubic(span(frame, start, 12));
  const settle = easeOutBack(span(frame, start + 12, 13), 2.2);
  const landed = frame >= start + 12;
  const scaleY = landed ? lerp(0.7, 1, settle) : 1 + 0.22 * fall;
  const scaleX = 1 / Math.sqrt(scaleY);

  // the bar: every bar reaches the same height
  const barIn = easeOutBack(span(frame, BAR_FROM + index * BAR_STAGGER, 18), 1.4);
  const barOut = easeInOutCubic(span(frame, 292, 22));

  // the feed: the cell falls into the mouth and is gone
  const feedAt = FEED_FROM + index * FEED_STAGGER;
  const feed = easeInCubic(span(frame, feedAt, FEED_FALL));
  const eaten = span(frame, feedAt + FEED_FALL - 4, 6);

  return {
    offsetY: -720 * (1 - fall) + feed * (FURNACE.cy - CELL.rowY),
    scaleX,
    scaleY: scaleY * (1 + 0.3 * feed),
    opacity: 1 - eaten,
    bar: barIn * (1 - barOut),
    barHeight: 420,
    glow: pulse(frame, start + 12, 10) * 0.9,
  };
};

/** Set B: the row is back on the floor and the beam is crossing it. */
const cellStateB = (frame, beamX) => (index) => {
  const cx = CELL_X[index];
  const scan = clamp01((beamX - (cx - CELL.size / 2)) / CELL.size);
  const broken = isBroken(index);
  // after the hit, the three that broke keep a slow heartbeat
  const beat =
    frame < SHOT.result.from + 60
      ? 0
      : 0.5 + 0.5 * Math.sin((frame - SHOT.result.from - 60) * 0.105 + index);
  return {
    scaleX: 1,
    scaleY: 1,
    opacity: 1,
    broken,
    scan,
    glow: broken ? beat * 0.75 : 0,
    dim: 0,
  };
};

/** The flare that carries the cut from the furnace to the result. */
const Flare = ({ frame }) => {
  const up = easeInCubic(span(frame, 458, 22));
  const down = easeOutCubic(span(frame, 480, 26));
  const value = frame < 480 ? up * 0.94 : 0.94 * (1 - down);
  if (value <= 0.002) return null;
  return (
    <AbsoluteFill
      style={{
        background: `radial-gradient(circle at 50% 62%, ${COLOR.whiteHot} 0%, ${COLOR.gold} 20%, ${COLOR.accentHot} 46%, ${COLOR.accent} 74%, rgba(228, 74, 10, 0.6) 100%)`,
        opacity: value,
      }}
    />
  );
};

export const FilmScene = ({ frame, onAutoLayoutReady }) => {
  useEffect(() => {
    onAutoLayoutReady?.();
  }, [onAutoLayoutReady]);

  const inA = frame < SHOT.result.from;
  const camera = cameraAt(inA ? CAMERA_A : CAMERA_B, frame);

  // the beam crosses the row, then parks and fades
  const beamT = easeInOutCubic(span(frame, BEAM_FROM, BEAM_TO - BEAM_FROM));
  const beamX = lerp(210, 1710, beamT);
  const beamOpacity =
    clamp01(span(frame, BEAM_FROM, 6)) * (1 - span(frame, BEAM_TO + 4, 14));

  // the fire: it answers every cell that lands in it, then roars into the cut
  const feedFlare = CELL_X.reduce(
    (most, _, index) =>
      Math.max(most, pulse(frame, FEED_FROM + index * FEED_STAGGER + FEED_FALL - 2, 11)),
    0
  );
  const roar = easeInCubic(span(frame, 436, 40));
  const flare = Math.max(feedFlare, roar);

  const furnaceOn = frame >= 288 && frame < SHOT.result.from;
  const heat = easeOutCubic(span(frame, 288, 30));

  // the room's light follows the action
  const glowY = inA ? lerp(52, 78, easeInOutCubic(span(frame, 296, 46))) : lerp(78, 50, easeOutCubic(span(frame, 480, 40)));
  const glow = inA
    ? 0.75 + 0.35 * flare
    : 0.85 + 0.2 * Math.sin((frame - 480) * 0.05);

  return (
    <AbsoluteFill style={{ backgroundColor: COLOR.night, overflow: "hidden" }}>
      <Audio src={staticFile("audio/score.wav")} />

      <Atmosphere
        frame={frame}
        glow={glow}
        glowY={glowY}
        embers={frame >= LOCKUP_FROM ? 0.55 : 1}
        lattice={frame >= LOCKUP_FROM ? 0.35 : 1}
        drift={camera.ty}
      />

      {/* the stage: everything the camera looks at */}
      {frame < SHOT.proof.to ? (
        <AbsoluteFill
          style={{
            transform: `translateY(${camera.ty}px) scale(${camera.scale})`,
            transformOrigin: "50% 50%",
            opacity: 1 - span(frame, SHOT.proof.to - 16, 14),
          }}
        >
          <Floor
            draw={inA ? easeOutCubic(span(frame, 20, 40)) : 1}
            opacity={
              inA
                ? 1 - span(frame, 420, 40)
                : 1 - span(frame, 700, 30)
            }
          />
          {furnaceOn ? <FurnaceBack frame={frame} heat={heat} flare={flare} /> : null}
          <CellRow
            stateAt={inA ? cellStateA(frame) : cellStateB(frame, beamX)}
          />
          {furnaceOn ? <FurnaceFront frame={frame} heat={heat} flare={flare} /> : null}
          {!inA && beamOpacity > 0.001 ? (
            <Beam x={beamX} opacity={beamOpacity} />
          ) : null}
        </AbsoluteFill>
      ) : null}

      <Flare frame={frame} />

      {frame >= SHOT.proof.from - 2 && frame < SHOT.proof.to + 2 ? (
        <ProofCards frame={frame} />
      ) : null}

      <Supers frame={frame} />
      <CaptionBand frame={frame} />

      {frame >= LOCKUP_FROM ? (
        <Lockup local={frame - LOCKUP_FROM} length={DURATION_FRAMES - LOCKUP_FROM} />
      ) : null}

      <Lens strength={frame >= LOCKUP_FROM ? 0.7 : 1} />
    </AbsoluteFill>
  );
};

export { easeOutQuint };
