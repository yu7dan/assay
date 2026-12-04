import React from "react";
import crops from "../../src/site-crops.json";
import { COLOR, FONT, HOST, PROOF } from "./config.js";
import {
  clamp01,
  easeInCubic,
  easeOutBack,
  easeOutCubic,
  lerp,
  span,
} from "./ease.js";
import { SiteLayer } from "./SiteLayer.jsx";

/**
 * The proof that this is a real product: a capture of the live site, held in a
 * card and moved by the film. Two cards, two seconds each. No browser chrome,
 * no scrolling recording — the picture is pushed inside a mask and the card is
 * what moves.
 */
const ProofCard = ({ frame, card }) => {
  const enter = easeOutBack(span(frame, card.from, 16), 1.15);
  const exit = easeInCubic(span(frame, card.to - 10, 10));
  const hold = span(frame, card.from, card.to - card.from);
  const y = (1 - enter) * 560 - exit * 620;
  const tilt = (1 - enter) * 16 + exit * 10;
  const scale = 1 + 0.035 * hold;
  const zoom = lerp(card.zoom, card.zoomTo, easeOutCubic(hold));
  const cx = PROOF.width / 2;
  const cy = PROOF.height / 2;

  if (frame < card.from - 1 || frame > card.to + 1) return null;

  return (
    <div
      style={{
        position: "absolute",
        left: 960 - cx,
        top: 500 - cy,
        width: PROOF.width,
        height: PROOF.height,
        transform: `perspective(2000px) translateY(${y}px) rotateX(${tilt}deg) scale(${scale})`,
        transformOrigin: "50% 60%",
        borderRadius: 28,
        overflow: "hidden",
        backgroundColor: COLOR.ivory,
        boxShadow:
          "0 60px 160px rgba(0, 0, 0, 0.78), 0 0 0 1px rgba(250, 248, 244, 0.14)",
      }}
    >
      <SiteLayer
        src={card.src}
        crop={crops[card.crop]}
        cx={card.cx}
        cy={card.cy}
        zoom={zoom}
        originX={cx}
        originY={cy}
      />
    </div>
  );
};

export const ProofCards = ({ frame }) => {
  const label = clamp01(span(frame, PROOF.cards[0].from + 8, 12)) *
    (1 - span(frame, PROOF.cards[1].to - 12, 12));

  return (
    <>
      {PROOF.cards.map((card) => (
        <ProofCard key={card.src} frame={frame} card={card} />
      ))}
      <div
        style={{
          position: "absolute",
          left: 960 - PROOF.width / 2,
          top: 500 + PROOF.height / 2 + 34,
          display: "flex",
          alignItems: "center",
          gap: 16,
          opacity: label,
          fontFamily: FONT.mono,
          fontSize: 22,
          letterSpacing: "0.02em",
          color: "rgba(250, 248, 244, 0.62)",
        }}
      >
        <span
          style={{
            width: 12,
            height: 12,
            borderRadius: 3,
            backgroundColor: COLOR.accentHot,
            boxShadow: `0 0 14px ${COLOR.accentHot}`,
          }}
        />
        <span>the live site</span>
        <span style={{ color: "rgba(250, 248, 244, 0.34)" }}>·</span>
        <span>{HOST}</span>
      </div>
    </>
  );
};
