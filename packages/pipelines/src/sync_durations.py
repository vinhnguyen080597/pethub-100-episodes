"""Sync manifest duration_sec from normalized TTS audio lengths."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
from pathlib import Path


VIDEO_EXTS = {".mp4", ".mov", ".webm", ".mkv"}


def resolve_manifest(args: argparse.Namespace) -> Path:
    if args.manifest:
        return args.manifest
    if args.episode:
        return args.repo_root / "episodes" / args.episode / "manifest.json"
    raise SystemExit("Provide manifest.json or --episode ep001_ear_mites")


def ffprobe_duration(path: Path) -> float:
    if shutil.which("ffprobe") is None:
        raise SystemExit("ffprobe not found in PATH")
    result = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=nw=1:nk=1",
            str(path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return float(result.stdout.strip())


def detect_indent(raw: str) -> int:
    for line in raw.splitlines():
        if line.startswith(" "):
            return len(line) - len(line.lstrip(" "))
    return 4


def main() -> int:
    parser = argparse.ArgumentParser(description="Sync shot duration_sec from audio length.")
    parser.add_argument("manifest", nargs="?", type=Path)
    parser.add_argument("--episode")
    parser.add_argument("--padding", type=float, default=0.25)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path(__file__).resolve().parents[3],
    )
    args = parser.parse_args()

    manifest_path = resolve_manifest(args)
    raw = manifest_path.read_text(encoding="utf-8")
    data = json.loads(raw)
    indent = detect_indent(raw)

    print(f"{'shot':<6} {'old':>8} {'audio':>8} {'new':>8}")
    warnings: list[str] = []

    for shot in data.get("shots", []):
        sid = shot.get("id", "?")
        old = shot.get("duration_sec")
        audio_rel = shot.get("audio")
        if not audio_rel:
            print(f"{sid:<6} {str(old):>8} {'-':>8} {str(old):>8}")
            continue

        audio_path = args.repo_root / audio_rel
        if not audio_path.exists():
            raise SystemExit(f"Missing audio for {sid}: {audio_rel}")

        audio_dur = ffprobe_duration(audio_path)
        new_dur = round(audio_dur + args.padding, 2)
        print(f"{sid:<6} {str(old):>8} {audio_dur:8.2f} {new_dur:8.2f}")

        source = shot.get("source")
        if source:
            source_path = args.repo_root / source
            if source_path.suffix.lower() in VIDEO_EXTS and source_path.exists():
                video_dur = ffprobe_duration(source_path)
                if video_dur + 1e-3 < new_dur:
                    warnings.append(
                        f"{sid}: video {source} is {video_dur:.2f}s, shorter than duration_sec {new_dur:.2f}s"
                    )

        if not args.dry_run:
            if old and float(old) > 0 and abs(float(old) - new_dur) > 0.009:
                scale = new_dur / float(old)
                for item in shot.get("highlights") or []:
                    if "at_sec" in item:
                        item["at_sec"] = round(min(float(item["at_sec"]) * scale, max(new_dur - 0.05, 0.0)), 2)
            shot["duration_sec"] = new_dur

    for warning in warnings:
        print(f"WARN: {warning}")

    if args.dry_run:
        print("DRY-RUN: manifest not written")
        return 0

    backup = manifest_path.with_suffix(manifest_path.suffix + ".bak")
    shutil.copy2(manifest_path, backup)
    manifest_path.write_text(
        json.dumps(data, ensure_ascii=False, indent=indent) + "\n",
        encoding="utf-8",
    )
    print(f"WROTE: {manifest_path}")
    print(f"BACKUP: {backup}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
