#!/usr/bin/env python3
"""Plan or run 3D-guided AI shots for an episode.

Default is --dry-run. Cloud GPU jobs run only with --execute.
Never prints secret values from .env.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
STYLE_BIBLE = REPO_ROOT / "packages" / "pipelines" / "style_bible.json"
ENV_PATH = REPO_ROOT / ".env"

PROVIDER_KEYS = {
    "comfyui": ["COMFYUI_API_URL"],
    "fal": ["FAL_KEY"],
}
OPTIONAL_PROVIDER_KEYS = {
    "comfyui": ["MODAL_TOKEN_ID", "MODAL_TOKEN_SECRET", "RUNPOD_API_KEY"],
    "fal": [],
}


def load_env_flags(path: Path) -> dict[str, bool]:
    flags: dict[str, bool] = {}
    if path.exists():
        for raw in path.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            flags[key.strip()] = bool(value.strip().strip('"').strip("'"))
    for key, present in list(flags.items()):
        if os.environ.get(key):
            flags[key] = True
    return flags


def env_present(flags: dict[str, bool], key: str) -> bool:
    return bool(flags.get(key) or os.environ.get(key))


def episode_dir(episode: str) -> Path:
    return REPO_ROOT / "episodes" / episode


def pass_dir(episode: str) -> Path:
    return episode_dir(episode) / "renders" / "passes"


def existing(path: Path) -> bool:
    return path.exists()


def shot_jobs(episode: str, shot: str, bible: dict) -> list[dict]:
    ep = episode_dir(episode)
    passes = pass_dir(episode)
    hero = ep / "clean_plates" / "hero_ref.png"
    jobs: list[dict] = []

    if shot in {"s02", "all"}:
        first = ep / "raw" / "pov_hook.jpg"
        last = passes / "s03_first_frame.png"
        jobs.append(
            {
                "shot": "s02",
                "task": "wan22_flf2v",
                "model": bible.get("wan", {}).get(
                    "s02_model",
                    "Wan2.2 I2V-A14B first-last-frame",
                ),
                "inputs": {
                    "first_frame": str(first.relative_to(REPO_ROOT)),
                    "last_frame": str(last.relative_to(REPO_ROOT)),
                },
                "missing": [
                    str(p.relative_to(REPO_ROOT))
                    for p in (first, last)
                    if not existing(p)
                ],
                "output": f"episodes/{episode}/ai_shots/ep001_s02_guided_v2.mp4",
                "notes": "Zoom from real ear into L-canal cutaway. 4n+1 frames, 16 fps native.",
            }
        )

    if shot in {"s03", "all"}:
        depth = passes / "s03_depth.mp4"
        jobs.append(
            {
                "shot": "s03",
                "task": "wan22_fun_control_depth",
                "model": bible.get("wan", {}).get(
                    "s03_s04_model",
                    "Wan2.2 Fun Control 14B",
                ),
                "inputs": {
                    "control_video": str(depth.relative_to(REPO_ROOT)),
                    "hero_ref": str(hero.relative_to(REPO_ROOT)),
                    "prompt": "Cotton swab enters feline vertical ear canal, jams at the L-bend, and pushes dark cerumen deeper toward the eardrum. "
                    + bible["positive_style"],
                    "negative_prompt": bible["negative_prompt"],
                },
                "missing": [
                    str(p.relative_to(REPO_ROOT))
                    for p in (depth, hero)
                    if not existing(p)
                ],
                "output": f"episodes/{episode}/ai_shots/ep001_s03_guided_v2.mp4",
                "notes": "Depth-guided L-canal cause and effect. Clean plate, no labels.",
            }
        )

    if shot in {"s04", "all"}:
        depth = passes / "s04_depth.mp4"
        jobs.append(
            {
                "shot": "s04",
                "task": "wan22_fun_control_depth",
                "model": bible.get("wan", {}).get(
                    "s03_s04_model",
                    "Wan2.2 Fun Control 14B",
                ),
                "inputs": {
                    "control_video": str(depth.relative_to(REPO_ROOT)),
                    "hero_ref": str(hero.relative_to(REPO_ROOT)),
                    "prompt": "Five to seven Otodectes cynotis mites crawl on moist feline ear-canal mucosa, mild local irritation. "
                    + bible["positive_style"],
                    "negative_prompt": bible["negative_prompt"],
                },
                "missing": [
                    str(p.relative_to(REPO_ROOT))
                    for p in (depth, hero)
                    if not existing(p)
                ],
                "output": f"episodes/{episode}/ai_shots/ep001_s04_guided_v2.mp4",
                "notes": "Placeholder mite meshes until Hunyuan3D-2.1 asset exists.",
            }
        )

    post = []
    for item in jobs:
        post.extend(
            [
                {
                    "shot": item["shot"],
                    "task": "flashvsr_upscale",
                    "model": "JunhaoZhuang/FlashVSR",
                    "output": item["output"],
                    "notes": "Upscale to 1080x1920.",
                },
                {
                    "shot": item["shot"],
                    "task": "rife_interpolate",
                    "model": "RIFE",
                    "output": item["output"],
                    "notes": "Interpolate native 16 fps to 30 fps.",
                },
                {
                    "shot": item["shot"],
                    "task": "hunyuanvideo_foley",
                    "model": "tencent/HunyuanVideo-Foley",
                    "output": f"episodes/{episode}/audio/sfx/ep001_{item['shot']}.wav",
                    "notes": "48 kHz micro-SFX. Tencent Hunyuan community license.",
                },
            ]
        )
    return jobs + post


def missing_provider_keys(provider: str, flags: dict[str, bool]) -> list[str]:
    needed = PROVIDER_KEYS.get(provider, [])
    missing = [key for key in needed if not env_present(flags, key)]
    if provider == "comfyui" and missing:
        # A local/cloud Comfy URL is required. Modal/RunPod tokens are only needed
        # when that URL is hosted there; report them as optional context.
        return missing
    return missing


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate 3D-guided AI shots.")
    parser.add_argument("--episode", default="ep001_ear_mites")
    parser.add_argument("--shot", default="all", choices=["s02", "s03", "s04", "all"])
    parser.add_argument("--provider", default="comfyui", choices=["comfyui", "fal"])
    parser.add_argument("--dry-run", action="store_true", default=True)
    parser.add_argument("--execute", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    dry_run = not args.execute
    bible = json.loads(STYLE_BIBLE.read_text(encoding="utf-8"))
    flags = load_env_flags(ENV_PATH)
    jobs = shot_jobs(args.episode, args.shot, bible)
    missing_keys = missing_provider_keys(args.provider, flags)
    optional = [
        key
        for key in OPTIONAL_PROVIDER_KEYS.get(args.provider, [])
        if not env_present(flags, key)
    ]

    print(f"episode: {args.episode}")
    print(f"provider: {args.provider}")
    print(f"mode: {'execute' if not dry_run else 'dry-run'}")
    print(f"style: {bible.get('look')}")
    print("hero_ref license: Qwen-Image-2.1 is non-commercial; fallback to Blender beauty frame until a commercial generator is chosen.")
    if missing_keys:
        print("missing provider keys:")
        for key in missing_keys:
            print(f"  - {key}")
    else:
        print("provider keys: present")
    if optional:
        print("optional cloud host keys not set:")
        for key in optional:
            print(f"  - {key}")

    print("jobs:")
    blocked = False
    for job in jobs:
        missing = job.get("missing") or []
        status = "READY" if not missing else "MISSING_INPUTS"
        if missing:
            blocked = True
        print(f"  - {job['shot']} {job['task']} [{status}] -> {job['output']}")
        if job.get("model"):
            print(f"      model: {job['model']}")
        for path in missing:
            print(f"      missing: {path}")
        if job.get("notes"):
            print(f"      notes: {job['notes']}")

    if dry_run:
        print("dry-run only: no cloud GPU job submitted.")
        if blocked:
            print("complete Blender passes and hero_ref before --execute.")
        return 0

    print("execute requested, but cloud generation is blocked in this step.")
    if missing_keys:
        print("add the missing provider keys first, then ask to --execute.")
        return 1
    print("provider keys exist, but this run still refuses to spend cloud credit without a dedicated execute confirmation.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
