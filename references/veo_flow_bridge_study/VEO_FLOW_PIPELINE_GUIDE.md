# Pipeline Hibrida AGY Studio dan Google Flow Veo 3.1 (Chrome AutoConnect)

Dokumen ini merangkum alur kerja enam fase untuk video dengan jembatan AI. Penataan lokal di `studio_kit/` digabungkan dengan generasi Veo 3.1 pada akun Google AI Pro lewat `chrome-devtools-mcp` (`--autoConnect`) agar pemakaian kredit Flow tetap hemat dan terkendali. Transisi gerak kamera tetap berjalan lokal tanpa biaya tambahan.

*(Catatan penulisan: dokumen ini memakai laras semiformal netral karena belum tersedia contoh tulisan pribadi dari pengguna untuk kalibrasi gaya suara.)*

## 1. Peta Enam Fase Alur Kerja

```text
[Fase 0: Router Transisi Lokal vs Veo]
   ├── WHIP / CRASH / ROLL ---------> slide_ramp_engine.py (Gratis Lokal)
   └── SET / SEAMLESS / ARC --------> [Fase 1: Ekstrak Frame & Prompt]
                                              |
                                     [Fase 2: Gerbang Izin Kredit User]
                                              | (ACC User)
                                     [Fase 3: Chrome MCP ke Google Flow]
                                              | (Unduh MP4 Veo)
                                     [Fase 4: Jahit Mulus & Color LUT]
                                              |
                                     [Fase 5: Tipografi & Audio 5-Stem]
                                              |
                                     [Fase 6: Audit Audio & Kontak Visual]
```

## 2. Penjelasan Detail Tiap Fase

### Fase 0: Pemilihan Mesin Transisi (`route_transition_engine`)
Sebelum memanggil model generatif, skrip `studio_kit/veo_bridge.py` memeriksa jenis transisi pada adegan. Transisi `the_whip`, `the_crash` (occlusion wipe), dan `the_roll` (putaran 360 derajat `render_barrel_roll_transition`) diarahkan ke `studio_kit/slide_ramp_engine.py` secara gratis. Jembatan Veo 3.1 di Google Flow hanya akan dipakai untuk transisi `the_set`, `the_seamless`, atau `the_arc` yang harus membangun ruang baru di antara dua klip terpisah. Biayanya tetap terkendali.

### Fase 1: Ekstraksi Titik Batas & Prompt Lokal (`prepare_bridge`)
Skrip membaca resolusi serta laju bingkai dari `clip_a` dan `clip_b` lewat `bin/ffprobe.exe`. Fungsi `extract_boundary_frame` mengambil frame terakhir `clip_a` menjadi `start_frame.png` beserta frame pertama `clip_b` menjadi `end_frame.png` dengan pemotongan aspek yang seragam. Setelah kedua gambar tersebut siap, skrip membuat pratinjau `endpoints_preview.jpg` bersama berkas `manifest.json`.

### Fase 2: Gerbang Persetujuan Kredit (`credit_gate`)
Pemakaian kredit Google Flow tidak pernah berjalan tanpa izin. Agen akan memperlihatkan `endpoints_preview.jpg` dan perkiraan biaya kepada pengguna sebelum menekan tombol generate. Sebagai patokan, `veo_3_1_lite` memakai sekitar 10 kredit, `veo_3_1_fast` sekitar 20 kredit, serta `veo_3_1_quality` sekitar 100 kredit. Proses berhenti aman sampai persetujuan diberikan.

### Fase 3: Eksekusi Chrome MCP (`--autoConnect`) pada Sesi Pre-Login
Konfigurasi global `chrome-devtools-mcp` memakai argumen `--autoConnect` supaya dapat menyambung ke jendela Chrome yang sudah mengaktifkan remote debugging melalui halaman `chrome://inspect/#remote-debugging`. Langkah kerjanya singkat dan aman:
1. Agen memeriksa tab aktif Google Flow lewat `list_pages`, lalu membaca elemen kontrol memakai `take_snapshot`.
2. Jika halaman meminta login ulang atau muncul tantangan verifikasi manusia, proses berhenti langsung dan pengguna menyelesaikannya sendiri di layar Chrome.
3. Pada antarmuka `Frames to Video`, agen mengunggah `start_frame.png` dan `end_frame.png` memakai `upload_file`, mengisi kotak prompt lewat `fill`, klik tombol pembuatan video sesuai izin kredit, lalu menyimpan MP4 hasil unduhan ke folder proyek.

### Fase 4: Penjahitan Mulus Lokal (`stitch_bridge`)
Video mentah dari model AI sering menaruh beberapa frame diam di kedua ujung klip. Kondisi itu membuat sambungan terasa patah saat diputar. Fungsi `detect_static_seam_trim` membandingkan ujung MP4 Veo terhadap kedua frame batas untuk memangkas bagian yang beku. Isi gerak di tengah dipetakan melalui kurva kecepatan lonceng (`_remap_bell_ramp`), diberi blur vektor optis `apply_optical_flow_rsmb`, dan disatukan warnanya memakai preset `.cube` LUT dari `studio_kit/color_grade.py`.

### Fase 5: Lapisan Tipografi & Tata Suara 5-Stem
Elemen teks bergaya `@johnbucog` ditaruh di atas pelat warna bersih setelah sambungan selesai dijahit, termasuk efek Circular Arc, Subject Depth Sandwich lewat `occlusion_cutout.py`, kilatan mosaik singkat, dan susunan kata kiri-kanan wajah di area aman `safe_zones.py`. Tata suara diracik lewat `studio_kit/sound_engine.py` pada lima jalur audio dari pustaka lokal `D:\Clip\Edit\Sound`.

### Fase 6: Uji Kualitas Ganda Sebelum Penyerahan
Setiap hasil penjahitan menghasilkan lembar `seam_audit_sheet.jpg` berisi enam cuplikan kritis (`A -2f`, `A last`, `Veo in`, `Veo mid`, `Veo out`, `B first`) agar Anda dapat memeriksa kecocokan warna maupun kehalusan sambungan secara langsung lewat `read_file`. Pada sisi suara, `studio_kit/acoustic_audit.py` memeriksa kenyaringan LUFS serta kebersihan pita frekuensi sesuai profil video yang dipilih. Hasil akhirnya terverifikasi penuh.
