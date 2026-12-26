from __future__ import annotations

import math
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw


ROOT = Path(__file__).resolve().parents[3]
EP = ROOT / "episodes" / "ep001_ear_mites"
W, H = 1080, 1920


def save_plate(path: Path, draw_fn) -> None:
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw_fn(ImageDraw.Draw(img, "RGBA"), img)
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path)


def draw_outer_ear(draw: ImageDraw.ImageDraw, img: Image.Image) -> None:
    draw.ellipse((250, 430, 860, 1500), fill=(232, 196, 120, 235))
    draw.ellipse((340, 560, 780, 1380), fill=(244, 214, 168, 240))
    draw.polygon([(540, 470), (700, 760), (380, 760)], fill=(236, 196, 150, 230))
    draw.ellipse((455, 860, 640, 1120), fill=(92, 58, 48, 230))


def draw_l_canal(draw: ImageDraw.ImageDraw, img: Image.Image) -> None:
    draw.rounded_rectangle((470, 420, 610, 980), radius=60, fill=(214, 160, 132, 230))
    draw.rounded_rectangle((470, 900, 860, 1060), radius=60, fill=(206, 148, 122, 230))
    draw.ellipse((430, 980, 650, 1220), fill=(188, 92, 84, 210))


def draw_eardrum(draw: ImageDraw.ImageDraw, img: Image.Image) -> None:
    draw.ellipse((390, 1180, 700, 1490), fill=(232, 214, 196, 235))
    draw.ellipse((455, 1245, 635, 1425), fill=(214, 186, 168, 220))
    draw.ellipse((530, 1310, 575, 1355), fill=(168, 132, 118, 230))


def make_mite_frames(frame_dir: Path, frames: int = 150) -> None:
    frame_dir.mkdir(parents=True, exist_ok=True)
    for i in range(frames):
        img = Image.new("RGB", (W, H), (28, 16, 14))
        draw = ImageDraw.Draw(img, "RGBA")
        draw.ellipse((90, 360, 990, 1560), fill=(92, 48, 40))
        draw.ellipse((220, 520, 860, 1400), fill=(122, 64, 52))
        t = i / frames * math.tau
        for n in range(7):
            cx = 540 + math.cos(t + n * 0.9) * (120 + n * 18)
            cy = 960 + math.sin(t * 1.3 + n) * (160 + n * 12)
            draw.ellipse((cx - 28, cy - 18, cx + 28, cy + 18), fill=(46, 28, 18))
            draw.ellipse((cx - 10, cy - 8, cx + 6, cy + 6), fill=(18, 10, 8))
        img.save(frame_dir / f"mite_{i:03d}.png")


def run(cmd: list[str]) -> None:
    subprocess.run(cmd, check=True)


def main() -> int:
    plates = EP / "clean_plates"
    save_plate(plates / "outer_ear.png", draw_outer_ear)
    save_plate(plates / "l_canal_cutaway.png", draw_l_canal)
    save_plate(plates / "eardrum.png", draw_eardrum)

    frame_dir = EP / "ai_shots" / "_mite_frames"
    make_mite_frames(frame_dir)
    loop_path = EP / "ai_shots" / "ep001_otodectes_loop.mov"
    run(
        [
            "ffmpeg",
            "-y",
            "-framerate",
            "30",
            "-i",
            str(frame_dir / "mite_%03d.png"),
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(loop_path),
        ]
    )

    care_path = EP / "raw" / "care_outer.mp4"
    src = EP / "raw" / "pov_hook.jpg"
    run(
        [
            "ffmpeg",
            "-y",
            "-loop",
            "1",
            "-i",
            str(src),
            "-vf",
            "scale=2160:3840:force_original_aspect_ratio=increase,crop=2160:3840,"
            "zoompan=z='min(1.02+0.0007*on,1.12)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=180:s=1080x1920:fps=30,"
            "format=yuv420p",
            "-frames:v",
            "180",
            "-c:v",
            "libx264",
            "-crf",
            "18",
            "-pix_fmt",
            "yuv420p",
            str(care_path),
        ]
    )
    print("Wrote clean plates, mite loop, and care_outer.mp4")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
