# AGY Local Video Studio

Pipeline produksi video lokal 100% open-source ini berjalan penuh di drive `D:` pada perangkat kelas menengah (`AMD Ryzen 5 5500`, `16 GB RAM`, `NVIDIA GTX 1650 4 GB VRAM`, Windows). Mesin kerja utamanya menggabungkan **WeftCut (`v0.8.1`)**, **HyperFrames (`0.9.84`)**, **GSAP (`3.15.1`)**, dan **Three.js (`0.186.1`)** bersama **FFmpeg**. Seluruh alur itu dilengkapi pustaka **354 aset suara lokal**, rotoscoping GPU **RVM dan SAM 2.1**, serta jembatan transisi **Google Flow Veo 3.1** yang hanya dipanggil saat benar-benar perlu.

> [!NOTE]
> Catatan gaya penulisan: dokumen ini memakai register semiformal netral tanpa kalibrasi contoh tulisan pribadi penulis karena tidak ada berkas rujukan gaya personal yang diberikan.

---

## Ringkasan Kapasitas Sistem

Semua tahapan produksi berjalan di mesin lokal. Pendekatan ini menekan biaya cloud sekaligus menjaga konsistensi tiap frame. Angka pada tabel berikut berasal langsung dari pengujian nyata dan indeks pustaka terpasang.

| Komponen | Spesifikasi atau Hasil Terukur |
| :--- | :--- |
| Perangkat keras target | `AMD Ryzen 5 5500`, `16 GB RAM`, `NVIDIA GTX 1650 (4 GB VRAM)` |
| Render naratif acuan (`16:9` dan `9:16`) | `1920x1080` & `1080x1920`, `30 fps`, durasi `22,8 detik` |
| Kualitas audio final (`5-Stem`) | `-16,3 LUFS`, True Peak `-5,7 dBFS`, variasi shot `CV 0,577` |
| Rotoscope GPU manusia (`RVM MobileNetV3`) | Puncak VRAM `148,3 MiB`, kecepatan `7,98 FPS` (`48 frame` dalam `6,01 detik`) |
| Rotoscope GPU objek (`SAM 2.1 Tiny` + Guided Filter) | Puncak VRAM `758,7 MiB`, kecepatan `0,45 FPS` (`24 frame` dalam `53,39 detik`) |
| Pustaka audio lokal (`D:\Clip\Edit\Sound` + repo) | `354` berkas terindeks dalam 7 folder kategori |
| Pengujian integrasi dan anti-slop | `23` kasus uji `pytest` lulus pada suite `tests/test_option_a_stack.py` |

---

## Bukti Visual dan Kualitas Render

Sebelum video diserahkan, setiap proyek melewati pemeriksaan contact sheet dan audit safe-zone. Gambar berikut memperlihatkan hasil render sinematik 16:9 lengkap dengan angka audit spektral audio.

![Bukti Render Sinematik Narrative 16:9](studio_kit/renders/narrative_cinema_16x9_sheet.jpg)
*Keluaran acuan `1920x1080` (`30 fps`, `22,8 detik`) dengan `-16,3 LUFS`, True Peak `-5,7 dBFS`, rasio spektral `mud 44,39%`, pita vokal `39,96%`, `detail+air 10,36%`, serta variasi durasi shot `CV 0,577`.*

### Galeri Bukti Lintas Modul (v5 sampai v8)

Empat panel di bawah memperlihatkan hasil rotoscoping GPU, manipulasi slide/roll kecepatan tinggi, serta penempatan teks aman di layar vertikal.

| Rotoscoping Manusia (`RVM MobileNetV3`) | Segmentasi Objek (`SAM 2.1 Tiny` + Guided Filter) |
| :---: | :---: |
| ![Bukti RVM Matting GPU](studio_kit/renders/roto_rvm_proof_sheet.jpg) | ![Bukti SAM 2.1 Tiny GPU](studio_kit/renders/roto_sam2_proof_sheet.jpg) |
| **Slide dan Barrel Roll (`slide_ramp_engine.py`)** | **Tipografi Safe-Zone Vertikal (`9:16`)** |
| ![Bukti Slide Ramp dan Barrel Roll](studio_kit/renders/slide_ramp_proof_sheet.jpg) | ![Bukti Safe-Zone 9x16](studio_kit/renders/safe_zone_typo_proof_9x16.jpg) |

<details>
<summary>Buka arsip bukti warna, gaya editorial v4, dan esai naratif longform 16:9</summary>

| Modul yang Diuji | Lembar Kontak Hasil Render |
| :--- | :--- |
| Color Grade Clean-Plate LUT (`color_grade.py`) | ![Bukti Color Grade LUT](studio_kit/renders/color_grade_proof_sheet.jpg) |
| Gaya Editorial v4 (`editorial_styles_proof_sheet.jpg`) | ![Bukti Gaya Editorial](studio_kit/renders/editorial_styles_proof_sheet.jpg) |
| Tipografi Longform 16:9 (`narrative_typo_longform_proof_16x9.jpg`) | ![Bukti Longform 16:9](studio_kit/renders/narrative_typo_longform_proof_16x9.jpg) |

</details>

---

## Arsitektur Alur Produksi (v1 sampai v8)

Untuk setiap proyek baru, pipeline dimulai dari tanya jawab brief kreatif. Jawaban tersebut langsung mengarahkan mesin konteks dalam menentukan ritme, tipografi, transisi, dan campuran audio.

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

### Evolusi Versi Studio

Pengembangan studio disusun bertahap dari fondasi gerak hingga rotoscoping GPU. Setiap versi menutup celah spesifik yang muncul saat produksi nyata.

1. **v1 (Fondasi Transisi dan Tipografi)**: Pembakuan motif dasar WeftCut dan font self-hosted. Panduan gerak kamera serta teks bersih tanpa hiasan berlebih juga dikunci di fase ini.
2. **v2 (Kedalaman Optik dan Kurva Halus)**: Penambahan easing dinamis dan motion blur berbasis vektor. Arsitektur pemisahan latar dan subjek mulai dirintis.
3. **v3 (Sinematografi Suara 5-Stem)**: Pembangunan mixer lima jalur (`voice`, `ambience`, `foley`, `transitions`, `music`). Sistem ini sudah menyertakan ducking otomatis dan audit spektral (`acoustic_audit.py`).
4. **v4 (Klasifikasi Gaya Editorial dan Clean-Plate LUT)**: Penyeragaman LUT warna sebelum komposisi teks. Dengan urutan ini, huruf tetap tajam pada latar terang maupun gelap.
5. **v5 (Tipografi Naratif dan Safe-Zone Ketat)**: Penerapan koordinat aman `universal_vertical` (`9:16`) dan `youtube_16x9`. Anchor teks juga dipaksa berpindah antarbeat agar tidak menumpuk di satu titik.
6. **v6 (Slide Ramp dan Indeks Audio 354 Aset)**: Peluncuran `slide_ramp_engine.py` untuk efek `The WHIP` dan `The CRASH`. Indeks pustaka suara `D:\Clip\Edit\Sound` turut dirapikan pada tahap ini.
7. **v7 (GSAP 3.15.1, `The ROLL`, dan Jembatan Google Flow)**: Integrasi plugin penuh GSAP luring dan empat skill animasi Emil Kowalski. Mesin barrel roll dan koneksi Chrome `--autoConnect` menuju **Google Flow Veo 3.1** ikut ditambahkan lewat `veo_bridge.py`.
8. **v8 (Rotoscoping GPU Lokal pada GTX 1650)**: Pembuatan virtual environment CUDA terisolasi `tools/roto_venv` untuk **RVM** dan **SAM 2.1 Tiny** dengan Guided Filter, sehingga hanya transisi morph atau relighting penuh yang memakai kredit Flow.

---

## Efisiensi Kredit Flow dan Benchmark GTX 1650

Di dalam `studio_kit/veo_bridge.py`, fungsi `route_transition_engine` menyaring seluruh permintaan transisi ke dalam tiga tingkat prioritas. Tujuannya sederhana: kuota **Google Flow Veo 3.1** tidak habis untuk efek yang sanggup dihitung secara lokal.

| Tingkat dan Kategori Transisi | Mesin Eksekusi | Biaya Kredit Flow | Kebutuhan dan Keterangan |
| :--- | :--- | :--- | :--- |
| **Tier 1 (`the_whip`, `the_crash`, `the_roll`)** | `slide_ramp_engine.py` (FFmpeg + Optical Flow) | `0` (Lokal) | Whip pan, kecepatan tinggi, dan barrel roll berbasis piksel asli. |
| **Tier 2 (`the_set` tanpa relighting berat)** | `rotoscope_engine.py` (`RVM` / `SAM 2.1`) | `0` (Lokal) | Pemisahan manusia atau objek depan untuk animasi masuk/keluar terpisah. |
| **Tier 3 (`the_arc`, `the_seamless`, relighting)** | `veo_bridge.py` + Chrome `--autoConnect` | Memakai kredit Flow | Morfologi kamera 3D kontinyu atau perubahan pencahayaan lintas adegan. |

Pengujian langsung pada klip `veo_talk_en.mp4` di `NVIDIA GTX 1650 (4 GB VRAM)` mencatat dua hasil terukur:
- **`rvm_mobilenetv3`** (`float16`, `downsample_ratio=0.35`, 48 frame): puncak memori **`148,3 MiB`**, total waktu `6,01 detik` (**`7,98 FPS`**).
- **`sam2_1_hiera_tiny`** (`float16`, CPU offload, potongan 24 frame + Guided Filter): puncak memori **`758,7 MiB`**, total waktu `53,39 detik` (**`0,45 FPS`**).

Setiap eksekusi rotoscoping selalu mengeluarkan tiga berkas standar NLE. Ketiganya terdiri atas `matte.mp4` hitam-putih, klip foreground alfa lurus `foreground_alpha.mov`, serta `roto_qa_sheet.jpg` untuk pengecekan cepat.

---

## Peta Modul Repositori dan Skill Terpasang

Struktur direktori memisahkan aturan editorial, modul Python, motif visual, dan uji regresi. Pemisahan itu memastikan sesi berikutnya langsung memakai konfigurasi yang sudah teruji.

| Jalur | Peran Utama |
| :--- | :--- |
| [GEMINI.md](GEMINI.md) | Aturan inti anti-slop, batas VRAM/storage, dan gerbang wajib sebelum render. |
| [DESIGN.md](DESIGN.md) | Token warna kertas taktil (`#F4EFE6`), hijau cutting mat (`#1B3B2B`), serta dial energi dan ritme. |
| `studio_kit/context_router.py` | Penentu profil editorial dan profil audio dari brief proyek. |
| `studio_kit/beat_sheet.py` | Validasi zero-waste shot, justifikasi B-roll, variasi durasi, serta jeda napas audio. |
| `studio_kit/sound_engine.py` | Mixer 5-stem dengan pemangkasan pita vokal, reverb Great Hall, serta penyeimbang LUFS. |
| `studio_kit/acoustic_audit.py` | Pengukur LUFS, True Peak, mud ratio, dan deteksi dengung frekuensi rendah. |
| `studio_kit/safe_zones.py` | Penjaga koordinat `universal_vertical` dan `youtube_16x9` via Playwright live. |
| `studio_kit/color_grade.py` | Penerapan LUT pada pelat gambar bersih sebelum tipografi dirender. |
| `studio_kit/slide_ramp_engine.py` | Mesin kurva kecepatan, `The WHIP`, `The CRASH`, dan `The ROLL` (`render_barrel_roll_transition`). |
| `studio_kit/veo_bridge.py` | Persiapan frame `veo_bridge.py`, penyambung potong Veo, dan router kredit 3 tingkat. |
| `studio_kit/rotoscope_engine.py` | Pengarah `RVM` dan `SAM 2.1 Tiny` GPU dengan Guided Filter serta pratinjau grid klik. |
| `studio_kit/narrative_composer.py` | Orkestrator render HTML/GSAP/FFmpeg ke MP4 naratif standar 16:9 maupun 9:16. |
| `studio_kit/motifs/` | Enam starter Motif WeftCut (`paper-callout`, `punch-kinetic-caption`, `editorial-quote-card`, `chapter-marker`, `timeline-progress-bar`, `clean-diagram-canvas`). |
| `.agents/skills/` | Paket skill resmi `directing-agy-video`, `managing-video-brand`, `hyperframes*`, `threejs-*`, `gsap-*` (5 skill), `choreograph`, `improve-animations`, `animation-vocabulary`, dan `driving-weftcut`. |
| `tests/test_option_a_stack.py` | Suite regresi 23 pengujian yang menjaga bebas em/en dash, safe-zone, audio, dan router. |

---

## Pustaka Audio Lokal (354 Aset Terindeks)

Seluruh koleksi musik, ambience, foley, dan sisipan efek disimpan di `D:\Clip\Edit\Sound` bersama aset bawaan repositori. Daftar lengkapnya dikompilasi ke `studio_kit/sound_palette_index.json` supaya mudah dicari oleh skrip mixer. Total `354` berkas tersebut berisi `103` SFX CC0, `19` trek Pixabay, `27` SFX CC0 `ghost-editor`, `24` berkas tonal Multiply Sound WAV, `120` efek meme kreator, dan `61` rekaman VoiceFan Rie Kugimiya (`48 kHz` PCM WAV).

| Folder Kategori | Jumlah Aset | Fungsi Produksi |
| :--- | :---: | :--- |
| `01_Music_BGM` | `19` | Musik latar dengan pengosongan pita vokal saat narasi masuk. |
| `02_Ambience_RoomTone` | `7` | Lapisan napas ruangan agar jeda hening tidak terasa kosong total. |
| `03_Transitions_Whoosh_Riser` | `58` | Pengantar perpindahan frame dan aksen kurva kecepatan. |
| `04_Impacts_Hits_Sub` | `53` | Hentakan sub-bass singkat penanda perubahan ide atau cut keras. |
| `05_UI_Foley_Tactile` | `89` | Klik antarmuka, ketikan mekanis, serta foley kertas atau objek nyata. |
| `06_Memes_Comedy_Gaming` | `69` | Sisipan timing komedi maupun montase klip gaming. |
| `07_Anime_Voice_SFX` | `61` | Potongan suara ekspresif karakter beresolusi tinggi. |

---

## Panduan Setup dan Perintah Harian

Pastikan seluruh dependensi Node.js serta lingkungan Python mengarah ke drive `D:` sebelum memulai render atau pengindeksan.

### 1. Inisialisasi Lingkungan Pertama Kali

```powershell
# Pasang GSAP 3.15.1 dan dependensi JS lokal di workspace
cd "d:\Files\Project Iseng\AGY Video Editor"
npm install

# Pastikan alat FFmpeg lokal terdeteksi untuk HyperFrames & OneTake
$env:PATH = "d:\Files\Project Iseng\AGY Video Editor\bin;" + $env:PATH
$env:HYPERFRAMES_FFMPEG_PATH = "d:\Files\Project Iseng\AGY Video Editor\bin\ffmpeg.exe"
$env:HYPERFRAMES_FFPROBE_PATH = "d:\Files\Project Iseng\AGY Video Editor\bin\ffprobe.exe"
```

### 2. Perintah Harian Produksi

```powershell
# Perbarui indeks pustaka suara lokal (354+ aset)
python studio_kit\build_sound_index.py

# Cek apakah transisi butuh GPU lokal atau Google Flow Veo 3.1
python studio_kit\veo_bridge.py route --type the_set --relighting false

# Rotoscoping manusia otomatis memakai RVM GPU di venv terisolasi
tools\roto_venv\Scripts\python.exe studio_kit\rotoscope_engine.py rvm --input klip.mp4 --outdir hasil_roto

# Buat grid koordinat klik untuk segmentasi objek bebas (SAM 2.1 Tiny)
tools\roto_venv\Scripts\python.exe studio_kit\rotoscope_engine.py grid --input klip.mp4 --out preview_grid.jpg

# Siapkan frame pangkal dan ujung sebelum dikirim ke Chrome --autoConnect (Google Flow)
python studio_kit\veo_bridge.py prepare --clip-a clip_a.mp4 --clip-b clip_b.mp4 --outdir out_veo

# Jalankan uji kualitas lengkap repositori (23 kasus uji)
python -m pytest tests\test_option_a_stack.py -v
```

---

## Kumpulan Kajian Teknis (`references/`)

Setiap pembaruan besar dicatat sebagai panduan ringkas. Catatan ini menjaga agar pola kerja yang sudah terbukti tidak hilang antarsesi:

- **v1**: [TRANSITIONS_GUIDE.md](references/transitions_study/TRANSITIONS_GUIDE.md) dan [TEXT_MOTION_GUIDE.md](references/text_motion_study/TEXT_MOTION_GUIDE.md)
- **v2**: [TRANSITIONS_V2_GUIDE.md](references/transitions_study_v2/TRANSITIONS_V2_GUIDE.md) dan [DEPTH_OPTICS_ARCHITECTURE.md](references/depth_optical_study/DEPTH_OPTICS_ARCHITECTURE.md)
- **v3**: [SOUND_CINEMA_ARCHITECTURE.md](references/sound_cinematography_study/SOUND_CINEMA_ARCHITECTURE.md)
- **v4**: [EDITORIAL_CLASSUP_GUIDE.md](references/editorial_classup_study/EDITORIAL_CLASSUP_GUIDE.md)
- **v5**: [NARRATIVE_TYPOGRAPHY_SAFEZONE_GUIDE.md](references/narrative_typography_study/NARRATIVE_TYPOGRAPHY_SAFEZONE_GUIDE.md)
- **v6**: [SLIDE_RAMP_MANIPULATION_GUIDE.md](references/kmn_style_study/SLIDE_RAMP_MANIPULATION_GUIDE.md)
- **v7**: [VEO_FLOW_PIPELINE_GUIDE.md](references/veo_flow_bridge_study/VEO_FLOW_PIPELINE_GUIDE.md)
- **v8**: [LOCAL_ROTOSCOPE_GUIDE.md](references/rotoscope_local_study/LOCAL_ROTOSCOPE_GUIDE.md)
