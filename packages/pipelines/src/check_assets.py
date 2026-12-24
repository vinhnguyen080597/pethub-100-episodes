from __future__ import annotations

import argparse
import json
from pathlib import Path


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
    missing: list[str] = []

    ref_voice = data.get("audio_pipeline", {}).get("ref_voice")
    if ref_voice and not (args.repo_root / ref_voice).exists():
        missing.append(f"ref_voice: {ref_voice}")

    for shot in data.get("shots", []):
        sid = shot.get("id", "unknown")
        if "source" in shot and shot["source"]:
            p = args.repo_root / shot["source"]
            if not p.exists():
                missing.append(f"{sid}.source: {shot['source']}")
        for layer in shot.get("layers", []) or []:
            p = args.repo_root / layer
            if not p.exists():
                missing.append(f"{sid}.layer: {layer}")
        audio = shot.get("audio")
        if audio and not (args.repo_root / audio).exists():
            missing.append(f"{sid}.audio: {audio}")

    if missing:
        print("MISSING ASSETS:")
        for item in missing:
            print(f"  - {item}")
        return 1

    print(f"OK: All assets referenced in {data.get('episode_id')} exist.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())