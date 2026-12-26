# Prompt 01 — Dọn nền repo: .gitignore, Git, CONTEXT.md, pipeline rules

> Dán toàn bộ nội dung bên dưới vào Cursor Agent.

---

Bạn đang làm việc trong workspace:
`/Users/pethub/Documents/projects/pethub-marketing-workspace`
Dự án chính nằm trong thư mục con:
`/Users/pethub/Documents/projects/pethub-marketing-workspace/pethub-100-episodes`

## Bối cảnh
- Workspace hiện **chưa phải Git repo**.
- `pethub-100-episodes/.env` đã tồn tại → tuyệt đối không được commit, không in nội dung `.env` ra màn hình/log.
- `pethub-100-episodes/tools/OpenMontage` là repo tham chiếu có `.git` riêng → **không sửa, không commit** thư mục này.
- `CONTEXT.md` (ở gốc workspace) đang ghi đường dẫn cũ `~/Documents/VideoProjects/pethub-100-episodes`.
- Script pipeline hiện nằm ở `pethub-100-episodes/packages/pipelines/src/` (`tts_fish_batch.py`, `audio_normalize.py`, `check_assets.py`, `make_ep001_test_assets.py`).

## Nguyên tắc bắt buộc
1. Trước khi sửa, **liệt kê và đọc** `CONTEXT.md`, `pethub-100-episodes/.cursor/rules/pipeline.mdc`, và kiểm tra `git status` ở cả gốc workspace lẫn `pethub-100-episodes` để biết đã có repo lồng nhau chưa.
2. **Không xóa, không di chuyển** file media hay file nào khác. Chỉ thêm/sửa các file nêu dưới đây.
3. **Không chạy `git commit`** cho tới khi Sếp xác nhận. Chỉ `git init` + `git status` + `git check-ignore`.
4. Không sửa bất kỳ file nào trong `tools/OpenMontage`.

## Việc cần làm

### 1. Tạo `.gitignore`
Tạo `.gitignore` ở **gốc workspace** (`pethub-marketing-workspace/.gitignore`). Nếu `pethub-100-episodes` đã là một repo Git riêng, tạo thêm bản tương ứng trong `pethub-100-episodes/.gitignore` và báo lại cho Sếp.

Nội dung tối thiểu:
```gitignore
# Secrets
.env
.env.*
!.env.example

# Heavy media per episode
**/raw/
**/clean_plates/
**/ai_shots/
**/audio/
**/renders/
*.wav
*.mp3
*.mp4
*.mov
*.webm

# Blender backups
*.blend1
*.blend2

# Python / Node
.venv/
venv/
__pycache__/
*.pyc
node_modules/

# Reference tool (nested repo)
**/tools/OpenMontage/

# OS / editor
.DS_Store
```

Giữ được track (KHÔNG ignore): `manifest.json`, script `.py`/`.ts`/`.tsx`, `package.json`, `package-lock.json`, `.cursor/rules/*.mdc`, `CONTEXT.md`, và các file `.blend` base trong `packages/blender/base/` (ví dụ `cat_ear_l_canal.blend`, ~440KB). Nếu sau này `.blend`/asset `.glb` vượt ~50MB thì đề xuất Git LFS, chưa cần cài ngay.

Nếu có biến môi trường cần chia sẻ tên (không phải giá trị), tạo `.env.example` chỉ chứa **tên biến**, không chứa giá trị thật.

### 2. Khởi tạo Git
- `git init` ở gốc workspace (nếu chưa có).
- Chạy `git status --short --ignored` và `git check-ignore -v` cho: `pethub-100-episodes/.env`, một file trong `episodes/ep001_ear_mites/raw/`, `audio/`, `renders/`, `ai_shots/`, `clean_plates/`, `packages/blender/base/cat_ear_l_canal.blend1`, `tools/OpenMontage/`.
- Xác nhận `manifest.json`, các script và `cat_ear_l_canal.blend` **không** bị ignore.
- **Dừng lại, báo cáo cho Sếp, không commit.**

### 3. Cập nhật `CONTEXT.md`
- Đổi mọi chỗ `~/Documents/VideoProjects/pethub-100-episodes` thành `/Users/pethub/Documents/projects/pethub-marketing-workspace/pethub-100-episodes`.
- Cập nhật mô tả pipeline Giai đoạn 1:
  `POV thật → VieNeu-TTS 0.5B (local, Apache 2.0) → FFmpeg (-16 LUFS) → sync_durations.py → WhisperX captions → Blender Depth/Clay Pass → 3D-Guided AI (Wan 2.2 Fun-Control / FLF2V) → FlashVSR + RIFE → HunyuanVideo-Foley → Remotion (manifest-driven labels/zoom + phụ đề động) → MP4 hoàn chỉnh`
- **Bỏ bước "CapCut final"** (phụ đề và hoàn thiện làm trong Remotion).
- Ghi chú TTS: dùng **chỉ bản VieNeu-TTS 0.5B (Apache 2.0)**; không dùng bản 0.3B (CC BY-NC 4.0) và không dùng v4 (đóng, không open-source). Fish Speech chỉ giữ làm tham chiếu cũ, không dùng cho bản phát hành vì giới hạn giấy phép thương mại.
- Thêm quy tắc nội dung Giai đoạn 1:
  - `show_brand_badge: false` cho tới khi PETHUB được Bộ Công Thương phê duyệt; không nhắc PETHUB trong lời thoại/CTA ở giai đoạn này.
  - Thêm dòng miễn trừ thú y ngắn: *"Thông tin mang tính tham khảo, hỏi bác sĩ thú y trước khi dùng thuốc"*.
  - Khi đăng, bật nhãn nội dung AI (TikTok AI-generated content / YouTube altered or synthetic content) nếu video có cảnh mô phỏng AI.

### 4. Cập nhật `.cursor/rules/pipeline.mdc`
Giữ nguyên các rule hiện có (clean plate, nhãn qua Remotion, -16 LUFS, không sửa `tools/OpenMontage`) và bổ sung:
- TTS mặc định: VieNeu-TTS 0.5B (Apache 2.0), chạy local.
- Không dùng CapCut; phụ đề động render trong Remotion từ `audio/captions.json`.
- `duration_sec` lấy từ `sync_durations.py`, không gõ tay.
- `show_brand_badge` mặc định `false` tới khi BCT duyệt.
- Luôn có dòng miễn trừ thú y với nội dung sức khỏe.
- Shot AI/3D phải là clean plate, không chữ/nhãn/logo.

## Lệnh kiểm tra (chạy và dán kết quả vào báo cáo)
```bash
cd /Users/pethub/Documents/projects/pethub-marketing-workspace
git rev-parse --is-inside-work-tree
git status --short --ignored
git check-ignore -v pethub-100-episodes/.env \
  pethub-100-episodes/episodes/ep001_ear_mites/raw/care_outer.mp4 \
  pethub-100-episodes/episodes/ep001_ear_mites/audio \
  pethub-100-episodes/episodes/ep001_ear_mites/renders \
  pethub-100-episodes/packages/blender/base/cat_ear_l_canal.blend1 \
  pethub-100-episodes/tools/OpenMontage
git check-ignore -v pethub-100-episodes/episodes/ep001_ear_mites/manifest.json \
  pethub-100-episodes/packages/blender/base/cat_ear_l_canal.blend || echo "OK: manifest + blend base được track"
grep -n "VideoProjects" CONTEXT.md || echo "OK: không còn đường dẫn cũ"
```

## Báo cáo lại
- Danh sách file đã tạo/sửa.
- Kết quả `git status` / `git check-ignore`.
- Xác nhận chưa commit, chưa đụng `tools/OpenMontage`, chưa lộ nội dung `.env`.
