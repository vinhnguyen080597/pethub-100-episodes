export const DEFAULT_EPISODE_ID = "ep001_ear_mites";

export interface Callout {
  text: string;
  x: number;
  y: number;
}

export interface Highlight {
  label: string;
  at_sec: number;
  x: number;
  y: number;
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
  sfx?: string;
  duration_sec?: number;
  narration?: string;
  narration_personal?: string;
  narration_pethub?: string;
  callout?: Callout | null;
  highlights?: Highlight[];
  pethub_badge?: string;
}

export interface CaptionWord {
  shot_id: string;
  word: string;
  start: number;
  end: number;
  start_frame: number;
  end_frame: number;
}

export interface CaptionsFile {
  episode_id: string;
  language: string;
  fps: number;
  words: CaptionWord[];
}

export interface EpisodeManifest {
  episode_id: string;
  slug: string;
  title: string;
  fps: number;
  resolution: { width: number; height: number };
  show_brand_badge?: boolean;
  show_vet_disclaimer?: boolean;
  captions?: {
    enabled?: boolean;
    position?: number;
  };
  audio_mix?: {
    sfx_db?: number;
    bgm_db?: number;
  };
  audio_pipeline?: {
    tts_engine?: string;
    ref_voice?: string;
    normalize_lufs?: number;
    bgm?: string;
    tts_speed?: number;
  };
  shots: Shot[];
}

export interface HybridEpisodeProps extends Record<string, unknown> {
  episodeId: string;
  manifest: EpisodeManifest | null;
  captions: CaptionsFile | null;
  availableAssets: string[];
  loadError: string | null;
}

export const collectManifestAssets = (manifest: EpisodeManifest): string[] => {
  const paths = new Set<string>();
  if (manifest.audio_pipeline?.bgm) {
    paths.add(manifest.audio_pipeline.bgm);
  }
  for (const shot of manifest.shots) {
    if (shot.source) {
      paths.add(shot.source);
    }
    if (shot.audio) {
      paths.add(shot.audio);
    }
    if (shot.sfx) {
      paths.add(shot.sfx);
    }
    for (const layer of shot.layers ?? []) {
      paths.add(layer);
    }
  }
  return [...paths];
};

export const episodeDurationInFrames = (manifest: EpisodeManifest): number => {
  return manifest.shots.reduce((sum, shot) => {
    const durSec = shot.duration_sec ?? 5;
    return sum + Math.max(1, Math.round(durSec * manifest.fps));
  }, 0);
};
