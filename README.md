# AGY Video Studio

Alur kerja produksi video lokal ini menyatukan penyuntingan naratif, audio 5-stem, grading warna, tipografi spasial, motion graphics, dan rotoscoping GPU. Mesinnya memadukan WeftCut (`v0.8.1`), HyperFrames (`0.9.84`), GSAP (`3.15.1`), Three.js (`0.186.1`), serta FFmpeg. Konfigurasinya disetel untuk PC Windows penulis (`AMD Ryzen 5 5500`, `16 GB RAM`, `NVIDIA GTX 1650 4 GB VRAM`, drive `D:`). Saat dipakai di komputer lain, sesuaikan jalur folder, batas VRAM atau FPS render, dan direktori aset audio masing-masing.

![Master render 16:9](studio_kit/renders/narrative_cinema_16x9_sheet.jpg)
*Cuplikan master 16:9 (`1920x1080`, `30 fps`, `22,8 detik`): `-16,3 LUFS`, Peak `-5,7 dBFS`, `mud 44,39%`, pita vokal `39,96%`, `detail+air 10,36%`, dan `Shot CV 0,577`.*

Bagian utama: [Ruang Lingkup](#ruang-lingkup-studio) · [Bukti Hasil](#bukti-hasil-lintas-disiplin) · [Isi Repo](#isi-repositori) · [Instalasi](#instalasi) · [Batasan & Lisensi](#batasan-dan-lisensi).

---

## Ruang lingkup studio

Pada tahap editorial, proyek diawali tanya jawab brief kreatif, termasuk tingkat intensitas rotoscope serta konfirmasi B-roll lewat `broll_planner.py`. Router konteks memilih gaya yang cocok dari tujuh profil bawaan, sementara `takes_dom.py` merapikan potongan awal rekaman bicara tanpa bergantung pada transkripsi cloud. Validator beat sheet lalu mengecek variasi durasi shot, rotasi lima pola penempatan teks, ketahanan visual B-roll, serta jeda napas. Ritme tontonan tetap hidup.

Urutan kerjanya tetap rapi di lokal. Urusan sound design dikerjakan pada lima jalur terpisah: vokal, room-tone ruangan, foley, transisi, dan musik latar. Mixer memangkas frekuensi musik di bawah dialog secara otomatis, melepas ekor reverb Great Hall ketika musik berhenti, serta menjaga jeda hening supaya suaranya tetap lega sebelum diaudit otomatis pada tahap akhir. Loudness dan spektralnya terjaga.

Di sisi visual, pelat footage melewati clean-plate LUT terlebih dahulu sebelum teks ditumpuk supaya kontras tetap tajam. Seluruh tipografi memakai font lokal dari dalam repositori dan berpindah posisi secara spasial mengikuti alur cerita. Playwright memeriksa koordinat overlay langsung di DOM terhadap batas aman vertikal (`9:16`) maupun layar lebar (`16:9`).

Untuk gerak dan transisi, WeftCut bekerja bersama HyperFrames, GSAP, Three.js, pelacak objek 2D (`motion_tracker.py`), optical-flow speed ramp, serta rotoscoping GPU lokal lengkap dengan audit kebersihan matte pada GPU `4 GB`. Gerak kamera reguler tetap dihitung lokal. Jembatan opsional Google Flow Veo 3.1 lewat Chrome `--autoConnect` hanya aktif sebagai pengisi celah frame singkat (`extend_handle` atau klip berjangkar sama) untuk melindungi kuota akun Anda. Peninjauan revisi visual pun langsung dilakukan lewat `review_viewer.py` berbasis `selection.json`. Kuota tetap aman.

```mermaid
flowchart LR
    A["Brief Kreatif"] --> B["Konteks & Beat Sheet"]
    B --> C["Audio 5-Stem"]
    B --> D["Warna, Tipografi & Motion"]
    C --> E["Audit Audio & Safe-Zone"]
    D --> E
    E --> F["Render Final"]
```

---

## Bukti hasil lintas disiplin

Setiap cabang produksi diuji langsung lewat lembar kontak, audit spektral audio, dan inspeksi koordinat DOM sebelum hasil akhir diserahkan. Berikut contoh keluaran dari modul warna, tipografi, transisi gerak, serta rotoscope GPU.

| Clean-Plate LUT & Color Grade (`color_grade.py`) | Tipografi Spasial & Safe-Zone 9:16 (`safe_zones.py`) |
| :---: | :---: |
| ![Bukti Color Grade LUT](studio_kit/renders/color_grade_proof_sheet.jpg) | ![Bukti Safe-Zone 9:16](studio_kit/renders/safe_zone_typo_proof_9x16.jpg) |
| **Motion & Optical-Flow (`slide_ramp_engine.py`)** | **Rotoscoping GPU Lokal (`rotoscope_engine.py`)** |
| ![Bukti Slide Ramp dan Barrel Roll](studio_kit/renders/slide_ramp_proof_sheet.jpg) | ![Bukti RVM Matting GPU](studio_kit/renders/roto_rvm_proof_sheet.jpg) |

<details>
<summary>Lihat lembar bukti lainnya: gaya editorial v4, longform 16:9, serta segmentasi objek SAM 2.1.</summary>

| Gaya Editorial v4 | Tipografi Longform 16:9 | Segmentasi Objek `SAM 2.1 Tiny` |
| :---: | :---: | :---: |
| ![Bukti Gaya Editorial v4](studio_kit/renders/editorial_styles_proof_sheet.jpg) | ![Bukti Longform 16:9](studio_kit/renders/narrative_typo_longform_proof_16x9.jpg) | ![Bukti SAM 2.1 Tiny GPU](studio_kit/renders/roto_sam2_proof_sheet.jpg) |

</details>

---

## Isi repositori

Semua aturan produksi, skrip studio, motif WeftCut, dan pengujian tersusun pada direktori berikut. Ini peta ringkasnya.

| Jalur | Fungsi di Dalam Studio |
| :--- | :--- |
| [GEMINI.md](GEMINI.md) & [DESIGN.md](DESIGN.md) | Doktrin anti-slop, target hardware PC lokal, serta 7 profil gaya editorial |
| `studio_kit/` | Modul editorial (`context_router.py`, `beat_sheet.py`, `broll_planner.py`, `takes_dom.py`, `checkpoint_manager.py`, `brand_vars.py`, `stock_fetcher.py`), audio 5-stem (`sound_engine.py`, `acoustic_audit.py`, `build_sound_index.py`), dan visual/GPU (`color_grade.py`, `safe_zones.py`, `slide_ramp_engine.py`, `motion_tracker.py`, `review_viewer.py`, `rotoscope_engine.py`, `veo_bridge.py`, `occlusion_cutout.py`, `narrative_composer.py`, `motion_primitives.js`, `keyframe_rig.js`, `optical_stage.js`) |
| `studio_kit/motifs/` | Enam starter motif WeftCut (`apple-follower-reveal`, `cylinder-3d-orbit`, `ghost-echo-kinetic`, `kinetic-3d-spatial`, `rolling-cylinder-slot`, `signature-glow-trim`) |
| `.agents/skills/` | Paket skill `directing-agy-video`, `managing-video-brand`, `hyperframes*`, `threejs-*`, lima modul `gsap-*`, `choreograph`, `improve-animations`, `animation-vocabulary`, dan `driving-weftcut` |
| `tests/test_option_a_stack.py` | Suite regresi dengan `33` kasus uji |

<details>
<summary>Catatan kajian teknis v1 sampai v11 di folder references/.</summary>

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
| v9 | [STUDIO_V9_FUNCTIONAL_UPGRADES.md](references/functional_upgrades_v9/STUDIO_V9_FUNCTIONAL_UPGRADES.md) |
| v10 | [STUDIO_V10_CRAFT_MOTION_BROLL_GUIDE.md](references/v10_craft_and_broll_study/STUDIO_V10_CRAFT_MOTION_BROLL_GUIDE.md) |
| v11 | [STUDIO_V11_DOM_TRACKING_REVIEW_GUIDE.md](references/v11_dom_tracking_review_study/STUDIO_V11_DOM_TRACKING_REVIEW_GUIDE.md) |

</details>

---

## Instalasi

Alur kerja ini berjalan di Windows 10 atau 11 pada drive `D:` dengan ruang kosong minimal `15 GB`. Siapkan `Python 3.11+`, `Node.js 18+`, `Git`, Google Chrome, serta GPU NVIDIA minimal `4 GB VRAM` bila memakai akselerasi rotoscope. Proses pasangnya cukup singkat.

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

Untuk jembatan opsional ke Google Flow Veo 3.1, buka Chrome memakai profil pribadi dengan `--remote-debugging-port=9222` dan aktifkan `--autoConnect` pada `chrome-devtools-mcp`. Terakhir, pastikan seluruh `33` kasus uji lulus.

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

Repositori ini disetel untuk PC lokal penulis (`AMD Ryzen 5 5500`, `16 GB RAM`, `NVIDIA GTX 1650 4 GB VRAM`, Windows drive `D:`). Jika memakainya di komputer lain, sesuaikan jalur direktori, target resolusi atau FPS, serta arahkan `studio_kit/build_sound_index.py` ke folder audio Anda sendiri.

Integrasi Google Flow Veo 3.1 di `veo_bridge.py` hanya opsi tambahan. Fitur tersebut menumpang sesi Chrome yang Anda buka serta login secara manual. Repositori ini tidak menyimpan kata sandi atau skrip bypass CAPTCHA; pemakaian kredit dan aturan layanan Google berada di tanggung jawab pengguna.

Skrip orkestrasi di repo ini berlisensi `ISC` (`package.json`), sedangkan model serta perangkat eksternal mengikuti lisensi masing-masing (`RVM` GPL-3.0, `SAM 2.1` Apache-2.0, `FFmpeg` LGPL/GPL, `Three.js` MIT, GSAP, HyperFrames, dan WeftCut). Periksa kewajiban lisensi serta hak cipta musik, SFX, dan footage sebelum merilis karya komersial. Proyek pribadi ini berdiri sendiri tanpa afiliasi dengan Google, Meta, GreenSock, atau pengembang WeftCut.
