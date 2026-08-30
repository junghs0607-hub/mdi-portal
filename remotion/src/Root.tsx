import React from "react";
import {Composition} from "remotion";
import {FinalVideo} from "./FinalVideo";
import {CompositionProps} from "./types";

export const defaultProps: CompositionProps = {
  fps: 30,
  width: 1080,
  height: 1920,
  aspect_ratio: "9:16",
  durationInFrames: 1,
  durationSeconds: 1,
  scenes: [],
};

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="Final"
      component={FinalVideo}
      calculateMetadata={({props}) => ({
        // Scene + audio timing comes from the server-built manifest.
        durationInFrames: Math.max(1, props.durationInFrames || 1),
        fps: props.fps || 30,
        width: props.width || 1080,
        height: props.height || 1920,
      })}
      defaultProps={defaultProps}
    />
  );
};
