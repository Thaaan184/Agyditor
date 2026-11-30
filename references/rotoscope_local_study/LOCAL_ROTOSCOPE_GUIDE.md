# Panduan Rotoscope Lokal GTX 1650 untuk Efisiensi Kredit Google Flow

Dokumen ini menjelaskan arsitektur rotoscope lokal gratis di `studio_kit/rotoscope_engine.py` beserta cara menekan pemakaian kredit Google Flow hingga batas minimum. Seluruh inferensi GPU berjalan lewat environment CUDA terisolasi `tools/roto_venv`. Lokasi cache tersebut ditempatkan di `tools/roto_cache` pada drive `D:` supaya drive `C:` tetap lega.

*(Catatan penulisan: dokumen ini memakai laras semiformal netral karena belum tersedia contoh tulisan pribadi dari pengguna untuk kalibrasi gaya suara.)*

## 1. Masalah Lama dan Perbaikan Lingkungan GPU

Pada pemeriksaan awal, Python global sistem ini hanya memasang PyTorch versi CPU (`cuda=False`). Kondisi itu membuat pemotongan latar belakang lewat `rembg` berjalan lambat tanpa akselerasi kartu grafis. Pemotongan berbasis gambar diam itu juga sering memicu kedipan antarbanyak frame karena tidak menyimpan riwayat temporal. Sekarang studio memakai `tools/roto_venv` berbasis PyTorch `2.6.0+cu124` untuk kartu grafis NVIDIA GTX 1650 (4 GB VRAM). Performa pemotongannya melonjak jauh.

## 2. Perbandingan Dua Mesin Komersial-Aman di GTX 1650

Uji coba nyata pada klip pembicara lokal `veo_talk_en.mp4` membuktikan kedua mesin berjalan stabil di bawah batas 4 GB VRAM:

| Mesin | Lisensi | Target Utama | Hasil Uji Nyata GTX 1650 | Catatan Teknis Wajib |
| :--- | :--- | :--- | :--- | :--- |
| **RobustVideoMatting (`MobileNetV3`)** | GPL-3.0 | Subjek manusia tunggal + rambut halus | Puncak **`148.3 MiB`** VRAM, **`7.98 FPS`** (48 frame dalam `6.01 dtk` termasuk muat bobot) | Pakai `float16` CUDA dengan `downsample_ratio=0.30-0.35` dan memori ConvGRU |
| **SAM 2.1 (`hiera_tiny`) + Guided Filter** | Apache-2.0 | Objek bebas, tangan, produk, atau pemisahan podium | Puncak **`758.7 MiB`** VRAM, **`0.45 FPS`** (24 frame pertama termasuk muat bobot HF) | Wajib `torch.float16` (bukan `bfloat16`), CPU offload, plus chunk 45 frame |

Model `MatAnyone` memang menghasilkan tepian rambut sangat halus, tetapi lisensi `NTU S-Lab 1.0` melarang pemakaian komersial untuk proyek klien. Jalur utama studio memilih kombinasi **RVM + SAM 2.1 Hiera Tiny + OpenCV Guided Filter** yang sah untuk proyek pribadi maupun klien berbayar.

## 3. Hierarki Tiga Tingkat agar Google Flow Tetap Hemat

Penentuan jalur efek mengikuti router di `studio_kit/veo_bridge.py` (`route_transition_engine`) sebelum ada kredit yang keluar:

1. **Tingkat 1, Lokal Gratis (`slide_ramp_engine.py`):** transisi `the_whip`, `the_crash`, dan `the_roll` (putaran 360 derajat `render_barrel_roll_transition`) selesai di mesin lokal tanpa biaya.
2. **Tingkat 2, Rotoscope GPU Lokal (`rotoscope_engine.py`):** efek ganti latar `the_set` tanpa perubahan pantulan cahaya ekstrem maupun teks Depth Sandwich di belakang badan dikerjakan di GTX 1650. Mesin ini juga memisahkan subjek dari podium untuk menghasilkan `matte.mp4` serta `foreground_alpha.mov` (RGBA lossless) tanpa kredit Flow sama sekali.
3. **Tingkat 3, Jembatan Veo 3.1 (`veo_bridge.py`):** Google Flow hanya dipanggil untuk adegan yang memang menciptakan ruang kamera 3D baru seperti `the_arc` 180 derajat penuh atau `the_seamless`. Pemakaiannya juga berlaku pada `the_set` yang menuntut perubahan pantulan cahaya besar di wajah (`relighting_required=True`).

## 4. Alur Kerja Praktis Saat Pemakaian di Proyek

Untuk subjek manusia tunggal, langsung panggil fungsi `run_rvm_matting`. Tepian rambut akan keluar halus tanpa perlu menentukan titik koordinat. Jika di layar ada benda mati atau podium yang harus dipisahkan dari pembicara, jalankan `make_click_grid_preview` guna melihat angka piksel pada kisi kuning `80x60`. Setelah titik positif (`label=1`) dan pengecualian (`label=0`) dipilih, jalankan `run_sam2_matting` dengan `apply_guided_refine=True`. Periksa hasil akhirnya melalui `roto_qa_sheet.jpg` sebelum masuk ke penyuntingan.
