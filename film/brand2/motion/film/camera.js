import { clamp01, lerp } from "./ease.js";

// A camera key: where the stage sits on screen and how big it is. `ease` is how
// the camera arrives at that key from the one before it.
export const key = (frame, ty, scale, ease = "linear") =>
  Object.freeze({ frame, ty, scale, ease });

const EASE = Object.freeze({
  hold: () => 0,
  linear: (t) => t,
  inOut: (t) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2),
  outCubic: (t) => 1 - Math.pow(1 - t, 3),
  outQuint: (t) => 1 - Math.pow(1 - t, 5),
  whip: (t) => (t < 0.5 ? 8 * t * t * t * t : 1 - Math.pow(-2 * t + 2, 4) / 2),
});

/** The camera at `frame`, read off a key list. Pure: any frame, any order. */
export const cameraAt = (keys, frame) => {
  if (frame <= keys[0].frame) return keys[0];
  for (let i = 1; i < keys.length; i += 1) {
    const to = keys[i];
    if (frame <= to.frame) {
      const from = keys[i - 1];
      const t = EASE[to.ease](
        clamp01((frame - from.frame) / Math.max(1, to.frame - from.frame))
      );
      return { ty: lerp(from.ty, to.ty, t), scale: lerp(from.scale, to.scale, t) };
    }
  }
  return keys[keys.length - 1];
};
