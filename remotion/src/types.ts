export type Caption = {
  from: number;
  durationInFrames: number;
  text: string;
};

export type SceneTiming = {
  scene_number: number;
  from: number;
  durationInFrames: number;
  durationSeconds: number;
  videoDurationSeconds: number;
  hasVideo: boolean;
  audioDurationSeconds: number;
  hasAudio: boolean;
  audioLeadInSeconds: number;
  audioLeadOutSeconds: number;
  captions: Caption[];
  videoUrl?: string;
  videoFormat?: string;
  audioUrl?: string;
  audioFormat?: string;
};

export type CompositionProps = {
  fps: number;
  width: number;
  height: number;
  aspect_ratio?: string;
  durationInFrames: number;
  durationSeconds?: number;
  scenes: SceneTiming[];
};
