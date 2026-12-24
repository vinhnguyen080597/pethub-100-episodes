import React from "react";
import {
  AbsoluteFill,
  Audio,
  Img,
  OffthreadVideo,
  Sequence,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";

export interface Callout {
  text: string;
  x: number; // 0..1
  y: number; // 0..1
}

export interface Highlight {
  label: string;
  at_sec: number;
  x: number; // 0..1
  y: number; // 0..1
}

export interface Shot {
  id: string;
  type:
    | "real_pov"
    | "transition_ai"
    | "exploded_3d_remotion"
    | "blender_loop"
    | "real_pov_cta";
  source?: string;
  layers?: string[];
  audio?: string;
  duration_sec?: number;
  narration?: string;
  callout?: Callout | null;
  highlights?: Highlight[];
  pethub_badge?: string;
}

export interface EpisodeManifest {
  episode_id: string;
  slug: string;
  title: string;
  fps: number;
  resolution: { width: number; height: number };
  shots: Shot[];
}

const CalloutOverlay: React.FC<{ text: string; x: number; y: number }> = ({
  text,
  x,
  y,
}) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const enter = spring({ frame, fps, config: { damping: 16, stiffness: 120 } });

  const px = x * width;
  const py = y * height;
  const labelLeft = x > 0.55 ? Math.max(48, px - 360) : Math.min(width - 420, px + 48);
  const labelTop = Math.max(120, Math.min(height - 320, py - 90));

  return (
    <AbsoluteFill style={{ pointerEvents: "none" }}>
      <svg width={width} height={height} style={{ position: "absolute", inset: 0 }}>
        <circle
          cx={px}
          cy={py}
          r={interpolate(enter, [0, 1], [0, 12])}
          fill="#22d3ee"
          stroke="#0f172a"
          strokeWidth={4}
        />
        <line
          x1={px}
          y1={py}
          x2={labelLeft + (x > 0.55 ? 280 : 0)}
          y2={labelTop + 34}
          stroke="#22d3ee"
          strokeWidth={4}
          opacity={enter}
        />
      </svg>
      <div
        style={{
          position: "absolute",
          left: labelLeft,
          top: labelTop,
          maxWidth: 340,
          padding: "12px 18px",
          borderRadius: 12,
          backgroundColor: "rgba(15, 23, 42, 0.88)",
          border: "2px solid #22d3ee",
          color: "#f8fafc",
          fontFamily: "Inter, system-ui, sans-serif",
          fontSize: 28,
          fontWeight: 700,
          lineHeight: 1.25,
          opacity: enter,
          transform: `translateY(${interpolate(enter, [0, 1], [12, 0])}px)`,
        }}
      >
        {text}
      </div>
    </AbsoluteFill>
  );
};

const ExplodedLayersShot: React.FC<{ shot: Shot }> = ({ shot }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const layers = shot.layers ?? [];
  const spread = spring({ frame, fps, config: { damping: 20, stiffness: 60 } });

  return (
    <AbsoluteFill style={{ backgroundColor: "#0b1120" }}>
      {layers.map((layerPath, idx) => {
        const offsetX = interpolate(spread, [0, 1], [0, (idx - (layers.length - 1) / 2) * 34]);
        const offsetY = interpolate(spread, [0, 1], [0, (idx - (layers.length - 1) / 2) * -18]);
        const scale = interpolate(spread, [0, 1], [1, 1.04 + idx * 0.015]);

        return (
          <Img
            key={layerPath}
            src={staticFile(layerPath)}
            style={{
              position: "absolute",
              width: "100%",
              height: "100%",
              objectFit: "contain",
              transform: `translate(${offsetX}px, ${offsetY}px) scale(${scale})`,
            }}
          />
        );
      })}

      {(shot.highlights ?? []).map((h) => {
        const startFrame = Math.round(h.at_sec * fps);
        return (
          <Sequence key={`${h.label}-${h.at_sec}`} from={startFrame} durationInFrames={Math.round(fps * 3.5)}>
            <CalloutOverlay text={h.label} x={h.x} y={h.y} />
          </Sequence>
        );
      })}
    </AbsoluteFill>
  );
};

export const HybridEpisode: React.FC<{ manifest: EpisodeManifest }> = ({ manifest }) => {
  const { fps } = useVideoConfig();
  let cursorFrame = 0;

  return (
    <AbsoluteFill style={{ backgroundColor: "#000" }}>
      {manifest.shots.map((shot) => {
        const durSec = shot.duration_sec ?? 5;
        const durationInFrames = Math.max(1, Math.round(durSec * fps));
        const from = cursorFrame;
        cursorFrame += durationInFrames;

        return (
          <Sequence key={shot.id} from={from} durationInFrames={durationInFrames}>
            {shot.audio ? <Audio src={staticFile(shot.audio)} /> : null}

            {shot.type === "exploded_3d_remotion" ? (
              <ExplodedLayersShot shot={shot} />
            ) : (
              <AbsoluteFill style={{ backgroundColor: "#05070c" }}>
                {shot.source ? (
                  <OffthreadVideo
                    src={staticFile(shot.source)}
                    style={{ width: "100%", height: "100%", objectFit: "cover" }}
                    muted
                  />
                ) : null}
                {shot.callout ? (
                  <CalloutOverlay text={shot.callout.text} x={shot.callout.x} y={shot.callout.y} />
                ) : null}
                {shot.pethub_badge ? (
                  <div
                    style={{
                      position: "absolute",
                      left: 56,
                      right: 160,
                      bottom: 220, // chừa safe-area TikTok/Reels
                      padding: "16px 24px",
                      borderRadius: 16,
                      backgroundColor: "rgba(15, 23, 42, 0.9)",
                      border: "2px solid #38bdf8",
                      color: "#e0f2fe",
                      fontFamily: "Inter, system-ui, sans-serif",
                      fontSize: 30,
                      fontWeight: 700,
                      textAlign: "center",
                    }}
                  >
                    {shot.pethub_badge}
                  </div>
                ) : null}
              </AbsoluteFill>
            )}
          </Sequence>
        );
      })}
    </AbsoluteFill>
  );
};