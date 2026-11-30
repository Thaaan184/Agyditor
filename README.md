# AGY Video Studio

Alur kerja produksi video lokal ini memadukan timeline WeftCut (`v0.8.1`), komposisi HyperFrames (`0.9.84`), GSAP (`3.15.1`), Three.js (`0.186.1`), FFmpeg, dan mixer audio 5-stem. Semua konfigurasi di repositori ini disetel untuk PC Windows penulis (`AMD Ryzen 5 5500`, `16 GB RAM`, `NVIDIA GTX 1650 4 GB VRAM`, drive `D:`). Jika dijalankan pada mesin lain, sesuaikan jalur folder, batas VRAM atau FPS render, serta direktori audio Anda sendiri.

![Master render 16:9](studio_kit/renders/narrative_cinema_16x9_sheet.jpg)
*Cuplikan master 16:9 (`1920x1080`, `30 fps`, `22,8 detik`): `-16,3 LUFS`, Peak `-5,7 dBFS`, `mud 44,39%`, pita vokal `39,96%`, `detail+air 10,36%`, dan `Shot CV 0,577`.*

Bagian utama: [Kenapa 3 Tingkat](#kenapa-dibagi-tiga-tingkat) · [Bukti Visual](#bukti-rotoscope-gerak-dan-safe-zone) · [Isi Repo](#isi-repositori) · [Instalasi](#instalasi) · [Batasan & Lisensi](#batasan-dan-lisensi).

---

## Kenapa dibagi tiga tingkat

Video generatif cepat menghabiskan kredit akun dan potongannya kerap meleset. Optical flow, rotoscoping, dan animasi tipografi bisa berjalan stabil pada GPU `4 GB`. Router `veo_bridge.py` menahan gerak mekanis serta pemisahan subjek di mesin lokal agar kuota tetap aman, sementara jembatan Google Flow Veo 3.1 via Chrome `--autoConnect` hanya dipanggil ketika adegan membutuhkan morph 3D atau relighting penuh. Kuota akun lebih hemat.

| Tingkat | Efek | Mesin Eksekusi | Biaya Flow |
| :--- | :--- | :--- | :--- |
| Tier 1 | `the_whip`, `the_crash`, `the_roll` | `slide_ramp_engine.py` (FFmpeg + optical flow) | Lokal (`0`) |
| Tier 2 | `the_set` (tanpa relighting berat) | `rotoscope_engine.py` (`RVM` atau `SAM 2.1 Tiny`) | Lokal (`0`) |
| Tier 3 | `the_arc`, `the_seamless`, relighting penuh | `veo_bridge.py` + Chrome `--autoConnect` | Pakai kredit Flow |

```mermaid
flowchart LR
    A["Creative Brief (Tanya Jawab Awal)"] --> B["Context Router & antislop-pixel"]
    B --> C["Beat Sheet Gate (Zero-Waste Check)"]
    C --> D["3-Tier Motion & Transition Router"]
    D --> D1["Tier 1-2: FFmpeg / GSAP / RVM / SAM2 (Lokal)"]
    D --> D2["Tier 3: Google Flow Veo 3.1 (Chrome Debug)"]
    D1 --> E["Clean-Plate Grade & 5-Stem Audio"]
    D2 --> E
    E --> F["Dual QA (Acoustic Audit + Safe-Zone + Visual)"]
```

---

## Bukti rotoscope, gerak, dan safe-zone

Uji rotoscope pada klip `veo_talk_en.mp4` berjalan di GPU `NVIDIA GTX 1650 (4 GB VRAM)` lewat venv CUDA terisolasi `tools/roto_venv`. Model `RVM MobileNetV3` (`FP16`, rasio `0.35`, `48 frame`) mencatat puncak VRAM `148,3 MiB` dalam `6,01 detik` (`7,98 FPS`). Untuk objek bebas, `SAM 2.1 Tiny` (`FP16`, CPU offload, Guided Filter, `24 frame`) memakai puncak `758,7 MiB` dalam `53,39 detik` (`0,45 FPS`). Tiap proses mengekspor `matte.mp4`, klip alfa lurus `foreground_alpha.mov`, serta lembar inspeksi `roto_qa_sheet.jpg`.

| RVM MobileNetV3 (Subjek Manusia) | SAM 2.1 Tiny + Guided Filter (Objek Bebas) |
| :---: | :---: |
| ![Bukti RVM Matting GPU](studio_kit/renders/roto_rvm_proof_sheet.jpg) | ![Bukti SAM 2.1 Tiny GPU](studio_kit/renders/roto_sam2_proof_sheet.jpg) |

Pelat footage selalu melewati clean-plate LUT sebelum teks ditumpuk agar keterbacaan tetap terjaga. Playwright lalu mengecek posisi overlay terhadap `universal_vertical` (`9:16`) dan `youtube_16x9`.

| Slide Ramp & Barrel Roll (`slide_ramp_engine.py`) | Tipografi Safe-Zone Vertikal (`safe_zones.py`) |
| :---: | :---: |
| ![Bukti Slide Ramp dan Barrel Roll](studio_kit/renders/slide_ramp_proof_sheet.jpg) | ![Bukti Safe-Zone 9:16](studio_kit/renders/safe_zone_typo_proof_9x16.jpg) |

<details>
<summary>Arsip bukti v4 dan v5: clean-plate LUT, gaya editorial, serta longform 16:9.</summary>

| Clean-Plate LUT (`color_grade.py`) | Gaya Editorial v4 | Longform 16:9 |
| :---: | :---: | :---: |
| ![Bukti Color Grade LUT](studio_kit/renders/color_grade_proof_sheet.jpg) | ![Bukti Gaya Editorial v4](studio_kit/renders/editorial_styles_proof_sheet.jpg) | ![Bukti Longform 16:9](studio_kit/renders/narrative_typo_longform_proof_16x9.jpg) |

</details>

---

## Isi repositori

Semua skrip, profil desain, motif WeftCut, dan unit pengujian ada pada struktur berikut. Ini peta modulnya.

| Jalur | Fungsi di Dalam Studio |
| :--- | :--- |
| [GEMINI.md](GEMINI.md) & [DESIGN.md](DESIGN.md) | Aturan anti-slop, batas hardware drive `D:`, serta 7 profil gaya editorial |
| `studio_kit/` | Modul editorial (`context_router.py`, `beat_sheet.py`), audio 5-stem (`sound_engine.py`, `acoustic_audit.py`, `build_sound_index.py`), dan visual/GPU (`color_grade.py`, `safe_zones.py`, `slide_ramp_engine.py`, `rotoscope_engine.py`, `veo_bridge.py`, `occlusion_cutout.py`, `narrative_composer.py`, `motion_primitives.js`, `keyframe_rig.js`, `optical_stage.js`) |
| `studio_kit/motifs/` | Enam starter motif WeftCut (`apple-follower-reveal`, `cylinder-3d-orbit`, `ghost-echo-kinetic`, `kinetic-3d-spatial`, `rolling-cylinder-slot`, `signature-glow-trim`) |
| `.agents/skills/` | Paket skill `directing-agy-video`, `managing-video-brand`, `hyperframes*`, `threejs-*`, lima modul `gsap-*`, `choreograph`, `improve-animations`, `animation-vocabulary`, dan `driving-weftcut` |
| `tests/test_option_a_stack.py` | Suite regresi dengan `23` kasus uji |

<details>
<summary>Catatan kajian teknis v1 sampai v8 di folder references/.</summary>

| Versi | Catatan |
| :---: | :--- |
| v1 | [TRANSITIONS_GUIDE.md](references/transitions_study/TRANSITIONS_GUIDE.md) · [TEXT_MOTION_GUIDE.md](references/text_motion_study/TEXT_MOTION_GUIDE.md) |
| v2 | [TRANSITIONS_V2_GUIDE.md](references/transitions_study_v2/TRANSITIONS_V2_GUIDE.md) · [DEPTH_OPTICS_ARCHITECTURE.md](references/depth_optical_study/DEPTH_OPTICS_ARCHITECTURE.md) |
| v3 | [SOUND_CINEMA_ARCHITECTURE.md](references/sound_cinematography_study/SOUND_CINEMA_ARCHITECTURE.md) |
| v4 | [EDITORIAL_CLASSUP_GUIDE.md](references/editorial_classup_study/EDITORIAL_CLASSUP_GUIDE.md) |
| v5 | [NARRATIVE_TYPOGRAPHY_SAFEZONE_GUIDE.md](references/narrative_typography_study/NARRATIVE_TYPOGRAPHY_SAFEZONE_GUIDE.md) |
| v6 | [SLIDE_RAMP_MANIPULATION_GUIDE.md](references/kmn_style_study/SLIDE_RAMP_MANIPULATION_GUIDE.md) |
| v7 | [VEO_FLOW_PIPELINE_GUIDE.md](references/veo_flow_bridge_study/VEO_FLOW_PIPELINE_GUIDE.md) |
| v8 | [LOCAL_ROTOSCOPE_GUIDE.md](references/rotoscope_local_study/LOCAL_ROTOSCOPE_GUIDE.md) |

</details>

---

## Instalasi

Alur kerja ini berjalan di Windows 10 atau 11 pada drive `D:` dengan ruang kosong minimal `15 GB`. Siapkan `Python 3.11+`, `Node.js 18+`, `Git`, Google Chrome, serta GPU NVIDIA minimal `4 GB VRAM` untuk akselerasi rotoscope. Prosesnya ringkas.

Clone repositori, lalu pasang paket JavaScript lokal (`GSAP`, `HyperFrames`, `Three.js`).

```powershell
git clone https://github.com/Thaaan184/Agyditor.git
cd Agyditor
npm install
```

Taruh `ffmpeg.exe`, `ffprobe.exe`, dan `yt-dlp.exe` ke folder `bin\`, ekspor jalur lokalnya di PowerShell, lalu pasang paket Python inti.

```powershell
$env:PATH = "$PWD\bin;" + $env:PATH
$env:HYPERFRAMES_FFMPEG_PATH = "$PWD\bin\ffmpeg.exe"
$env:HYPERFRAMES_FFPROBE_PATH = "$PWD\bin\ffprobe.exe"

pip install numpy scipy pillow matplotlib fonttools brotli opencv-python playwright faster-whisper librosa pytest
```

Buat virtual environment GPU terisolasi di `tools\roto_venv` untuk PyTorch CUDA `cu124` bila Anda memakai rotoscope lokal.

```powershell
python -m venv tools\roto_venv
tools\roto_venv\Scripts\python.exe -m pip install --upgrade pip
tools\roto_venv\Scripts\pip.exe install torch torchvision --index-url https://download.pytorch.org/whl/cu124
tools\roto_venv\Scripts\pip.exe install transformers av opencv-python pillow numpy
```

Untuk jembatan opsional ke Google Flow Veo 3.1, buka Chrome memakai profil pribadi Anda dengan `--remote-debugging-port=9222` dan aktifkan `--autoConnect` pada `chrome-devtools-mcp`. Pastikan seluruh `23` kasus uji lulus.

```powershell
python -m pytest tests\test_option_a_stack.py -v
```

<details>
<summary>Daftar perintah CLI harian studio.</summary>

```powershell
python studio_kit\build_sound_index.py
python studio_kit\veo_bridge.py route --type the_set --relighting false
tools\roto_venv\Scripts\python.exe studio_kit\rotoscope_engine.py rvm --input klip.mp4 --outdir hasil_roto
tools\roto_venv\Scripts\python.exe studio_kit\rotoscope_engine.py grid --input klip.mp4 --out preview_grid.jpg
python studio_kit\veo_bridge.py prepare --clip-a clip_a.mp4 --clip-b clip_b.mp4 --outdir out_veo
```

</details>

---

## Batasan dan lisensi

Repositori ini disetel untuk PC lokal penulis (`AMD Ryzen 5 5500`, `16 GB RAM`, `NVIDIA GTX 1650 4 GB VRAM`, Windows drive `D:`). Jika memakainya di komputer lain, sesuaikan jalur folder, batas VRAM atau FPS render, serta arahkan `studio_kit/build_sound_index.py` ke direktori audio Anda sendiri.

Integrasi Google Flow Veo 3.1 di `veo_bridge.py` hanya opsi tambahan. Fitur tersebut menumpang sesi Chrome yang Anda buka serta login secara manual. Repositori ini tidak menyimpan kata sandi atau skrip bypass CAPTCHA; pemakaian kredit dan aturan layanan Google berada di tanggung jawab pengguna.

Skrip orkestrasi di repo ini berlisensi `ISC` (`package.json`), sedangkan model serta perangkat eksternal mengikuti lisensi masing-masing (`RVM` GPL-3.0, `SAM 2.1` Apache-2.0, `FFmpeg` LGPL/GPL, `Three.js` MIT, GSAP, HyperFrames, dan WeftCut). Periksa kewajiban lisensi serta hak cipta musik, SFX, dan footage sebelum merilis karya komersial. Proyek pribadi ini berdiri sendiri tanpa afiliasi dengan Google, Meta, GreenSock, atau pengembang WeftCut.
