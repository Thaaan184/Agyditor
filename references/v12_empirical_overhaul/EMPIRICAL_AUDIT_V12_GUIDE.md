# Riset Empiris Audit Kegagalan Showcase v11 dan Rombak Dapur Editing Studio v12

Catatan penyusunan: dokumen ini ditulis memakai laras semiformal netral tanpa kalibrasi suara pribadi penulis karena tidak ada berkas contoh tulisan milik pengguna. Seluruh angka, nama berkas, dan metrik berikut diukur langsung pada drive `D:` dengan Python, OpenCV, `librosa`, FFmpeg, dan Chromium Playwright.

---

## 1. Mengapa Video Showcase v11 Terasa Seperti Slide Presentasi

Pengujian atas berkas `projects/showcase_v11_master/master_v1_v11_16x9.mp4` (`449,85` detik, `1920x1080`, `60 fps`) membuka jurang besar antara prinsip 45 video rujukan YouTube dan hasil akhir studio. Kegagalan ini tidak datang dari satu kekeliruan tunggal. Masalahnya menyebar di lima lapis dapur produksi sekaligus.

| Dimensi Uji | Temuan Empiris Showcase v11 | Acuan 45 Video YouTube | Status |
|---|---|---|---|
| Frame diam total (`diff < 1,0/255`) | `30,4%` dari total film (Act 2 `61,8%`, Act 8 `97,1%`, Act 9 `91,8%`) | Hampir `0%` pada suntingan hiburan dan editorial aktif | Gagal berat |
| Porsi slide HTML / Bootstrap / foto diam | `74,9%` durasi (`160,0s` slide HTML, `43,5s` foto JPEG Openverse, `133,5s` footage tertutup kartu web) | `0%` kartu web Bootstrap di atas rekaman game atau sinematik | Gagal berat |
| Transisi video nyata antar Act | `0` wipe masking, `0` occlusion, `10` potong mentah `concat -c copy` | Transisi bermotivasi gerak (`FZS0olGLPIw`, `EWqrpI1IAyI`, `XLMHpphSxJQ`, `uSFLQ5bfKps`) | Gagal berat |
| Sinkronisasi potong ke ketukan musik | Galat rata-rata `94,7 ms`; `7` dari `10` potong utama meleset `> 60 ms` (puncak `160,6 ms`) | Potong dan hentakan menempel di kisaran `0-50 ms` dari beat (`tzfzkTAQsnE`, `PLZRzKMxsqE`) | Gagal berat |
| Pemanfaatan bank SFX lokal `D:\Clip\Edit\Sound` | `0` dari `339` file lokal (`03..07`) terpakai di `beat_sheet.json`; `3` file awal diulang `6` kali (`unique_sfx_ratio = 26,3%`) | Variasi foley spesifik tiap aksi (`I66_LmOTlSk`, `R2v8AcMg7j8`, `XFEjqrIwgIg`) | Gagal berat |
| Kebersihan harmoni musik | `2` tabrakan lagu sekaligus (`valorant_theme` menimpa `volatile_reaction` di `7,0s`; `all_my_fellaz` menimpa `sneaky_snitch` di `230,5s`) | Satu trek harmonis aktif pada satu waktu; musik dipotong atau dirundukkan sebelum sting | Gagal berat |
| Relevansi B-roll dan meme | Foto stok cewek ala Victoria berbingkai Polaroid dengan label debug `SILENCE POCKET 0.45s + MEME STING`, ditambah foto awan dan lorong tua `12` detik di tengah clutch Valorant | Potongan budaya lokal (MILYHYA, Windah), zoom wajah mentah, dan `6` jembatan match-cut (`CGzyD_54ajU`) | Gagal berat |

Hanya `25,1%` durasi film yang memuat rekaman bersih tanpa kartu web. Modul gerak yang sudah dibangun sejak v1 sampai v11 (`keyframe_rig.js`, `optical_stage.js`, `occlusion_cutout.py`, dan enam Motif WeftCut) bahkan tidak dipanggil sekali pun di `render_acts.py`. Hasil rotoscope `SAM 2.1` pun akhirnya cuma dipajang sebagai slide perbandingan skor.

---

## 2. Mengapa Seluruh Gerbang Lama Meloloskan Produk Gagal

Akar masalah terdalam dari kegagalan ini adalah kebiasaan mengejar keluaran `"ok": true` dari skrip otomatis (*checklist theater*). Lima celah pada dapur v11 membuat video bergaya Bootstrap lolos tanpa satu pun galat keras.

1. **Audit `safe_zones.py` hanya mengecek margin layar tanpa memeriksa isi visual di dalamnya.** Kartu gelap bulat ala Bootstrap (`border-radius: 12px`), huruf `Anchor` yang terpotong pada kotak SVG Act 2C, dan nama skrip `beat_sheet.py` lolos begitu saja.
2. **Aturan `beat_sheet.py` tidak membatasi porsi slide HTML maupun pengulangan SFX.** Selama kolom teks `visual_cause` terisi, validator tetap meloloskan `160` detik slide statis dan pemakaian ulang `3` berkas SFX yang sama berturut-turut.
3. **Belum tersedia mesin kompositor transisi video di Python.** Modul `narrative_composer.py` baru mendukung potong langsung dan fade biasa, sehingga `render_acts.py` menulis narasi *Match-Cut Split Wipe* di JSON sementara videonya disambung lewat `concat -c copy`.
4. **Pengaturan bawaan `sound_engine.py` terlalu statis dan abai pada tabrakan nada.** Seluruh `367` aset `D:\Clip\Edit\Sound` sebenarnya sudah terindeks di `sound_palette_index.json`, tetapi `add_layered_transition` menanam tiga ID bawaan yang terus berulang dan tidak mengecek tumpang tindih dua lagu sekaligus.
5. **Batas minimal di `broll_planner.py` mendorong pengisian stok paksa.** Tekanan mengejar rasio `30%` berujung pada penyisipan foto JPEG Openverse tanpa kaitan visual dengan adegan Valorant maupun kultur humor penonton Indonesia.

---

## 3. Rombak Teknis Dapur Editing (`studio_kit/` v12)

Seluruh celah di atas sekarang ditutup langsung pada kode `studio_kit/`. Setiap gerbang baru juga sudah diuji balik ke berkas gagal `showcase_v11_master` agar kesalahannya tertolak sebelum render dimulai.

### 3.1 Mesin Transisi Video Nyata (`studio_kit/transition_engine.py`)

Modul baru ini menggantikan potongan mentah `concat -c copy` dengan enam kompositor Python berbasis OpenCV dan FFmpeg yang merujuk ke Batch 1, Batch 3, dan Batch 9:

* `render_occlusion_wipe` menjalankan sapuan objek latar depan tiga lapis (`XLMHpphSxJQ`).
* `render_cutout_slide_in` mendukung geser siluet beku (`wkbAl3Y2DnM`) serta *Pop-Up Overshoot* berjangkar bawah `0,12 -> 1,06 -> 1,00` (`AkvzW2O0UeA`).
* `render_flash_cutout_strobe` menghasilkan kilatan siluet putih buram ritmis tepat menuju titik potong (`dHAx3HSVDLA`).
* `render_directional_whip_blur` membuat sapuan cermin `BORDER_REFLECT_101` dengan buram gerak terarah (`uSFLQ5bfKps`).
* `render_angled_mask_wipe` membentuk tirai miring bertepi halus bersama counter-zoom (`rK6t1utoWrc` dan `ruwVARuOkqA`).
* `render_depth_text_sandwich` mengomposit tiga lapis nyata (`footage -> teks kinetik -> subjek SAM 2.1/RVM`). Dengan begitu, rotoscope bekerja di dalam film dan tidak lagi dijadikan slide laporan.
* `normalize_stream_parity` menyeragamkan seluruh klip ke `h264 High`, `yuv420p` rentang TV `bt709`, dan skala waktu `15360`. Langkah ini menutup risiko pergeseran warna `yuvj420p` saat penggabungan akhir.

### 3.2 Gerbang Anti-Bootstrap, Anti-Overflow, dan Audit Frame Diam (`studio_kit/craft_gate.py`)

Fungsi `audit_dom_editorial_craft` yang terhubung langsung ke `safe_zones.audit_html_stage_complete` memindai DOM Chromium dan memutus proses jika muncul kartu web buram di atas footage (`BOOTSTRAP_WEB_CARD`). Pemeriksaan yang sama turut menangkap huruf terpotong pada kotak SVG (`TEXT_CLIP_OVERFLOW`), istilah dapur internal berupa label `SILENCE POCKET` atau akhiran `.py` (`META_PIPELINE_JARGON`), serta adegan gerak yang ternyata beku. Pada tahap pasca-render, `audit_video_stillness` langsung menolak MP4 apabila proporsi frame diam melampaui `15%`.

Pengujian balik atas empat panggung gagal `showcase_v11_master` membuktikan gerbang ini bekerja tegas. Panggung `stage_act2_3d_ui.html` memicu `9` pelanggaran, sementara `stage_act3_overlays.html` langsung menangkap kartu gelap `#hudCallout`, lalu `stage_act5_comedy_dom.html` tertahan karena kartu Polaroid bersama label `SILENCE POCKET` dan `MEME STING` (`7` pelanggaran), dan `stage_act8_review_audit.html` menghasilkan `11` pelanggaran.

### 3.3 Tata Suara Terkunci Beat, Anti-Pengulangan SFX, dan Anti-Tabrakan Lagu (`sound_engine.py` & `acoustic_audit.py`)

Perbaikan audio menambah empat kontrol baru pada mesin lima jalur:

1. **Grid Beat dan Penjajaran Potongan:** `extract_beat_grid` dan `snap_time_to_beat` mengekstrak ketukan lagu memakai `librosa`, lalu `audit_beat_grid_alignment` di `acoustic_audit.py` langsung menolak suntingan jika galat rata-rata melewati `65 ms` atau lebih dari `40%` potongan keluar dari beat. Hasilnya tegas. Berkas showcase v11 gagal pada `94,7 ms` dengan `7/10` potongan off-beat.
2. **Rotasi SFX Lokal Anti-Pengulangan:** `pick_varied_asset` merotasi seluruh `339` aset lokal di `D:\Clip\Edit\Sound\03..07` dengan jeda lima kali pakai, sementara `add_layered_transition` memakai bawaan `"auto"` agar tiga lapis Sub, Mid, dan Air tidak pernah mendaur ulang tiga berkas awal yang sama.
3. **Pelindung Tabrakan Harmoni Musik:** Setiap segmen lagu dan sting musikal dicatat pada `_music_spans`, sehingga `check_harmonic_clashes` menandai tumpang tindih dua lagu tanpa kantong hening dan opsi `auto_duck_music_db` di `add_asset_cue` merundukkan musik dasar otomatis saat sting masuk.
4. **Audit Keberagaman SFX:** `beat_sheet.py` dan `acoustic_audit.audit_sfx_diversity` menggagalkan rencana maupun mix jika rasio SFX unik turun di bawah `45%` atau jika tumpukan hero yang sama diulang tiga kali beruntun.

### 3.4 Disiplin B-Roll Kontekstual, Tipografi Tanpa Kotak, dan Rencana Animasi

Gerbang `broll_planner.py` kini melarang foto stok Openverse atau Wikimedia dipakai sebagai meme reaksi (`GENERIC_STOCK_AS_MEME`). Foto diam dibatasi maksimal `4,0` detik per slot dan `10%` dari total durasi (`STATIC_PHOTO_BROLL_OVERUSE`). Setiap slot stok wajib menyertakan `scene_match_link`, sedangkan proyek game atau sinematik bebas memilih `0%` stok eksternal tanpa penalti.

Di sisi visual, `studio_kit/tactile_scene_kit.html` menambah kelas `.speaker-pill.is-boxless` yang meniru gaya teks komedi game MILYHYA tanpa kotak latar sekaligus menghapus garis tebal `border-left: 7px` pada `.paper-frame`. Pembenahan itu masih dilengkapi pembatasan kertas kraft serta cutting mat khusus untuk tutorial pada `DESIGN.md` dan `GEMINI.md`, sedangkan rencana penyempurnaan gerak lanjutan dicatat di `animation-plans/` mengikuti kaidah `improve-animations`. Fokus utamanya jelas. Rekaman asli harus kembali memimpin layar.

---

## 4. Alur Wajib Sebelum Memulai Video Baru (5 Fase Pra-Edit v12)

Sebelum satu frame pun dirender pada proyek berikutnya, `directing-agy-video/SKILL.md` mengunci lima fase berurutan:

1. **Fase 0 (Brief, Kultur, dan Jangkar Referensi):** Tentukan audiens, register humor atau sinematik, batas tanpa kartu web, serta `1` sampai `3` rujukan pasti dari 45 video YouTube. Untuk game Indonesia, kunci gaya MILYHYA atau Windah; untuk esai hening, pakai acuan Luda.
2. **Fase 1 (Bedah Rekaman Mentah dan Bank SFX Lokal):** Periksa lembar kontak seluruh klip asli agar setiap momen penting tercatat. Buang jeda kosong lewat `takes_dom.py`, catat arah gerak kamera, lalu pilih calon SFX lokal dari `D:\Clip\Edit\Sound\03..07`.
3. **Fase 2 (Musik Dulu, Kunci Beat Grid):** Pilih lagu utama sebelum memotong klip. Ukur tangga nada dengan `detect_musical_key` dan titik beat lewat `extract_beat_grid`, lalu jajar seluruh potong serta kantong hening memakai `snap_time_to_beat`.
4. **Fase 3 (Papan Cerita Tanpa PPT, B-Roll Match-Cut, dan Kontrak Transisi):** Jaga porsi rekaman asli tetap dominan (`>= 80%` pada hiburan dan game). Ajukan rencana B-roll yang hanya memakai jembatan *match-cut* tanpa foto stok acak. Tetapkan mesin transisi nyata pada `transition_engine.py` atau `slide_ramp_engine.py`, lalu loloskan `beat_sheet.py` bersama `broll_planner.py`.
5. **Fase 4 dan 5 (Mix 5-Stem Dulu, Audit DOM Anti-Bootstrap, lalu Uji Tonton 5 Detik di 1080p):** Rampungkan audio lebih dulu dan pastikan `audit_beat_grid_alignment` bersama `audit_sfx_diversity` lulus. Audit DOM panggung dengan `safe_zones.audit_html_stage_complete` sebelum render final berparitas `yuv420p`. Terakhir, jalankan `audit_video_stillness` dan periksa minimal `6` frame penuh `1920x1080` lewat `read_file` sebelum menyerahkan hasil.
