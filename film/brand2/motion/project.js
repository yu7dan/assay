import { filmPlugin } from "./film/plugin.js";

export const ACTIVE_COMPOSITION = Object.freeze({
  id: "AssayBrandSample",
  fps: 30,
  plugin: filmPlugin,
});

export const ACTIVE_COMPOSITION_ID = ACTIVE_COMPOSITION.id;
