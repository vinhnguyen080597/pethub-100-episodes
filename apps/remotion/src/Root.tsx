import React from "react";
import { CalculateMetadataFunction, Composition, staticFile } from "remotion";
import { HybridEpisode } from "./compositions/HybridEpisode";
import {
  collectManifestAssets,
  DEFAULT_EPISODE_ID,
  episodeDurationInFrames,
  type CaptionsFile,
  type EpisodeManifest,
  type HybridEpisodeProps,
} from "./lib/episode";

const defaultProps: HybridEpisodeProps = {
  episodeId: DEFAULT_EPISODE_ID,
  manifest: null,
  captions: null,
  availableAssets: [],
  loadError: null,
};

const assetExists = async (path: string, abortSignal: AbortSignal): Promise<boolean> => {
  try {
    const response = await fetch(staticFile(path), { method: "HEAD", signal: abortSignal });
    if (response.ok) {
      return true;
    }
    const fallback = await fetch(staticFile(path), { method: "GET", signal: abortSignal });
    return fallback.ok;
  } catch {
    return false;
  }
};

export const calculateHybridMetadata: CalculateMetadataFunction<HybridEpisodeProps> = async ({
  props,
  abortSignal,
}) => {
  const episodeId = props.episodeId?.trim() || DEFAULT_EPISODE_ID;

  try {
    const manifestResponse = await fetch(staticFile(`episodes/${episodeId}/manifest.json`), {
      signal: abortSignal,
    });
    if (!manifestResponse.ok) {
      throw new Error(
        `Không đọc được episodes/${episodeId}/manifest.json. Kiểm tra episodeId và symlink apps/remotion/public/episodes.`,
      );
    }

    const manifest = (await manifestResponse.json()) as EpisodeManifest;
    if (!manifest?.shots?.length || !manifest.resolution || !manifest.fps) {
      throw new Error(`Manifest của ${episodeId} thiếu shots, resolution hoặc fps.`);
    }

    let captions: CaptionsFile | null = null;
    try {
      const captionsResponse = await fetch(
        staticFile(`episodes/${episodeId}/audio/captions.json`),
        { signal: abortSignal },
      );
      if (captionsResponse.ok) {
        captions = (await captionsResponse.json()) as CaptionsFile;
      }
    } catch {
      captions = null;
    }

    const assetPaths = collectManifestAssets(manifest);
    const availability = await Promise.all(
      assetPaths.map(async (path) => ((await assetExists(path, abortSignal)) ? path : null)),
    );

    return {
      durationInFrames: Math.max(1, episodeDurationInFrames(manifest)),
      fps: manifest.fps,
      width: manifest.resolution.width,
      height: manifest.resolution.height,
      defaultOutName: episodeId,
      props: {
        episodeId,
        manifest,
        captions,
        availableAssets: availability.filter((path): path is string => Boolean(path)),
        loadError: null,
      },
    };
  } catch (error) {
    const detail = error instanceof Error ? error.message : String(error);
    return {
      durationInFrames: 90,
      fps: 30,
      width: 1080,
      height: 1920,
      props: {
        episodeId,
        manifest: null,
        captions: null,
        availableAssets: [],
        loadError: detail,
      },
    };
  }
};

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="HybridEpisode"
      component={HybridEpisode}
      durationInFrames={300}
      fps={30}
      width={1080}
      height={1920}
      defaultProps={defaultProps}
      calculateMetadata={calculateHybridMetadata}
    />
  );
};
