import { DURATION_FRAMES, FILM } from "./config.js";
import { FilmScene } from "./Scene.jsx";

const resolveVariant = (params) => (params?.variant === "full" ? "full" : "sample");

export const filmPlugin = Object.freeze({
  id: "assay-brand-film",
  defaultProps: { variant: "sample" },
  SceneComponent: FilmScene,
  resolveSceneContext: (pluginParams) => ({
    variant: resolveVariant(pluginParams),
    layout: { videoWidth: FILM.width, videoHeight: FILM.height },
  }),
  getDurationInFrames: ({ fps, sceneContext }) =>
    Math.max(1, Math.round((DURATION_FRAMES / FILM.fps) * (fps ?? FILM.fps))),
  buildSceneProps: ({ frame, fps, sceneContext }) => ({
    ...sceneContext,
    frame,
    fps,
  }),
  getLayout: ({ sceneContext }) => sceneContext.layout,
});
