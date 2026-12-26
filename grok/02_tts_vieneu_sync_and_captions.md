# Prompt 02 — TTS VieNeu-TTS 0.5B, tự khớp duration, phụ đề từng từ bằng WhisperX

> Chạy sau khi Prompt 01 đã được Sếp duyệt. Dán toàn bộ nội dung bên dưới vào Cursor Agent.

---

Bạn đang làm việc trong:
`/Users/pethub/Documents/projects/pethub-marketing-workspace/pethub-100-episodes`

## Bối cảnh repo (đã kiểm tra)
- Script hiện có: `packages/pipelines/src/tts_fish_batch.py`, `packages/pipelines/src/audio_normalize.py`, `packages/pipelines/src/check_assets.py`.
- `audio_normalize.py` nhận `input_dir output_dir [--lufs -16]`, dùng `loudnorm=I=-16:TP=-1.5:LRA=11`, xuất 48kHz mono.
- `episodes/ep001_ear_mites/manifest.json` có `audio_pipeline.tts_engine = "fish-speech"`, `audio_pipeline.ref_voice = "packages/pipelines/voice_profiles/ref_voice.wav"`, và mỗi shot có `id`, `narration`, `audio` (ví dụ `episodes/ep001_ear_mites/audio/norm_tts/ep001_s01.wav`), `duration_sec` đang gõ tay.
- Quy ước tên file TTS hiện tại: `{episode_id}_{shot_id}.wav` (ví dụ `ep001_s01.wav`).
- Máy: Apple M5, 16GB RAM, chạy local.

## Nguyên tắc
1. Đặt script mới **cùng thư mục với script hiện có**: `packages/pipelines/src/`.
2. Giữ `tts_fish_batch.py` nguyên vẹn (không xóa) để đối chiếu; chỉ chuyển mặc định sang VieNeu.
3. Không sửa gì trong `tools/OpenMontage`. Không commit.
4. Trước khi cài thư viện, đọc tài liệu/README chính thức của gói để dùng đúng API; nếu API khác mô tả dưới đây, làm theo tài liệu chính thức và ghi chú lại.

## Việc cần làm

### 1. `packages/pipelines/src/tts_vieneu_batch.py`
- Dùng **VieNeu-TTS bản 0.5B, giấy phép Apache 2.0** (gói PyPI `vieneu`, repo `https://github.com/pnnbao97/VieNeu-TTS`).
- **Chỉ dùng model 0.5B (Apache 2.0).** Không dùng bản 0.3B (CC BY-NC 4.0, phi thương mại) và không dùng v4 (proprietary, không open-source). Ghi rõ điều này trong docstring.
- Chạy local trên CPU Apple M5 (không cần GPU).
- CLI:
  - `--episode ep001_ear_mites` (tìm `episodes/<episode>/manifest.json`), **hoặc** truyền trực tiếp đường dẫn `manifest.json` (giống script cũ).
  - `--ref-voice` (mặc định lấy `audio_pipeline.ref_voice` trong manifest) để clone giọng.
  - `--ref-text` transcript của giọng mẫu (nếu engine cần).
  - `--overwrite` để tạo lại file đã có; mặc định bỏ qua file đã tồn tại.
  - `--repo-root` mặc định là gốc `pethub-100-episodes`.
- Đọc `narration` của từng shot; bỏ qua shot không có `narration`.
- Xuất WAV **48kHz** vào `episodes/<episode>/audio/raw_tts/{episode_id}_{shot_id}.wav`. Nếu model xuất sample rate khác, resample về 48kHz bằng FFmpeg.
- Nếu không tìm thấy `ref_voice`, cảnh báo rõ và dừng (không tự dùng giọng mặc định) — trừ khi có cờ `--allow-default-voice`.
- In log từng shot: id, 60 ký tự đầu của câu, đường dẫn file đã lưu.

### 2. Tương thích với `audio_normalize.py`
- Chạy:
  ```bash
  python packages/pipelines/src/audio_normalize.py \
    episodes/ep001_ear_mites/audio/raw_tts \
    episodes/ep001_ear_mites/audio/norm_tts
  ```
- Kiểm tra output là 48kHz, mono, khoảng -16 LUFS. Nếu cần, chỉ sửa nhỏ `audio_normalize.py` (ví dụ báo lỗi rõ khi thiếu `ffmpeg`), không đổi chuẩn -16 LUFS.

### 3. `packages/pipelines/src/sync_durations.py`
- Nhận `manifest.json` hoặc `--episode ep001_ear_mites`.
- Với mỗi shot có `audio`: dùng `ffprobe` đọc thời lượng thật của file trong `audio/norm_tts/`.
- `duration_sec = round(audio_duration + padding, 2)`, `padding` mặc định `0.25` giây, chỉnh bằng `--padding`.
- Nếu shot không có audio nhưng có `duration_sec`, giữ nguyên.
- Nếu file video nguồn của shot ngắn hơn `duration_sec`, in cảnh báo (không tự cắt).
- Ghi lại `manifest.json` giữ nguyên tiếng Việt (UTF-8, `ensure_ascii=False`, indent như file gốc), và tạo bản sao lưu `manifest.json.bak` trước khi ghi.
- Có `--dry-run` chỉ in bảng: shot | duration cũ | audio | duration mới.

### 4. `packages/pipelines/src/gen_captions.py`
- Dùng **WhisperX** (backend `faster-whisper`), `language="vi"`, để lấy **timestamp từng từ**.
- Đầu vào: các file `episodes/<episode>/audio/norm_tts/{episode_id}_{shot_id}.wav`.
- Tính mốc bắt đầu của từng shot trên timeline tổng = tổng `duration_sec` của các shot trước đó (sau khi đã chạy `sync_durations.py`), cộng offset của audio trong shot nếu có.
- Xuất `episodes/<episode>/audio/captions.json`:
  ```json
  {
    "episode_id": "ep001",
    "language": "vi",
    "fps": 30,
    "words": [
      { "shot_id": "s01", "word": "Vén", "start": 0.12, "end": 0.34, "start_frame": 4, "end_frame": 10 }
    ]
  }
  ```
- **Chữ hiển thị lấy từ `narration` gốc trong manifest** (đúng chính tả, đúng dấu), còn WhisperX chỉ dùng để lấy thời gian. Nếu số từ nhận dạng lệch với `narration`, căn theo `narration` và nội suy thời gian, đồng thời in cảnh báo để Sếp kiểm tra.
- Chọn model Whisper phù hợp 16GB RAM (ví dụ `large-v3` hoặc `medium`), cho phép đổi bằng `--model`; dùng `compute_type` phù hợp CPU (ví dụ `int8`).
- Nếu WhisperX không cài được trên máy, báo lỗi rõ ràng và đề xuất phương án thay thế; không tự đổi sang dịch vụ trả phí.

### 5. Cập nhật manifest
- Đổi `audio_pipeline.tts_engine` thành `"vieneu-0.5b"`.
- Không đổi nội dung `narration` trong bước này.

## Lệnh kiểm tra
```bash
cd /Users/pethub/Documents/projects/pethub-marketing-workspace/pethub-100-episodes
source packages/pipelines/.venv/bin/activate

python packages/pipelines/src/tts_vieneu_batch.py --episode ep001_ear_mites
python packages/pipelines/src/audio_normalize.py \
  episodes/ep001_ear_mites/audio/raw_tts episodes/ep001_ear_mites/audio/norm_tts

for f in episodes/ep001_ear_mites/audio/norm_tts/*.wav; do
  ffprobe -v error -show_entries stream=sample_rate,channels -show_entries format=duration -of default=nw=1 "$f"
done
ffmpeg -hide_banner -i episodes/ep001_ear_mites/audio/norm_tts/ep001_s01.wav -af ebur128 -f null - 2>&1 | tail -n 12

python packages/pipelines/src/sync_durations.py --episode ep001_ear_mites --dry-run
python packages/pipelines/src/sync_durations.py --episode ep001_ear_mites

python packages/pipelines/src/gen_captions.py --episode ep001_ear_mites
python -m json.tool episodes/ep001_ear_mites/audio/captions.json | head -n 40
python packages/pipelines/src/check_assets.py episodes/ep001_ear_mites/manifest.json
```

## Tiêu chí nghiệm thu
- 5 file giọng đọc `ep001_s01.wav` … `ep001_s05.wav` trong `raw_tts/` và `norm_tts/`, 48kHz mono, khoảng -16 LUFS.
- Giọng đọc tiếng Việt tự nhiên, đúng dấu, đúng tên Latin *Otodectes cynotis* (nếu đọc sai, đề xuất cách viết phiên âm trong một trường riêng, không sửa `narration` khi chưa hỏi Sếp).
- `duration_sec` trong manifest khớp độ dài audio + padding.
- `captions.json` có timestamp từng từ, tăng dần, nằm trong khoảng thời gian của shot tương ứng, chữ đúng như `narration`.

## Báo cáo lại
File đã tạo/sửa, phiên bản thư viện đã cài, model VieNeu thực tế đang dùng + giấy phép, kết quả các lệnh kiểm tra, và mọi cảnh báo.
