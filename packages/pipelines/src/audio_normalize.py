from __future__ import annotations

import argparse
import shutil
import subprocess
from pathlib import Path


def normalize_wav(src: Path, dst: Path, lufs: float = -16.0) -> None:
    if shutil.which("ffmpeg") is None:
        raise SystemExit("ffmpeg not found in PATH; cannot normalize TTS audio")
    dst.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        str(src),
        "-af",
        f"loudnorm=I={lufs}:TP=-1.5:LRA=11",
        "-ar",
        "48000",
        "-ac",
        "1",
        str(dst),
    ]
    subprocess.run(cmd, check=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="Normalize TTS wav files with FFmpeg.")
    parser.add_argument("input_dir", type=Path, help="Directory with raw_tts/*.wav")
    parser.add_argument("output_dir", type=Path, help="Directory for norm_tts/*.wav")
    parser.add_argument("--lufs", type=float, default=-16.0)
    args = parser.parse_args()

    wavs = sorted(args.input_dir.glob("*.wav"))
    if not wavs:
        print(f"No .wav files found in {args.input_dir}")
        return 1

    for wav in wavs:
        out = args.output_dir / wav.name
        normalize_wav(wav, out, args.lufs)
        print(f"Normalized: {wav.name} -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())