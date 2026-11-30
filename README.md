<div align="center">

![AGY Video Studio](studio_kit/assets/banner_dark.svg#gh-dark-mode-only)
![AGY Video Studio](studio_kit/assets/banner_light.svg#gh-light-mode-only)

**Studio produksi video lokal open-source untuk cinema, motion graphics, dan rotoscoping GPU di Windows.**
Dibangun di atas WeftCut, HyperFrames, GSAP, Three.js, FFmpeg, dan mixer audio 5-stem agar tetap ringan pada GPU kelas menengah.

![Release v8.0](https://img.shields.io/badge/Release-v8.0-1B3B2B?style=flat-square)
![Stack Local Open-Source](https://img.shields.io/badge/Stack-100%25%20Local%20Open--Source-18181B?style=flat-square)
![GPU GTX 1650](https://img.shields.io/badge/GPU-GTX%201650%20(4GB)-D97706?style=flat-square)
![Audio 354 Local Assets](https://img.shields.io/badge/Audio-354%20Local%20Assets-1B3B2B?style=flat-square)
![Tests 23 Passing](https://img.shields.io/badge/Tests-23%20Passing-22C55E?style=flat-square)
![Windows Drive D](https://img.shields.io/badge/OS-Windows%20%C2%B7%20Drive%20D%3A-18181B?style=flat-square)

</div>

---

Navigasi cepat: [Showcase](#showcase-visual) · [Detail Produk](#detail-produk) · [Alur Kerja](#alur-produksi) · [Benchmark](#benchmark-gtx-1650--efisiensi-flow) · [Instalasi](#instalasi--setup) · [Pustaka Audio](#pustaka-audio--arsitektur-modul) · [Disclaimer](#disclaimer--lisensi).

---

## Showcase Visual

Setiap hasil render selalu melalui pemeriksaan contact sheet, kontrol safe-zone, dan audit spektral audio sebelum diekspor. Cuplikan utama berikut merekam kualitas sinematik `16:9` langsung dari pipeline lokal.

![Bukti Render Sinematik Narrative 16:9](studio_kit/renders/narrative_cinema_16x9_sheet.jpg)
*Master Acuan 16:9 · `1920x1080` · `30 fps` · `22,8 detik` · `-16,3 LUFS` · `True Peak -5,7 dBFS` · `Shot CV 0,577`.*

| RVM MobileNetV3 GPU (Manusia) | SAM 2.1 Tiny + Guided Filter (Objek) |
| :---: | :---: |
| ![Bukti RVM Matting GPU](studio_kit/renders/roto_rvm_proof_sheet.jpg) | ![Bukti SAM 2.1 Tiny GPU](studio_kit/renders/roto_sam2_proof_sheet.jpg) |
| Puncak VRAM `148,3 MiB` · Kecepatan `7,98 FPS` · Keluaran alfa siap NLE | Puncak VRAM `758,7 MiB` · Kecepatan `0,45 FPS` · Isolasi objek bebas |
| **Slide Ramp & Barrel Roll Engine** | **Tipografi Safe-Zone Vertikal (9:16)** |
| ![Bukti Slide Ramp dan Barrel Roll](studio_kit/renders/slide_ramp_proof_sheet.jpg) | ![Bukti Safe-Zone 9:16](studio_kit/renders/safe_zone_typo_proof_9x16.jpg) |
| Transisi `The WHIP`, `The CRASH`, dan `The ROLL` berbasis optical flow | Penjaga koordinat `universal_vertical` agar teks bebas tertutup antarmuka |

<details>
<summary>Lihat arsip bukti lainnya: Clean-Plate LUT, Gaya Editorial v4, dan Longform 16:9.</summary>

| Clean-Plate LUT (`color_grade.py`) | Profil Editorial v4 (Kontras & Kertas) | Tipografi Longform 16:9 (Mixed-Voice) |
| :---: | :---: | :---: |
| ![Bukti Color Grade LUT](studio_kit/renders/color_grade_proof_sheet.jpg) | ![Bukti Gaya Editorial v4](studio_kit/renders/editorial_styles_proof_sheet.jpg) | ![Bukti Longform 16:9](studio_kit/renders/narrative_typo_longform_proof_16x9.jpg) |

</details>

---

## Detail Produk

Studio ini menyatukan kontrol timeline NLE yang presisi dengan fleksibilitas kode animasi modern. Seluruh modul disusun rapi di dalam [studio_kit/](studio_kit) tanpa ketergantungan langganan cloud bulanan.

| Pilar Kemampuan Utama | Arsitektur & Integrasi Lapisan Produksi |
| :--- | :--- |
| **1. Hybrid NLE + Code Motion**<br>Menggabungkan timeline desktop **WeftCut `v0.8.1`** via MCP dengan komposisi HTML dan WebGL dari **HyperFrames `0.9.84`**. Grafis serta teks digerakkan memakai **GSAP `3.15.1`** (`SplitText`, `DrawSVG`, `MorphSVG`, `Flip`), **Three.js `0.186.1`**, dan `opentype.js 2.0.0`. | **2. Rotoscoping GPU Lokal (`v8`)**<br>Virtual environment CUDA terisolasi di `tools/roto_venv` menjalankan **RVM** untuk subjek manusia dan **SAM 2.1 Tiny** plus Guided Filter untuk objek bebas. Outputnya langsung menghasilkan `matte.mp4`, `foreground_alpha.mov` alfa lurus, serta `roto_qa_sheet.jpg`. |
| **3. Router Kredit Google Flow (`v7` & `v8`)**<br>Router 3 tingkat di `veo_bridge.py` menahan efek yang sanggup dihitung lokal agar tetap gratis. `the_whip`, `the_crash`, `the_roll`, serta `the_set` standar berjalan penuh di mesin lokal, sedangkan **Google Flow Veo 3.1** via Chrome `--autoConnect` hanya aktif untuk morph 3D atau relighting penuh. | **4. Audio 5-Stem & 354 Aset Lokal**<br>Mixer `sound_engine.py` memisahkan jalur `voice`, `ambience`, `foley`, `transitions`, dan `music`. Sistem ini melakukan pemangkasan pita vokal otomatis, memberi ekor reverb Great Hall, menjaga jeda napas sunyi, serta memindai `354` aset lokal di `D:\Clip\Edit\Sound`. |
| **5. Tujuh Profil Editorial Kontekstual**<br>`context_router.py` mengarahkan brief ke profil `cinematic-essay`, `podcast-collage-short`, `creator-editorial`, `kinetic-reel-typography`, `mograph-pro`, `gaming-montage`/`gaming-comedic`, atau `talking-head-reel`. | **6. Gerbang Anti-Slop & Safe-Zone**<br>Tipografi memakai font self-hosted dari `studio_kit/fonts/` dan clean-plate LUT sebelum overlay teks dirender. Audit DOM Playwright live menjamin tata letak aman untuk `universal_vertical` (`9:16`) maupun `youtube_16x9`. |

---

## Alur Produksi

Setiap proyek dimulai dari tanya jawab brief kreatif singkat. Jawaban tersebut memicu router konteks dalam menyusun beat sheet bebas pemborosan. Setelah itu, mesin memilih jalur lokal atau Flow, lalu menjalankan audit ganda sebelum ekspor final.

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

<details>
<summary>Riwayat evolusi studio (v1 sampai v8) serta rujukan kajian teknis.</summary>

| Versi | Fokus Pengembangan | Rujukan Teknis |
| :---: | :--- | :--- |
| **v1** | Pembakuan motif dasar WeftCut, font lokal, dan gerak kamera bersih | [TRANSITIONS_GUIDE.md](references/transitions_study/TRANSITIONS_GUIDE.md) · [TEXT_MOTION_GUIDE.md](references/text_motion_study/TEXT_MOTION_GUIDE.md) |
| **v2** | Easing dinamis, shutter motion blur, dan pemisahan kedalaman optik | [TRANSITIONS_V2_GUIDE.md](references/transitions_study_v2/TRANSITIONS_V2_GUIDE.md) · [DEPTH_OPTICS_ARCHITECTURE.md](references/depth_optical_study/DEPTH_OPTICS_ARCHITECTURE.md) |
| **v3** | Mixer 5-stem, pemangkasan vokal, dan audit spektral `acoustic_audit.py` | [SOUND_CINEMA_ARCHITECTURE.md](references/sound_cinematography_study/SOUND_CINEMA_ARCHITECTURE.md) |
| **v4** | Klasifikasi profil editorial dan clean-plate LUT sebelum overlay teks | [EDITORIAL_CLASSUP_GUIDE.md](references/editorial_classup_study/EDITORIAL_CLASSUP_GUIDE.md) |
| **v5** | Rotasi anchor tipografi naratif dan pagar safe-zone 9:16 serta 16:9 | [NARRATIVE_TYPOGRAPHY_SAFEZONE_GUIDE.md](references/narrative_typography_study/NARRATIVE_TYPOGRAPHY_SAFEZONE_GUIDE.md) |
| **v6** | Mesin slide ramp (`The WHIP`/`CRASH`) dan indeks audio 354 aset | [SLIDE_RAMP_MANIPULATION_GUIDE.md](references/kmn_style_study/SLIDE_RAMP_MANIPULATION_GUIDE.md) |
| **v7** | GSAP 3.15.1 penuh, `The ROLL`, skill Emil Kowalski, dan jembatan Flow Veo | [VEO_FLOW_PIPELINE_GUIDE.md](references/veo_flow_bridge_study/VEO_FLOW_PIPELINE_GUIDE.md) |
| **v8** | Isolasi rotoscoping GPU RVM serta SAM 2.1 Tiny di GTX 1650 | [LOCAL_ROTOSCOPE_GUIDE.md](references/rotoscope_local_study/LOCAL_ROTOSCOPE_GUIDE.md) |

</details>

---

## Benchmark GTX 1650 & Efisiensi Flow

Pengujian dilakukan langsung pada komputer acuan (`AMD Ryzen 5 5500`, `16 GB RAM`, `NVIDIA GTX 1650 4 GB VRAM`, Windows, drive `D:`). Angka berikut mencerminkan performa nyata tanpa estimasi sintetis.

| Tingkat | Kategori Efek | Mesin Eksekusi | Kredit Flow |
| :--- | :--- | :--- | :---: |
| **Tier 1** | `the_whip`, `the_crash`, `the_roll` | `slide_ramp_engine.py` (FFmpeg + Optical Flow) | **Gratis (Lokal)** |
| **Tier 2** | `the_set` (tanpa relighting berat) | `rotoscope_engine.py` (`RVM` / `SAM 2.1 Tiny`) | **Gratis (Lokal)** |
| **Tier 3** | `the_arc`, `the_seamless`, relighting penuh | `veo_bridge.py` + Chrome `--autoConnect` | **Pakai Kredit** |

| Skenario Uji | Konfigurasi Eksekusi | Hasil Terukur |
| :--- | :--- | :--- |
| **Rotoscope Manusia (`RVM`)** | `veo_talk_en.mp4`, `48 frame`, FP16, rasio `0.35` | Puncak VRAM **`148,3 MiB`**, total `6,01 detik` (**`7,98 FPS`**) |
| **Rotoscope Objek (`SAM 2.1 Tiny`)** | `veo_talk_en.mp4`, `24 frame`, FP16 + CPU offload + Guided Filter | Puncak VRAM **`758,7 MiB`**, total `53,39 detik` (**`0,45 FPS`**) |
| **Render Narrative Showcase 16:9** | `1920x1080`, `30 fps`, durasi `22,8 detik`, 5-stem mix | **`-16,3 LUFS`**, Peak **`-5,7 dBFS`**, `mud 44,39%`, `vokal 39,96%`, `detail+air 10,36%`, `CV 0,577` |

---

## Instalasi & Setup

> [!TIP]
> Seluruh cache model, virtual environment CUDA, dan render sementara sebaiknya disimpan di drive `D:` agar partisi sistem `C:` tetap lega.

### Prasyarat Lingkungan

- **Sistem Operasi**: Windows 10/11 dengan ruang kosong minimal `15 GB` pada drive `D:`.
- **Runtime**: `Python 3.11+`, `Node.js 18+`, serta `Git`.
- **Perangkat Keras**: GPU NVIDIA minimal `4 GB VRAM` dan driver CUDA mutakhir untuk akselerasi RVM/SAM 2.1.
- **Browser**: Google Chrome terpasang untuk audit DOM Playwright serta koneksi opsional ke Google Flow.

### Langkah Pemasangan

**1. Clone repositori lalu pasang paket Node.js (`GSAP`, `HyperFrames`, `Three.js`)**

```powershell
git clone https://github.com/Thaaan184/Agyditor.git
cd Agyditor
npm install
```

**2. Siapkan FFmpeg lokal serta pustaka Python utama**

Simpan `ffmpeg.exe`, `ffprobe.exe`, dan `yt-dlp.exe` di dalam folder `bin\`. Ekspor jalur tersebut ke PowerShell, lalu pasang paket Python inti proyek ini.

```powershell
$env:PATH = "$PWD\bin;" + $env:PATH
$env:HYPERFRAMES_FFMPEG_PATH = "$PWD\bin\ffmpeg.exe"
$env:HYPERFRAMES_FFPROBE_PATH = "$PWD\bin\ffprobe.exe"

pip install numpy scipy pillow matplotlib fonttools brotli opencv-python playwright faster-whisper librosa pytest
```

**3. (Opsional) Buat venv GPU Rotoscoping terisolasi (`tools/roto_venv`)**

```powershell
python -m venv tools\roto_venv
tools\roto_venv\Scripts\python.exe -m pip install --upgrade pip
tools\roto_venv\Scripts\pip.exe install torch torchvision --index-url https://download.pytorch.org/whl/cu124
tools\roto_venv\Scripts\pip.exe install transformers av opencv-python pillow numpy
```

**4. (Opsional) Hubungkan sesi Chrome ke Google Flow Veo 3.1**

Jalankan Chrome memakai profil pribadi Anda dengan flag `--remote-debugging-port=9222`. Login ke Google Flow secara manual di jendela tersebut, lalu aktifkan flag `--autoConnect` pada konfigurasi `chrome-devtools-mcp`.

**5. Verifikasi seluruh modul lewat suite uji**

```powershell
python -m pytest tests\test_option_a_stack.py -v
```

Seluruh rangkaian pengujian harus tertutup rapi dengan laporan **`23 passed`**.

<details>
<summary>Cheat sheet perintah harian produksi.</summary>

```powershell
# Perbarui indeks pustaka suara lokal (354+ aset)
python studio_kit\build_sound_index.py

# Cek jalur router apakah efek cukup lokal atau perlu Google Flow
python studio_kit\veo_bridge.py route --type the_set --relighting false

# Jalankan RVM otomatis untuk klip manusia
tools\roto_venv\Scripts\python.exe studio_kit\rotoscope_engine.py rvm --input klip.mp4 --outdir hasil_roto

# Buat lembar grid koordinat klik untuk segmentasi objek SAM 2.1 Tiny
tools\roto_venv\Scripts\python.exe studio_kit\rotoscope_engine.py grid --input klip.mp4 --out preview_grid.jpg

# Siapkan frame awal dan akhir sebelum diumpankan ke Google Flow
python studio_kit\veo_bridge.py prepare --clip-a clip_a.mp4 --clip-b clip_b.mp4 --outdir out_veo
```

</details>

---

## Pustaka Audio & Arsitektur Modul

Koleksi suara tersimpan di `D:\Clip\Edit\Sound` bersama aset bawaan repositori dan dicatat di `studio_kit/sound_palette_index.json`. Total `354` berkas tersebut menghimpun `103` SFX CC0, `19` trek Pixabay, `27` SFX CC0 `ghost-editor`, `24` berkas tonal Multiply Sound WAV, `120` efek meme kreator, serta `61` rekaman VoiceFan Rie Kugimiya (`48 kHz` PCM WAV).

| Folder Kategori | Jumlah | Kegunaan Utama |
| :--- | :---: | :--- |
| `01_Music_BGM` | `19` | Musik latar dengan pengosongan pita vokal saat narasi berjalan |
| `02_Ambience_RoomTone` | `7` | Lapisan ruangan halus supaya jeda sunyi tidak terdengar kosong |
| `03_Transitions_Whoosh_Riser` | `58` | Aksen gerak kamera, sapuan frame, dan kurva kecepatan |
| `04_Impacts_Hits_Sub` | `53` | Hentakan sub-bass singkat untuk perpindahan babak atau cut keras |
| `05_UI_Foley_Tactile` | `89` | Klik antarmuka, ketikan mekanis, dan tekstur kertas nyata |
| `06_Memes_Comedy_Gaming` | `69` | Efek komedi serta pengisi jeda montase klip gaming |
| `07_Anime_Voice_SFX` | `61` | Potongan suara ekspresif karakter beresolusi tinggi |

<details>
<summary>Peta lengkap modul studio_kit/, 6 starter motif WeftCut, dan dokumen aturan inti.</summary>

- **Dokumen Aturan & Desain**: [GEMINI.md](GEMINI.md) · [DESIGN.md](DESIGN.md) · [directing-agy-video](.agents/skills/directing-agy-video/SKILL.md)
- **Mesin Audio & Editorial**: `context_router.py`, `beat_sheet.py`, `sound_engine.py`, `acoustic_audit.py`, `build_sound_index.py`, `organize_sound_library.py`
- **Mesin Visual, Optika & GPU**: `color_grade.py`, `safe_zones.py`, `slide_ramp_engine.py`, `rotoscope_engine.py`, `veo_bridge.py`, `occlusion_cutout.py`, `narrative_composer.py`, `motion_primitives.js`, `keyframe_rig.js`, `optical_stage.js`
- **Enam Starter Motif (`studio_kit/motifs/`)**: `apple-follower-reveal`, `cylinder-3d-orbit`, `ghost-echo-kinetic`, `kinetic-3d-spatial`, `rolling-cylinder-slot`, `signature-glow-trim`
- **Paket Skill Terpasang (`.agents/skills/`)**: `directing-agy-video`, `managing-video-brand`, `hyperframes*`, `threejs-*`, `gsap-*` (5 skill), `choreograph`, `improve-animations`, `animation-vocabulary`, `driving-weftcut`

</details>

---

## Disclaimer & Lisensi

> [!IMPORTANT]
> Perhatikan cakupan lisensi model pihak ketiga, batas hak cipta aset audio, dan ketentuan akun cloud sebelum memakai hasil produksi secara komersial.

1. **Lingkungan Pengujian Lokal**: Konfigurasi dan benchmark dikalibrasi pada Windows drive `D:` (`Ryzen 5 5500` / `GTX 1650`). Lokasi folder eksternal seperti `D:\Clip\Edit\Sound` atau binari pada `bin\` perlu disesuaikan dengan mesin Anda sendiri.
2. **Integrasi Google Flow Veo 3.1**: Fitur jembatan ini bersifat opsional dan berjalan di sesi Chrome terautentikasi milik Anda sendiri (`--remote-debugging-port=9222`). Repositori tidak menyimpan kata sandi, token akun, atau mekanisme bypass CAPTCHA. Pemakaian kredit dan kepatuhan atas ketentuan layanan Google sepenuhnya berada di tangan pengguna.
3. **Lisensi Kode & Model Pihak Ketiga**: Skrip orkestrasi di repositori ini memakai lisensi `ISC` (`package.json`). Komponen serta model eksternal di dalamnya tetap mengikuti lisensi masing-masing: **RVM** (`GPL-3.0`), **SAM 2.1** (`Apache-2.0`), **FFmpeg** (`LGPL`/`GPL`), **Three.js** (`MIT`), beserta **GSAP**, **HyperFrames**, dan **WeftCut**. Tinjau kembali kewajiban lisensi (`GPL-3.0` khususnya) sebelum merilis turunan komersial tertutup.
4. **Hak Cipta Pustaka Audio**: Aset CC0 (`103` + `27` SFX) dan paket royalty-free aman untuk proyek komersial sesuai syarat atribusi sumbernya. Koleksi `06_Memes_Comedy_Gaming` dan `07_Anime_Voice_SFX` ditujukan sebatas eksperimen pribadi atau konten non-komersial hingga izin pemilik hak cipta diperoleh.
5. **Independensi Proyek**: Proyek studio pribadi independen ini tidak berafiliasi dengan Google, Meta, GreenSock, maupun pengembang WeftCut.

---

Dibangun lokal di drive `D:` · [Kembali ke atas](#showcase-visual).
