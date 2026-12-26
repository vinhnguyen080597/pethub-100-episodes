# Prompt 04 — Step 4 nâng cấp: Mô phỏng khoa học 3D-Guided AI cho `ep001_ear_mites`

> Chạy sau khi Prompt 03 đã được Sếp duyệt. Dán toàn bộ nội dung bên dưới vào Cursor Agent.

---

Bạn đang làm việc trong:
`/Users/pethub/Documents/projects/pethub-marketing-workspace/pethub-100-episodes`

## Mục tiêu
Làm các cảnh mô phỏng khoa học của `ep001_ear_mites` (Rận tai mèo) **chân thật, chi tiết, chuyển động mượt và thú vị**, theo hướng **3D-Guided AI Rendering**:
**Blender khóa hình học + đường camera (xuất Clay/Beauty + Depth Pass) → AI video phủ chất liệu mô sống theo đúng hình khối đó → upscale + nội suy khung hình → Foley đồng bộ → Remotion gắn nhãn.**

Lý do: thuần Blender làm nhanh dễ bị "giả nhựa"; thuần AI prompt dễ bịa giải phẫu và chảy hình (morphing). Kết hợp hai bên để vừa chuẩn giải phẫu vừa chân thật.

## Bối cảnh repo (đã kiểm tra)
- File Blender nền: `packages/blender/base/cat_ear_l_canal.blend` (có bản backup `cat_ear_l_canal.blend1` — không dùng, không commit).
- `episodes/ep001_ear_mites/manifest.json` có 5 shot:
  - `s01` `real_pov` — `raw/pov_hook.jpg` (ảnh tĩnh).
  - `s02` `transition_ai` — `ai_shots/ep001_zoom_to_3d.mp4` (đã có thử nghiệm `ep001_zoom_to_3d_wan22_test.mp4`).
  - `s03` `exploded_3d_remotion` — `ai_shots/ep001_l_canal_blender.mp4`, có 3 highlight: *Ống tai đứng*, *Khúc cua chữ L*, *Màng nhĩ*.
  - `s04` `blender_loop` — `ai_shots/ep001_otodectes_loop.mov` (*Otodectes cynotis*).
  - `s05` `real_pov_cta` — `raw/care_outer.mp4`.
- `clean_plates/` có các ảnh nền: `l_canal_3d_1080.png`, `l_canal_3d_ai.png`, `otodectes_3d_ai.png`, `outer_ear_3d_ai.png`, ...
- `CONTEXT.md`: mọi shot AI/Blender phải là **clean plate** (không chữ, nhãn, logo); nhãn tiếng Việt render bằng Remotion.
- Máy: Apple M5, 16GB RAM → Blender chạy local; model video AI chạy trên **cloud GPU**.

## Nguyên tắc
1. **Không ghi đè** `cat_ear_l_canal.blend` gốc. Script mở file gốc và lưu bản làm việc mới, ví dụ `packages/blender/work/ep001_ear_mites.blend`.
2. Không sửa file cũ trong `ai_shots/`; xuất kết quả mới với hậu tố rõ ràng (ví dụ `_v2`) để Sếp so sánh.
3. Không sửa gì trong `tools/OpenMontage`. Không commit. Không in giá trị key trong `.env`.
4. **Không tự phát sinh chi phí cloud.** Mọi lần gọi cloud GPU phải có `--dry-run` để xem trước job/ước tính, và chỉ chạy thật khi có cờ `--execute` do Sếp yêu cầu.
5. Trước khi viết workflow, kiểm tra tài liệu chính thức của từng model/node để dùng đúng tên checkpoint, input và giấy phép; nếu khác mô tả dưới đây thì theo tài liệu chính thức và ghi chú.

## Phân chia local / cloud
| Việc | Nơi chạy |
|---|---|
| Blender dựng cảnh, camera, xuất Clay/Beauty + Depth Pass | **Local (M5)** |
| Hunyuan3D-2.1 tạo mesh `.glb` rận tai (nếu chạy local không đủ tài nguyên) | Cloud GPU hoặc local nếu khả thi |
| Qwen-Image-2.1 tạo `hero_ref.png` | Cloud GPU (ComfyUI trên Modal/RunPod hoặc fal.ai) |
| Wan 2.2 FLF2V (s02), Wan 2.2 Fun-Control (s03, s04) | Cloud GPU |
| FlashVSR upscale, RIFE nội suy, HunyuanVideo-Foley | Cloud GPU (RIFE có thể local) |
| Remotion ghép, nhãn, phụ đề | **Local (M5)** |

## Việc cần làm

### 1. `packages/pipelines/style_bible.json`
Khóa "Visual DNA" dùng chung cho 100 tập:
```json
{
  "version": 1,
  "aspect_ratio": "9:16",
  "resolution": { "width": 1080, "height": 1920 },
  "fps": 30,
  "look": "photorealistic medical macro endoscopy",
  "positive_style": "photorealistic medical macro endoscopy, wet translucent feline tissue, subsurface scattering, fine micro-hairs, shallow depth of field, soft studio rim light, dark depth background, smooth cinematic camera motion, highly detailed",
  "negative_prompt": "text, letters, labels, captions, watermark, logo, subtitles, cartoon, plastic look, low detail, flicker, morphing, deformed anatomy, extra limbs, blurry",
  "clean_plate": true,
  "camera_rules": {
    "change_every_sec": [2.5, 4.0],
    "easing": "ease-in-out",
    "no_static_model_rotation_only": true
  },
  "story_rules": {
    "always_show_cause_and_effect": true
  },
  "reference_image": {
    "per_episode_hero_ref": "clean_plates/hero_ref.png",
    "generator": "qwen-image-2.1"
  },
  "audio_mix_db": { "voice": -16, "sfx_relative": -20, "bgm_relative": -28 }
}
```
Có thể điều chỉnh giá trị nhưng phải giữ: clean plate, negative prompt cấm chữ, 9:16, 30fps.

### 2. `packages/blender/scripts/render_ep001_passes.py` (Blender headless, local)
Chạy dạng:
```bash
blender -b packages/blender/base/cat_ear_l_canal.blend \
  --python packages/blender/scripts/render_ep001_passes.py -- --shot s03 --out episodes/ep001_ear_mites/renders/passes
```
Yêu cầu chung:
- Không lưu đè file gốc.
- Camera dọc 9:16; render pass ở độ phân giải phù hợp model (ví dụ 720×1280) rồi upscale sau.
- Xuất **Clay/Beauty Pass** và **Depth Pass** (trắng = gần, đen = xa; chuẩn hóa depth ổn định theo toàn shot, không nhấp nháy giữa các frame).
- Số frame mỗi pass theo chuẩn **4n+1** của Wan (ví dụ 81 frame) hoặc ghi rõ fps gốc để nội suy về 30fps sau.
- Camera chuyển động mượt, ease-in/out, có ít nhất 2 nhịp chuyển động nếu shot dài ≥ 8s.

**Shot `s03` — ống tai chữ L + tình huống nhân–quả:**
- Thêm một **đầu tăm bông 3D** đi vào ống tai đứng, **bị kẹt ở khúc cua chữ L**, và **đẩy ráy tai/dịch nâu dồn sâu hơn về phía màng nhĩ**.
- Chuyển động dễ hiểu trong 8–10s: toàn cảnh cắt lớp → tăm bông đi xuống → kẹt ở khúc cua → zoom vào vùng ráy bị đẩy sâu.
- Giữ đúng hình học chữ L của file gốc.

**Shot `s04` — *Otodectes cynotis*:**
- Nạp asset 3D `packages/blender/assets/otodectes_cynotis.glb` (tạo bằng **Hunyuan3D-2.1** từ ảnh tham chiếu sạch; nếu chưa có asset, tạo placeholder hình khối đơn giản đúng tỉ lệ và báo rõ là placeholder).
- Dùng **Geometry Nodes** (hoặc particle/animation bằng Python nếu phù hợp hơn) để rải và cho **5–7 con rận bò** trên bề mặt niêm mạc, chuyển động chân/thân nhẹ, không xuyên mô.
- Có thể làm niêm mạc ửng đỏ nhẹ ở vùng rận bò (thể hiện kích ứng) — ở mức gợi ý, không gây phản cảm.
- Xuất Clay/Beauty + Depth Pass.

Xuất kèm 1 ảnh `first_frame` và `last_frame` của mỗi shot (PNG) để dùng cho chuyển cảnh FLF2V.

### 3. `packages/pipelines/src/gen_ai_shots.py`
- CLI: `--episode ep001_ear_mites`, `--shot s02|s03|s04|all`, `--provider comfyui|fal`, `--dry-run` (mặc định), `--execute`.
- Đọc endpoint/key từ `.env` (ví dụ `COMFYUI_API_URL`, `MODAL_*`, `RUNPOD_*`, `FAL_KEY`); nếu thiếu thì báo rõ biến nào thiếu, không in giá trị.
- Đọc `style_bible.json` để lấy prompt phong cách + negative prompt.
- **`s02` — chuyển cảnh thật → 3D bằng Wan 2.2 FLF2V:**
  - **First frame** = frame cuối của cảnh thật `s01` (nếu `s01` là ảnh tĩnh `raw/pov_hook.jpg` thì dùng chính ảnh đó; nếu có clip thật thì lấy frame cuối).
  - **Last frame** = frame đầu của Clay/Beauty Pass `s03` (góc cắt lớp 3D).
  - Mục tiêu: cú zoom "lặn nội soi" liền mạch từ tai mèo thật vào mô hình 3D, 3–5s.
- **`s03`, `s04` — Wan 2.2 Fun-Control (Depth + Reference Image):**
  - Control video = Depth Pass từ Blender.
  - Reference image = **1 ảnh `clean_plates/hero_ref.png` dùng chung cho cả tập**, tạo bằng **Qwen-Image-2.1** (clean plate, không chữ), để các shot cùng màu sắc/phong cách.
  - Prompt = mô tả nội dung shot + `positive_style`; negative = `negative_prompt`.
- **Hậu kỳ theo chuỗi:**
  1. **FlashVSR** → upscale lên 1080×1920, giữ chi tiết mô ẩm/lông tơ.
  2. **RIFE** → nội suy mượt về **30fps**.
  3. **HunyuanVideo-Foley** → sinh micro-SFX 48kHz đồng bộ, lưu `episodes/ep001_ear_mites/audio/sfx/{episode_id}_{shot_id}.wav`.
- Lưu kết quả vào `episodes/ep001_ear_mites/ai_shots/` với tên có hậu tố `_v2`, ví dụ `ep001_s03_guided_v2.mp4`.
- Ghi log mỗi job: shot, provider, model, seed, thời gian chạy, file output (không log key).
- **Fallback:** nếu chưa có cloud key, `--dry-run` vẫn phải in ra kế hoạch job + file input còn thiếu; đồng thời cho phép dùng Clay/Beauty Pass từ Blender làm shot tạm để Remotion vẫn render được bản nháp.

### 4. Kiểm tra chất lượng shot AI
- Clean plate: không có chữ/nhãn/logo do AI sinh.
- Giải phẫu không bị biến dạng: ống tai vẫn chữ L, màng nhĩ đúng vị trí, rận không mọc thêm chân.
- Không nhấp nháy, không chảy hình.
- Đúng 1080×1920, 30fps sau hậu kỳ.
- Xuất contact sheet (ví dụ 6 frame cách đều) cho mỗi shot bằng FFmpeg để Sếp duyệt nhanh.

### 5. Cập nhật manifest (đề xuất, chờ Sếp duyệt)
- Đề xuất đổi `source` của `s02`, `s03`, `s04` sang file `_v2` và thêm `sfx` tương ứng. Không tự thay nếu Sếp chưa xem contact sheet.

## Lệnh kiểm tra
```bash
cd /Users/pethub/Documents/projects/pethub-marketing-workspace/pethub-100-episodes
source packages/pipelines/.venv/bin/activate

# Blender passes (local)
BLENDER="$(command -v blender || echo /Applications/Blender.app/Contents/MacOS/Blender)"
"$BLENDER" -b packages/blender/base/cat_ear_l_canal.blend \
  --python packages/blender/scripts/render_ep001_passes.py -- --shot s03 --out episodes/ep001_ear_mites/renders/passes
"$BLENDER" -b packages/blender/base/cat_ear_l_canal.blend \
  --python packages/blender/scripts/render_ep001_passes.py -- --shot s04 --out episodes/ep001_ear_mites/renders/passes
ls -la episodes/ep001_ear_mites/renders/passes

# Kiểm tra file .blend gốc không bị thay đổi (so sánh thời gian sửa trước/sau)
ls -la packages/blender/base/

# AI shots: chỉ dry-run
python packages/pipelines/src/gen_ai_shots.py --episode ep001_ear_mites --shot all --dry-run

# Sau khi Sếp cho phép chạy cloud (--execute), kiểm tra output:
for f in episodes/ep001_ear_mites/ai_shots/*_v2.mp4; do
  ffprobe -v error -select_streams v:0 -show_entries stream=width,height,r_frame_rate,nb_frames -of default=nw=1 "$f"
  ffmpeg -y -i "$f" -vf "fps=1,scale=270:480,tile=6x1" -frames:v 1 "${f%.mp4}_sheet.jpg"
done

python packages/pipelines/src/check_assets.py episodes/ep001_ear_mites/manifest.json
```

## Tiêu chí nghiệm thu
- Có `style_bible.json`, `render_ep001_passes.py`, `gen_ai_shots.py`.
- File `cat_ear_l_canal.blend` gốc không bị sửa.
- Pass `s03` thể hiện rõ tăm bông kẹt ở khúc cua chữ L và đẩy ráy sâu vào trong; pass `s04` có 5–7 rận bò trên niêm mạc.
- Depth Pass ổn định, không nhấp nháy; số frame đúng chuẩn model hoặc được ghi chú rõ.
- `gen_ai_shots.py --dry-run` chạy được khi chưa có key và báo rõ những gì còn thiếu.
- Khi đã chạy cloud: `s02` chuyển cảnh thật → 3D liền mạch; `s03`, `s04` chân thật, đúng giải phẫu, 1080×1920 @ 30fps, clean plate; có SFX trong `audio/sfx/`.
- Có contact sheet cho Sếp duyệt.

## Báo cáo lại
File đã tạo/sửa, phần nào đã chạy local, phần nào mới dry-run, chi phí cloud dự kiến (nếu biết), đường dẫn pass/shot/contact sheet, và các điểm cần Sếp quyết định.
