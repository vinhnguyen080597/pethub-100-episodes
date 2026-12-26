"""Batch Vietnamese TTS with VieNeu-TTS 0.5B (Apache 2.0).

Only the 0.5B checkpoint ``pnnbao-ump/VieNeu-TTS`` is allowed for release audio.
Do not use VieNeu-TTS-0.3B (CC BY-NC 4.0, non-commercial) or VieNeu-TTS v4
(proprietary, not open-source). The current ``vieneu`` SDK defaults to v3 Turbo;
this script pins the legacy ``standard`` backend to the 0.5B PyTorch weights.

Official API notes:
- current ``vieneu`` SDK defaults to v3 Turbo; 0.5B needs ``mode="standard"``
- ``Vieneu(mode="standard", backbone_repo="pnnbao-ump/VieNeu-TTS", gguf_filename=None)``
- 0.5B cloning needs ``ref_audio`` and ``ref_text``
- official 0.5B codec ``neuphonic/neucodec`` is gated on Hugging Face and needs
  ``HF_TOKEN`` after accepting the model terms
- model output is 24 kHz; this script resamples to 48 kHz with FFmpeg
- 0.5B PyTorch chat format ignores storytelling emotion tags; short-form pace
  comes from a slightly faster clone reference, pause tightening, and atempo
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

MODEL_REPO = "pnnbao-ump/VieNeu-TTS"
MODEL_LICENSE = "Apache-2.0"
CODEC_REPO = "neuphonic/neucodec"
TARGET_SAMPLE_RATE = 48000


def resolve_manifest(args: argparse.Namespace) -> Path:
    if args.manifest:
        return args.manifest
    if args.episode:
        return args.repo_root / "episodes" / args.episode / "manifest.json"
    raise SystemExit("Provide manifest.json or --episode ep001_ear_mites")


def episode_dir(repo_root: Path, data: dict) -> Path:
    ep_id = data.get("episode_id", "ep000")
    slug = data.get("slug", "episode")
    return repo_root / "episodes" / f"{ep_id}_{slug}"


def pick_device(requested: str) -> str:
    if requested != "auto":
        return requested
    try:
        import torch

        if torch.backends.mps.is_available():
            return "mps"
    except Exception:
        pass
    return "cpu"


def run_ffmpeg(args: list[str]) -> None:
    if shutil.which("ffmpeg") is None:
        raise SystemExit("ffmpeg not found in PATH")
    subprocess.run(
        ["ffmpeg", "-y", *args],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def resample_to_48k(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    run_ffmpeg(
        [
            "-i",
            str(src),
            "-ar",
            str(TARGET_SAMPLE_RATE),
            "-ac",
            "1",
            str(dst),
        ]
    )


def atempo_filter(speed: float) -> str:
    if speed <= 0:
        raise SystemExit("--speed and --ref-speed must be > 0")
    # ffmpeg atempo accepts 0.5-2.0 per stage.
    filters: list[str] = []
    remaining = speed
    while remaining > 2.0:
        filters.append("atempo=2.0")
        remaining /= 2.0
    while remaining < 0.5:
        filters.append("atempo=0.5")
        remaining /= 0.5
    filters.append(f"atempo={remaining:.4f}")
    return ",".join(filters)


def speed_wav(src: Path, dst: Path, speed: float) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if abs(speed - 1.0) < 1e-3:
        shutil.copy2(src, dst)
        return
    run_ffmpeg(["-i", str(src), "-af", atempo_filter(speed), "-ar", str(TARGET_SAMPLE_RATE), "-ac", "1", str(dst)])


def shape_shortform_delivery(src: Path, dst: Path, speed: float, tighten_pauses: bool) -> None:
    """Make cloned 0.5B speech tighter and more urgent for short-form VO."""
    filters: list[str] = []
    if tighten_pauses:
        filters.extend(
            [
                "silenceremove=start_periods=1:start_silence=0.04:start_threshold=-42dB:detection=peak",
                "areverse",
                "silenceremove=start_periods=1:start_silence=0.08:start_threshold=-42dB:detection=peak",
                "areverse",
                "silenceremove=stop_periods=-1:stop_duration=0.22:stop_silence=0.10:stop_threshold=-42dB:detection=peak",
            ]
        )
    if abs(speed - 1.0) >= 1e-3:
        filters.append(atempo_filter(speed))
    # Light compression adds presence without changing the -16 LUFS target later.
    filters.append("acompressor=threshold=-18dB:ratio=2.2:attack=8:release=70:makeup=2")
    dst.parent.mkdir(parents=True, exist_ok=True)
    run_ffmpeg(
        [
            "-i",
            str(src),
            "-af",
            ",".join(filters),
            "-ar",
            str(TARGET_SAMPLE_RATE),
            "-ac",
            "1",
            str(dst),
        ]
    )


def _whisperx_python() -> Path | None:
    candidate = Path(__file__).resolve().parents[1] / ".venv-whisperx" / "bin" / "python"
    return candidate if candidate.exists() else None


def transcribe_ref_voice(ref_voice: Path) -> str:
    print(f"REF_TEXT: transcribing {ref_voice}")
    # Load via ffmpeg/WhisperX so faster-whisper does not hit the PyAV 19 decode bug.
    helper = r"""
import sys
import whisperx
from faster_whisper import WhisperModel
audio = whisperx.load_audio(sys.argv[1])
model = WhisperModel("medium", device="cpu", compute_type="int8")
segs, _ = model.transcribe(audio, language="vi", beam_size=5)
print(" ".join(s.text.strip() for s in segs).strip())
"""
    py = _whisperx_python()
    if py is None:
        try:
            import whisperx
            from faster_whisper import WhisperModel
        except ImportError as exc:
            raise SystemExit(
                "0.5B cloning needs --ref-text. Install WhisperX or pass the "
                "reference transcript explicitly."
            ) from exc
        audio = whisperx.load_audio(str(ref_voice))
        model = WhisperModel("medium", device="cpu", compute_type="int8")
        segments, _info = model.transcribe(audio, language="vi", beam_size=5)
        text = " ".join(seg.text.strip() for seg in segments).strip()
    else:
        result = subprocess.run(
            [str(py), "-c", helper, str(ref_voice)],
            check=True,
            capture_output=True,
            text=True,
        )
        text = result.stdout.strip().splitlines()[-1].strip() if result.stdout.strip() else ""

    if not text:
        raise SystemExit("Could not transcribe ref_voice; pass --ref-text explicitly.")
    print(f"REF_TEXT: {text}")
    return text


def _restore_torch_jit_script() -> None:
    """PyTorch 2.16 removed torch.jit.script; NeuCodec still imports that decorator."""
    import torch

    if hasattr(torch.jit, "script"):
        return

    def _script(obj=None, *args, **kwargs):
        if obj is None:
            return lambda fn: fn
        return obj

    torch.jit.script = _script  # type: ignore[attr-defined]


def _restore_torchao_nf4_import() -> None:
    """torchtune 0.6.1 still imports torchao.dtypes.nf4tensor, moved in torchao 0.18."""
    import sys
    import types

    try:
        import torchao.dtypes.nf4tensor  # noqa: F401
        return
    except Exception:
        pass

    from torchao.quantization.quantize_.workflows.nf4 import nf4_tensor as nf4

    module = types.ModuleType("torchao.dtypes.nf4tensor")
    for name in ("NF4Tensor", "linear_nf4", "to_nf4", "implements"):
        setattr(module, name, getattr(nf4, name))
    sys.modules["torchao.dtypes.nf4tensor"] = module
    import torchao.dtypes as dtypes

    dtypes.nf4tensor = module


def _disable_mkldnn_for_apple_depthwise_conv() -> None:
    """oneDNN JIT depthwise conv1d can abort on Apple Silicon with long audio."""
    import torch

    if hasattr(torch.backends, "mkldnn"):
        torch.backends.mkldnn.enabled = False


def _patch_legacy_tts_runtime() -> None:
    _restore_torch_jit_script()
    _restore_torchao_nf4_import()
    _disable_mkldnn_for_apple_depthwise_conv()


def _hf_token(repo_root: Path) -> str | None:
    token = os.environ.get("HF_TOKEN") or os.environ.get("HUGGING_FACE_HUB_TOKEN")
    if token:
        return token.strip() or None
    env_path = repo_root / ".env"
    if not env_path.exists():
        return None
    for line in env_path.read_text(encoding="utf-8").splitlines():
        if line.startswith("HF_TOKEN=") or line.startswith("HUGGING_FACE_HUB_TOKEN="):
            value = line.split("=", 1)[1].strip().strip('"').strip("'")
            return value or None
    return None


def _codec_cached() -> bool:
    try:
        from huggingface_hub import try_to_load_from_cache

        path = try_to_load_from_cache(CODEC_REPO, "pytorch_model.bin")
        return isinstance(path, str) and Path(path).exists()
    except Exception:
        return False


def load_tts(device: str, hf_token: str | None = None):
    _patch_legacy_tts_runtime()
    if hf_token:
        # NeuCodec.from_pretrained does not receive VieNeu's hf_token kwarg.
        os.environ["HF_TOKEN"] = hf_token
        os.environ["HUGGING_FACE_HUB_TOKEN"] = hf_token
    from vieneu import Vieneu

    print(
        f"MODEL: {MODEL_REPO} license={MODEL_LICENSE} mode=standard "
        f"codec={CODEC_REPO} device={device}"
    )
    try:
        return Vieneu(
            mode="standard",
            backbone_repo=MODEL_REPO,
            backbone_device=device,
            codec_repo=CODEC_REPO,
            codec_device="cpu",
            gguf_filename=None,
            hf_token=hf_token,
        )
    except Exception as exc:
        message = str(exc)
        if "gated" in message.lower() or "401" in message:
            raise SystemExit(
                "ERROR: NeuCodec weights are gated on Hugging Face.\n"
                "1. Log in at https://huggingface.co/neuphonic/neucodec and accept the terms.\n"
                "2. Create a read token and put HF_TOKEN=... in pethub-100-episodes/.env\n"
                "3. Rerun this script. Do not switch to VieNeu 0.3B, v3 Turbo, or v4."
            ) from exc
        raise


def main() -> int:
    parser = argparse.ArgumentParser(description="Batch TTS with VieNeu-TTS 0.5B.")
    parser.add_argument("manifest", nargs="?", type=Path, help="Path to episode manifest.json")
    parser.add_argument("--episode", help="Episode folder name, e.g. ep001_ear_mites")
    parser.add_argument("--ref-voice", type=Path, help="Override reference voice wav")
    parser.add_argument("--ref-text", default="", help="Transcript of the reference voice")
    parser.add_argument(
        "--allow-default-voice",
        action="store_true",
        help="Allow synthesis without ref_voice; otherwise missing ref_voice stops the job",
    )
    parser.add_argument("--overwrite", action="store_true", help="Regenerate existing wav files")
    parser.add_argument("--device", default="cpu", help="cpu | mps | auto")
    parser.add_argument("--speed", type=float, default=1.15, help="Post-synthesis tempo for short-form VO")
    parser.add_argument(
        "--ref-speed",
        type=float,
        default=1.0,
        help="Temporarily speed the clone reference; keep 1.0 to preserve consonants",
    )
    parser.add_argument("--temperature", type=float, default=1.0, help="Sampling temperature; higher is more varied")
    parser.add_argument("--top-k", type=int, default=40)
    parser.add_argument(
        "--tighten-pauses",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Trim edge silence and compress long pauses",
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path(__file__).resolve().parents[3],
    )
    args = parser.parse_args()

    manifest_path = resolve_manifest(args)
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    ep_id = data.get("episode_id", "ep000")
    raw_dir = episode_dir(args.repo_root, data) / "audio" / "raw_tts"
    raw_dir.mkdir(parents=True, exist_ok=True)

    ref_voice = args.ref_voice
    if ref_voice is None:
        ref_rel = data.get("audio_pipeline", {}).get("ref_voice")
        ref_voice = (args.repo_root / ref_rel) if ref_rel else None

    use_clone = bool(ref_voice and ref_voice.exists())
    if not use_clone:
        missing = ref_voice if ref_voice else "(no ref_voice configured)"
        if not args.allow_default_voice:
            print(f"ERROR: ref_voice not found at {missing}. Refusing default voice.")
            print("Pass --ref-voice, restore the file, or use --allow-default-voice.")
            return 1
        print(f"WARN: ref_voice not found at {missing}; using model default voice.")

    hf_token = _hf_token(args.repo_root)
    if not hf_token and not _codec_cached():
        print("ERROR: NeuCodec weights are gated and no local cache was found.")
        print("Log in at https://huggingface.co/neuphonic/neucodec, accept the terms,")
        print("then set HF_TOKEN in the environment or in pethub-100-episodes/.env.")
        print("Do not switch to VieNeu 0.3B, v3 Turbo, or v4.")
        return 1

    ref_text = args.ref_text.strip()
    if use_clone and not ref_text:
        ref_text = transcribe_ref_voice(ref_voice)

    pending: list[tuple[str, str, Path]] = []
    for shot in data.get("shots", []):
        sid = shot["id"]
        text = (shot.get("narration") or "").strip()
        if not text:
            continue
        out_wav = raw_dir / f"{ep_id}_{sid}.wav"
        if out_wav.exists() and not args.overwrite:
            print(f"SKIP: {out_wav.name} already exists")
            continue
        pending.append((sid, text, out_wav))

    if not pending:
        print("Nothing to synthesize.")
        return 0

    device = pick_device(args.device)
    try:
        tts = load_tts(device, hf_token=hf_token)
    except SystemExit:
        raise
    except Exception as exc:
        if device != "cpu":
            print(f"WARN: failed to load 0.5B on {device}: {exc}")
            print("Retrying on CPU.")
            tts = load_tts("cpu", hf_token=hf_token)
        else:
            raise

    tmp_dir = raw_dir / ".tmp_vieneu"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    clone_ref = ref_voice
    try:
        if use_clone and abs(args.ref_speed - 1.0) >= 1e-3:
            clone_ref = tmp_dir / "ref_voice_fast.wav"
            speed_wav(ref_voice, clone_ref, args.ref_speed)
            print(f"REF_SPEED: {args.ref_speed:.2f} -> {clone_ref}")
        print(
            f"DELIVERY: speed={args.speed:.2f} temperature={args.temperature:.2f} "
            f"top_k={args.top_k} tighten_pauses={args.tighten_pauses}"
        )
        for sid, text, out_wav in pending:
            print(f"TTS: {ep_id}_{sid} -> {text[:60]}")
            infer_kwargs = {
                "text": text,
                "temperature": args.temperature,
                "top_k": args.top_k,
            }
            if use_clone:
                infer_kwargs["ref_audio"] = str(clone_ref)
                infer_kwargs["ref_text"] = ref_text
            audio = tts.infer(**infer_kwargs)
            tmp_wav = tmp_dir / out_wav.name
            shaped_wav = tmp_dir / f"shaped_{out_wav.name}"
            tts.save(audio, str(tmp_wav))
            resample_to_48k(tmp_wav, shaped_wav)
            shape_shortform_delivery(shaped_wav, out_wav, args.speed, args.tighten_pauses)
            print(f"SAVED: {out_wav}")
    finally:
        close = getattr(tts, "close", None)
        if callable(close):
            close()
        shutil.rmtree(tmp_dir, ignore_errors=True)

    return 0


if __name__ == "__main__":
    sys.exit(main())
