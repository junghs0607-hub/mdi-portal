import React from "react";
import {
  AbsoluteFill,
  Audio,
  Img,
  interpolate,
  OffthreadVideo,
  Sequence,
  useCurrentFrame,
} from "remotion";
import {Caption, CompositionProps, SceneTiming} from "./types";

const captionStyle: React.CSSProperties = {
  position: "absolute",
  bottom: "9%",
  left: "8%",
  right: "8%",
  textAlign: "center",
  color: "#fff",
  background: "rgba(0,0,0,0.55)",
  padding: "10px 18px",
  borderRadius: 12,
  fontSize: 42,
  fontWeight: 700,
  lineHeight: 1.3,
  textShadow: "0 2px 8px rgba(0,0,0,0.8)",
};

const CaptionLayer: React.FC<{caption: Caption}> = ({caption}) => {
  const frame = useCurrentFrame();
  const rel = frame - caption.from;
  if (rel < 0 || rel >= caption.durationInFrames) {
    return null;
  }
  const opacity = interpolate(
    rel,
    [0, 5, Math.max(6, caption.durationInFrames - 5), caption.durationInFrames],
    [0, 1, 1, 0],
    {extrapolateLeft: "clamp", extrapolateRight: "clamp"}
  );
  return (
    <div style={{...captionStyle, opacity}}>{caption.text}</div>
  );
};

const GradientBackground: React.FC<{index: number}> = ({index}) => {
  const hue = (index * 47) % 360;
  return (
    <AbsoluteFill
      style={{
        background: `linear-gradient(160deg, hsl(${hue}, 60%, 30%), hsl(${(hue + 40) % 360}, 60%, 12%))`,
      }}
    />
  );
};

const Scene: React.FC<{scene: SceneTiming; index: number}> = ({scene, index}) => {
  const isRealtimeVideo = scene.videoFormat === "mp4" || scene.videoFormat === "webm";
  return (
    <AbsoluteFill style={{backgroundColor: "#000"}}>
      {scene.videoUrl ? (
        isRealtimeVideo ? (
          <OffthreadVideo
            src={scene.videoUrl}
            style={{width: "100%", height: "100%", objectFit: "cover"}}
          />
        ) : (
          <Img
            src={scene.videoUrl}
            style={{width: "100%", height: "100%", objectFit: "cover"}}
          />
        )
      ) : (
        <GradientBackground index={index} />
      )}

      {scene.audioUrl ? <Audio src={scene.audioUrl} /> : null}

      {scene.captions.map((c, i) => (
        <CaptionLayer key={i} caption={c} />
      ))}
    </AbsoluteFill>
  );
};

export const FinalVideo: React.FC<CompositionProps> = ({scenes}) => {
  return (
    <>
      {scenes.map((scene, i) => (
        <Sequence
          key={i}
          from={scene.from}
          durationInFrames={scene.durationInFrames}
        >
          <Scene scene={scene} index={i} />
        </Sequence>
      ))}
    </>
  );
};
