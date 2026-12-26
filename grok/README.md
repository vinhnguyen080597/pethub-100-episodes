# Grok — Prompt cho Cursor Agent: Giai đoạn 1 (MVP `ep001_ear_mites`)

Thư mục này chứa prompt để Sếp đưa cho **Cursor Agent mode** thực hiện **Giai đoạn 1** của pipeline video ngắn hybrid (cảnh quay mèo thật + mô phỏng khoa học 3D).

> Các file trong `grok/` chỉ là **prompt hướng dẫn**. Mọi thay đổi code/repo do Sếp quyết định và do Cursor thực hiện theo lệnh của Sếp.

## Thứ tự chạy (bắt buộc 01 → 04)

| # | File prompt | Mục tiêu | Kết quả mong đợi |
|---|---|---|---|
| 01 | `01_repo_git_and_context.md` | Dọn nền repo: `.gitignore`, `git init`, cập nhật `CONTEXT.md` + `.cursor/rules/pipeline.mdc` | Git an toàn (không track `.env`/media nặng), tài liệu đúng đường dẫn & quy tắc Giai đoạn 1 |
| 02 | `02_tts_vieneu_sync_and_captions.md` | TTS tiếng Việt bằng **VieNeu-TTS 0.5B (Apache 2.0)**, tự khớp `duration_sec`, phụ đề từng từ bằng **WhisperX** | `audio/raw_tts/`, `audio/norm_tts/`, `manifest.json` đã sync, `audio/captions.json` |
| 03 | `03_remotion_dynamic_and_captions.md` | Remotion đọc manifest động, phụ đề động, cờ `show_brand_badge`, miễn trừ thú y, mix 3 lớp audio, nâng cấp `check_assets.py` | Render được MP4 1080×1920 hoàn chỉnh **không cần CapCut** |
| 04 | `04_step4_3d_simulation_ep001.md` | Step 4 nâng cấp: **3D-Guided AI Rendering** cho `ep001` (Blender Depth Pass → Wan 2.2 Fun-Control / FLF2V → FlashVSR → RIFE → HunyuanVideo-Foley) | `style_bible.json`, script Blender xuất pass, `gen_ai_shots.py`, shot `s02`–`s04` chân thật & mượt |

**Mẹo:** Mỗi lần chỉ mở 1 file prompt, dán toàn bộ nội dung vào Cursor Agent. Xem báo cáo + chạy lệnh kiểm tra của bước đó, Sếp duyệt xong mới sang bước tiếp theo.

## Điều kiện chuẩn bị

- **macOS, Apple M5, 16GB RAM** — chạy local: VieNeu-TTS, WhisperX, FFmpeg, Blender, Remotion.
- **Python venv:** `packages/pipelines/.venv` (kích hoạt: `source packages/pipelines/.venv/bin/activate`).
- **FFmpeg + ffprobe** có trong `PATH` (`ffmpeg -version`, `ffprobe -version`).
- **Node.js** `^20.19.0 || ^22.13.0 || >=24` + Remotion `4.0.551` trong `apps/remotion` (`npm install` nếu chưa có `node_modules`).
- **Symlink asset Remotion:** `ln -sfn ../../../episodes apps/remotion/public/episodes`.
- **Blender** (khuyến nghị 4.x trở lên) có lệnh `blender` gọi được từ terminal (hoặc dùng đường dẫn đầy đủ `/Applications/Blender.app/Contents/MacOS/Blender`).
- **Giọng mẫu clone:** `packages/pipelines/voice_profiles/ref_voice.wav` (giọng của Sếp, thu sạch 10–30s) + transcript của đoạn mẫu.
- **Cloud GPU cho Step 4 (prompt 04):** tài khoản **Modal** hoặc **RunPod Serverless** chạy ComfyUI headless, **hoặc** API key **fal.ai**. Lưu key trong `pethub-100-episodes/.env` (không commit). Nếu chưa có key, prompt 04 vẫn phải hoàn thành phần local + chế độ `--dry-run`.
- **Quy tắc chung:** Không sửa gì bên trong `tools/OpenMontage`. Không commit file nặng/bí mật. Không tự đăng/xuất bản bất cứ đâu.

## Tiêu chí nghiệm thu cuối Giai đoạn 1

1. Repo đã có Git + `.gitignore`; `git status` không hiện `.env`, `raw/`, `clean_plates/`, `ai_shots/`, `audio/`, `renders/`, `*.wav`, `*.mp4`, `*.blend1`, `.venv/`, `node_modules/`, `tools/OpenMontage/`.
2. Giọng đọc `ep001` được tạo bằng **VieNeu-TTS 0.5B** (không còn phụ thuộc Fish Speech), chuẩn hóa **-16 LUFS, 48kHz, mono**.
3. `duration_sec` trong `manifest.json` được tính tự động từ độ dài audio thật (không còn gõ tay).
4. Có `episodes/ep001_ear_mites/audio/captions.json` với timestamp từng từ tiếng Việt, dấu chính xác.
5. Remotion render được **bất kỳ tập nào** qua props (không hardcode `ep001_ear_mites`), có phụ đề động, dòng miễn trừ thú y, và **không hiện `pethub_badge`** khi `show_brand_badge: false`.
6. `check_assets.py` kiểm tra được: đủ file, 1080×1920, thời lượng video ≥ audio từng shot, -16 LUFS, có `captions.json`.
7. Shot mô phỏng `s02`–`s04` của `ep001` được làm theo Step 4 nâng cấp (hoặc có bản fallback Blender nếu chưa chạy cloud), clean plate, không chữ.
8. **Xuất được 1 file MP4 hoàn chỉnh `ep001_ear_mites` 1080×1920 @ 30fps từ Remotion mà không qua CapCut**, Sếp xem và duyệt.
