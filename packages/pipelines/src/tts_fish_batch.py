from __future__ import annotations

import argparse
import base64
import json
from pathlib import Path
import httpx


def synthesize_shot(
    client: httpx.Client,
    api_url: str,
    text: str,
    ref_audio_b64: str | None,
    ref_text: str,
    out_path: Path,
) -> None:
    payload: dict = {
        "text": text,
        "format": "wav",
        "streaming": False,
    }
    if ref_audio_b64:
        payload["references"] = [
            {
                "audio": ref_audio_b64,
                "text": ref_text,
            }
        ]

    resp = client.post(f"{api_url.rstrip('/')}/v1/tts", json=payload)
    resp.raise_for_status()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(resp.content)


def main() -> int:
    parser = argparse.ArgumentParser(description="Batch TTS via self-hosted Fish Speech API.")
    parser.add_argument("manifest", type=Path, help="Path to episode manifest.json")
    parser.add_argument(
        "--api-url",
        default="http://127.0.0.1:8080",
        help="Fish Speech API base URL",
    )
    parser.add_argument(
        "--ref-text",
        default="",
        help="Transcript of ref_voice.wav (optional, improves clone quality)",
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path(__file__).resolve().parents[3],
    )
    parser.add_argument("--overwrite", action="store_true", help="Re-generate existing wav files")
    args = parser.parse_args()

    data = json.loads(args.manifest.read_text(encoding="utf-8"))
    ep_id = data.get("episode_id", "ep000")
    slug = data.get("slug", "episode")
    raw_dir = args.repo_root / "episodes" / f"{ep_id}_{slug}" / "audio" / "raw_tts"

    ref_voice_rel = data.get("audio_pipeline", {}).get("ref_voice")
    ref_audio_b64: str | None = None
    if ref_voice_rel:
        ref_path = args.repo_root / ref_voice_rel
        if ref_path.exists():
            ref_audio_b64 = base64.b64encode(ref_path.read_bytes()).decode("ascii")
        else:
            print(f"WARN: ref_voice not found at {ref_path}, synthesizing without reference.")

    with httpx.Client(timeout=120.0) as client:
        for shot in data.get("shots", []):
            sid = shot["id"]
            text = (shot.get("narration") or "").strip()
            if not text:
                continue

            out_wav = raw_dir / f"{ep_id}_{sid}.wav"
            if out_wav.exists() and not args.overwrite:
                print(f"SKIP: {out_wav.name} already exists")
                continue

            print(f"TTS: {ep_id}_{sid} -> {text[:60]}...")
            synthesize_shot(client, args.api_url, text, ref_audio_b64, args.ref_text, out_wav)
            print(f"SAVED: {out_wav}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())