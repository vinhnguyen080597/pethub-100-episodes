# Prompt 03 — Remotion động theo manifest, phụ đề động, brand flag, miễn trừ thú y, mix audio 3 lớp

> Chạy sau khi Prompt 02 đã được Sếp duyệt. Dán toàn bộ nội dung bên dưới vào Cursor Agent.

---

Bạn đang làm việc trong:
`/Users/pethub/Documents/projects/pethub-marketing-workspace/pethub-100-episodes`

## Bối cảnh repo (đã kiểm tra)
- Remotion `4.0.551`, React `19.3.1`, trong `apps/remotion/`.
- `apps/remotion/src/Root.tsx` đang **import cứng** `../../../episodes/ep001_ear_mites/manifest.json`, đăng ký 1 composition `Ep001EarMites` dùng `HybridEpisode` từ `./compositions/HybridEpisode`, và tính `durationInFrames` bằng tổng `shot.duration_sec ?? 5`.
- `apps/remotion/src/Composition.tsx` là file mẫu mặc định (`MyComp`, 1280×720) — không dùng cho tập.
- Asset được đọc qua symlink `apps/remotion/public/episodes -> ../../../episodes`.
- `manifest.json` của `ep001`: 1080×1920, 30fps, 5 shot `s01`–`s05`. `s05` có lời *"Chỉ vệ sinh phần nhìn thấy, dùng thuốc theo chỉ định thú y và lưu lịch nhỏ gáy trên Pethub."* và `pethub_badge: "Nhắc lịch nhỏ gáy & tái khám"`.
- Sau Prompt 02 đã có `episodes/ep001_ear_mites/audio/captions.json` và `duration_sec` đã sync.

## Nguyên tắc
- Giữ quy tắc **clean plate**: chữ/nhãn/callout/phụ đề chỉ render bằng Remotion.
- Không sửa gì trong `tools/OpenMontage`. Không commit.
- Không hardcode đường dẫn tập trong code.

## Việc cần làm

### 1. Remotion đọc tập động
- Refactor `Root.tsx` (và `HybridEpisode` nếu cần) để nhận `episodeId` qua props, ví dụ:
  ```bash
  npx remotion studio --props='{"episodeId":"ep001_ear_mites"}'
  ```
- Dùng `calculateMetadata` để:
  - Đọc `manifest.json` của tập (qua `staticFile("episodes/<episodeId>/manifest.json")` hoặc import động có kiểm soát).
  - Đọc `audio/captions.json` nếu có.
  - Tính `durationInFrames` = tổng `Math.round(duration_sec * fps)` của các shot.
  - Lấy `width`, `height`, `fps` từ manifest.
- Có giá trị mặc định `episodeId = "ep001_ear_mites"` để Studio vẫn mở được khi không truyền props.
- Nếu thiếu manifest/asset, hiện thông báo lỗi rõ ràng trong composition thay vì crash khó hiểu.
- Có thể xóa hoặc để nguyên `Composition.tsx` mẫu, nhưng không để nó gây nhầm lẫn; nếu xóa thì báo lại.

### 2. Phụ đề động theo từng từ (bỏ CapCut)
- Tạo component `apps/remotion/src/components/WordCaptions.tsx`:
  - Đọc `captions.json` (`words[]` có `word`, `start_frame`, `end_frame`, `shot_id`).
  - Hiển thị theo cụm ngắn (khoảng 3–6 từ hoặc theo câu), highlight từ đang được đọc (đổi màu/scale nhẹ), chuyển động mượt.
  - Font hỗ trợ đầy đủ dấu tiếng Việt (ví dụ Be Vietnam Pro, Inter hoặc Noto Sans qua `@remotion/google-fonts`); kiểm tra các chữ như "ữ", "ặ", "ỗ" không bị mất dấu/cắt ngọn.
  - Đặt trong **safe area** của TikTok/Reels/Shorts: tránh vùng đáy khoảng 320–420px (UI caption/nút của nền tảng) và mép phải khoảng 120–160px (cột nút). Đề xuất vị trí mặc định quanh 60–68% chiều cao khung hình, không đè lên callout của shot; cho phép chỉnh qua manifest (`captions.position`).
  - Có công tắc bật/tắt phụ đề qua manifest (`captions.enabled`, mặc định `true`).

### 3. Cờ `show_brand_badge` + miễn trừ thú y
- Thêm vào `manifest.json` cấp tập: `"show_brand_badge": false` (mặc định `false` trong lúc chờ Bộ Công Thương phê duyệt).
- `pethub_badge` chỉ render khi `show_brand_badge === true`.
- Thêm footer miễn trừ thú y nhỏ, tinh tế, nằm trong safe area:
  *"Thông tin mang tính tham khảo, hỏi bác sĩ thú y trước khi dùng thuốc"*
  Bật/tắt qua `show_vet_disclaimer` (mặc định `true`), không che phụ đề.

### 4. Mix audio 3 lớp trong Remotion
- **Lớp 1 — Giọng đọc:** `shot.audio` (đã chuẩn hóa -16 LUFS), âm lượng gốc.
- **Lớp 2 — Foley/SFX theo shot (tùy chọn):** `shot.sfx` (ví dụ `episodes/ep001_ear_mites/audio/sfx/ep001_s02.wav`), mặc định khoảng **-20 dB** so với giọng đọc (volume ≈ 0.1), chỉnh được qua `audio_mix.sfx_db`.
- **Lớp 3 — Nhạc nền nhẹ (tùy chọn):** `audio_pipeline.bgm`, mặc định khoảng **-28 dB** (volume ≈ 0.04), lặp/cắt theo độ dài tập, fade in/out, chỉnh qua `audio_mix.bgm_db`.
- Thiếu `sfx` hoặc `bgm` thì bỏ qua, không báo lỗi.
- Dùng `<Audio>` của Remotion với `volume` tính từ dB: `volume = 10 ** (db / 20)`.

### 5. Cập nhật `episodes/ep001_ear_mites/manifest.json`
- Thêm `"show_brand_badge": false`, `"show_vet_disclaimer": true`.
- Với `s05`: khi `show_brand_badge: false`, dùng CTA giáo dục theo thương hiệu cá nhân, ví dụ:
  `"narration_personal": "Chỉ vệ sinh phần nhìn thấy thôi chưa đủ, mèo bị nặng tai hoặc tái phát nhiều lần thì nên đưa đi khám bác sĩ thú y."`
  và giữ CTA PETHUB ở trường riêng để bật sau:
  `"narration_pethub": "Chỉ vệ sinh phần nhìn thấy, dùng thuốc theo chỉ định thú y và lưu lịch nhỏ gáy trên Pethub."`
- Chọn `narration` thực tế theo cờ: `false` → `narration_personal`, `true` → `narration_pethub`. Nếu đổi lời `s05`, cần tạo lại TTS + normalize + sync + captions cho `s05` (ghi rõ trong báo cáo, không tự đổi nếu Sếp chưa duyệt câu chữ — đề xuất câu và chờ Sếp chọn).
- Không để chữ "Pethub" xuất hiện trên hình hoặc trong giọng đọc khi `show_brand_badge: false`.

### 6. Nâng cấp `packages/pipelines/src/check_assets.py`
Giữ các kiểm tra hiện có (source, layers, audio, ref_voice) và thêm:
- Manifest đúng `resolution` 1080×1920 và `fps` 30.
- Với shot có `source` là video: dùng `ffprobe` kiểm tra độ phân giải và **thời lượng video ≥ thời lượng audio** của shot (cảnh báo nếu video ngắn hơn `duration_sec`).
- Với mỗi file trong `norm_tts/`: kiểm tra 48kHz, mono, và loudness tích hợp khoảng **-16 LUFS ±1** (đo bằng `ffmpeg -af ebur128` hoặc `loudnorm=print_format=json`).
- Kiểm tra tồn tại `audio/captions.json`, JSON hợp lệ, timestamp tăng dần.
- Cảnh báo nếu `show_brand_badge: false` mà `narration` hoặc text hiển thị có chứa "pethub" (không phân biệt hoa thường).
- Trả exit code `1` khi có lỗi, `0` khi chỉ có cảnh báo hoặc đạt.

## Lệnh kiểm tra
```bash
cd /Users/pethub/Documents/projects/pethub-marketing-workspace/pethub-100-episodes
source packages/pipelines/.venv/bin/activate
python packages/pipelines/src/check_assets.py episodes/ep001_ear_mites/manifest.json

ln -sfn ../../../episodes apps/remotion/public/episodes
cd apps/remotion
npm run lint
npx remotion compositions --props='{"episodeId":"ep001_ear_mites"}'
npx remotion still HybridEpisode --frame=30 --props='{"episodeId":"ep001_ear_mites"}' --output=../../episodes/ep001_ear_mites/renders/check_f30.png
npx remotion render HybridEpisode ../../episodes/ep001_ear_mites/renders/ep001_ear_mites_phase1.mp4 --props='{"episodeId":"ep001_ear_mites"}'
ffprobe -v error -show_entries stream=width,height,r_frame_rate,codec_type -show_entries format=duration -of default=nw=1 ../../episodes/ep001_ear_mites/renders/ep001_ear_mites_phase1.mp4
```
*(Nếu `id` composition khác `HybridEpisode`, dùng đúng `id` đang đăng ký.)*

## Tiêu chí nghiệm thu
- Render được `ep001` bằng props; đổi `episodeId` sang tập khác (nếu có) không cần sửa code.
- Phụ đề tiếng Việt đúng dấu, highlight theo từng từ, không bị UI nền tảng che.
- Không có badge/chữ PETHUB khi `show_brand_badge: false`; bật `true` thì hiện lại.
- Có dòng miễn trừ thú y.
- Mix audio 3 lớp hoạt động, thiếu SFX/BGM không gây lỗi.
- `check_assets.py` báo đúng các lỗi mới thêm.
- **Xuất MP4 1080×1920 @ 30fps hoàn chỉnh, không qua CapCut.**

## Báo cáo lại
File đã tạo/sửa, lệnh đã chạy + kết quả, đường dẫn MP4 và ảnh still để Sếp xem, các câu chữ CTA đề xuất đang chờ Sếp duyệt.
