from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
from pathlib import Path

VIDEO_EXTS = {".mp4", ".mov", ".webm", ".mkv"}
PETHUB_RE = re.compile(r"pethub", re.IGNORECASE)


def ffprobe_json(path: Path) -> dict:
    result = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_streams",
            "-show_format",
            "-of",
            "json",
            str(path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(result.stdout)


def integrated_lufs(path: Path) -> float | None:
    result = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", str(path), "-af", "ebur128", "-f", "null", "-"],
        check=True,
        capture_output=True,
        text=True,
    )
    text = result.stderr
    block = text.split("Integrated loudness:")[-1] if "Integrated loudness:" in text else text
    for line in block.splitlines():
        stripped = line.strip()
        if stripped.startswith("I:"):
            token = stripped.split()[1]
            try:
                return float(token)
            except ValueError:
                return None
    return None


def display_texts(data: dict) -> list[str]:
    texts = [str(data.get("title") or "")]
    for shot in data.get("shots", []):
        if shot.get("narration"):
            texts.append(str(shot["narration"]))
        callout = shot.get("callout") or {}
        if isinstance(callout, dict) and callout.get("text"):
            texts.append(str(callout["text"]))
        for highlight in shot.get("highlights") or []:
            if highlight.get("label"):
                texts.append(str(highlight["label"]))
        if data.get("show_brand_badge") is True and shot.get("pethub_badge"):
            texts.append(str(shot["pethub_badge"]))
    return texts


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate episode manifest assets.")
    parser.add_argument("manifest", type=Path, help="Path to manifest.json")
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path(__file__).resolve().parents[3],
        help="Workspace root directory",
    )
    args = parser.parse_args()

    data = json.loads(args.manifest.read_text(encoding="utf-8"))
    errors: list[str] = []
    warnings: list[str] = []
    episode_dir = args.manifest.parent

    resolution = data.get("resolution") or {}
    if resolution.get("width") != 1080 or resolution.get("height") != 1920:
        errors.append(
            f"resolution must be 1080x1920, got {resolution.get('width')}x{resolution.get('height')}"
        )
    if data.get("fps") != 30:
        errors.append(f"fps must be 30, got {data.get('fps')}")

    ref_voice = data.get("audio_pipeline", {}).get("ref_voice")
    if ref_voice and not (args.repo_root / ref_voice).exists():
        errors.append(f"ref_voice: {ref_voice}")

    if shutil.which("ffprobe") is None or shutil.which("ffmpeg") is None:
        errors.append("ffmpeg/ffprobe not found in PATH")

    for shot in data.get("shots", []):
        sid = shot.get("id", "unknown")
        source = shot.get("source")
        audio = shot.get("audio")
        audio_dur = None

        if source:
            source_path = args.repo_root / source
            if not source_path.exists():
                errors.append(f"{sid}.source: {source}")
            elif source_path.suffix.lower() in VIDEO_EXTS and shutil.which("ffprobe"):
                probe = ffprobe_json(source_path)
                video_stream = next(
                    (s for s in probe.get("streams", []) if s.get("codec_type") == "video"),
                    None,
                )
                if not video_stream:
                    errors.append(f"{sid}.source has no video stream: {source}")
                else:
                    width = video_stream.get("width")
                    height = video_stream.get("height")
                    if not width or not height:
                        errors.append(f"{sid}.source missing resolution: {source}")
                video_dur = float(probe.get("format", {}).get("duration") or 0)
                if audio:
                    audio_path = args.repo_root / audio
                    if audio_path.exists():
                        audio_dur = float(ffprobe_json(audio_path).get("format", {}).get("duration") or 0)
                        if video_dur + 1e-3 < audio_dur:
                            errors.append(
                                f"{sid}: video {source} is {video_dur:.2f}s, shorter than audio {audio_dur:.2f}s"
                            )
                duration_sec = shot.get("duration_sec")
                if duration_sec is not None and video_dur + 1e-3 < float(duration_sec):
                    warnings.append(
                        f"{sid}: video {source} is {video_dur:.2f}s, shorter than duration_sec {float(duration_sec):.2f}s"
                    )

        for layer in shot.get("layers", []) or []:
            if not (args.repo_root / layer).exists():
                errors.append(f"{sid}.layer: {layer}")

        if audio:
            audio_path = args.repo_root / audio
            if not audio_path.exists():
                errors.append(f"{sid}.audio: {audio}")

        sfx = shot.get("sfx")
        if sfx and not (args.repo_root / sfx).exists():
            warnings.append(f"{sid}.sfx missing, will skip: {sfx}")

    bgm = (data.get("audio_pipeline") or {}).get("bgm")
    if bgm and not (args.repo_root / bgm).exists():
        warnings.append(f"bgm missing, will skip: {bgm}")

    norm_dir = episode_dir / "audio" / "norm_tts"
    wavs = sorted(norm_dir.glob("*.wav")) if norm_dir.exists() else []
    if not wavs:
        errors.append(f"no wav files in {norm_dir}")
    for wav in wavs:
        if shutil.which("ffprobe") is None:
            break
        probe = ffprobe_json(wav)
        stream = next((s for s in probe.get("streams", []) if s.get("codec_type") == "audio"), None)
        if not stream:
            errors.append(f"{wav.name}: no audio stream")
            continue
        if int(stream.get("sample_rate") or 0) != 48000:
            errors.append(f"{wav.name}: sample_rate {stream.get('sample_rate')} != 48000")
        if int(stream.get("channels") or 0) != 1:
            errors.append(f"{wav.name}: channels {stream.get('channels')} != 1")
        if shutil.which("ffmpeg"):
            lufs = integrated_lufs(wav)
            if lufs is None:
                errors.append(f"{wav.name}: could not measure integrated LUFS")
            elif abs(lufs - (-16.0)) > 1.0:
                errors.append(f"{wav.name}: integrated loudness {lufs:.1f} LUFS outside -16 ±1")

    captions_path = episode_dir / "audio" / "captions.json"
    if not captions_path.exists():
        errors.append(f"missing captions: {captions_path}")
    else:
        try:
            captions = json.loads(captions_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            errors.append(f"captions.json is not valid JSON: {exc}")
            captions = None
        if captions is not None:
            words = captions.get("words")
            if not isinstance(words, list) or not words:
                errors.append("captions.json has no words[]")
            else:
                prev_start = -1.0
                for index, word in enumerate(words):
                    try:
                        start = float(word["start"])
                        end = float(word["end"])
                    except (KeyError, TypeError, ValueError):
                        errors.append(f"captions word #{index} missing numeric start/end")
                        break
                    if end < start:
                        errors.append(f"captions word #{index} end < start")
                        break
                    if start + 1e-6 < prev_start:
                        errors.append(f"captions timestamps are not increasing at word #{index}")
                        break
                    prev_start = start

    if data.get("show_brand_badge") is False:
        for text in display_texts(data):
            if PETHUB_RE.search(text):
                warnings.append(
                    "show_brand_badge is false but narration or on-screen text still mentions Pethub"
                )
                break

    if warnings:
        print("WARNINGS:")
        for item in warnings:
            print(f"  - {item}")

    if errors:
        print("ERRORS:")
        for item in errors:
            print(f"  - {item}")
        return 1

    print(f"OK: {data.get('episode_id')} passed asset, format, LUFS, and captions checks.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
