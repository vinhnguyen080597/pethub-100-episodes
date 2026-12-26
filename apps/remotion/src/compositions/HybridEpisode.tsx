import React from "react";
import {
  AbsoluteFill,
  Img,
  OffthreadVideo,
  Sequence,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { BgmTrack, SfxTrack, VoiceTrack } from "../components/EpisodeAudio";
import { VetDisclaimer } from "../components/VetDisclaimer";
import { WordCaptions } from "../components/WordCaptions";
import { DEFAULT_SFX_DB } from "../lib/audioMix";
import { hasAsset } from "../lib/availableAssets";
import type { EpisodeManifest, HybridEpisodeProps, Shot } from "../lib/episode";
import { fontFamily } from "../lib/fonts";

const IMAGE_EXT = /\.(png|jpe?g|webp|gif)$/i;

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
  const labelLeft = x > 0.55 ? Math.max(48, px - 420) : Math.min(width - 500, px + 48);
  const labelTop = Math.max(120, Math.min(height - 520, py - 90));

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
          maxWidth: 440,
          padding: "12px 18px",
          borderRadius: 12,
          backgroundColor: "rgba(15, 23, 42, 0.88)",
          border: "2px solid #22d3ee",
          color: "#f8fafc",
          fontFamily,
          fontSize: 28,
          fontWeight: 700,
          lineHeight: 1.35,
          opacity: enter,
          translate: `0 ${interpolate(enter, [0, 1], [12, 0])}px`,
        }}
      >
        {text}
      </div>
    </AbsoluteFill>
  );
};

const MissingAssetPlate: React.FC<{ shotId: string; detail: string }> = ({
  shotId,
  detail,
}) => {
  return (
    <AbsoluteFill
      style={{
        backgroundColor: "#0b1120",
        justifyContent: "center",
        alignItems: "center",
        padding: 64,
      }}
    >
      <div
        style={{
          color: "#e2e8f0",
          fontFamily,
          textAlign: "center",
        }}
      >
        <div style={{ fontSize: 28, fontWeight: 700, marginBottom: 16 }}>
          {shotId}: thiếu asset preview
        </div>
        <div style={{ fontSize: 22, lineHeight: 1.4, color: "#94a3b8" }}>{detail}</div>
      </div>
    </AbsoluteFill>
  );
};

const LoadErrorPlate: React.FC<{ episodeId: string; detail: string }> = ({
  episodeId,
  detail,
}) => {
  return (
    <AbsoluteFill
      style={{
        backgroundColor: "#0b1120",
        justifyContent: "center",
        alignItems: "center",
        padding: 72,
      }}
    >
      <div style={{ color: "#e2e8f0", fontFamily, textAlign: "center" }}>
        <div style={{ fontSize: 34, fontWeight: 800, marginBottom: 18 }}>
          Không tải được tập {episodeId}
        </div>
        <div style={{ fontSize: 24, lineHeight: 1.45, color: "#94a3b8" }}>{detail}</div>
      </div>
    </AbsoluteFill>
  );
};

const ShotMedia: React.FC<{ source: string }> = ({ source }) => {
  const mediaStyle: React.CSSProperties = {
    width: "100%",
    height: "100%",
    objectFit: "cover",
  };

  if (IMAGE_EXT.test(source)) {
    return <Img src={staticFile(source)} style={mediaStyle} />;
  }

  return <OffthreadVideo src={staticFile(source)} style={mediaStyle} muted />;
};

const ExplodedLayersShot: React.FC<{
  shot: Shot;
  availableAssets: string[];
}> = ({ shot, availableAssets }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const layers = (shot.layers ?? []).filter((layerPath) =>
    hasAsset(layerPath, availableAssets),
  );
  const spread = spring({ frame, fps, config: { damping: 20, stiffness: 60 } });
  const videoSource =
    shot.source && hasAsset(shot.source, availableAssets) ? shot.source : null;

  if (!videoSource && layers.length === 0) {
    return (
      <MissingAssetPlate
        shotId={shot.id}
        detail={shot.source || (shot.layers ?? []).join("\n") || "Chưa có clean plate"}
      />
    );
  }

  return (
    <AbsoluteFill style={{ backgroundColor: "#0b1120" }}>
      {videoSource ? (
        <ShotMedia source={videoSource} />
      ) : (
        layers.map((layerPath, idx) => {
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
        })
      )}

      {(shot.highlights ?? []).map((h) => {
        const startFrame = Math.round(h.at_sec * fps);
        return (
          <Sequence
            key={`${h.label}-${h.at_sec}`}
            from={startFrame}
            durationInFrames={Math.round(fps * 2.0)}
          >
            <CalloutOverlay text={h.label} x={h.x} y={h.y} />
          </Sequence>
        );
      })}
    </AbsoluteFill>
  );
};

const BrandBadge: React.FC<{ text: string }> = ({ text }) => {
  return (
    <div
      style={{
        position: "absolute",
        left: 56,
        right: 160,
        top: "78%",
        padding: "16px 24px",
        borderRadius: 16,
        backgroundColor: "rgba(15, 23, 42, 0.9)",
        border: "2px solid #38bdf8",
        color: "#e0f2fe",
        fontFamily,
        fontSize: 30,
        fontWeight: 700,
        textAlign: "center",
      }}
    >
      {text}
    </div>
  );
};

const ShotScene: React.FC<{
  shot: Shot;
  manifest: EpisodeManifest;
  availableAssets: string[];
}> = ({ shot, manifest, availableAssets }) => {
  const showBadge = manifest.show_brand_badge === true && Boolean(shot.pethub_badge);
  const sfxDb = manifest.audio_mix?.sfx_db ?? DEFAULT_SFX_DB;

  return (
    <AbsoluteFill>
      {hasAsset(shot.audio, availableAssets) && shot.audio ? (
        <VoiceTrack src={shot.audio} />
      ) : null}
      {hasAsset(shot.sfx, availableAssets) && shot.sfx ? (
        <SfxTrack src={shot.sfx} db={sfxDb} />
      ) : null}

      {shot.type === "exploded_3d_remotion" ? (
        <ExplodedLayersShot shot={shot} availableAssets={availableAssets} />
      ) : (
        <AbsoluteFill style={{ backgroundColor: "#05070c" }}>
          {hasAsset(shot.source, availableAssets) && shot.source ? (
            <ShotMedia source={shot.source} />
          ) : (
            <MissingAssetPlate shotId={shot.id} detail={shot.source ?? "Chưa có source"} />
          )}
          {shot.callout ? (
            <CalloutOverlay text={shot.callout.text} x={shot.callout.x} y={shot.callout.y} />
          ) : null}
          {showBadge && shot.pethub_badge ? <BrandBadge text={shot.pethub_badge} /> : null}
        </AbsoluteFill>
      )}
    </AbsoluteFill>
  );
};

export const HybridEpisode: React.FC<HybridEpisodeProps> = ({
  episodeId,
  manifest,
  captions,
  availableAssets,
  loadError,
}) => {
  const { fps } = useVideoConfig();

  if (loadError || !manifest) {
    return (
      <LoadErrorPlate
        episodeId={episodeId}
        detail={loadError ?? "Thiếu manifest.json hoặc props chưa được calculateMetadata nạp."}
      />
    );
  }

  let cursorFrame = 0;
  const captionsEnabled = manifest.captions?.enabled !== false;
  const showDisclaimer = manifest.show_vet_disclaimer !== false;
  const bgm = manifest.audio_pipeline?.bgm;

  return (
    <AbsoluteFill style={{ backgroundColor: "#000" }}>
      {bgm && hasAsset(bgm, availableAssets) ? (
        <BgmTrack src={bgm} db={manifest.audio_mix?.bgm_db} />
      ) : null}

      {manifest.shots.map((shot) => {
        const durSec = shot.duration_sec ?? 5;
        const durationInFrames = Math.max(1, Math.round(durSec * fps));
        const from = cursorFrame;
        cursorFrame += durationInFrames;

        return (
          <Sequence key={shot.id} from={from} durationInFrames={durationInFrames}>
            <ShotScene
              shot={shot}
              manifest={manifest}
              availableAssets={availableAssets}
            />
          </Sequence>
        );
      })}

      {captionsEnabled && captions?.words?.length ? (
        <WordCaptions words={captions.words} position={manifest.captions?.position ?? 0.64} />
      ) : null}
      {showDisclaimer ? <VetDisclaimer /> : null}
    </AbsoluteFill>
  );
};
