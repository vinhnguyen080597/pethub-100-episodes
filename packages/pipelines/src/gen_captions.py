"""Generate word-level Vietnamese captions with WhisperX.

Display text always comes from manifest narration. WhisperX is used only for
timing. If recognized word counts differ, timings are aligned to narration and
a warning is printed.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from difflib import SequenceMatcher
from pathlib import Path


def _reexec_in_whisperx_venv() -> None:
    """WhisperX 3.8 pins torch~=2.8 and huggingface-hub<1, which conflict with VieNeu."""
    try:
        import whisperx  # noqa: F401
        return
    except ImportError:
        pass

    whisperx_python = Path(__file__).resolve().parents[1] / ".venv-whisperx" / "bin" / "python"
    whisperx_prefix = whisperx_python.parents[1]
    # Compare venv prefixes: both uv venvs may resolve to the same CPython binary.
    if whisperx_python.exists() and Path(sys.prefix).resolve() != whisperx_prefix.resolve():
        os.execv(str(whisperx_python), [str(whisperx_python), *sys.argv])


WORD_RE = re.compile(r"\S+")


def resolve_manifest(args: argparse.Namespace) -> Path:
    if args.manifest:
        return args.manifest
    if args.episode:
        return args.repo_root / "episodes" / args.episode / "manifest.json"
    raise SystemExit("Provide manifest.json or --episode ep001_ear_mites")


def episode_dir(repo_root: Path, data: dict) -> Path:
    return repo_root / "episodes" / f"{data.get('episode_id', 'ep000')}_{data.get('slug', 'episode')}"


def tokenize(text: str) -> list[str]:
    return WORD_RE.findall(text.strip())


def normalize_token(token: str) -> str:
    return re.sub(r"[^\wÀ-ỹ]+", "", token, flags=re.UNICODE).lower()


def word_span(words: list[dict]) -> float:
    if len(words) < 2:
        return 0.0
    return max(0.0, words[-1]["end"] - words[0]["start"])


_FASTER_WHISPER_MODELS: dict[tuple[str, str, str], object] = {}


def faster_whisper_words(audio, model_name: str, device: str, compute_type: str) -> list[dict]:
    from faster_whisper import WhisperModel

    key = (model_name, device, compute_type)
    fw = _FASTER_WHISPER_MODELS.get(key)
    if fw is None:
        fw = WhisperModel(model_name, device=device, compute_type=compute_type)
        _FASTER_WHISPER_MODELS[key] = fw
    segments, _info = fw.transcribe(audio, language="vi", word_timestamps=True, beam_size=5)
    words: list[dict] = []
    for segment in segments:
        for item in segment.words or []:
            token = (item.word or "").strip()
            if not token:
                continue
            words.append({"word": token, "start": float(item.start), "end": float(item.end)})
    return words


def timestamps_need_fallback(recognized: list[dict], seg_start: float, expected: float) -> str | None:
    if not recognized:
        return "no word timestamps"
    coverage = word_span(recognized) / max(expected, 0.01)
    if coverage < 0.7:
        return f"alignment collapsed to {word_span(recognized):.2f}s of {expected:.2f}s"
    late = recognized[0]["start"] - seg_start
    if late > 0.6:
        return f"first word starts {late:.2f}s after segment start"
    return None


def extract_recognized_words(aligned: dict) -> list[dict]:
    words: list[dict] = []
    for segment in aligned.get("segments", []):
        for item in segment.get("words", []) or []:
            token = (item.get("word") or "").strip()
            if not token:
                continue
            start = item.get("start")
            end = item.get("end")
            if start is None or end is None:
                continue
            words.append({"word": token, "start": float(start), "end": float(end)})
    return words


def align_to_narration(narration_words: list[str], recognized: list[dict], audio_dur: float) -> tuple[list[dict], str | None]:
    if not narration_words:
        return [], None

    if len(recognized) == len(narration_words):
        mapped = []
        for src, rec in zip(narration_words, recognized):
            mapped.append({"word": src, "start": rec["start"], "end": rec["end"]})
        return mapped, None

    warning = (
        f"word count mismatch: narration={len(narration_words)} whisperx={len(recognized)}; "
        "aligned display text to narration and interpolated unmatched timings"
    )
    if not recognized:
        step = audio_dur / max(len(narration_words), 1)
        mapped = []
        for i, word in enumerate(narration_words):
            start = i * step
            mapped.append({"word": word, "start": start, "end": min(audio_dur, start + step)})
        return mapped, warning

    narr_norm = [normalize_token(w) for w in narration_words]
    rec_norm = [normalize_token(item["word"]) for item in recognized]
    matcher = SequenceMatcher(a=narr_norm, b=rec_norm, autojunk=False)
    mapped: list[dict | None] = [None] * len(narration_words)

    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            for offset, rec in enumerate(recognized[j1:j2]):
                mapped[i1 + offset] = {
                    "word": narration_words[i1 + offset],
                    "start": rec["start"],
                    "end": rec["end"],
                }
        elif tag in {"replace", "delete", "insert"} and i1 < i2:
            left = recognized[j1]["start"] if j1 < len(recognized) else (
                recognized[j1 - 1]["end"] if j1 > 0 else 0.0
            )
            right = recognized[j2 - 1]["end"] if j2 > j1 else (
                recognized[j1]["start"] if j1 < len(recognized) else audio_dur
            )
            if tag == "insert":
                continue
            span = max(right - left, 0.01)
            count = i2 - i1
            for offset in range(count):
                start = left + span * (offset / count)
                end = left + span * ((offset + 1) / count)
                mapped[i1 + offset] = {
                    "word": narration_words[i1 + offset],
                    "start": start,
                    "end": end,
                }

    # Fill any remaining holes from neighboring timestamps.
    last_end = recognized[0]["start"]
    for i, item in enumerate(mapped):
        if item is None:
            next_start = audio_dur
            for later in mapped[i + 1 :]:
                if later is not None:
                    next_start = later["start"]
                    break
            mapped[i] = {"word": narration_words[i], "start": last_end, "end": max(last_end + 0.04, next_start)}
        last_end = mapped[i]["end"]

    return mapped, warning  # type: ignore[return-value]


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate word-level captions with WhisperX.")
    parser.add_argument("manifest", nargs="?", type=Path)
    parser.add_argument("--episode")
    parser.add_argument("--model", default="large-v3", help="Whisper model, e.g. medium or large-v3")
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--compute-type", default="int8")
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path(__file__).resolve().parents[3],
    )
    args = parser.parse_args()

    _reexec_in_whisperx_venv()
    try:
        import whisperx
    except ImportError as exc:
        raise SystemExit(
            "WhisperX is not installed. Create packages/pipelines/.venv-whisperx "
            "with Python 3.12 and `pip install whisperx`, then rerun this script. "
            "Do not switch to a paid caption service."
        ) from exc

    manifest_path = resolve_manifest(args)
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    fps = int(data.get("fps", 30))
    ep_id = data.get("episode_id", "ep000")
    audio_dir = episode_dir(args.repo_root, data) / "audio" / "norm_tts"

    print(f"WHISPERX: model={args.model} device={args.device} compute_type={args.compute_type}")
    model = whisperx.load_model(args.model, args.device, compute_type=args.compute_type, language="vi")
    align_model, metadata = whisperx.load_align_model(language_code="vi", device=args.device)

    words_out: list[dict] = []
    cursor = 0.0
    warnings: list[str] = []

    for shot in data.get("shots", []):
        sid = shot["id"]
        duration = float(shot.get("duration_sec") or 0)
        narration = (shot.get("narration") or "").strip()
        audio_rel = shot.get("audio")
        shot_offset = 0.0

        if narration and audio_rel:
            wav = args.repo_root / audio_rel
            if not wav.exists():
                wav = audio_dir / f"{ep_id}_{sid}.wav"
            if not wav.exists():
                raise SystemExit(f"Missing normalized audio for {sid}: {audio_rel}")

            audio = whisperx.load_audio(str(wav))
            audio_dur = len(audio) / 16000.0
            result = model.transcribe(audio, language="vi")
            aligned = whisperx.align(
                result["segments"],
                align_model,
                metadata,
                audio,
                args.device,
                return_char_alignments=False,
            )
            recognized = extract_recognized_words(aligned)
            segments = result.get("segments") or []
            seg_start = float(segments[0]["start"]) if segments else 0.0
            seg_end = float(segments[-1]["end"]) if segments else audio_dur
            expected = max(seg_end - seg_start, 0.01)
            reason = timestamps_need_fallback(recognized, seg_start, expected)
            if reason:
                msg = f"{sid}: WhisperX vi {reason}; using faster-whisper word timestamps"
                warnings.append(msg)
                print(f"WARN: {msg}")
                recognized = faster_whisper_words(audio, args.model, args.device, args.compute_type)
            mapped, warning = align_to_narration(tokenize(narration), recognized, audio_dur)
            if warning:
                msg = f"{sid}: {warning}"
                warnings.append(msg)
                print(f"WARN: {msg}")

            for item in mapped:
                start = cursor + shot_offset + item["start"]
                end = cursor + shot_offset + item["end"]
                words_out.append(
                    {
                        "shot_id": sid,
                        "word": item["word"],
                        "start": round(start, 3),
                        "end": round(end, 3),
                        "start_frame": int(round(start * fps)),
                        "end_frame": int(round(end * fps)),
                    }
                )

        cursor += duration

    out = {
        "episode_id": ep_id,
        "language": "vi",
        "fps": fps,
        "words": words_out,
    }
    out_path = episode_dir(args.repo_root, data) / "audio" / "captions.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"WROTE: {out_path} words={len(words_out)}")
    for warning in warnings:
        print(f"WARN: {warning}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
