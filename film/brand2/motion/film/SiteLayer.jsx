import React from "react";
import { Img, staticFile } from "remotion";

/**
 * One real capture of the live site, framed by a camera.
 *
 * `cx`/`cy` are the centre of the shot in the page's own CSS pixels (the page
 * is 1920 CSS px wide and the capture is 2x), `zoom` is screen pixels per CSS
 * pixel. Nothing is redrawn: the layer is the screenshot, cropped by the frame.
 */
export const SiteLayer = ({
  src,
  crop,
  cx,
  cy,
  zoom,
  offsetY = 0,
  blur = 0,
  opacity = 1,
  originX = 960,
  originY = 540,
}) => {
  const scale = zoom / 2;
  const left = originX - cx * zoom;
  const top = originY - (cy - crop.cssY) * zoom + offsetY;

  return (
    <div
      style={{
        position: "absolute",
        left,
        top,
        width: crop.width,
        height: crop.height,
        transform: `scale(${scale})`,
        transformOrigin: "0 0",
        opacity,
        filter: blur > 0.05 ? `blur(${blur}px)` : undefined,
        willChange: "transform",
      }}
    >
      <Img
        src={staticFile(src)}
        style={{ width: crop.width, height: crop.height, display: "block" }}
      />
    </div>
  );
};
