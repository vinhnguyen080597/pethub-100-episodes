import React from "react";
import { Audio, interpolate, staticFile, useVideoConfig } from "remotion";
import { dbToVolume, DEFAULT_BGM_DB } from "../lib/audioMix";

export const VoiceTrack: React.FC<{ src: string }> = ({ src }) => {
  return <Audio src={staticFile(src)} volume={1} />;
};

export const SfxTrack: React.FC<{ src: string; db: number }> = ({ src, db }) => {
  return <Audio src={staticFile(src)} volume={dbToVolume(db)} />;
};

export const BgmTrack: React.FC<{ src: string; db?: number }> = ({
  src,
  db = DEFAULT_BGM_DB,
}) => {
  const { durationInFrames, fps } = useVideoConfig();
  const base = dbToVolume(db);
  const fade = Math.max(1, Math.round(fps * 0.6));

  return (
    <Audio
      src={staticFile(src)}
      loop
      volume={(frame) =>
        interpolate(
          frame,
          [0, fade, Math.max(fade + 1, durationInFrames - fade), durationInFrames],
          [0, base, base, 0],
          { extrapolateLeft: "clamp", extrapolateRight: "clamp" },
        )
      }
    />
  );
};
