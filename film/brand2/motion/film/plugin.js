import { DURATION_FRAMES, FILM } from "./config.js";
import { FilmScene } from "./Scene.jsx";

export const filmPlugin = Object.freeze({
  id: "assay-brand-film",
  defaultProps: {},
  SceneComponent: FilmScene,
  resolveSceneContext: () => ({
    layout: { videoWidth: FILM.width, videoHeight: FILM.height },
  }),
  getDurationInFrames: ({ fps }) =>
    Math.max(1, Math.round((DURATION_FRAMES / FILM.fps) * (fps ?? FILM.fps))),
  buildSceneProps: ({ frame, fps, sceneContext }) => ({
    ...sceneContext,
    frame,
    fps,
  }),
  getLayout: ({ sceneContext }) => sceneContext.layout,
});
